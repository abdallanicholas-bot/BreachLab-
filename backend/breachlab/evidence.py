"""Case evidence, immutable source copies and append-only custody events."""
import csv
import hashlib
import io
import json
from pathlib import Path
from urllib.parse import unquote
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from pydantic import Field
from starlette.concurrency import run_in_threadpool

from .mail.parser import CONTROL
from .mail.service import analyze
from .storage import audit, database, now
from .workspace import Input

router = APIRouter(prefix="/api")
FORMATS = {"log", "txt", "csv", "json", "jsonl", "evtx", "eml"}


class Note(Input):
    text: str = Field(min_length=1, max_length=2000)


def history(db, key, action, detail):
    db.execute("INSERT INTO custody(evidence_id, stamp, action, detail, actor) VALUES (?, ?, ?, ?, current_actor())",
               (key, now(), action, detail))


def require_case(db, key):
    if not db.execute("SELECT id FROM investigations WHERE id=?", (key,)).fetchone():
        raise HTTPException(404, "Investigation not found.")


def evidence_list(db, case):
    return [dict(row) for row in db.execute(
        """SELECT e.id, e.name, e.origin, e.source, e.size, e.sha256, e.created_at, e.lab_id,
           (SELECT id FROM analyses WHERE evidence_id=e.id LIMIT 1) AS analysis_id,
           (SELECT action FROM custody WHERE evidence_id=e.id AND action IN
            ('Verified','Mismatch') ORDER BY id DESC LIMIT 1) AS integrity
           FROM evidence e JOIN case_evidence c ON e.id=c.evidence_id
           WHERE c.case_id=? ORDER BY c.linked_at DESC""", (case,))]


@router.get("/cases/{case}/evidence")
def inventory(request: Request, case: str):
    with database(request.app.state.database) as db:
        require_case(db, case)
        return {"items": evidence_list(db, case)}


def validate(raw, kind):
    if kind == "evtx":
        if not raw.startswith(b"ElfFile\x00") or len(raw) < 4096:
            raise ValueError
        return
    text = raw.decode("utf-8-sig")
    if "\x00" in text or not text.strip():
        raise ValueError
    if kind == "csv":
        rows = csv.reader(io.StringIO(text), strict=True)
        header = next(rows, [])
        if len(header) < 2 or len(set(header)) != len(header) or not all(header):
            raise ValueError
        if any(len(row) != len(header) for row in rows if row):
            raise ValueError
    if kind in ("json", "jsonl"):
        docs = [json.loads(line) for line in text.splitlines() if line.strip()] if kind == "jsonl" else json.loads(text)
        if not isinstance(docs, dict) and not (isinstance(docs, list) and all(isinstance(d, dict) for d in docs)):
            raise ValueError


def preserve(db, case, name, kind, origin, raw, lab=None):
    key, stamp = uuid4().hex, now()
    digest = hashlib.sha256(raw).hexdigest()
    db.execute("""INSERT INTO evidence(id,name,source,origin,raw,size,sha256,created_at,lab_id)
                  VALUES(?,?,?,?,?,?,?,?,?)""", (key, name, kind, origin, raw, len(raw), digest, stamp, lab))
    copy = db.execute("SELECT raw FROM evidence WHERE id=?", (key,)).fetchone()[0]
    if hashlib.sha256(copy).hexdigest() != digest:
        raise HTTPException(500, "Evidence write failed verification. Import cancelled.")
    db.execute("INSERT INTO case_evidence VALUES(?,?,?)", (case, key, stamp))
    db.execute("UPDATE investigations SET updated_at=? WHERE id=?", (stamp, case))
    audit(db, "Evidence imported", case)
    return key


def ingest(path, case, name, origin, raw):
    kind = Path(name).suffix[1:].lower()
    if not raw or kind not in FORMATS:
        raise HTTPException(422, "Select a nonempty supported file.")
    with database(path) as db:
        require_case(db, case)
    if kind == "eml":
        return analyze(path, raw, name, "file", case, origin)
    try:
        validate(raw, kind)
    except (ValueError, RecursionError, csv.Error):
        raise HTTPException(422, "Malformed evidence. Check the file type, structure and UTF-8 encoding.") from None
    with database(path) as db:
        key = preserve(db, case, name, kind, origin, raw)
    return {"evidence_id": key}


@router.post("/cases/{case}/evidence", status_code=201)
async def submit(request: Request, case: str):
    name, origin = (unquote(request.headers.get(k, "")).strip() for k in ("x-filename", "x-origin"))
    if (not name or len(name) > 255 or any(c in name for c in "/\\:")
            or not origin or len(origin) > 500 or CONTROL.search(name + origin)
            or any(c in name + origin for c in "\t\r\n")):
        raise HTTPException(422, "Supply a simple filename and a single-line source description.")
    return await run_in_threadpool(ingest, request.app.state.database, case, name, origin, await request.body())


@router.get("/evidence/{key}/history")
def records(request: Request, key: str):
    with database(request.app.state.database) as db:
        events = db.execute("SELECT * FROM custody WHERE evidence_id=? ORDER BY stamp,id", (key,)).fetchall()
        if not events:
            raise HTTPException(404, "Evidence not found.")
        return {"events": list(map(dict, events))}


@router.post("/evidence/{key}/notes")
def note(request: Request, key: str, data: Note):
    with database(request.app.state.database) as db:
        if not db.execute("SELECT id FROM evidence WHERE id=?", (key,)).fetchone():
            raise HTTPException(404, "Evidence not found.")
        history(db, key, "Analyst note", data.text)
    return {"id": key}


@router.post("/evidence/{key}/verify")
def verify(request: Request, key: str):
    with database(request.app.state.database) as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT raw, sha256 FROM evidence WHERE id=?", (key,)).fetchone()
        if not row:
            raise HTTPException(404, "Evidence not found.")
        actual = hashlib.sha256(row["raw"]).hexdigest()
        ok = actual == row["sha256"]
        history(db, key, "Verified" if ok else "Mismatch", actual)
    return {"verified": ok, "actual": actual}
