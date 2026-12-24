"""Virtual topology records only. Addresses and service names are labels."""
from ipaddress import IPv4Interface
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from pydantic import Field, field_validator, model_validator

from .storage import audit, database, now
from .workspace import Input

router = APIRouter(prefix="/api/labs")


class Device(Input):
    id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,50}$")
    name: str = Field(min_length=1, max_length=40)
    kind: Literal["Workstation", "Server", "Router", "Switch", "Firewall"]
    os: Literal["Windows", "Linux", "Appliance"]
    address: str
    segment: str = Field(min_length=1, max_length=40)
    services: list[Literal["Web", "Files", "Mail", "Identity"]] = Field(max_length=4)
    blocked: list[Literal["Web","Files","Mail","Identity"]] = Field(default_factory=list,max_length=4)
    isolated: bool
    hardened: bool
    policy: Literal["Allow", "Block crossing", "Block all"]
    x: int = Field(ge=78, le=922)
    y: int = Field(ge=50, le=450)

    @field_validator("address")
    @classmethod
    def address_format(cls, value):
        if "/" not in value:
            raise ValueError("CIDR required")
        return str(IPv4Interface(value))


class Edge(Input):
    a: str
    b: str


class Topology(Input):
    nodes: list[Device] = Field(max_length=32)
    edges: list[Edge] = Field(max_length=80)

    @model_validator(mode="after")
    def consistent(self):
        ids = {node.id for node in self.nodes}
        addresses = {IPv4Interface(node.address).ip for node in self.nodes}
        if len(ids) != len(self.nodes) or len(addresses) != len(self.nodes):
            raise ValueError("Duplicate device or IP")
        unique = set()
        for edge in self.edges:
            pair = frozenset((edge.a, edge.b))
            if len(pair) != 2 or not pair <= ids or pair in unique:
                raise ValueError("Invalid edge")
            unique.add(pair)
        return self


class Lab(Input):
    name: str = Field(min_length=1, max_length=100)
    topology: Topology
    revision: int = Field(default=0, ge=0, le=2**31)


def load_lab(db, key):
    row = db.execute("SELECT * FROM labs WHERE id=?", (key,)).fetchone()
    if not row:
        raise HTTPException(404, "Lab not found.")
    return {**dict(row), "topology": Topology.model_validate_json(row["topology"])}


@router.get("/{key}")
def lab(request: Request, key: str):
    with database(request.app.state.database) as db:
        return load_lab(db, key)


@router.post("", status_code=201)
def create(request: Request, data: Lab):
    key, stamp = uuid4().hex, now()
    with database(request.app.state.database) as db:
        db.execute("INSERT INTO labs(id,name,topology,created_at,updated_at) VALUES(?,?,?,?,?)",
                   (key, data.name, data.topology.model_dump_json(), stamp, stamp))
        audit(db, "Lab created", key)
    return {"id": key, "revision": 1}


@router.put("/{key}")
def change(request: Request, key: str, data: Lab):
    with database(request.app.state.database) as db:
        updated = db.execute(
            "UPDATE labs SET name=?, topology=?, updated_at=?,revision=revision+1 WHERE id=? AND revision=?",
            (data.name, data.topology.model_dump_json(), now(), key, data.revision))
        if not updated.rowcount:
            raise HTTPException(409, "Lab changed elsewhere. Save a copy or reload.")
        audit(db, "Lab updated", key)
    return {"id": key, "revision": data.revision + 1}
