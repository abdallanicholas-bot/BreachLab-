import os
from unittest.mock import patch
from http.client import HTTPConnection
from breachlab import vault
from breachlab.storage import database
from breachlab.accounts import provision
from test_evidence import EvidenceServer


class ProtectionTest(EvidenceServer):
    def test_recovery_and_retention(self):
        password = "test passphrase only"
        raw = b"original activity"
        key = self.upload(raw)["evidence_id"]
        path = "evidence/" + key
        vault.enable(self.path, password)
        with database(self.path) as db:
            self.assertNotEqual(db.execute("SELECT raw FROM evidence").fetchone()[0], raw)
        self.upload(b"second event")
        self.assertEqual(self.api(f"cases/{self.case}/events","POST")["added"], 2)
        backup = self.path.with_name("protected.age")
        restored = self.path.with_name("restored.db")
        vault.backup(self.path, backup, password)
        self.assertNotIn(raw, backup.read_bytes())
        with self.assertRaises(ValueError):
            vault.restore(backup, self.path, password)
        vault.restore(backup, restored, password)
        with patch.dict(vault._keys, {}, clear=True):
            self.assertTrue(vault.locked(restored))
            with self.assertRaises(ValueError):
                vault.unlock(restored, "wrong password")
            vault.unlock(restored, password)
            with database(restored) as db:
                self.assertEqual(vault.read(db, db.execute("SELECT * FROM evidence WHERE id=?", (key,)).fetchone()), raw)
        self.assertTrue(self.api(path + "/verify", "POST")["verified"])
        target = path + "/retention"
        token = provision(self.path, "named", "analyst")
        self.api(target, "POST", {"action":"Archive"}, 403, Authorization="Bearer " + token)
        self.api(target, "POST", {"action":"Remove","confirmation":key}, 409)
        self.api(target, "POST", {"action":"Archive"})
        self.api(target, "POST", {"action":"Remove"}, 409)
        self.api(target, "POST", {"action":"Remove","confirmation":key})
        self.api(path + "/verify", "POST", status=404)
        self.assertEqual(self.api(path + "/history")["events"][-1]["action"], "Remove")

    def test_encrypted_export(self):
        key = self.upload(b"untouched")["evidence_id"]
        conn = HTTPConnection("127.0.0.1", self.port, timeout=20)
        self.addCleanup(conn.close)
        conn.request("POST", "/api/evidence/" + key + "/export", b'{"password":"an export passphrase"}',
                     {"Authorization":"Bearer " + self.key,"Content-Type":"application/json"})
        res = conn.getresponse()
        self.assertEqual(res.status, 200)
        self.assertEqual(vault.unseal(res.read(), "an export passphrase"), b"untouched")

    def test_worker_boundary(self):
        self.api(Host="localhost:fake",status=403)
        import subprocess
        with patch("breachlab.mail.service.subprocess.run", wraps=subprocess.run) as launch:
            self.upload(b"ok")
            args = launch.call_args.kwargs
            self.assertNotIn("BREACHLAB_VT_KEY",args["env"])
            self.assertFalse(os.path.exists(args["cwd"]))
