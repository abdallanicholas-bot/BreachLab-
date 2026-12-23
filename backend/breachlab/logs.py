"""Convert evidence into bounded, source-attributed observations."""
import csv
import io
import json
import re
from datetime import datetime, UTC
from email.utils import parsedate_to_datetime

from .mail.indicators import defang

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
            "timestamp": record["timestamp"], "host": system.get("Computer"),
            "category": WINDOWS.get(int(code or 0), "Windows"),
            "description": f"Event {code} · Record {record['event_record_id']} · {fields}",
            "user": fields.get("TargetUserName") or fields.get("SubjectUserName"),
            "indicator": fields.get("DestAddress") or fields.get("IpAddress") or fields.get("ObjectName"),
            "pid": fields.get("NewProcessId") or fields.get("ProcessId"),
            "ppid": fields.get("ProcessId") if fields.get("NewProcessId") else None,
        }


def rows(raw, kind):
    if kind == "evtx":
        yield from windows(raw)
        return
    text = raw.decode("utf-8-sig")
    if kind == "csv":
        yield from csv.DictReader(io.StringIO(text))
    elif kind in ("json", "simulation"):
        doc = json.loads(text)
        if isinstance(doc, dict):
            doc = doc.get("events", doc.get("Browser History", [doc]))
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
            row = {k: v for k, v in re.findall(r"\b(user|host|pid|ppid|indicator|file|ip)=([^\s]+)", description)}
            if "sshd" in description:
                user = re.search(r"(?:for|user=) (?:invalid user )?(\S+)", description)
                if user:
                    row.setdefault("user", user[1])
                row.setdefault("host", description.split()[0])
            yield {**row, "timestamp": date, "description": description}


def normalize(row, year):
    if not isinstance(row, dict):
        raise ValueError
    fields = {str(k).lower(): str(v) for k, v in row.items() if v is not None}

    def get(*keys):
        return next((fields[k] for k in keys if fields.get(k)), "")

    original = get("timestamp", "time", "datetime", "date", "created_at", "last_visit_time", "modified")
    if not original and get("time_usec").isdigit():
        original = str(int(get("time_usec")) // 1000)
    stamp, note = timestamp(original, year)
    description = get("description", "message", "event", "title", "action", "path", "url") or str(row)
    kind = get("category", "type")
    if kind.lower() in {key.lower() for key in CLASSES} | {"windows"}:
        category = kind.capitalize()
    else:
        hint = (kind + " " + description).lower()
        category = next((key for key, words in CLASSES.items() if any(w in hint for w in words)),
                        "Browser" if get("url") else "Other")
    if len(description) > 750:
        note += " Display shortened."
    return dict(stamp=stamp, original=original[:120], assumption=note, description=defang(description[:750]),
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
