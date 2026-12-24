"""Deterministic policy exercises on a saved graph. No host or socket operations."""
import json
from collections import deque
from datetime import UTC, datetime, timedelta
from ipaddress import IPv4Interface
from typing import Literal
from uuid import uuid4

from pydantic import Field, field_validator
from fastapi import APIRouter, HTTPException, Request

from .labs import load_lab
from .storage import audit, database
from .workspace import Input

router = APIRouter(prefix="/api/labs/{key}/runs")


class Goal(Input):
    title: str = Field(min_length=1, max_length=80)
    source: str
    target: str
    service: Literal["Files", "Identity", "Web", "Mail"]
    allow: bool
    require_hardening: bool
    description: str = Field(default="", max_length=600)
    difficulty: Literal["Beginner","Intermediate","Advanced"] = "Intermediate"
    objective: str = Field(default="", max_length=400)
    expected: str = Field(default="", max_length=500)
    hint: str = Field(default="", max_length=400)
    events: list[str] = Field(default_factory=list, max_length=8)

    @field_validator("events")
    @classmethod
    def events_only(cls, events):
        if any(not s or len(s)>180 for s in events):
            raise ValueError("Keep each observation within 180 characters.")
        return events


class Exercise(Input):
    goal: Goal | None = None
    revision: int
    scenario: Literal["Containment", "Identity", "Segmentation", "Custom", "Web incident", "Suspicious sign-ins", "Phishing incident"]


def reachable(graph, source, target, enforce, service=None):
    devices = {n.id: n for n in graph.nodes}
    crossing = (source.segment != target.segment or
                IPv4Interface(source.address).network != IPv4Interface(target.address).network)
    queue = deque([source.id])
    seen = set()
    while queue:
        key = queue.popleft()
        if key in seen:
            continue
        seen.add(key)
        node = devices[key]
        if enforce and (node.isolated or (node.kind == "Firewall" and
                        (service in node.blocked or node.policy == "Block all" or (crossing and node.policy == "Block crossing")))):
            continue
        if key == target.id:
            return True
        if key != source.id and node.kind not in ("Switch", "Firewall", "Router"):
            continue
        for edge in graph.edges:
            if key in (edge.a, edge.b):
                queue.append(edge.b if edge.a == key else edge.a)
    return False


