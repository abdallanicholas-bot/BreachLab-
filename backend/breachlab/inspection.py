import http.client
from . import providers
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import Field, StrictBool

from .mail.indicators import WEB, inspect_link
from .mail.parser import CONTROL
from .mail.service import parse_in_worker
from .storage import database
from .watchlist import matches
from .workspace import Input

router = APIRouter(prefix="/api/inspect")


class Address(Input):
    url: str = Field(min_length=8, max_length=2048)


class Lookup(Input):
    kind: Literal["domains", "files"]
    value: str = Field(max_length=253)
    consent: bool


@router.post("/url")
def address(data: Address, request: Request):
    if not WEB.fullmatch(data.url) or CONTROL.search(data.url):
        raise HTTPException(422, "Enter a full HTTP or HTTPS URL without spaces.")
    result = inspect_link(data.url)
    if not result["host"]:
        raise HTTPException(422, "The URL has no readable host.")
    if matches(result["host"], request.app.state.indicators):
        result["flags"].append("Host matches local watchlist")
    return result


@router.post("/file")
async def inspect(request: Request):
    from starlette.concurrency import run_in_threadpool
    from urllib.parse import unquote

    name = unquote(request.headers.get("x-filename", ""))
    raw = await request.body()
    if not raw or not name or len(name) > 255 or CONTROL.search(name) or any(c in name for c in "/\\\r\n:"):
        raise HTTPException(422, "Choose a nonempty file with a simple name.")
    record = await run_in_threadpool(parse_in_worker, raw, name)
    if matches(record["sha256"], request.app.state.indicators):
        record["flags"].append("Digest matches local watchlist")
    return record


@router.post("/reputation")
def reputation(request: Request, data: Lookup):
    if not request.app.state.external:
        raise HTTPException(403, "External reports are disabled in the launcher.")
    return providers.report(request.app.state.database, "VirusTotal",
                            "Hash" if data.kind=="files" else "Domain", data.value, data.consent, True)


class Query(Input):
    provider: str
    kind: str
    value: str = Field(max_length=2048)
    consent: StrictBool
    refresh: bool = False


@router.post("/lookup")
def lookup(request: Request, data: Query):
    if not request.app.state.external:
        raise HTTPException(403, "External reports are disabled in the launcher.")
    return providers.report(request.app.state.database, **data.model_dump())
