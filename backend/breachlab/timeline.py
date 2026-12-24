import hashlib
import json

from fastapi import APIRouter, HTTPException, Query, Request

from .observations import capture, capture_events
from . import vault
from .evidence import history, require_case
from .logs import normalize
from .mail.service import parse_in_worker
from .storage import database

router = APIRouter(prefix="/api/cases/{case}/events")
JOIN = """ FROM events v JOIN case_evidence c ON c.evidence_id=v.evidence_id
           JOIN evidence e ON e.id=v.evidence_id WHERE c.case_id=? """
FIELDS = "SELECT v.*, e.name AS source, e.lab_id"


def insert_events(db, key, items):
    db.executemany("""INSERT INTO events
        (evidence_id,ordinal,stamp,original,category,description,host,actor,indicator,pid,parent,assumption,fields)
        VALUES (:key,:ordinal,:stamp,:original,:category,:description,:host,:actor,:indicator,:pid,:parent,:assumption,:fields)""",
        ({**item, "key": key, "ordinal": n} for n, item in enumerate(items, 1)))
    capture(db,key)
    capture_events(db,key)
    history(db, key, "Timeline indexed", f"{len(items)} events · log-2")


def index_source(path, key):
    with database(path) as db:
        item = db.execute("SELECT * FROM evidence WHERE id=?", (key,)).fetchone()
        mail = db.execute("SELECT result FROM analyses WHERE evidence_id=? AND kind='email'", (key,)).fetchone()
        try:
            raw = vault.read(db, item)
            observed = hashlib.sha256(raw).hexdigest()
        except vault.pyrage.DecryptError:
            observed = "Protected original unreadable"
    if observed != item["sha256"]:
        with database(path) as db:
            history(db, key, "Mismatch", observed)
        raise HTTPException(409, "Hash mismatch. Review custody history.")
    year = int(item["created_at"][:4])
    if mail:
        report = json.loads(mail[0])
        indicator = report["urls"][0]["host"] if report["urls"] else ""
        events = [normalize({"category": "Email", "timestamp": report["date"], "description": report["subject"],
                             "actor": report["to"], "indicator": indicator}, year)]
    else:
        events = parse_in_worker(raw, log=(item["source"], str(year)))["events"]
    with database(path) as db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM events WHERE evidence_id=?", (key,)).fetchone():
            return 0
        current = db.execute("SELECT raw,sha256 FROM evidence WHERE id=? AND phase='Active'", (key,)).fetchone()
        if not current or current["sha256"] != observed or hashlib.sha256(vault.read(db, current)).hexdigest() != observed:
            raise HTTPException(409, "Evidence changed while indexing. Verify before retrying.")
        insert_events(db, key, events)
    return len(events)


@router.post("")
def build(request: Request, case: str):
    path = request.app.state.database
    with database(path) as db:
        require_case(db, case)
        pending = db.execute("""SELECT e.id, e.name FROM case_evidence c JOIN evidence e ON e.id=c.evidence_id
            WHERE c.case_id=? AND e.phase='Active' AND NOT EXISTS (SELECT 1 FROM events WHERE evidence_id=e.id)""", (case,)).fetchall()
    added, warnings = 0, []
    for row in pending:
        try:
            added += index_source(path, row["id"])
        except HTTPException as exc:
            warnings.append(row["name"] + " · " + exc.detail)
    return {"added": added, "warnings": warnings}


@router.get("")
def events(request: Request, case: str, q: str = Query("", max_length=200),
           category: str = "", source: str = "", start: str = "", end: str = "",
           offset: int = Query(0, ge=0, le=100000000)):
    sql, args = JOIN, [case]
    for field, value in (("v.category=?", category), ("v.evidence_id=?", source),
                         ("v.stamp>=?", start), ("v.stamp<=?", end)):
        if value:
            sql += " AND " + field
            args.append(value)
    if q:
        sql += " AND instr(lower(v.description||' '||v.host||' '||v.actor||' '||v.indicator||' '||v.fields),lower(?))>0"
        args.append(q)
    with database(request.app.state.database) as db:
        require_case(db, case)
        counts = dict(db.execute("SELECT category,count(*)" + JOIN + " GROUP BY category", (case,)))
        sources = dict(db.execute("SELECT v.evidence_id,e.name" + JOIN + " GROUP BY v.evidence_id", (case,)))
        total = db.execute("SELECT count(*)" + sql, args).fetchone()[0]
        page = db.execute(FIELDS + sql + " ORDER BY v.stamp IS NULL,v.stamp,v.id LIMIT 60 OFFSET ?", (*args, offset))
        return {"rows": list(map(dict, page)), "total": total, "counts": counts, "sources": sources}


@router.get("/{event_id}")
def related(request: Request, case: str, event_id: int):
    with database(request.app.state.database) as db:
        item = db.execute(FIELDS + JOIN + " AND v.id=?", (case, event_id)).fetchone()
        if not item:
            raise HTTPException(404, "Event not found.")
        hints = []
        if item["stamp"]:
            rows = db.execute(FIELDS + JOIN + """
                AND v.id!=? AND abs(unixepoch(v.stamp)-unixepoch(?))<=900
                AND ((v.actor!='' AND v.actor=?) OR (v.indicator!='' AND v.indicator=?)
                  OR (v.host!='' AND v.host=? AND ((v.pid!='' AND v.pid=?) OR (v.parent!='' AND v.parent=?))))
                ORDER BY abs(unixepoch(v.stamp)-unixepoch(?)),v.id LIMIT 20""",
                (case, event_id, item["stamp"], item["actor"], item["indicator"], item["host"],
                 item["parent"], item["pid"], item["stamp"]))
            for other in rows:
                reason = [f for f in ("actor","indicator") if item[f] and item[f] == other[f]]
                hints.append({**dict(other), "confidence": "Medium" if len(reason)>1 else "Low", "reason": ", ".join(reason) or "host and process IDs"})
        return {"item": dict(item), "related": hints}
