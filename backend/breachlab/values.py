"""Shared canonical values. Retain URL path and query case."""
import ipaddress
import re
from urllib.parse import urlsplit, urlunsplit

KINDS = ("Domain", "IP", "URL", "Hash", "Email", "File", "Process", "Certificate", "User")
DIGEST = re.compile(r"[0-9a-f]{32}(?:[0-9a-f]{8}|[0-9a-f]{32})?")


def host(value):
    value = value.rstrip(".").encode("idna").decode("ascii").lower()
    if (len(value) > 253 or not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,62}", value)):
        raise ValueError
    return value


def normalize(kind, value):
    value = value.strip()
    if not value or len(value) > 2048 or re.search(r"[\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069\ud800-\udfff]", value):
        raise ValueError
    if kind in ("Domain","IP","URL","Email"):
        value = value.replace("[.]", ".")
    if kind == "Domain":
        return host(value)
    if kind == "IP":
        if "%" in value:
            raise ValueError
        return str(ipaddress.ip_address(value))
    if kind == "URL":
        link = urlsplit(re.sub("^hxxp", "http", value, flags=re.I))
        if link.scheme not in ("http","https") or not link.hostname or "\\" in value or re.search(r"\s", value):
            raise ValueError
        try:
            name = normalize("IP",link.hostname)
            if ":" in name:
                name = "[" + name + "]"
        except ValueError:
            name = host(link.hostname)
        auth, sep, _ = link.netloc.rpartition("@")
        port = ":" + str(link.port) if link.port is not None else ""
        return urlunsplit((link.scheme, auth + sep + name + port, link.path, link.query, link.fragment))
    if kind in ("Hash","Certificate"):
        value = value.replace(":","").lower()
        if DIGEST.fullmatch(value) and (kind == "Hash" or len(value) in (40,64)):
            return value
    if kind == "Email" and re.fullmatch(r"[^@\s]+@[^@\s]+",value):
        local, domain = value.split("@")
        return local + "@" + host(domain)
    if kind in ("File","User","Process"):
        return value
    raise ValueError


def infer(value):
    for kind in ("URL", "IP", "Hash", "Email", "Domain"):
        try:
            normalize(kind, value)
            return kind
        except ValueError:
            continue
    return "File"
