"""Local observations. Never resolve an indicator or visit a submitted destination."""
import ipaddress
import re
import unicodedata
from urllib.parse import urlsplit, parse_qsl

from fastapi import APIRouter, HTTPException, Request
from pydantic import Field

from .mail.indicators import inspect_link, defang
from .storage import now
from .findings import finding
from .values import normalize
from .watchlist import matches
from .workspace import Input

router = APIRouter(prefix="/api/intel")


class Subject(Input):
    kind: str
    value: str = Field(max_length=2048)
    expected: str = Field(default="", max_length=253)
    redirects: list[str] = Field(default_factory=list, max_length=10)


def skeleton(host):
    name = host.encode("ascii").decode("idna")
    mapping = str.maketrans("аесорхуіӏοαе01", "aecopxyiloaeol")
    return "".join(c for c in unicodedata.normalize("NFKD",name.lower()).translate(mapping)
                   if not unicodedata.combining(c))


def analyze(data, indicators):
    value = normalize(data.kind, data.value)
    facts, findings, related = {}, [], []
    domain = ""
    step = "Compare against known records and verify the source independently."
    def flag(title, detail, evidence, severity="Medium", confidence="High", source="Local rules"):
        findings.append(finding(title, detail, severity, confidence, evidence, source, step))
    if data.kind == "URL":
        url = urlsplit(value)
        domain = url.hostname
        facts.update(Scheme=url.scheme, Host=domain, Port=str(url.port or (443 if url.scheme == "https" else 80)))
        for item in inspect_link(value)["flags"]:
            flag(item, "Structural observation only.", defang(value))
        names = [k for k,v in parse_qsl(url.query, keep_blank_values=True) if k.lower() in
                 ("password","token","code","auth","email","key","session","access_token","signature")]
        if names:
            flag("Potentially sensitive parameters", "Avoid sharing this URL externally.", ", ".join(names))
        if re.search(r"%25[0-9a-f]{2}|%(?![0-9a-f]{2})", value, re.I):
            flag("Layered or malformed encoding", "The displayed address may hide delimiters.",defang(value))
        if data.redirects:
            chain = [normalize("URL",v) for v in data.redirects]
            facts["Redirects supplied by analyst"] = " → ".join(map(defang, chain))
            related.extend(["URL",v] for v in chain)
            if any(urlsplit(v).hostname != domain for v in chain):
                flag("Host changed", "Reported redirects cross hosts.",facts["Redirects supplied by analyst"],
                     "Low","Medium","Analyst-supplied chain")
        try:
            normalize("IP", domain)
            related.append(["IP", domain])
            domain = ""
        except ValueError:
            related.append(["Domain",domain])
    elif data.kind == "Domain":
        domain = value
    elif data.kind == "IP":
        ip = ipaddress.ip_address(value)
        facts.update(Family="IPv" + str(ip.version), Scope="Global" if ip.is_global else "Non-global",
                     **{"Reverse lookup name (not resolved)": ip.reverse_pointer})
    elif data.kind == "Hash":
        facts["Digest length"] = str(len(value)*4) + " bits"
    if domain:
        decoded = domain.encode("ascii").decode("idna")
        facts.update(ASCII=domain, Unicode=decoded, **{"Labels from left": " · ".join(decoded.split("."))})
        if not decoded.isascii():
            flag("Internationalized name","Check the Unicode spelling against the expected domain.",decoded,"Low")
        if data.expected:
            expected = normalize("Domain",data.expected)
            if domain != expected and not domain.endswith("." + expected):
                lookalike = skeleton(expected) == skeleton(domain)
                flag("Possible lookalike" if lookalike else "Different host",
                     "A limited character comparison cannot prove impersonation.",
                     decoded + " versus " + expected, "High" if lookalike else "Medium", "Medium")
    for item in {domain,value} - {""}:
        if matches(item,indicators):
            flag("Offline list match", "Matched the configured local list.",item,"High","High","Offline list")
    if not findings:
        flag("Local inspection complete", "No local rule matched. Safety remains unknown.",
             defang(value),"Informational")
    return dict(kind=data.kind,value=value,facts=facts,findings=findings,related=related,source="Local",timestamp=now())


@router.post("/analyze")
def inspect(data: Subject, request: Request):
    try:
        return analyze(data, request.app.state.indicators)
    except (ValueError, UnicodeError):
        raise HTTPException(422, "Check the indicator type, value and any supplied hosts.") from None


class Certificate(Input):
    pem: str = Field(max_length=32768)


@router.post("/certificate")
def certificate(data: Certificate):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes
    from datetime import UTC, datetime
    try:
        cert = x509.load_pem_x509_certificate(data.pem.encode())
        try:
            names = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value.get_values_for_type(x509.DNSName)[:50]
        except x509.ExtensionNotFound:
            names = []
        digest = cert.fingerprint(hashes.SHA256()).hex()
        start, end = cert.not_valid_before_utc, cert.not_valid_after_utc
        current = start <= datetime.now(UTC) <= end
        facts = dict(Subject=cert.subject.rfc4514_string(), Issuer=cert.issuer.rfc4514_string(),
                     From=start.isoformat(), Until=end.isoformat(), DNS=", ".join(names))
        return dict(kind="Certificate",value=digest,source="Local PEM",timestamp=now(),facts=facts,
                    related=[["Domain", d.removeprefix("*.")] for d in names],
                    findings=[finding("Within validity dates" if current else "Outside validity dates",
                        "No chain, revocation or hostname verification.", "Informational" if current else "Medium",
                        "High",digest,"Supplied certificate","Compare with the expected issuer and hostname.")])
    except (ValueError, TypeError, OverflowError, x509.DuplicateExtension):
        raise HTTPException(422,"Supply a valid PEM-encoded public X.509 certificate.") from None
