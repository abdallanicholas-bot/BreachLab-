from breachlab.storage import database, initialize
from support import LocalServer


class WorkspaceTest(LocalServer):
    def test_cases(self):
        self.assertEqual(self.api()["cases"], [])
        data = {"name": " Payroll '22 ", "classification": "Phishing", "notes": "private"}
        key = self.api("cases", "POST", data, 201)["id"]
        second = self.api("cases", "POST", {**data, "name": "Other case"}, 201)["id"]
        path = "cases/" + key
        self.assertEqual(self.api(path)["name"], "Payroll '22")
        updated = {**data, "revision": 1, "status": "Closed"}
        self.api(path, "PUT", updated)
        self.api(path, "PUT", updated, 409)
        self.api("cases/missing", status=404)
        initialize(self.path)
        self.assertEqual(self.api(path)["revision"], 2)
        self.assertEqual(self.api("cases/" + second)["status"], "Open")
        self.assertNotIn("private", str(self.api()))
        with database(self.path) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM audit").fetchone()[0], 3)

    def test_invalid_data(self):
        for data in [{"name": " "}, {"name": "A" * 121}, {"id": "fake"}, {"status": "unknown"}]:
            self.api("cases", "POST", {"name": "New", "classification": "Other", **data}, 422)
        self.api("cases", "POST", {"name": "New", "classification": "Other"}, 401, Authorization="")
        self.assertFalse(self.api()["activity"])

    def test_preferences(self):
        prefs = {"density": "Compact", "time_zone": "UTC", "show_activity": False}
        self.api("preferences", "PUT", prefs)
        self.api("preferences", "PUT", {**prefs, "show_activity": "yes"}, 422)
        initialize(self.path)
        self.assertEqual(self.api()["preferences"], prefs)
        self.assertEqual(self.api()["activity"], [])
        self.api("preferences", "PUT", {**prefs, "show_activity": True})
        self.assertEqual(len(self.api()["activity"]), 2)
