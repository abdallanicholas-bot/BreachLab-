"""Cross-case leads and case-specific progress through reviewed procedures."""
import json
from uuid import uuid4
from fastapi import APIRouter, Request, HTTPException
from pydantic import Field

from .storage import database, audit, now
from .observations import record
from .evidence import require_case
from .workspace import Input

router=APIRouter(prefix="/api")

PLAYBOOKS = {
    "Phishing": ["Determine who received a suspicious message and what happened after delivery.",
        "Original message with headers", "Gateway logs, browser history",
        "Analyze the original email and compare From and Reply-To.",
        "Check reported authentication against trusted mail logs.",
        "Review link hosts and attachment digests in Threat Intelligence.",
        "Identify affected recipients and follow-up activity in the timeline."],
    "Suspicious attachment": ["Assess an attachment without opening it.",
        "Attachment metadata and digest", "Endpoint alerts, delivery record",
        "Record the original message or the authorized source digest.",
        "Compare signature, extension and archive flags in Phishing Analysis.",
        "Check the hash history and related cases.",
        "Review file and process events for independent signs of use."],
    "Compromised workstation": ["Establish the scope and sequence of workstation activity.",
        "Host logs and device identifier", "Browser exports, registry export",
        "Preserve source logs in Forensics and verify their digests.",
        "Review process branches and associated network activity.",
        "Check startup configuration and user changes.",
        "Record containment status and remaining recovery checks."],
    "Suspicious login": ["Determine whether a reported account event requires escalation.",
        "Authentication records and account ID", "Access reviews, expected network history",
        "Normalize event times and compare failed and successful logins.",
        "Review account changes in Forensics and verify the actor.",
        "Compare recorded source IPs against trusted activity.",
        "Document independent verification and escalation decisions."],
    "Malware indicator": ["Evaluate the significance of a reported indicator.",
        "Indicator value with provenance", "Reputation history, file metadata",
        "Verify the source digest or canonical indicator.",
        "Review offline list matches and attributed reports.",
        "Trace matching activity in the case graph.",
        "Distinguish weak associations from observed impact."]
}


class Attach(Input):
    kind: str
    value: str = Field(max_length=2048)
    context: str = Field(default="", max_length=4000)
    name: str = Field(default="", max_length=120)


class Progress(Input):
    name: str
    revision: int = Field(ge=0,le=2**31)
    steps: list[bool] = Field(max_length=10)
    findings: str = Field(max_length=4000)


@router.post("/cases/{case}/indicators")
def attach(request:Request,case:str,body:Attach):
    with database(request.app.state.database) as db:
        stamp = now()
        if case=="new":
            case = uuid4().hex
            db.execute("""INSERT INTO investigations VALUES(?,?,'Other','','','Open',?,?,1)""",
                       (case,body.name or body.kind+" investigation",stamp,stamp))
            audit(db,"Investigation created",case)
        require_case(db,case)
        key=record(db,body.kind,body.value,"Manual",detail="Analyst linked to case " + case)
        if not key:
            raise HTTPException(422,"Check the indicator.")
        if not db.execute("INSERT OR IGNORE INTO case_indicators VALUES(?,?,?,current_actor(),?)",
                          (case,key,body.context,stamp)).rowcount:
            raise HTTPException(409,"This indicator is already linked directly to that case.")
        db.execute("UPDATE investigations SET updated_at=? WHERE id=?",(stamp,case))
        audit(db,"Indicator linked",case)
    return {"case":case,"id":key}


def leads(db,case):
    rows=db.execute("""SELECT i.*,l.context,l.actor,l.stamp,
              (SELECT group_concat(DISTINCT s.evidence) FROM sightings s JOIN case_evidence c
               ON c.evidence_id=s.evidence WHERE c.case_id=x.case_id AND s.indicator=i.id) AS sources,
              (SELECT result FROM lookups WHERE kind=i.kind AND value=i.value ORDER BY id DESC LIMIT 1) AS latest
            FROM indicator_cases x JOIN indicators i ON i.id=x.indicator
            LEFT JOIN case_indicators l ON l.indicator=i.id AND l.case_id=x.case_id
            WHERE x.case_id=? ORDER BY l.stamp IS NULL,l.stamp DESC,i.id LIMIT 101""",(case,)).fetchall()
    items=[]
    for row in rows[:100]:
        item=dict(row)
        latest=item.pop("latest")
        if latest:
            result=json.loads(latest)
            item["report"]=dict(provider=result["provider"],at=result["timestamp"],summary=result["findings"][0]["title"])
        item["others"]=list(map(dict,db.execute("""SELECT i.id,i.name FROM indicator_cases c
                  JOIN investigations i ON i.id=c.case_id WHERE c.indicator=? AND c.case_id!=? LIMIT 10""",
                  (row["id"],case))))
        item["confidence"]="Medium" if item["kind"] in ("Hash","Certificate","URL") else "Low"
        items.append(item)
    progress=[]
    for row in db.execute("SELECT * FROM procedures WHERE case_id=?",(case,)):
        progress.append({**dict(row),"steps":json.loads(row["steps"])})
    return dict(items=items,more=len(rows)>100,progress=progress)


@router.get("/cases/{case}/workflow")
def workflow(request:Request,case:str):
    with database(request.app.state.database) as db:
        require_case(db,case)
        return {**leads(db,case),"guides":PLAYBOOKS}


@router.put("/cases/{case}/workflow")
def save(request:Request,case:str,body:Progress):
    if body.name not in PLAYBOOKS or len(body.steps)!=len(PLAYBOOKS[body.name])-2:
        raise HTTPException(422,"Choose a valid playbook and checklist.")
    with database(request.app.state.database) as db:
        db.execute("BEGIN IMMEDIATE")
        require_case(db,case)
        prev = db.execute("SELECT revision FROM procedures WHERE case_id=? AND name=?",(case,body.name)).fetchone()
        if body.revision!=(prev[0] if prev else 0):
            raise HTTPException(409,"Playbook changed. Copy your notes and reload.")
        db.execute("""INSERT INTO procedures VALUES(?,?,?,?,?,current_actor(),?)
                   ON CONFLICT(case_id,name) DO UPDATE SET revision=excluded.revision,steps=excluded.steps,
                   findings=excluded.findings,actor=excluded.actor,stamp=excluded.stamp""",
                   (case,body.name,body.revision+1,json.dumps(body.steps),body.findings,now()))
        audit(db,"Playbook saved",case)
    return {"revision":body.revision+1}
