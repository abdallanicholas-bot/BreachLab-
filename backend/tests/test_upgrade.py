"""A populated 0.2.0 database must survive startup, restart and recovery."""
import hashlib
import json
from pathlib import Path
import secrets
import tempfile
import unittest
from unittest.mock import patch

from breachlab import vault
from breachlab.accounts import identify, provision
from breachlab.app import create_app
from breachlab.reports import combined
from breachlab.storage import MIGRATIONS, database, initialize
from test_labs import template


def seed(path):
    raw = b"From: desk@example.test\r\nSubject: Prior message\r\n\r\nPractice"
    digest = hashlib.sha256(raw).hexdigest()
    mail = dict(sender="desk@example.test", reply_to="", to="", cc="", urls=[], attachments=[], findings=[])
    graph = json.dumps(template()["topology"])
    stamp = "2026-01-01T00:00:00+00:00"
    with database(path) as db:
        for file in sorted(MIGRATIONS.glob("*.sql"))[:10]:
            db.executescript(file.read_text(encoding="utf-8"))
        db.execute("PRAGMA user_version = 10")
        db.execute("UPDATE preferences SET time_zone='UTC',density='Compact',show_activity=0")
        db.execute("INSERT INTO investigations VALUES('c','Earlier case','Phishing','','Prior notes','Open',?,?,3)",
                   (stamp, stamp))
        db.execute("INSERT INTO labs VALUES('l','Saved lab',?,?,2,?)", (graph, stamp, stamp))
        db.execute("INSERT INTO evidence VALUES('e','prior.eml','file',NULL,?,?,?,?,'Test import')",
                   (raw, len(raw), digest, stamp))
        db.execute("INSERT INTO case_evidence VALUES('c','e',?)", (stamp,))
        db.execute("INSERT INTO analyses VALUES('a','e','email','email-2','Prior message','Review',?,?)",
                   (json.dumps(mail), stamp))
        db.execute("""INSERT INTO events VALUES(1,'e',1,?,'','Email','Prior message','host',
                   'operator','example.test','','','')""", (stamp,))
        db.execute("INSERT INTO runs VALUES('r','l',2,'Containment',?,1,?,'{}')", (stamp, graph))
        db.execute("INSERT INTO run_links VALUES('r','c','e','a')")
        db.execute("INSERT INTO reports VALUES('c',4,?,?)", (json.dumps({"findings": "Preserved"}), stamp))
    return raw, provision(path, "legacy", "reviewer")


class UpgradeTest(unittest.TestCase):
    def test_populated_schema_ten(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "workspace.sqlite3"
            raw, token = seed(path)
            counts = []
            for _ in range(2):
                create_app(path, secrets.token_urlsafe(32))
                self.assertEqual(tuple(identify(path, token.encode())), ("legacy", "reviewer"))
                with database(path) as db:
                    self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], len(list(MIGRATIONS.glob("*.sql"))))
                    self.assertFalse(db.execute("PRAGMA foreign_key_check").fetchall())
                    self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
                    report = combined(db, "c")
                    self.assertEqual(report["sections"]["findings"], "Preserved")
                    self.assertEqual(report["case"]["notes"], "Prior notes")
                    self.assertEqual(report["labs"][0]["revision"], 2)
                    self.assertEqual(report["timeline"][0]["indicator"], "example.test")
                    self.assertEqual(tuple(db.execute("SELECT * FROM preferences").fetchone()), (1, "UTC", "Compact", 0))
                    item = db.execute("SELECT * FROM evidence").fetchone()
                    self.assertEqual(vault.read(db, item), raw)
                    self.assertEqual(item["sha256"], hashlib.sha256(raw).hexdigest())
                    self.assertEqual(db.execute("SELECT count(*) FROM custody").fetchone()[0], 3)
                    self.assertTrue(db.execute("SELECT 1 FROM indicators WHERE value='desk@example.test'").fetchone())
                    counts.append(db.execute("SELECT count(*) FROM sightings").fetchone()[0])
            self.assertEqual(counts[0], counts[1])
            copies = list((path.parent / "before-upgrade").glob("schema-10-*.sqlite3"))
            self.assertEqual(len(copies), 1)
            with database(copies[0]) as copy:
                self.assertEqual(copy.execute("PRAGMA user_version").fetchone()[0], 10)
                self.assertEqual(copy.execute("SELECT raw FROM evidence").fetchone()[0], raw)
                self.assertEqual(copy.execute("PRAGMA integrity_check").fetchone()[0], "ok")

    def test_backup_failure_stops_upgrade(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "workspace.sqlite3"
            seed(path)
            before = path.read_bytes()
            with patch.object(Path, "mkdir", autospec=True, side_effect=[None, PermissionError()]):
                with self.assertRaises(PermissionError):
                    initialize(path)
            self.assertEqual(path.read_bytes(), before)
