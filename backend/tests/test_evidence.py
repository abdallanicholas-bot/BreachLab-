import hashlib
import sqlite3

from breachlab.storage import database
from support import LocalServer


class EvidenceServer(LocalServer):
    def setUp(self):
        super().setUp()
        self.case = self.api("cases", "POST", {"name": "Review", "classification": "Other"}, 201)["id"]
        self.inventory = "cases/" + self.case + "/evidence"

    def upload(self, data, name="events.log", status=201):
        return self.api(self.inventory, "POST", data, status,
                        **{"X-Filename": name, "X-Origin": "Device%201"})


class EvidenceTest(EvidenceServer):
    def test_chain(self):
        raw = b"Test event\r\n"
        key = self.upload(raw)["evidence_id"]
        item = self.api(self.inventory)["items"][0]
        self.assertEqual(item["sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(item["origin"], "Device 1")
        path = "evidence/" + key
        self.api(path + "/notes", "POST", {"text": "Observation"})
        self.assertTrue(self.api(path + "/verify", "POST")["verified"])
        with database(self.path) as db:
            db.execute("UPDATE evidence SET raw=zeroblob(size) WHERE id=?", (key,))
        self.assertFalse(self.api(path + "/verify", "POST")["verified"])
        self.assertEqual(self.api(self.inventory)["items"][0]["integrity"], "Mismatch")
        events = self.api(path + "/history")["events"]
        self.assertEqual(events[-1]["action"], "Mismatch")
        self.assertIn("Analyst note", [row["action"] for row in events])
        with self.assertRaises(sqlite3.IntegrityError), database(self.path) as db:
            db.execute("DELETE FROM custody")

    def test_rejections(self):
        for name, data in [("photo.exe", b"a"), ("..%2Ftest.log", b"x"), ("x.json", b"{"),
                           ("bad.csv", b"a,b\nwrong"), ("bad.evtx", b"00"), ("z.log", b"\x00")]:
            self.upload(data, name, 422)
        self.assertFalse(self.api(self.inventory)["items"])

    def test_message_and_other_case(self):
        self.upload(b"From: a@example.test\nSubject: Hello\n\nHi", "msg.eml")
        self.assertTrue(self.api(self.inventory)["items"][0]["analysis_id"])
        other = self.api("cases", "POST", {"name": "B", "classification": "Other"}, 201)
        self.assertFalse(self.api("cases/" + other["id"] + "/evidence")["items"])
