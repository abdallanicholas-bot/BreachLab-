"""Manual version check. No identifier, credential or evidence is sent."""
import http.client
import json
import re

from fastapi import HTTPException


def check(current):
    conn=http.client.HTTPSConnection("api.github.com",timeout=6)
    try:
        conn.request("GET","/repos/abdallanicholas-bot/BreachLab-/contents/frontend/package.json?ref=main",
                     headers={"Accept":"application/vnd.github.raw+json","User-Agent":"BreachLab"})
        res=conn.getresponse()
        if res.status!=200:
            raise ValueError
        version=json.loads(res.read(32768))["version"]
        if not re.fullmatch(r"[0-9]{1,5}(?:\.[0-9]{1,5}){2}",version):
            raise ValueError
        return {"latest":version,"newer":list(map(int,version.split(".")))>list(map(int,current.split(".")))}
    except (TypeError,ValueError,OSError,KeyError,http.client.HTTPException):
        raise HTTPException(502,"Version check unavailable. No software was changed.") from None
    finally:
        conn.close()
