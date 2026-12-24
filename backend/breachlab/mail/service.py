import hashlib
import json
import os
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from typing import Literal
from urllib.parse import unquote
from uuid import uuid4

from fastapi import APIRouter, Header, HTTPException, Request
from starlette.concurrency import run_in_threadpool

from ..observations import capture
from .. import vault
from ..watchlist import matches
from ..storage import audit, database, now
from .parser import CONTROL

router = APIRouter(prefix="/api/analyses")
slots = threading.BoundedSemaphore(2)
VERSION = "email-2"


def parse_in_worker(raw: bytes, filename: str | None = None, *, log=None, validation=None) -> dict:
    if not slots.acquire(blocking=False):
        raise HTTPException(429, "Two analyses are already running. Try again shortly.")
    args = list(log) if log else ([filename] if filename else [])
    if validation:
        args = ["validate", validation]
    try:
        with tempfile.TemporaryDirectory(prefix="bl-worker-") as work:
            system = ("SYSTEMROOT", "WINDIR", "LANG", "LC_ALL", "LD_LIBRARY_PATH", "DYLD_LIBRARY_PATH")
            env = {k: v for k, v in os.environ.items() if k in system}
            env.update(TMP=work, TEMP=work, TMPDIR=work)
            root = Path(__file__).resolve().parents[2]
            command = [sys.executable, "-I", "-B", "-c",
                       "import sys; sys.path.insert(0, sys.argv.pop(1)); from breachlab.mail.worker import main; main()",
                       str(root)]
            if getattr(sys, "frozen", False):
                command = [sys.executable, "--parse-worker"]
            process = subprocess.run(
                [*command, *args], cwd=work, input=raw, stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL, check=True, timeout=5, shell=False, env=env,
            )
        result = json.loads(process.stdout)
    except (subprocess.SubprocessError, ValueError, OSError):
        raise HTTPException(422, "This input could not be parsed within the processing limits.") from None
    finally:
        slots.release()
    if "error" in result:
        raise HTTPException(422, result["error"])
    return result


def analyze(path: Path, raw: bytes, name: str, source: str, case=None, origin="") -> dict:
    digest = hashlib.sha256(raw).hexdigest()
    report = parse_in_worker(raw)
    key, evidence_id = uuid4().hex, uuid4().hex
    timestamp = now()
    with database(path) as db:
        data = vault.pack(db, raw)
        db.execute(
            """INSERT INTO evidence(id, name, source, raw, size, sha256, created_at, origin, original_size)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (evidence_id, name, source, data, len(data), digest, timestamp, origin, len(raw)),
        )
        stored = db.execute("SELECT raw FROM evidence WHERE id = ?", (evidence_id,)).fetchone()
        if hashlib.sha256(vault.read(db, stored)).hexdigest() != digest:
            raise HTTPException(500, "Integrity check failed. Import cancelled.")
        db.execute(
            """INSERT INTO analyses(id, evidence_id, kind, version, title, assessment, result, created_at)
               VALUES (?, ?, 'email', ?, ?, ?, ?, ?)""",
            (key, evidence_id, VERSION, report["subject"], report["assessment"],
             json.dumps(report), timestamp),
        )
        capture(db,evidence_id)
        if case:
            db.execute("INSERT INTO case_evidence VALUES (?,?,?)", (case, evidence_id, timestamp))
            db.execute("UPDATE investigations SET updated_at=? WHERE id=?", (timestamp, case))
        audit(db, "Email analyzed", key)
    return {"id": key, "evidence_id": evidence_id}


@router.post("", status_code=201)
async def submit(request: Request, source: Literal["file", "paste"], x_filename: str = Header("")):
    data_type = request.headers.get("content-type", "").split(";")[0].strip().lower()
    if data_type != "message/rfc822":
        raise HTTPException(415, "Expected a raw email message.")
    name = "Pasted message" if source == "paste" else unquote(x_filename)
    if not name or len(name) > 255 or CONTROL.search(name) or any(c in name for c in "/\\\r\n:"):
        raise HTTPException(422, "Use a short file name without directory or control characters.")
    if source == "file" and not name.lower().endswith(".eml"):
        raise HTTPException(422, "Select an .eml file.")
    raw = await request.body()
    return await run_in_threadpool(analyze, request.app.state.database, raw, name, source)


@router.get("/{key}")
def analysis(request: Request, key: str):
    with database(request.app.state.database) as db:
        row = db.execute(
            """SELECT a.id, a.evidence_id, a.created_at, a.version, a.result,
               e.name, e.source, coalesce(e.original_size,e.size) AS size, e.phase, e.sha256, e.lab_id
               FROM analyses AS a JOIN evidence AS e ON a.evidence_id = e.id WHERE a.id = ?""",
            (key,),
        ).fetchone()
        if not row:
            raise HTTPException(404, "Analysis not found.")
        cases = db.execute(
            """SELECT i.id, i.name FROM investigations AS i JOIN case_evidence AS c ON i.id = c.case_id
               WHERE c.evidence_id = ? ORDER BY c.linked_at DESC""", (row["evidence_id"],),
        ).fetchall()
    item = dict(row)
    item["result"] = json.loads(item["result"])
    item["cases"] = list(map(dict, cases))
    for finding in item["result"]["findings"]:
        finding.update(source="Message and local rules", timestamp=item["created_at"], confidence="Medium",
                       evidence=finding["detail"], level="High" if finding["severity"] == "Elevated" else "Medium")
    indicators = request.app.state.indicators
    item["watchlist"] = [v for v in [item["sha256"],
        *(f["sha256"] for f in item["result"]["attachments"]),
        *(u["host"] for u in item["result"]["urls"])] if matches(v, indicators)]
    return item


@router.put("/{key}/cases/{case_id}")
def link(request: Request, key: str, case_id: str):
    with database(request.app.state.database) as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT evidence_id FROM analyses WHERE id = ?", (key,)).fetchone()
        if not row or not db.execute("SELECT 1 FROM investigations WHERE id = ?", (case_id,)).fetchone():
            raise HTTPException(404, "Analysis or investigation not found.")
        stamp = now()
        linked = db.execute(
            "INSERT OR IGNORE INTO case_evidence VALUES (?, ?, ?)", (case_id, row[0], stamp),
        )
        if linked.rowcount:
            db.execute("UPDATE investigations SET updated_at=? WHERE id=?", (stamp, case_id))
            audit(db, "Email linked to case", case_id)
    return {"id": case_id}
