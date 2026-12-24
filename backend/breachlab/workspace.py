import os
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from . import vault, providers
from .storage import audit, database, now

router = APIRouter(prefix="/api")


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, strict=True)


class Preferences(Input):
    time_zone: Literal["Local", "UTC"]
    density: Literal["Comfortable", "Compact"]
    show_activity: bool


class Case(Input):
    name: str = Field(min_length=1, max_length=120)
    classification: Literal["Phishing", "Unauthorized access", "Malware", "Data exposure", "Other"]
    description: str = Field(default="", max_length=2000)
    notes: str = Field(default="", max_length=8000)
    status: Literal["Open", "In review", "Closed"] = "Open"


class CaseUpdate(Case):
    revision: int = Field(ge=1, le=2**31)


@router.get("/workspace")
def workspace(request: Request):
    with database(request.app.state.database) as db:
        db.execute("BEGIN")
        protected = bool(vault.config(db))
        schema = db.execute("PRAGMA user_version").fetchone()[0]
        prefs = dict(db.execute("SELECT time_zone, density, show_activity FROM preferences").fetchone())
        prefs["show_activity"] = bool(prefs["show_activity"])
        cases = db.execute(
            """SELECT id, name, classification, status, updated_at, created_at,
               (SELECT count(*) FROM case_evidence WHERE case_id = i.id) AS evidence_count
               FROM investigations AS i ORDER BY updated_at DESC, rowid DESC"""
        ).fetchall()
        analyses = db.execute(
            """SELECT a.id, a.title, a.kind, a.created_at, a.assessment, a.evidence_id, e.source
               FROM analyses AS a JOIN evidence AS e ON a.evidence_id = e.id
               ORDER BY a.created_at DESC, a.rowid DESC"""
        ).fetchall()
        events = db.execute(
            "SELECT id, created_at, action, target, actor FROM audit ORDER BY id DESC LIMIT 8"
        ).fetchall()
        labs = db.execute("SELECT id, name, revision, updated_at FROM labs ORDER BY updated_at DESC").fetchall()
        count = db.execute("SELECT count(*) FROM evidence").fetchone()[0]
        guide = db.execute("SELECT state FROM guide_preferences WHERE name=?", (request.state.name,)).fetchone()
        totals = db.execute(
            "SELECT COUNT(*), SUM(severity IN ('High','Critical')) FROM indicators"
        ).fetchone()
        indexed = db.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    if request.state.role == "reviewer":
        return {"role": "reviewer", "name": request.state.name, "cases": list(map(dict, cases)),
                "preferences": prefs, "activity": [], "labs": [], "analyses": [], "evidence_count": 0,
                "reputation": False, "storage": "SQLite", "schema": schema}
    return {
        "role": "analyst", "name": request.state.name, "operator": request.state.operator, "providers": providers.configured() if request.app.state.external else {},
        "guide": guide[0] if guide else ("existing" if cases or labs or count else "new"),
        "totals": {"indicators": totals[0], "high": totals[1] or 0, "events": indexed},
        "desktop": request.app.state.desktop and request.state.operator, "protected": protected,
        "reputation": request.app.state.external and bool(os.environ.get("BREACHLAB_VT_KEY")), "schema": schema, "storage": "SQLite", "preferences": prefs, "evidence_count": count,
        "labs": list(map(dict, labs)), "cases": list(map(dict, cases)), "analyses": list(map(dict, analyses)),
        "activity": list(map(dict, events)) if prefs["show_activity"] else [],
    }


@router.put("/preferences")
def preferences(request: Request, options: Preferences):
    with database(request.app.state.database) as db:
        db.execute(
            "UPDATE preferences SET time_zone=:time_zone, density=:density, show_activity=:show_activity WHERE id=1",
            options.model_dump(),
        )
        audit(db, "Preferences updated", "settings")
    return options


@router.post("/cases", status_code=201)
def create_case(request: Request, case: Case, analysis_id: str | None = None):
    case_id = uuid4().hex
    with database(request.app.state.database) as db:
        db.execute(
            """INSERT INTO investigations(id, name, classification, description, notes, status, created_at, updated_at)
               VALUES (:id, :name, :classification, :description, :notes, :status, :time, :time)""",
            {**case.model_dump(), "id": case_id, "time": now()},
        )
        audit(db, "Investigation created", case_id)
        if analysis_id is not None:
            row = db.execute("SELECT evidence_id FROM analyses WHERE id=?", (analysis_id,)).fetchone()
            if not row:
                raise HTTPException(404, "Analysis not found. No case created.")
            db.execute("INSERT INTO case_evidence VALUES (?, ?, ?)", (case_id, row[0], now()))
            audit(db, "Email linked to case", case_id)
    return {"id": case_id}


@router.get("/cases/{case_id}")
def get_case(request: Request, case_id: str):
    with database(request.app.state.database) as db:
        item = db.execute("SELECT * FROM investigations WHERE id = ?", (case_id,)).fetchone()
        if not item:
            raise HTTPException(404, "Investigation not found.")
        links = db.execute(
            """SELECT a.id, a.title, a.assessment, a.evidence_id, e.source, a.created_at
               FROM case_evidence AS c JOIN evidence AS e ON c.evidence_id = e.id
               JOIN analyses AS a ON a.evidence_id = e.id
               WHERE c.case_id = ? ORDER BY c.linked_at DESC""",
            (case_id,),
        ).fetchall()
    return {**dict(item), "analyses": list(map(dict, links))}


@router.put("/cases/{case_id}")
def update_case(request: Request, case_id: str, case: CaseUpdate):
    with database(request.app.state.database) as db:
        result = db.execute(
            """UPDATE investigations SET name=:name, classification=:classification, notes=:notes,
               description=:description, status=:status, updated_at=:time, revision=revision+1
               WHERE id=:id AND revision=:revision""",
            {**case.model_dump(), "id": case_id, "time": now()},
        )
        if result.rowcount == 0:
            raise HTTPException(409, "This case changed elsewhere. Copy your notes and reload before saving.")
        audit(db, "Investigation updated", case_id)
    return {"id": case_id}


class Guide(Input):
    state: Literal["active", "skipped", "finished"]


@router.put("/guide")
def set_guide(request: Request, options: Guide):
    with database(request.app.state.database) as db:
        db.execute(
            """INSERT INTO guide_preferences(name,state) VALUES (?,?)
               ON CONFLICT(name) DO UPDATE SET state=excluded.state""",
            (request.state.name, options.state),
        )
    return options
