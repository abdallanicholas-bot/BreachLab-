"""Only the local launch operator can export or remove original bytes."""
import hashlib
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import Field

from . import vault
from .evidence import history
from .storage import database, audit
from .workspace import Input

router = APIRouter(prefix="/api/evidence/{key}")


class Action(Input):
    action: Literal["Archive", "Restore", "Remove"]
    confirmation: str = ""


class Export(Input):
    password: str = Field(min_length=12, max_length=512)
    model_config = {"str_strip_whitespace": False}


def operator(request):
    if not request.state.operator:
        raise HTTPException(403, "Only the local launch operator may do this.")


@router.post("/retention")
def change(request: Request, key: str, body: Action):
    operator(request)
    with database(request.app.state.database) as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT phase FROM evidence WHERE id=?", (key,)).fetchone()
        if not row:
            raise HTTPException(404, "Evidence not found.")
        if body.action == "Remove" and row[0] == "Archived" and body.confirmation == key:
            db.execute("""UPDATE evidence SET phase='Removed',original_size=coalesce(original_size,size),
                          raw=x'',size=0 WHERE id=?""", (key,))
        elif (row[0], body.action) in {("Active", "Archive"), ("Archived", "Restore")}:
            phase = "Archived" if body.action == "Archive" else "Active"
            db.execute("UPDATE evidence SET phase=? WHERE id=?", (phase, key))
        else:
            raise HTTPException(409, "Check the archive state and confirmation ID.")
        history(db, key, body.action, "Original only. Derived records and prior backups remain.")
        audit(db, "Evidence " + body.action.lower(), key)
    return {"id": key}


@router.post("/export")
def export(request: Request, key: str, body: Export):
    operator(request)
    with database(request.app.state.database) as db:
        row = db.execute("SELECT * FROM evidence WHERE id=? AND phase!='Removed'", (key,)).fetchone()
        if not row:
            raise HTTPException(404, "Original unavailable.")
        raw = vault.read(db, row)
        if hashlib.sha256(raw).hexdigest() != row["sha256"]:
            raise HTTPException(409, "Integrity mismatch. Export cancelled.")
        encrypted = vault.seal(raw, body.password)
        history(db, key, "Exported", "Verified original in a passphrase-protected age file")
    return Response(encrypted, media_type="application/octet-stream",
                    headers={"Content-Disposition": f'attachment; filename="{key}.age"'})
