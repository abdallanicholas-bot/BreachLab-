import hashlib
import os
from pathlib import Path
import tempfile
import unittest

from breachlab.storage import MIGRATIONS, database, initialize
from test_evidence import EvidenceServer


class UpgradeTest(unittest.TestCase):
    def test_schema_2_upgrade_and_backup(self):
        with tempfile.TemporaryDirectory() as home:
            path = Path(home) / "prior.sqlite"
            backup = Path(home) / "backup.sqlite"
            raw = b"Subject: Prior release\r\n\r\nTest"
            digest = hashlib.sha256(raw).hexdigest()
            with database(path) as db:
                for script in sorted(MIGRATIONS.glob("*.sql"))[:2]:
                    db.executescript(script.read_text())
                db.execute("PRAGMA user_version=2")
                db.execute("INSERT INTO evidence VALUES('e','test.eml','file',NULL,?,?,?,'2026-01-01')",
                           (raw, len(raw), digest))
                db.execute("""INSERT INTO investigations VALUES
                           ('c','Saved','Other','','Original notes','Open','2026-01-01','2026-01-01',1)""")
                db.execute("INSERT INTO case_evidence VALUES('c','e','2026-01-01')")
            backup.write_bytes(path.read_bytes())
            for target in (path, backup):
                initialize(target)
                initialize(target)
                with database(target) as db:
                    self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
                    self.assertFalse(db.execute("PRAGMA foreign_key_check").fetchall())
                    self.assertEqual(db.execute("SELECT notes FROM investigations").fetchone()[0], "Original notes")
                    self.assertEqual(db.execute("SELECT raw FROM evidence").fetchone()[0], raw)
                    self.assertEqual(db.execute("SELECT count(*) FROM custody").fetchone()[0], 2)

    @unittest.skipIf(os.name == "nt", "POSIX file modes")
    def test_private_storage(self):
        with tempfile.TemporaryDirectory() as home:
            db = Path(home) / "workspace" / "case.sqlite"
            initialize(db)
            self.assertEqual(db.stat().st_mode & 0o077, 0)
            self.assertEqual(db.parent.stat().st_mode & 0o077, 0)


class ReleaseTest(EvidenceServer):
    def test_index_boundary_and_report_limits(self):
        data = b'{"timestamp":"2026-01-01T00:00:00Z","message":"Observed event"}\n'
        self.upload(data * 20000, "history.jsonl")
        path = f"cases/{self.case}/events"
        # The client must allow for parsing, transferring the results and committing the full index.
        result = self.api(path, "POST", timeout=30)
        self.assertEqual(result["added"], 20000, result)
        self.assertEqual(self.api(path + "?q=observed&offset=19980")["total"], 20000)
        self.assertEqual(len(self.api(path + "?offset=19980")["rows"]), 20)
        report = self.api(f"cases/{self.case}/report")
        self.assertTrue(report["truncated"])
        self.assertEqual(len(report["timeline"]), 500)
        self.upload(data * 20001, "oversized.jsonl")
        self.assertTrue(self.api(path, "POST", timeout=30)["warnings"])
        self.assertEqual(self.api(path)["total"], 20000)

    def test_binary_rejection_and_mismatch(self):
        self.upload(b"ElfFile\x00" + bytes(5000), "broken.evtx", 422)
        key = self.upload(b"Device activity")["evidence_id"]
        with database(self.path) as db:
            db.execute("UPDATE evidence SET raw=zeroblob(size) WHERE id=?", (key,))
        result = self.api(f"cases/{self.case}/events", "POST")
        self.assertEqual(result["added"], 0)
        self.assertTrue(result["warnings"])
        self.assertEqual(self.api(self.inventory)["items"][0]["integrity"], "Mismatch")

    def test_source_values_and_truncation(self):
        self.upload(b'{"Browser History":[{"time_usec":1767225600123456,'
                    b'"title":"Visit","url":"https://example.invalid/"}]}', "browser.json")
        self.upload(b" user,USER,message\nx,y,ambiguous", "bad.csv", 422)
        self.upload(b"timestamp,indicator\n" + b"".join(
            f"2026-01-02T12:00:00Z,i{n:04}\n".encode() for n in range(1001)), "activity.csv")
        path = f"cases/{self.case}"
        self.assertEqual(self.api(path + "/events", "POST")["added"], 1002)
        visit = self.api(path + "/events")["rows"][0]
        self.assertEqual(visit["original"], "1767225600123456")
        self.assertEqual(visit["stamp"], "2026-01-01T00:00:00.123+00:00")
        report = self.api(path + "/report")
        self.assertTrue(report["indicators_truncated"])
        self.assertEqual(len(report["indicators"]), 1000)
