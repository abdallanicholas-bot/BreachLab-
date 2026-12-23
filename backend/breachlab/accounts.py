"""Optional local accounts. Only the workstation operator can issue or revoke keys."""
import hashlib
import re
import secrets
import sqlite3

from .storage import audit, database, now


def provision(path, name, role):
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,40}", name):
        raise ValueError("Choose a short name with letters, digits, dot, dash or underscore.")
    key = "bl_" + secrets.token_urlsafe(32)
    with database(path) as db:
        if role == "revoke":
            if not db.execute("DELETE FROM accounts WHERE name=?", (name,)).rowcount:
                raise ValueError("Unknown account.")
            audit(db, "Account revoked", name)
            return None
        try:
            db.execute("INSERT INTO accounts VALUES(?,?,?,?)",
                       (name, role, hashlib.sha256(key.encode()).hexdigest(), now()))
        except sqlite3.IntegrityError:
            raise ValueError("Account exists. Revoke the previous key before replacing it.") from None
        audit(db, "Account added", name)
    return key


def identify(path, token):
    with database(path) as db:
        return db.execute("SELECT name,role FROM accounts WHERE digest=?",
                          (hashlib.sha256(token).hexdigest(),)).fetchone()
