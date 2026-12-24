"""Read-only, fixed-destination reputation reports. Never follow provider redirects."""
import base64
from datetime import UTC, datetime, timedelta
import http.client
import ipaddress
import json
import os
import time
from urllib.parse import quote, urlsplit

from fastapi import HTTPException

from .findings import finding
from .storage import audit, database, now
from .observations import record, relation
from .values import normalize


def get(host, path, headers):
    conn = http.client.HTTPSConnection(host, timeout=6)
    try:
        conn.request("GET",path,headers={"Accept":"application/json", **headers})
        response = conn.getresponse()
        if response.status == 429:
            raise HTTPException(429, "Provider quota exceeded. Retry later.")
        if response.status == 404 and host == VirusTotal.host:
            return None
        if response.status != 200:
            raise HTTPException(502, "Provider rejected the request. Check your key and license.")
        body = response.read(1048577)
        if len(body) > 1048576:
            raise ValueError
        result = json.loads(body)["data"]
        if not isinstance(result, dict):
            raise ValueError
        return result
    finally:
        conn.close()


class VirusTotal:
    host, env = "www.virustotal.com", "BREACHLAB_VT_KEY"
    kinds = {"Domain":"domains","IP":"ip_addresses","Hash":"files","URL":"urls"}
    limits = (4,500)

    @classmethod
    def fetch(cls, kind, value, token):
        identifier = base64.urlsafe_b64encode(value.encode()).decode().rstrip("=") if kind == "URL" else value
        r = get(cls.host, "/api/v3/" + cls.kinds[kind] + "/" + identifier, {"x-apikey":token})
        if r is None:
            return {"found":False, "facts":{}, "flagged":False}
        attrs = r["attributes"]
        stats = attrs["last_analysis_stats"]
        if not all(type(n) is int and n >= 0 for n in stats.values()):
            raise ValueError
        facts = {}
        for key in ("registrar","creation_date","expiration_date","last_analysis_date","country","asn","as_owner",
                    "network","categories","tags","redirection_chain","last_final_url","reputation"):
            if attrs.get(key) is not None:
                v = attrs[key]
                if key.endswith("_date"):
                    v = datetime.fromtimestamp(int(v),UTC).isoformat()
                facts[key] = str(v)[:2000]
        for record in (attrs.get("last_dns_records") or [])[:60]:
            field = "DNS " + record["type"]
            facts[field] = (facts.get(field,"") + " " + record["value"]).strip()[:2000]
        cert = attrs.get("last_https_certificate") or {}
        for key in ("issuer","subject","validity","thumbprint_sha256"):
            if key in cert:
                facts["TLS " + key] = str(cert[key])[:600]
        total = sum(stats.values())
        facts["Detection counts"] = f"{stats['malicious']} malicious · {stats['suspicious']} suspicious · {total} results"
        return dict(found=True, malicious=stats["malicious"], suspicious=stats["suspicious"], total=total,
                    facts=facts,flagged=bool(stats["malicious"] or stats["suspicious"]))


class AbuseIPDB:
    env = "BREACHLAB_ABUSEIPDB_KEY"
    kinds = {"IP":"check"}
    limits = (4, 100)

    @staticmethod
    def fetch(kind, value, token):
        r = get("api.abuseipdb.com","/api/v2/check?maxAgeInDays=90&ipAddress=" + quote(value,safe=""),{"Key":token})
        if ipaddress.ip_address(r["ipAddress"]) != ipaddress.ip_address(value):
            raise ValueError
        score = r["abuseConfidenceScore"]
        if type(score) is not int or not 0 <= score <= 100:
            raise ValueError
        facts = {k:str(r[k])[:600] for k in ("usageType","isp","domain","hostnames","countryCode","totalReports",
                 "lastReportedAt","abuseConfidenceScore") if r.get(k) is not None}
        return dict(found=True,facts=facts,flagged=score>0)


ADAPTERS = {"VirusTotal":VirusTotal,"AbuseIPDB":AbuseIPDB}


def configured():
    return {p:list(cls.kinds) for p,cls in ADAPTERS.items() if os.getenv(cls.env)}


def reserve(db, provider, limits):
    stamp = time.time()
    db.execute("DELETE FROM provider_usage WHERE requested<=?",(stamp-86400,))
    counts = db.execute("SELECT count(*),sum(requested>?) FROM provider_usage WHERE provider=?",
                        (stamp-60,provider)).fetchone()
    if counts[0] >= limits[1] or (counts[1] or 0) >= limits[0]:
        raise HTTPException(429,"Local request limit reached. Try later.")
    db.execute("INSERT INTO provider_usage VALUES(?,?)",(provider,stamp))


def report(path, provider, kind, value, consent, refresh=False):
    adapter = ADAPTERS.get(provider)
    if not adapter or kind not in adapter.kinds or not os.getenv(adapter.env) or not consent:
        raise HTTPException(403,"Enable this provider and confirm the selected value.")
    try:
        value = normalize(kind,value)
        if kind == "IP" and not ipaddress.ip_address(value).is_global:
            raise ValueError
        if kind == "URL" and ("@" in urlsplit(value).netloc or urlsplit(value).fragment):
            raise ValueError
    except ValueError:
        raise HTTPException(422, "Use a valid public indicator. Omit credentials and fragments.") from None
    with database(path) as db:
        db.execute("BEGIN IMMEDIATE")
        cutoff = (datetime.now(UTC)-timedelta(hours=6)).isoformat()
        row = db.execute("""SELECT result FROM lookups WHERE provider=? AND kind=? AND value=?
                          AND fetched>? ORDER BY id DESC LIMIT 1""",(provider,kind,value,cutoff)).fetchone()
        if row and not refresh:
            return {**json.loads(row[0]),"source":"Cached"}
        reserve(db,provider,adapter.limits)
    try:
        response = adapter.fetch(kind,value,os.environ[adapter.env])
        flagged = response["flagged"]
        description = ("Provider reported concerns." if flagged else "No positive signal in the returned data.") if response["found"] else "No report on file."
        response.update(provider=provider,kind=kind,value=value,timestamp=now(),source="Live",
                        findings=[finding(description, "Reputation is contextual. Safety is unknown.",
                                          "High" if flagged else "Informational","Medium" if flagged else "Low",
                                          str(response["facts"])[:300],provider,"Check the report age and corroborate with case evidence.")])
        payload = json.dumps(response,allow_nan=False)
        payload.encode()
    except (http.client.HTTPException,OSError,ValueError,TypeError,KeyError,AttributeError,OverflowError,RecursionError):
        raise HTTPException(502,"Reputation report unavailable. No result was saved.") from None
    with database(path) as db:
        db.execute("""INSERT INTO lookups(provider,kind,value,fetched,result,actor)
                    VALUES(?,?,?,?,?,current_actor())""",(provider,kind,value,response["timestamp"],payload))
        key = record(db,kind,value,provider)
        for field,linked in (("DNS A","IP"),("DNS AAAA","IP"),("DNS NS","Domain"),("TLS thumbprint_sha256","Certificate")):
            for part in response["facts"].get(field,"").split()[:30]:
                relation(db,key,record(db,linked,part,provider),provider + " · " + field)
        audit(db,"Reputation report · " + provider,kind)
    return response
