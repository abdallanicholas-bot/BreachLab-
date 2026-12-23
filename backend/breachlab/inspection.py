import http.client
import json
import os
import re
import time
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import Field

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


def provider(kind, value, key):
    # Fixed destination. No redirect handling, user-supplied paths or file submissions.
    connection = http.client.HTTPSConnection("www.virustotal.com", timeout=6)
    try:
        connection.request("GET", f"/api/v3/{kind}/{value}", headers={"x-apikey": key})
        response = connection.getresponse()
        if response.status == 404:
            return {"found": False}
        if response.status == 429:
            raise HTTPException(429, "Provider quota exceeded. Retry later.")
        if response.status != 200:
            raise HTTPException(502, "Provider rejected the request. Check your key and license.")
        data = json.loads(response.read(1024 * 1024))
        stats = data["data"]["attributes"]["last_analysis_stats"]
        return {"found": True, "malicious": int(stats["malicious"]),
                "suspicious": int(stats["suspicious"]), "total": sum(stats.values())}
    except (http.client.HTTPException, OSError, ValueError, KeyError, TypeError, AttributeError):
        raise HTTPException(502, "Reputation report unavailable.") from None
    finally:
        connection.close()


@router.post("/reputation")
def reputation(request: Request, data: Lookup):
    key = os.environ.get("BREACHLAB_VT_KEY")
    if not key or not data.consent:
        raise HTTPException(403, "Configure a licensed key and confirm the lookup first.")
    value = data.value.lower()
    pattern = (r"[0-9a-f]{64}" if data.kind == "files" else
               r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}")
    if not re.fullmatch(pattern, value):
        raise HTTPException(422, "Use a SHA-256 digest or ASCII domain name.")
    with database(request.app.state.database) as db:
        db.execute("BEGIN IMMEDIATE")
        stamp = time.time()
        db.execute("DELETE FROM reputation_requests WHERE requested <= ?", (stamp - 86400,))
        day, minute = db.execute("SELECT count(*), sum(requested>?) FROM reputation_requests", (stamp - 60,)).fetchone()
        if day >= 500 or (minute or 0) >= 4:
            raise HTTPException(429, "Local request limit reached. Try later.")
        db.execute("INSERT INTO reputation_requests VALUES (?)", (stamp,))
    return provider(data.kind, value, key)
