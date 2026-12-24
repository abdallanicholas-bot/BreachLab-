"""Convert evidence into bounded, source-attributed observations."""
import csv
import io
import json
import re
from datetime import datetime, UTC
from email.utils import parsedate_to_datetime

from .artifacts import browser, registry, enrich
from .mail.indicators import defang
from .mail.parser import CONTROL

PREFIX = re.compile(r"^(\d{4}-\d\d-\d\d[T ]\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:?\d\d)?|[A-Z][a-z]{2}\s+\d{1,2} \d\d:\d\d:\d\d)\s+(.*)")
CLASSES = {
    "Authentication": ("auth", "logon", "login", "sshd", "password", "sign-in"),
    "Process": ("process", "spawned", "exec", "pid="),
    "File": ("file", "download", "attachment"),
    "Network": ("network", "connection", "firewall", "dns", "flow"),
    "Email": ("email", "mailbox"),
    "Browser": ("browser", "visit", "history"),
    "Alert": ("alert", "anomaly", "suspicious"),
}
WINDOWS = {4624: "Authentication", 4625: "Authentication", 4634: "Authentication",
           4688: "Process", 4689: "Process", 4663: "File", 5156: "Network", 5152: "Network"}


def validate(raw, kind):
    if kind in ("reg","db","sqlite"):
        if next((registry if kind=="reg" else browser)(raw), None) is None:
            raise ValueError
        return
    if kind == "evtx":
        if (not raw.startswith(b"ElfFile\x00") or len(raw) < 69632
                or raw[4096:4104] != b"ElfChnk\x00"):
            raise ValueError
        return
    text = raw.decode("utf-8-sig")
    if "\x00" in text or not text.strip():
        raise ValueError
    if kind == "csv":
        rows = csv.reader(io.StringIO(text), strict=True)
        header = next(rows, [])
        if len(header) < 2 or len({h.strip().casefold() for h in header}) != len(header) or not all(h.strip() for h in header):
            raise ValueError
        if any(len(row) != len(header) for row in rows if row):
            raise ValueError
    if kind in ("json", "jsonl"):
        if kind == "jsonl":
            if any(line.strip() and not isinstance(json.loads(line), dict) for line in io.StringIO(text)):
                raise ValueError
        else:
            docs = json.loads(text)
            if not isinstance(docs, dict) and not (isinstance(docs, list) and all(isinstance(d, dict) for d in docs)):
                raise ValueError


def timestamp(value, year):
    assumption = ""
    try:
        if re.match(r"^[A-Z][a-z]{2}\s+\d{1,2} ", value):
            dt = datetime.strptime(str(year) + " " + value, "%Y %b %d %H:%M:%S")
            assumption = f"Year {year} inferred from import. "
        elif re.fullmatch(r"\d{10}|\d{13}", value):
            dt = datetime.fromtimestamp(int(value) / (1000 if len(value) == 13 else 1), UTC)
        else:
            try:
                dt = datetime.fromisoformat(value.removesuffix(" UTC"))
            except ValueError:
                dt = parsedate_to_datetime(value)
        if dt.tzinfo is None:
            assumption += "UTC assumed."
            dt = dt.replace(tzinfo=UTC)
        return dt.astimezone(UTC).isoformat(timespec="milliseconds"), assumption
    except (ValueError, TypeError, OverflowError, OSError, IndexError):
        return None, "Time unavailable or unrecognized."


def windows(raw):
    from evtx import PyEvtxParser

    parser = PyEvtxParser(io.BytesIO(raw), number_of_threads=1, validate_checksums=True)
    for record in parser.records_json():
        event = json.loads(record["data"])["Event"]
        system, fields = event["System"], event.get("EventData") or {}
        if not isinstance(fields, dict):
            fields = {}
        code = system.get("EventID")
        if isinstance(code, dict):
            code = code.get("#text")
        yield {
            "eventid":code,"process":fields.get("NewProcessName") or fields.get("ProcessName"),
            "path":fields.get("ObjectName"),"ip":fields.get("DestAddress") or fields.get("IpAddress"),
            "timestamp": record["timestamp"], "host": system.get("Computer"),
            "category": WINDOWS.get(int(code or 0), "Windows"),
            "description": f"Event {code} · Record {record['event_record_id']} · {fields}",
            "user": fields.get("TargetUserName") or fields.get("SubjectUserName"),
            "indicator": fields.get("DestAddress") or fields.get("IpAddress") or fields.get("ObjectName"),
            "pid": fields.get("NewProcessId") or fields.get("ProcessId"),
            "ppid": fields.get("ProcessId") if fields.get("NewProcessId") else None,
        }


