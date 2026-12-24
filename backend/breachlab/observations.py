"""Normalize without rewriting originals. Discover case membership through evidence links."""
import json
import re
from urllib.parse import urlsplit

from .values import infer, normalize
from .storage import database, now


def record(db, kind, value, source, evidence=None, event=None, stamp=None, detail=""):
    try:
        value = normalize(kind, value)
    except (ValueError, UnicodeError):
        return None
    db.execute("INSERT OR IGNORE INTO indicators(kind,value) VALUES (?,?)", (kind,value))
    key = db.execute("SELECT id FROM indicators WHERE kind=? AND value=?", (kind,value)).fetchone()[0]
    db.execute("""INSERT INTO sightings(indicator,evidence,event,observed,source,detail,actor)
                  VALUES(?,?,?,?,?,?,current_actor())""", (key,evidence,event,stamp or now(),source,detail))
    if kind in ("Email","URL"):
        name = value.rsplit("@",1)[1] if kind == "Email" else urlsplit(value).hostname
        related = record(db, infer(name), name,source,evidence,event,stamp,"Host of " + kind)
        if related:
            relation(db,key,related,kind + " host")
    return key


def relation(db, subject, other, source):
    if other and subject and subject != other:
        db.execute("INSERT OR IGNORE INTO indicator_links VALUES (?,?,?)", (subject,other,source))


def capture(db, key):
    if not db.execute("INSERT OR IGNORE INTO indicator_indexed VALUES (?)",(key,)).rowcount:
        return
    row = db.execute("SELECT created_at,sha256,name,lab_id FROM evidence WHERE id=?", (key,)).fetchone()
    source = "Simulation" if row["lab_id"] else "Evidence"
    def add(kind, value, origin):
        record(db,kind,value,"Simulation" if row["lab_id"] else origin,key,stamp=row["created_at"])
    add("Hash",row["sha256"],source)
    if row["name"] != "Pasted message":
        add("File",row["name"],source)
    for entry in db.execute("SELECT result FROM analyses WHERE kind='email' AND evidence_id=?", (key,)):
        report = json.loads(entry[0])
        for field in ("sender","reply_to","to","cc"):
            for email in re.findall(r'[^\s@<>,;"]+@[^\s@<>,;"]+', report[field])[:100]:
                add("Email", email,"Email")
        for link in report["urls"]:
            add("URL",link["display"],"Email")
        for file in report["attachments"]:
            add("Hash",file["sha256"],"Email")
            add("File",file["name"],"Email")


def capture_events(db, key):
    meta = db.execute("SELECT lab_id,created_at FROM evidence WHERE id=?", (key,)).fetchone()
    source = "Simulation" if meta["lab_id"] else "Timeline"
    for row in db.execute("SELECT * FROM events WHERE evidence_id=?", (key,)):
        candidates = set()
        if row["actor"]:
            candidates.add(("Email" if "@" in row["actor"] else "User",row["actor"]))
        if row["indicator"]:
            value = row["indicator"]
            kind = "File" if row["category"] == "File" else infer(value)
            candidates.add((kind, value))
        if "fields" in row.keys():
            fields = json.loads(row["fields"])
            for name,kind in (("process","Process"),("path","File"),("old_path","File"),("sha256","Hash"),
                              ("url","URL"),("referrer","URL"),("ip","IP"),("domain","Domain"),("fingerprint","Certificate")):
                if fields.get(name):
                    candidates.add((kind,fields[name]))
        for kind,value in sorted(candidates):
            record(db,kind,value,source,key,row["id"],row["stamp"] or meta["created_at"],
                   "Record " + str(row["ordinal"]) + ("" if row["stamp"] else " · time of import"))


def backfill(path):
    with database(path) as db:
        for row in db.execute("""SELECT e.id FROM evidence e LEFT JOIN indicator_indexed i
                               ON e.id=i.evidence WHERE i.evidence IS NULL""").fetchall():
            capture(db,row[0])
            capture_events(db,row[0])
