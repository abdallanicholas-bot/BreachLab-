"""Optional offline digest, domain and HTTP(S) host lists supplied by the operator."""
import re
import ipaddress
from pathlib import Path
from urllib.parse import urlsplit


def read_indicators(filename):
    if not filename:
        return frozenset()
    with Path(filename).expanduser().open("rb") as stream:
        raw = stream.read(8 * 1024**2 + 1)
    if len(raw) > 8 * 1024**2:
        raise ValueError("Offline indicator list exceeds 8 MiB.")
    entries = set()
    for line in raw.decode("utf-8-sig").splitlines():
        value = line.strip().lower()
        if not value or value.startswith("#"):
            continue
        if value.startswith(("https://", "http://")):
            value = urlsplit(value).hostname or ""
        value = value.removesuffix(".").replace("[.]", ".")
        try:
            value = str(ipaddress.ip_address(value))
        except ValueError:
            if not re.fullmatch(r"[0-9a-f]{64}|[a-z0-9_-]+(?:\.[a-z0-9_-]+)+", value) or len(value) > 253:
                raise ValueError("Use one IP, SHA-256, ASCII host or HTTP(S) URL per line.")
        entries.add(value)
        if len(entries) > 100000:
            raise ValueError("Offline list exceeds 100,000 unique indicators.")
    return frozenset(entries)


def matches(value, entries):
    return value.replace("[.]", ".").lower().rstrip(".") in entries
