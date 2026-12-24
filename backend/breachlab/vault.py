"""Standard age encryption for originals and portable snapshots."""
import hashlib
import os
import sqlite3
from uuid import uuid4

import pyrage
from pyrage import passphrase, x25519

from .storage import database, now

_keys = {}


def private_file(path, data):
    with open(path, "xb", opener=lambda p, flags: os.open(p, flags, 0o600)) as file:
        file.write(data)
        file.flush()
        os.fsync(file.fileno())


def seal(data, password):
    if len(password) < 12:
        raise ValueError("Use at least 12 characters. Save the passphrase separately.")
    return passphrase.encrypt(data, password)


def unseal(data, password):
    try:
        return passphrase.decrypt(data, password)
    except pyrage.DecryptError:
        raise ValueError("Incorrect passphrase or damaged encrypted file.") from None


def validate_snapshot(db):
    if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok" or db.execute("PRAGMA foreign_key_check").fetchone():
        raise ValueError("Backup integrity check failed.")
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='investigations'").fetchone():
        raise ValueError("This is not a BreachLab snapshot.")


def backup(path, target, password):
    if not path.is_file():
        raise ValueError("No workspace to back up.")
    with database(path) as db:
        db.execute("BEGIN")
        validate_snapshot(db)
        data = db.serialize()
    private_file(target, seal(data, password))


def restore(source, target, password):
    if target.exists():
        raise ValueError("Restore to an empty destination. Existing workspaces are never replaced.")
    raw = unseal(source.read_bytes(), password)
    check = sqlite3.connect(":memory:")
    try:
        check.deserialize(raw)
        check.execute("PRAGMA trusted_schema=OFF")
        validate_snapshot(check)
    finally:
        check.close()
    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    private_file(target, raw)


def config(db):
    return db.execute("SELECT * FROM vault").fetchone()


def locked(path):
    with database(path) as db:
        cfg = config(db)
        return bool(cfg and cfg["id"] not in _keys)


def unlock(path, password):
    with database(path) as db:
        cfg = config(db)
        if cfg:
            identity = unseal(cfg["identity"], password)
            _keys[cfg["id"]] = x25519.Identity.from_str(identity.decode())


def key_for(db):
    cfg = config(db)
    if not cfg:
        return None
    if cfg["id"] not in _keys:
        raise ValueError("Unlock the evidence vault before opening this workspace.")
    return _keys[cfg["id"]]


def pack(db, raw):
    identity = key_for(db)
    return pyrage.encrypt(raw, [identity.to_public()]) if identity else raw


def read(db, item):
    identity = key_for(db)
    return pyrage.decrypt(item["raw"], [identity]) if identity else item["raw"]


def enable(path, password):
    identity = x25519.Identity.generate()
    wrapped = seal(str(identity).encode(), password)
    key = uuid4().hex
    with database(path) as db:
        db.execute("BEGIN IMMEDIATE")
        if config(db):
            raise ValueError("The vault is already enabled.")
        db.execute("INSERT INTO vault VALUES (?,?)", (key, wrapped))
        for row in db.execute("SELECT * FROM evidence WHERE phase!='Removed'"):
            raw = row["raw"]
            if hashlib.sha256(raw).hexdigest() != row["sha256"]:
                raise ValueError("An original did not match its digest. Encryption cancelled.")
            encrypted = pyrage.encrypt(raw, [identity.to_public()])
            if pyrage.decrypt(encrypted, [identity]) != raw:
                raise ValueError("Encryption verification failed.")
            db.execute("UPDATE evidence SET raw=?, size=?, original_size=? WHERE id=?",
                       (encrypted, len(encrypted), len(raw), row["id"]))
            db.execute("""INSERT INTO custody(evidence_id,stamp,action,detail,actor)
                       VALUES (?,?,'Protected','Original encrypted with age and verified',current_actor())""",
                       (row["id"], now()))
    _keys[key] = identity
