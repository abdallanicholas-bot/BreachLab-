import sqlite3

from breachlab.boundary import MAX_BYTES
from breachlab.storage import audit, database, initialize
from support import LocalServer


class FoundationTest(LocalServer):
    def test_boundary(self):
        self.assertEqual(self.api(Origin=self.url)["storage"], "SQLite")
        self.api(Authorization="", status=401)
        self.api(Authorization="Bearer wrong", status=401)
        self.api(Origin="https://foreign.invalid", status=403)
        self.api(Host="foreign.invalid", status=403)
        self.api(Origin="null", status=403)
        self.api("no-such-route", status=404)
        self.api(method="POST", data=iter([b"x" * MAX_BYTES, b"x"]), status=413)

    def test_reopen_and_rollback(self):
        with database(self.path) as db:
            audit(db, "test", "one")
        with self.assertRaises(sqlite3.IntegrityError), database(self.path) as db:
            audit(db, "rolled back", "two")
            db.execute("INSERT INTO audit(action) VALUES ('bad')")
        initialize(self.path)
        with database(self.path) as db:
            self.assertEqual(db.execute("PRAGMA foreign_keys").fetchone()[0], 1)
            self.assertEqual(db.execute("SELECT count(*) FROM audit").fetchone()[0], 1)
            db.execute("PRAGMA user_version = 999")
        with self.assertRaises(RuntimeError):
            initialize(self.path)
