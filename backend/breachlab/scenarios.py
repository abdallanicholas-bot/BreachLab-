"""Immutable lesson versions and deterministic replay on historical model state."""
import json
from datetime import datetime
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request

from .exercises import Exercise, Goal, simulate
from .labs import Topology, load_lab
from .storage import audit, database, now

router=APIRouter(prefix="/api/labs/{key}/scenarios")


@router.get("")
def versions(request:Request,key:str):
    with database(request.app.state.database) as db:
        load_lab(db,key)
        return [{"id":r["id"],"revision":r["revision"],"stamp":r["created_at"],"goal":json.loads(r["goal"])}
                for r in db.execute("SELECT * FROM scenarios WHERE lab_id=? ORDER BY created_at DESC LIMIT 50",(key,))]


@router.post("",status_code=201)
def save(request:Request,key:str,exercise:Exercise):
    with database(request.app.state.database) as db:
        db.execute("BEGIN IMMEDIATE")
        lab=load_lab(db,key)
        if exercise.scenario!="Custom" or not exercise.goal:
            raise HTTPException(422,"Define a custom scenario first.")
        if lab["revision"]!=exercise.revision:
            raise HTTPException(409,"The lab changed. Reopen before saving.")
        stamp=now()
        simulate(lab["topology"],"Custom",datetime.fromisoformat(stamp),exercise.goal)
        version=uuid4().hex
        db.execute("INSERT INTO scenarios VALUES(?,?,?,?,?,?,current_actor())",
                   (version,key,lab["revision"],exercise.goal.model_dump_json(),lab["topology"].model_dump_json(),stamp))
        audit(db,"Scenario saved",key)
    return {"id":version}


@router.post("/{version}/replay",status_code=201)
def replay(request:Request,key:str,version:str):
    with database(request.app.state.database) as db:
        db.execute("BEGIN IMMEDIATE")
        v=db.execute("SELECT * FROM scenarios WHERE id=? AND lab_id=?",(version,key)).fetchone()
        if not v:
            raise HTTPException(404,"Unknown scenario.")
        goal=Goal.model_validate_json(v["goal"])
        graph=Topology.model_validate_json(v["snapshot"])
        result=simulate(graph,"Custom",datetime.fromisoformat(v["created_at"]),goal)
        result.update(goal=goal.model_dump(),scenario_id=version)
        run_id=uuid4().hex
        db.execute("INSERT INTO runs VALUES(?,?,?,?,?,?,?,?)",
                   (run_id,key,v["revision"],"Custom",now(),result["completed"],v["snapshot"],json.dumps(result)))
        audit(db,"Scenario replayed",key)
    return {"id":run_id}