def rows(raw, kind):
    if kind in ("reg","db","sqlite"):
        yield from (registry if kind=="reg" else browser)(raw)
        return
    if kind == "evtx":
        yield from windows(raw)
        return
    text = raw.decode("utf-8-sig")
    if kind == "csv":
        yield from csv.DictReader(io.StringIO(text))
    elif kind in ("json", "simulation"):
        doc = json.loads(text)
        if isinstance(doc, dict):
            if "Browser History" in doc or "Downloads" in doc:
                for item in doc.get("Browser History",[]):
                    yield {"category":"Browser",**item}
                for item in doc.get("Downloads",[]):
                    yield {"category":"Browser","action":"Download",**item}
                return
            doc = doc.get("events",[doc])
        if not isinstance(doc, list):
            raise ValueError
        yield from doc
    elif kind == "jsonl":
        for line in text.splitlines():
            if line.strip():
                yield json.loads(line)
    else:
        for line in text.splitlines():
            if not line.strip():
                continue
            match = PREFIX.match(line)
            date, description = match.groups() if match else ("", line)
            row = {k: v for k, v in re.findall(r"\b(user|host|pid|ppid|indicator|file|ip|process|path|sha256|domain)=([^\s]+)", description)}
            if "sshd" in description:
                user = re.search(r"(?:for|user=) (?:invalid user )?(\S+)", description)
                if user:
                    row.setdefault("user", user[1])
                row.setdefault("host", description.split()[0])
                peer = re.search(r"\bfrom ([a-fA-F0-9:.]+)",description)
                if peer:
                    row["ip"] = peer[1]
            yield {**row, "timestamp": date, "description": description}


def normalize(row, year):
    if not isinstance(row, dict):
        raise ValueError
    fields = {str(k).strip().lower(): CONTROL.sub("�", str(v)) for k, v in row.items() if v is not None}

    def get(*keys):
        return next((fields[k] for k in keys if fields.get(k)), "")

    original = get("timestamp", "time", "datetime", "date", "created_at", "last_visit_time", "modified")
    if not original and get("chromium_usec"):
        original = get("chromium_usec")
        from datetime import timedelta
        stamp = (datetime(1601,1,1,tzinfo=UTC) + timedelta(microseconds=int(original))).isoformat(timespec="milliseconds")
        note = "Converted from Chromium microseconds since 1601."
    elif not original and get("time_usec"):
        original = get("time_usec")
        if re.fullmatch(r"[0-9]{1,17}", original):
            stamp = datetime.fromtimestamp(int(original) // 1000000, UTC).replace(
                microsecond=int(original) % 1000000).isoformat(timespec="milliseconds")
            note = "Converted from Unix microseconds."
        else:
            stamp, note = None, "Invalid microsecond timestamp."
    else:
        stamp, note = timestamp(original, year)
    description = get("description", "message", "event", "title", "action", "path", "url") or str(row)
    kind = get("category", "type")
    if kind.lower() in {key.lower() for key in CLASSES} | {"windows","registry"}:
        category = kind.capitalize()
    else:
        hint = (kind + " " + description).lower()
        category = next((key for key, words in CLASSES.items() if any(w in hint for w in words)),
                        "Browser" if get("url") else "Other")
    category, extra = enrich(get,category,description)
    if len(description) > 750:
        note += " Display shortened."
    return dict(fields=json.dumps(extra), stamp=stamp, original=original[:120], assumption=note, description=defang(CONTROL.sub("�", description[:750])),
                category=category, actor=get("user", "actor", "username")[:100],
                host=get("host", "computer", "device")[:140], pid=get("pid", "process_id")[:40],
                parent=get("ppid", "parent", "parent_id")[:40],
                indicator=defang(get("indicator", "ip", "domain", "file", "url", "path")[:300]))


def parse_log(raw, kind, year):
    events = []
    for row in rows(raw, kind):
        if len(events) >= 20000:
            raise ValueError
        events.append(normalize(row, year))
    if not events:
        raise ValueError
    return {"events": events}
