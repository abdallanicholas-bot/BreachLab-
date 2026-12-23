"""Explainable triage based solely on supplied content."""
import ipaddress
import re
from urllib.parse import urlsplit

WEB = re.compile(r"""https?://[^\s<>"'\x00-\x1f]+""", re.I)
AUTH = re.compile(r"(?:^|;)\s*(spf|dkim|dmarc)\s*=\s*([a-z_]+)", re.I)
URGENT = re.compile(r"\b(urgent|immediately|final notice|action required|account suspended)\b", re.I)
ACTIVE = (".exe", ".scr", ".cmd", ".bat", ".vbs", ".js", ".lnk", ".ps1", ".hta", ".msi", ".docm", ".xlsm")


def defang(text: str) -> str:
    def inert(match):
        value = match.group()
        return "hxxp" + value[4:].replace(".", "[.]")

    return WEB.sub(inert, text)


def inspect_link(value: str) -> dict:
    flags = []
    host = ""
    try:
        parts = urlsplit(value)
        host = parts.hostname or ""
        if not host:
            flags.append("Missing host")
        if parts.username is not None:
            flags.append("User information in URL")
        if parts.scheme == "http":
            flags.append("Unencrypted HTTP")
        if "xn--" in host or not host.isascii():
            flags.append("Internationalized domain")
        try:
            ipaddress.ip_address(host)
            flags.append("IP address as host")
        except ValueError:
            pass
        if "\\" in parts.netloc or "%" in parts.netloc:
            flags.append("Ambiguous host syntax")
        if parts.port and parts.port not in (80, 443):
            flags.append("Unusual port")
        if len(host.split(".")) > 5:
            flags.append("Deep subdomain chain")
        if re.search(r"(?:^|&)(?:url|next|redirect|return|target)=", parts.query, re.I):
            flags.append("Possible redirect parameter")
        if re.search(r"%(?:2f|40|5c|25)", value, re.I):
            flags.append("Encoded delimiters")
        if not host.isascii() and re.search("[a-z]", host.split(".")[0]):
            flags.append("Check for mixed-script lookalikes")
    except ValueError:
        flags.append("Invalid address or port")
    return {"display": defang(value), "host": host.replace(".", "[.]"), "flags": flags}


def authentication(values: list[str]) -> dict[str, list[str]]:
    results = {"spf": [], "dkim": [], "dmarc": []}
    for header in values:
        for method, status in AUTH.findall(header):
            bucket = results[method.lower()]
            if status.lower() not in bucket:
                bucket.append(status.lower())
    return results


def assess(report: dict, sender: str, reply: str, repeated_sender: bool) -> None:
    findings = []

    def flag(title: str, detail: str, next_step: str, elevated: bool = False):
        findings.append({
            "title": title, "detail": detail, "next_step": next_step,
            "severity": "Elevated" if elevated else "Review",
        })

    if repeated_sender:
        flag("Multiple From headers", "Mail clients can disagree on the visible sender.",
             "Compare the original headers with trusted gateway logs.")
    if not sender:
        flag("Missing or ambiguous sender", "No single sender domain was recovered.",
             "Confirm the sender through a known channel.")
    if sender and reply and sender != reply:
        flag("Reply domain differs", f"From uses {sender}. Replies go to {reply}.",
             "Check whether this sender normally delegates replies to another domain.")
    for method, statuses in report["authentication"].items():
        if any(value in ("fail", "softfail", "permerror") for value in statuses):
            flag(method.upper() + " reported a problem", "Header values include " + ", ".join(statuses) + ".",
                 "Check your receiving gateway. Forwarding or configuration errors can affect these results.")
    if URGENT.search(report["subject"] + "\n" + report["body"]):
        flag("Pressure to act", "The subject or body uses urgent language.",
             "Verify the request independently before taking action.")
    flagged = [link for link in report["urls"] if link["flags"]]
    if flagged:
        detail = f"Links flagged for unusual syntax or unencrypted HTTP · {len(flagged)}"
        flag("Links need inspection", detail,
             "Review the defanged hosts and compare them with the expected service.")
    if any(item["name"].lower().rstrip(". ").endswith(ACTIVE) for item in report["attachments"]):
        flag("Potentially active attachment", "A filename indicates executable content, a script or a macro-enabled document.",
             "Keep it closed. Compare its hash with trusted internal records.", True)
    for item in report["attachments"]:
        if item["flags"]:
            elevated = any(f.startswith("Potentially active") for f in item["flags"])
            flag("Attachment inspection · " + item["name"], ", ".join(item["flags"]),
                 "Verify the file type and source. Keep it closed during triage.", elevated)
    report["confidence"] = "Limited to local indicators. No independent confirmation."
    if report["limitations"]:
        flag("Incomplete extraction", "Part of this message could not be represented fully.",
             "Read the parsing notes before drawing conclusions.")
    report["findings"] = findings
    report["assessment"] = (
        "Elevated" if any(f["severity"] == "Elevated" for f in findings)
        else "Review" if findings else "No flags"
    )
