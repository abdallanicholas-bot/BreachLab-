"""Read only relationships derived from the selected case."""
from fastapi import APIRouter, Query, Request
from .storage import database
from .evidence import require_case

router = APIRouter(prefix="/api/cases/{case}")

GRAPH = """
WITH files AS (SELECT e.id,e.name FROM case_evidence c JOIN evidence e ON e.id=c.evidence_id WHERE c.case_id=?),
records AS (SELECT v.id,v.description,v.evidence_id FROM events v JOIN files f ON v.evidence_id=f.id),
direct AS (SELECT indicator FROM case_indicators WHERE case_id=?),
links AS (SELECT s.indicator,s.evidence,s.event FROM sightings s JOIN files f ON s.evidence=f.id),
nodes(key,kind,label,source) AS (
    SELECT 'c','Case',name,'' FROM investigations WHERE id=?
    UNION ALL SELECT 'e'||id,'Evidence',name,id FROM files
    UNION ALL SELECT 'v'||id,'Event',description,evidence_id FROM records
    UNION ALL SELECT 'i'||i.id,i.kind,i.value,min(l.evidence) FROM (SELECT indicator,evidence FROM links UNION ALL SELECT indicator,NULL FROM direct) l JOIN indicators i ON i.id=l.indicator GROUP BY i.id
),
edges(a,b,reason,via) AS (
    SELECT 'c','e'||id,'Case evidence',id FROM files
    UNION ALL SELECT 'c','i'||indicator,'Analyst link','' FROM direct
    UNION ALL SELECT 'e'||evidence_id,'v'||id,'Indexed record',evidence_id FROM records
    UNION ALL SELECT 'e'||evidence,'i'||indicator,'Observed in source',evidence FROM links
    UNION ALL SELECT 'v'||event,'i'||indicator,'Observed in event',evidence FROM links WHERE event IS NOT NULL
),
adjacent AS (
    SELECT b AS target,reason,via FROM edges WHERE a=?
    UNION SELECT a,reason,via FROM edges WHERE b=?
)
SELECT DISTINCT n.key,n.kind,n.label,coalesce(a.via,n.source) AS source,
       coalesce(a.reason,'Case search') AS reason
FROM nodes n LEFT JOIN adjacent a ON a.target=n.key
WHERE (? OR a.target IS NOT NULL) AND (?='' OR n.kind=?) AND instr(lower(n.label),lower(?))>0
ORDER BY n.kind,n.label LIMIT 81 OFFSET ?
"""


@router.get("/graph")
def graph(request:Request, case:str, node:str=Query("c",max_length=40),kind:str="",q:str=Query("",max_length=200),
          offset:int=Query(0,ge=0,le=10000000)):
    with database(request.app.state.database) as db:
        require_case(db,case)
        rows=db.execute(GRAPH,(case,case,case,node,node,bool(q or (node=="c" and kind)),kind,kind,q,offset)).fetchall()
        return {"rows":list(map(dict,rows[:80])),"more":len(rows)>80}


@router.get("/processes")
def processes(request:Request,case:str):
    with database(request.app.state.database) as db:
        require_case(db,case)
        rows = db.execute("""SELECT v.*,e.name AS source,e.lab_id FROM events v JOIN case_evidence c
                  ON v.evidence_id=c.evidence_id JOIN evidence e ON e.id=v.evidence_id
                  WHERE c.case_id=? AND v.pid!='' ORDER BY v.stamp IS NULL,v.stamp,v.id LIMIT 501""",(case,)).fetchall()
        return {"rows":list(map(dict,rows[:500])),"more":len(rows)>500}


@router.get("/accounts/activity")
def signals(request:Request,case:str):
    with database(request.app.state.database) as db:
        require_case(db,case)
        signals = db.execute("""WITH failures AS (
             SELECT v.id,v.actor,v.host,v.stamp,e.name,
             count(*) OVER (PARTITION BY v.actor,v.host ORDER BY unixepoch(v.stamp)
                             RANGE BETWEEN 600 PRECEDING AND CURRENT ROW) AS times
             FROM events v JOIN case_evidence c ON v.evidence_id=c.evidence_id
             JOIN evidence e ON v.evidence_id=e.id WHERE c.case_id=? AND v.category='Authentication'
               AND v.stamp IS NOT NULL AND v.actor!='' AND lower(json_extract(v.fields,'$.action')) LIKE '%fail%')
             SELECT * FROM failures WHERE times>=3 ORDER BY stamp DESC LIMIT 20""",(case,))
        return {"rows":list(map(dict,signals))}