def simulate(graph, scenario, start, goal=None):
    station = next((n for n in graph.nodes if n.kind == "Workstation"), None)
    server = next((n for n in graph.nodes if n.kind == "Server"), None)
    if scenario == "Custom":
        if not goal:
            raise HTTPException(422, "Define the exercise goal.")
        station = next((n for n in graph.nodes if n.id == goal.source and n.kind == "Workstation"), None)
        server = next((n for n in graph.nodes if n.id == goal.target and n.kind == "Server"), None)
    if not station or not server or not reachable(graph, station, server, False):
        pair = "selected" if scenario == "Custom" else "first"
        raise HTTPException(422, f"Connect the {pair} workstation and server through your topology before running.")
    service = goal.service if scenario=="Custom" else {
        "Identity":"Identity","Suspicious sign-ins":"Identity","Web incident":"Web",
        "Phishing incident":"Mail"}.get(scenario)
    allowed = reachable(graph, station, server, True, service)
    events = []

    def log(category, summary, device=station, **extra):
        events.append({"timestamp": (start + timedelta(seconds=5 * len(events))).isoformat(),
                       "category": category, "description": summary, "host": device.name,
                       "user": "training-user", "simulated": True, **extra})

    if service:
        address = server.address.split("/")[0]
        domain = service.lower()+".training.invalid"
        port = {"Web":443,"Mail":25,"Identity":389,"Files":445}[service]
        log("Network", f"Simulated DNS · {domain} → {address}", domain=domain, ip=address, protocol="DNS")
        outcome = "Policy denied" if not allowed else "Service offline" if service not in server.services else "Service available"
        log("Network", f"{service} · TCP {port} · {outcome}", server, service=service,
            ip=address, protocol="TCP", port=port, action=outcome)
    if scenario == "Custom":
        for event in goal.events:
            log("Alert",event)
        available = allowed and goal.service in server.services
        complete = available == goal.allow and (not goal.require_hardening or server.hardened)
        log("Network", f"{goal.service} · " + ("available" if available else "unavailable"), server)
        log("Authentication", "Hardened policy" if server.hardened else "Standard policy", server)
        explanation = goal.title + " · " + ("Allow " if goal.allow else "Deny ") + goal.service
        if goal.require_hardening:
            explanation += " with hardened server access"
    elif scenario == "Web incident":
        log("Process","Web worker activity flagged",server,process="training-web",pid="205")
        log("File","Unexpected content change",server,process="training-web",pid="205",path="lesson.html",action="Modified")
        log("Network","Unusual session recorded in exercise history",server,pid="205",ip="192.0.2.45")
        complete=server.hardened and server.isolated
        explanation="Verify the changed file, contain the affected server and harden access before recovery."
    elif scenario in ("Containment","Phishing incident"):
        if scenario=="Phishing incident":
            log("Browser","Training download recorded",url="https://training.invalid/lesson",path="lesson.txt",action="Download")
        log("Email", "Training message received", indicator="training[.]invalid")
        log("File", "Training attachment saved", indicator="lesson.txt")
        log("Process", "Mail viewer opened", pid="101")
        log("Process", "Unusual child activity reported", pid="102", ppid="101", indicator="lesson.txt")
        log("Alert", "Review the workstation and isolate it")
        complete = station.isolated
        log("Network", "Workstation isolated" if complete else "Workstation remains connected")
        explanation = "Isolation limits communication. Preserve and review endpoint evidence before reconnecting."
    elif scenario in ("Identity","Suspicious sign-ins"):
        if scenario=="Suspicious sign-ins":
            for i in range(3):
                log("Authentication",f"Sign-in rejected · observation {i+1}",server,action="Failed sign-in",ip="192.0.2.32")
        if not allowed or "Identity" not in server.services:
            raise HTTPException(422, "Keep the Identity service connected and enabled for this exercise.")
        log("Authentication", "Simulated access request", server)
        log("Authentication", "Unverified sign-in rejected", server)
        complete = server.hardened
        log("Authentication", "Additional verification enforced" if complete else "Weak policy accepted training sign-in", server)
        explanation = "Stronger access checks can reject this modeled request while keeping the service available."
    else:
        complete = not allowed and not any(n.isolated for n in graph.nodes)
        visible = sorted(s for s in set(server.services) if reachable(graph, station, server, True, s)) if allowed else []
        summary = ", ".join(visible) or ("No services configured" if allowed else "Hidden by policy")
        log("Network", "Service visibility in this model · " + summary, server, indicator=server.address.split("/")[0])
        log("Network", "Policy permits a path" if allowed else "No permitted path to restricted server")
        log("Alert", "Review alternate paths and boundary rules" if not complete else "Segmentation objective met")
        explanation = "One unfiltered path can defeat a boundary rule. Preserve connectivity and enforce the policy on every path."
    log("Alert", "Objective complete" if complete else "Defensive change needed")
    return {"completed": complete, "events": events, "explanation": explanation,
            "workstation": station.name, "server": server.name, "permitted": allowed}


@router.post("", status_code=201)
def run(request: Request, key: str, exercise: Exercise):
    with database(request.app.state.database) as db:
        db.execute("BEGIN IMMEDIATE")
        lab = load_lab(db, key)
        if lab["revision"] != exercise.revision:
            raise HTTPException(409, "Reload the saved lab before running.")
        start, run_id = datetime.now(UTC), uuid4().hex
        result = simulate(lab["topology"], exercise.scenario, start, exercise.goal)
        if exercise.scenario == "Custom":
            result["goal"] = exercise.goal.model_dump()
        db.execute("INSERT INTO runs VALUES(?,?,?,?,?,?,?,?)",
                   (run_id, key, exercise.revision, exercise.scenario, start.isoformat(),
                    result["completed"], lab["topology"].model_dump_json(), json.dumps(result)))
        audit(db, "Exercise completed" if result["completed"] else "Exercise attempted", key)
    return {"id": run_id}


@router.get("")
def recent(request: Request, key: str):
    with database(request.app.state.database) as db:
        load_lab(db, key)
        rows = db.execute("""SELECT id,revision,scenario,started_at,result FROM runs WHERE lab_id=?
                            ORDER BY started_at DESC LIMIT 50""", (key,))
        return {"runs": [{**dict(row), "result": json.loads(row["result"])} for row in rows]}
