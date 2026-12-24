"""Case handoff and reports. Never serialize evidence bytes to the client."""
import json
from datetime import datetime
from email.utils import format_datetime
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from pydantic import Field

from .evidence import evidence_list, preserve, require_case
from .logs import normalize
from .mail.parser import parse_message
from .mail.service import VERSION
from .storage import audit, database, now
from .timeline import FIELDS, JOIN, insert_events
from .workflows import leads
from .watchlist import matches
from .workspace import Input

router = APIRouter(prefix="/api")


def training_mail(db, case, lab, origin, stamp):
    # Fixed synthetic content. No user-provided HTML, executable data or recipients.
    raw = ("From: Exercise <desk@training.invalid>\r\nTo: training-user@example.invalid\r\n"
           "Subject: [Simulation] Training document received\r\n"
           "Date: " + format_datetime(datetime.fromisoformat(stamp)) + "\r\n"
           "Authentication-Results: lab.invalid; spf=fail; dkim=none\r\n"
           "Content-Type: multipart/mixed; boundary=lesson\r\n\r\n"
           "--lesson\r\nContent-Type: text/plain\r\n\r\nSimulation only. https://training.invalid/lesson\r\n"
           "--lesson\r\nContent-Type: text/plain\r\nContent-Disposition: attachment; filename=lesson.txt\r\n\r\n"
           "Synthetic classroom material.\r\n--lesson--\r\n").encode()
    report = parse_message(raw)
    evidence = preserve(db, case, "training.eml", "training", origin, raw, lab)
    key = uuid4().hex
    db.execute("""INSERT INTO analyses(id,evidence_id,kind,version,title,assessment,result,created_at)
               VALUES(?,?,'email',?,?,?,?,?)""",
               (key, evidence, VERSION, report["subject"], report["assessment"], json.dumps(report), now()))
    insert_events(db, evidence, [normalize({"category": "Email", "timestamp": report["date"],
        "description": report["subject"], "indicator": "training[.]invalid", "actor": "training-user"}, 2026)])
    return key


@router.post("/runs/{run}/cases/{target}")
def handoff(request: Request, run: str, target: str):
    with database(request.app.state.database) as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT * FROM runs WHERE id=?", (run,)).fetchone()
        if not row:
            raise HTTPException(404, "Run not found.")
        if target == "new":
            target = uuid4().hex
            stamp = now()
            db.execute("""INSERT INTO investigations
                (id,name,classification,description,notes,status,created_at,updated_at)
                VALUES(?,?,'Other','Synthetic lab evidence','','Open',?,?)""",
                (target, "Exercise · " + row["scenario"] + " · " + run[:6], stamp, stamp))
            audit(db, "Investigation created", target)
        require_case(db, target)
        prior = db.execute("SELECT * FROM run_links WHERE run_id=? AND case_id=?", (run, target)).fetchone()
        if prior:
            return dict(prior)
        lab = row["lab_id"]
        events = json.loads(row["result"])["events"]
        origin = f"Synthetic run {run} · revision {row['revision']}"
        key = preserve(db, target, row["scenario"] + ".json", "simulation", origin,
                       json.dumps(events).encode(), lab)
        insert_events(db, key, [normalize(e, 2026) for e in events])
        mail = training_mail(db, target, lab, origin, row["started_at"]) if row["scenario"] in ("Containment","Phishing incident") else None
        db.execute("INSERT INTO run_links VALUES(?,?,?,?)", (run, target, key, mail))
        audit(db, "Exercise linked", target)
    return {"case_id": target, "evidence_id": key, "mail_id": mail}


class Sections(Input):
    revision: int = Field(ge=0, le=2**31)
    findings: str = Field(max_length=5000)
    hypotheses: str = Field(max_length=5000)
    uncertainty: str = Field(max_length=5000)
    conclusion: str = Field(max_length=5000)
    next_steps: str = Field(max_length=5000)


@router.put("/cases/{case}/report")
def edit(request: Request, case: str, body: Sections):
    with database(request.app.state.database) as db:
        db.execute("BEGIN IMMEDIATE")
        require_case(db, case)
        old = db.execute("SELECT revision FROM reports WHERE case_id=?", (case,)).fetchone()
        if body.revision != (old[0] if old else 0):
            raise HTTPException(409, "Report has changed. Copy your edits before reloading.")
        revision = body.revision + 1
        db.execute("""INSERT INTO reports VALUES(?,?,?,?) ON CONFLICT(case_id) DO UPDATE SET
                   revision=excluded.revision,sections=excluded.sections,updated_at=excluded.updated_at""",
                   (case, revision, body.model_dump_json(exclude={"revision"}), now()))
        audit(db, "Report saved", case)
    return {"revision": revision}


def combined(db, case):
    require_case(db, case)
    item = dict(db.execute("SELECT * FROM investigations WHERE id=?", (case,)).fetchone())
    report = db.execute("SELECT * FROM reports WHERE case_id=?", (case,)).fetchone()
    inventory = evidence_list(db, case)
    sources, observations = {}, []
    for row in db.execute("""SELECT a.evidence_id,a.title,a.assessment,a.result FROM analyses a
                          JOIN case_evidence c ON a.evidence_id=c.evidence_id WHERE c.case_id=?""", (case,)):
        result = json.loads(row["result"])
        observations.append({"id": row["evidence_id"], "title": row["title"], "assessment": row["assessment"],
                             "rules": [f["title"] for f in result["findings"]]})
        for value in [u["host"] for u in result["urls"]] + [f["sha256"] for f in result["attachments"]]:
            if value:
                sources.setdefault(value, set()).add(row["evidence_id"])
    pairs = db.execute("SELECT DISTINCT v.indicator,v.evidence_id" + JOIN +
                       " AND v.indicator!='' ORDER BY v.indicator,v.evidence_id LIMIT 1001", (case,)).fetchall()
    for value, key in pairs[:1000]:
        sources.setdefault(value, set()).add(key)
    rows = db.execute(FIELDS + JOIN + " ORDER BY v.stamp IS NULL,v.stamp,v.id LIMIT 501", (case,))
    timeline = list(map(dict, rows))
    labs = list(map(dict, db.execute("""SELECT r.id, r.lab_id, r.revision,r.scenario,r.completed,r.started_at
                    FROM runs r JOIN run_links l ON r.id=l.run_id WHERE l.case_id=?""", (case,))))
    return {"workflow":leads(db,case), "case": item, "evidence": inventory, "observations": observations, "labs": labs,
            "revision": report["revision"] if report else 0, "at": now(),
            "sections": json.loads(report["sections"]) if report else {},
            "timeline": timeline[:500], "truncated": len(timeline) > 500,
            "indicators_truncated": len(pairs) > 1000 or len(sources) > 1000,
            "indicators": [{"value": k, "sources": sorted(v)} for k, v in list(sources.items())[:1000]]}


@router.get("/cases/{case}/report")
def generate(request: Request, case: str):
    with database(request.app.state.database) as db:
        db.execute("BEGIN")
        report = combined(db, case)
        values = [i["value"] for i in report["indicators"]] + [e["sha256"] for e in report["evidence"]]
        report["watchlist"] = [v for v in values if matches(v, request.app.state.indicators)]
        return report
