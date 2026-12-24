"""Read text exports and closed browser database copies only in the parsing worker."""
import re
import sqlite3


def registry(raw):
    text = raw.decode("utf-16" if raw.startswith((b"\xff\xfe",b"\xfe\xff")) else "utf-8-sig")
    lines = text.splitlines()
    if not lines or lines[0].strip() not in ("Windows Registry Editor Version 5.00","REGEDIT4"):
        raise ValueError
    path = ""
    for line in lines[1:]:
        line = line.strip()
        if line.startswith("[") and line.endswith("]"):
            path = line[1:-1]
            if not path.lstrip("-").startswith("HKEY_"):
                raise ValueError
            area = next((label for fragment,label in (
                ("\\run","Startup"),("\\uninstall","Installed software"),("\\services","Service configuration"),
                ("\\profilelist","Account profile"),("\\userassist","Execution history"),("\\recentdocs","Recent files")
            ) if fragment in path.lower()), "Other key")
            yield {"category":"Registry","action":area,"path":path,"description":area + " · " + path}
        elif line and not line.startswith(";"):
            if not path or (not line.startswith(('"',"@")) and not line.lower().startswith(("0","1","2","3","4","5","6","7","8","9","a","b","c","d","e","f"))):
                raise ValueError
            if "=" in line:
                yield {"category":"Registry","action":area,"path":path,
                       "description":area+" · "+path+" · "+line[:500]}


def browser(raw):
    if not raw.startswith(b"SQLite format 3\x00"):
        raise ValueError
    db = sqlite3.connect(":memory:")
    try:
        db.deserialize(raw)
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA query_only=ON")
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH,2*1024*1024)
        db.setlimit(sqlite3.SQLITE_LIMIT_ATTACHED,0)
        from time import monotonic
        deadline = monotonic() + 2
        db.set_progress_handler(lambda: int(monotonic() > deadline), 10000)
        schema = dict(db.execute("SELECT name,sql FROM sqlite_master WHERE type='table'"))
        if any("VIRTUAL TABLE" in (v or "").upper() for v in schema.values()):
            raise ValueError
        if {"urls","visits"} <= schema.keys():
            for url,t,ref in db.execute("""SELECT u.url,v.visit_time,r.url FROM visits v JOIN urls u ON u.id=v.url
                         LEFT JOIN visits prev ON prev.id=v.from_visit LEFT JOIN urls r ON r.id=prev.url"""):
                yield {"category":"Browser","url":url,"chromium_usec":t,"referrer":ref,"action":"Visit","description":url}
            if "downloads" in schema:
                columns = {r[1] for r in db.execute("PRAGMA table_info(downloads)")}
                if {"target_path","start_time"} <= columns:
                    query = "SELECT d.target_path,d.start_time,"
                    query += "d.referrer" if "referrer" in columns else "NULL"
                    query += ",c.url FROM downloads d LEFT JOIN downloads_url_chains c ON d.id=c.id AND c.chain_index=0" if "downloads_url_chains" in schema else ",NULL FROM downloads d"
                    for path,t,ref,url in db.execute(query):
                        yield {"category":"Browser","path":path,"chromium_usec":t,"referrer":ref,
                               "url":url,"action":"Download","description":"Download · " + (path or "")}
        elif {"moz_places","moz_historyvisits"} <= schema.keys():
            for url,t,ref in db.execute("""SELECT p.url,v.visit_date,r.url FROM moz_historyvisits v
                 JOIN moz_places p ON p.id=v.place_id LEFT JOIN moz_historyvisits prev ON prev.id=v.from_visit
                 LEFT JOIN moz_places r ON r.id=prev.place_id"""):
                yield {"category":"Browser","url":url,"time_usec":t,"referrer":ref,"action":"Visit","description":url}
        else:
            raise ValueError
    finally:
        db.close()


ACCOUNT = {4624:"Successful sign-in",4625:"Failed sign-in",4634:"Sign-out",4672:"Special privileges",
           4720:"Account created",4726:"Account deleted",4728:"Group member added",4729:"Group member removed",
           4732:"Group member added",4733:"Group member removed",4738:"Account changed"}
ACTIONS = (
    ("Authentication","Failed sign-in",r"failed (password|login)|authentication failure|invalid user"),
    ("Authentication","Successful sign-in",r"accepted (password|publickey)|login success|session opened"),
    ("Authentication","Account created",r"\buseradd\b|new user:"),
    ("Authentication","Account deleted",r"\buserdel\b|delete user"),
    ("Authentication","Group membership",r"\b(groupmod|gpasswd|usermod)\b"),
    ("Authentication","Privilege activity",r"\bsudo[:\[]"),
    ("File","Renamed",r"\brenam(e|ed)\b"),("File","Metadata changed",r"chmod|metadata|permission"),
    ("File","Modified",r"\b(modif(y|ied)|write|written)\b"),("File","Deleted",r"\bdelet(e|ed)\b"),
    ("File","Created",r"\bcreat(e|ed)\b")
)


def enrich(get, category, description):
    fields = {}
    for key, aliases in (("path",("file","target_path","objectname")), ("process",("image","process_name","newprocessname")),
              ("ip",("destaddress","ipaddress","remote_ip")),("url",("tab_url",)),("referrer",("referring_url",)),
              ("domain",()),("sha256",("hash",)),("old_path",("from_path",)),("fingerprint",()),
              ("action",("operation","outcome")),("service",()),("port",()),("protocol",())):
        value = get(key,*aliases)
        if value:
            fields[key] = value[:2048 if key in ("url","referrer") else 400]
    code = get("eventid","event_id")
    if code.isdecimal() and len(code)<=6 and int(code) in ACCOUNT:
        category = "Authentication"
        fields["action"] = ACCOUNT[int(code)]
    if "url" in fields and category in ("Other","Browser"):
        category="Browser"
        fields.setdefault("action", "Download" if "path" in fields else "Visit")
    if "path" in fields and category=="Other":
        category="File"
    if not fields.get("action") or category=="Other":
        for kind,label,pattern in ACTIONS:
            if (kind=="File" and category!="File") or category not in (kind,"Other","Process"):
                continue
            if re.search(pattern,description[:1000],re.I):
                category=kind
                fields.setdefault("action",label)
                break
    return category, fields
