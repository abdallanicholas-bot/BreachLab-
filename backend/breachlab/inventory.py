import json
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, Query
from pydantic import Field

from .observations import record, relation
from .storage import audit, database, now
from .values import normalize
from .watchlist import matches
from .workspace import Input

router = APIRouter(prefix="/api/indicators")
BASE = """SELECT i.*,min(s.observed) AS first_seen,max(s.observed) AS last_seen,count(*) AS observations,
          group_concat(DISTINCT s.source) AS sources FROM indicators i JOIN sightings s ON i.id=s.indicator """


class Manual(Input):
    kind: str
    value: str = Field(max_length=2048)
    related: list[list[str]] = Field(default_factory=list,max_length=64)


class Edit(Input):
    label: str = Field(max_length=80)
    severity: Literal["Informational","Low","Medium","High","Critical"]
    note: str = Field(max_length=2000)
    revision: int = Field(ge=0, le=2**31)


@router.post("",status_code=201)
def create(request: Request, body: Manual):
    with database(request.app.state.database) as db:
        key = record(db,body.kind,body.value,"Manual")
        if not key:
            raise HTTPException(422,"Check the indicator type and value.")
        for pair in body.related:
            if len(pair) != 2:
                raise HTTPException(422,"Supply type and value for related indicators.")
            kind,value = pair
            relation(db,key,record(db,kind,value,"Manual"),"Analyst supplied")
        audit(db,"Indicator recorded",str(key))
    return {"id":key}


@router.put("/{key}")
def annotate(request: Request, key: int, body: Edit):
    with database(request.app.state.database) as db:
        updated = db.execute("""UPDATE indicators SET severity=?,label=?,revision=revision+1
                              WHERE id=? AND revision=?""",(body.severity,body.label,key,body.revision))
        if not updated.rowcount:
            raise HTTPException(409,"Indicator changed. Reopen before saving.")
        db.execute("INSERT INTO indicator_notes VALUES(?,?,current_actor(),?,?,?)",
                   (key,now(),body.label,body.severity,body.note))
        audit(db,"Indicator annotated",str(key))
    return {"id":key}


def present(request,row):
    return {**dict(row),"match":matches(row["value"],request.app.state.indicators)}


@router.get("")
def listing(request: Request, q:str=Query("",max_length=2048),kind:str="",severity:str="",
            source:str="",evidence:str="",case:str="",offset:int=Query(0,ge=0,le=10000000)):
    where = " WHERE instr(lower(i.value||' '||i.label),lower(?))"
    args = [q]
    for field, value in (("i.kind",kind),("i.severity",severity)):
        if value:
            where += " AND " + field + "=?"
            args.append(value)
    for condition,value in (("f.source=?",source),("f.evidence=?",evidence),
                            ("f.evidence IN (SELECT evidence_id FROM case_evidence WHERE case_id=?)",case)):
        if value:
            where += " AND EXISTS(SELECT 1 FROM sightings f WHERE f.indicator=i.id AND " + condition + ")"
            args.append(value)
    with database(request.app.state.database) as db:
        rows = db.execute(BASE + where + " GROUP BY i.id ORDER BY last_seen DESC,i.id LIMIT 41 OFFSET ?",(*args,offset)).fetchall()
        result = []
        for item in rows[:40]:
            cases = db.execute("""SELECT DISTINCT c.case_id AS id,i.name FROM indicator_cases c JOIN investigations i ON i.id=c.case_id
                  WHERE c.indicator=? LIMIT 25""",(item["id"],))
            result.append({**present(request,item),"cases":list(map(dict,cases))})
    return {"rows":result,"more":len(rows)>40}


@router.get("/{key}")
def detail(request: Request, key:int):
    with database(request.app.state.database) as db:
        item = db.execute(BASE+" WHERE i.id=? GROUP BY i.id",(key,)).fetchone()
        if not item:
            raise HTTPException(404,"Unknown indicator.")
        def rows(sql, args=(key,)):
            return list(map(dict,db.execute(sql,args)))
        related = rows("""SELECT DISTINCT i.id,i.kind,i.value,l.source AS reason FROM indicator_links l
                       JOIN indicators i ON i.id=CASE WHEN l.subject=? THEN l.related ELSE l.subject END
                       WHERE l.subject=? OR l.related=? LIMIT 20""",(key,key,key))
        related += rows("""SELECT DISTINCT i.id,i.kind,i.value,'Shared evidence · '||s.evidence AS reason
                   FROM sightings s JOIN sightings o ON o.evidence=s.evidence
                   JOIN indicators i ON i.id=o.indicator WHERE s.indicator=? AND i.id!=? LIMIT 20""",(key,key))
        observations = rows("""SELECT s.*,e.name,c.case_id,i.name AS investigation FROM sightings s
                    LEFT JOIN evidence e ON e.id=s.evidence LEFT JOIN case_evidence c ON c.evidence_id=s.evidence
                    LEFT JOIN investigations i ON i.id=c.case_id WHERE s.indicator=? ORDER BY observed DESC LIMIT 100""")
        history = rows("SELECT result FROM lookups WHERE kind=? AND value=? ORDER BY id DESC LIMIT 20",
                       (item["kind"],item["value"]))
        return {**present(request,item),"related":related,"history":[json.loads(r["result"]) for r in history],
                "sightings":observations,"cases":rows("SELECT i.id,i.name FROM indicator_cases c JOIN investigations i ON i.id=c.case_id WHERE c.indicator=?"),"notes":rows("SELECT * FROM indicator_notes WHERE indicator=? ORDER BY rowid DESC")}
