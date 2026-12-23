import hashlib
import re
from email import policy
from email.header import decode_header
from email.parser import BytesParser
from email.utils import getaddresses
from html.parser import HTMLParser

from .indicators import WEB, assess, authentication, defang, inspect_link

MAX_HEADERS = 128 * 1024
MAX_TEXT = 128 * 1024
MAX_PARTS = 80
MAX_LINKS = 100
CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u202a-\u202e\u2066-\u2069\ud800-\udfff]")
CHARSETS = {"utf-8", "utf8", "ascii", "us-ascii", "iso-8859-1", "windows-1252", "cp1252", "iso-2022-jp", "shift_jis"}


class InvalidMessage(ValueError):
    pass


class TextOnly(HTMLParser):
    """Collect text and web references without a browser or network client."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lines = []
        self.links = []
        self.ignored = None

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.ignored = tag
        for name, value in attrs:
            if name in ("href", "src", "action") and value:
                value = value.strip()
                if value.startswith("//"):
                    value = "https:" + value
                if WEB.match(value):
                    self.links.append(value)

    def handle_endtag(self, tag):
        if tag == self.ignored:
            self.ignored = None

    def handle_data(self, data):
        if not self.ignored and data.strip():
            self.lines.append(data.strip())


def decode(data: bytes, charset: str | None, notes: set[str]) -> str:
    encoding = (charset or "utf-8").lower()
    if encoding not in CHARSETS:
        notes.add("Unsupported character set. Text was decoded as UTF-8.")
        encoding = "utf-8"
    try:
        return data.decode(encoding)
    except UnicodeError:
        notes.add("Undecodable text was replaced in the preview.")
        return data.decode(encoding, errors="replace")


def clean(value: str, notes: set[str]) -> str:
    if CONTROL.search(value):
        notes.add("Control or direction characters were replaced for display.")
    return CONTROL.sub("�", value)


def header_text(value: str, notes: set[str]) -> str:
    # BytesParser represents raw UTF-8 header bytes using surrogate escapes.
    if any(0xDC80 <= ord(char) <= 0xDCFF for char in value):
        value = decode(value.encode("utf-8", errors="surrogateescape"), "utf-8", notes)
    pieces = decode_header(value)
    text = "".join(decode(blob, cs, notes) if isinstance(blob, bytes) else blob for blob, cs in pieces)
    return clean(" ".join(text.splitlines()), notes)


def domain(values: list[str]) -> str:
    addresses = getaddresses(values)
    if len(addresses) == 1 and "@" in addresses[0][1]:
        return addresses[0][1].rsplit("@", 1)[1].casefold()
    return ""


def parse_message(raw: bytes) -> dict:
    head = re.split(rb"\r?\n\r?\n", raw, maxsplit=1)[0]
    if not head or b"\x00" in head or len(head) > MAX_HEADERS or len(head.splitlines()) > 1500:
        raise InvalidMessage("Empty, binary or oversized email header block.")
    message = BytesParser(policy=policy.compat32).parsebytes(raw)
    if not any(k in message for k in ("From", "To", "Subject", "Message-ID")):
        raise InvalidMessage("Supply an email with From, To, Subject or Message-ID headers.")
    if message.defects:
        raise InvalidMessage("Malformed email headers or MIME boundaries.")
    notes: set[str] = set()
    fields = {}
    headers = []
    for name, value in message.raw_items():
        decoded = header_text(value, notes)
        fields.setdefault(name.lower(), []).append(decoded)
        headers.append([clean(name, notes), defang(decoded)])

    def field(name):
        return defang(", ".join(fields.get(name, [])))

    result = {
        "subject": field("subject")[:500] or "(No subject)",
        "sender": field("from"), "reply_to": field("reply-to"),
        "to": field("to"), "cc": field("cc"), "date": field("date"),
        "headers": headers, "authentication": authentication(fields.get("authentication-results", [])),
        "attachments": [], "urls": [],
    }
    if len(field("subject")) > 500:
        notes.add("The subject preview is truncated. See the full headers.")

    bodies = []
    remaining = MAX_TEXT
    urls = {}
    for index, part in enumerate(message.walk()):
        if index >= MAX_PARTS:
            raise InvalidMessage("The message exceeds the limit of 80 MIME parts.")
        if part.get_content_maintype() == "message":
            raise InvalidMessage("Attached or nested messages are unsupported.")
        if part.is_multipart():
            if part.get_content_disposition() == "attachment":
                raise InvalidMessage("Multipart attachments are unsupported.")
            continue
        kind = part.get_content_type()
        transfer = part.get("Content-Transfer-Encoding", "7bit").lower().strip()
        if transfer not in ("base64", "quoted-printable", "7bit", "8bit", "binary"):
            raise InvalidMessage("Unsupported content transfer encoding.")
        content = part.get_payload(decode=True) or b""
        if part.defects:
            raise InvalidMessage("A MIME part has invalid encoding or structure.")
        filename = part.get_filename()
        if filename or part.get_content_disposition() == "attachment" or kind not in ("text/plain", "text/html"):
            result["attachments"].append({
                "name": defang(header_text(filename or "(unnamed)", notes)),
                "declared_type": clean(kind, notes), "size": len(content),
                "sha256": hashlib.sha256(content).hexdigest(),
            })
            continue

        if len(content) > remaining:
            notes.add("Body and URL extraction stop after 128 KiB of decoded body content.")
        if not remaining:
            continue
        text = clean(decode(content[:remaining], part.get_content_charset(), notes), notes)
        remaining -= min(remaining, len(content))
        references = []
        if kind == "text/html":
            parser = TextOnly()
            parser.feed(text)
            parser.close()
            text = "\n".join(parser.lines)
            references = parser.links
        references.extend(match.group().rstrip(".,;!)") for match in WEB.finditer(text))
        for url in references:
            if len(url) > 2048 or (len(urls) >= MAX_LINKS and url not in urls):
                notes.add("Link list limited to 100 unique web URLs of at most 2048 characters each.")
                continue
            urls[url] = None
        bodies.append(defang(text.strip()))

    result["body"] = "\n\n".join(bodies)
    result["urls"] = [inspect_link(url) for url in urls]
    result["limitations"] = sorted(notes)
    assess(result, domain(fields.get("from", [])), domain(fields.get("reply-to", [])),
           len(fields.get("from", [])) > 1)
    return result
