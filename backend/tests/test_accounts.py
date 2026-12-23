from breachlab.accounts import provision
from breachlab.storage import database
from support import LocalServer


class AccountTest(LocalServer):
    def test_review_privileges(self):
        token = provision(self.path, "review", "reviewer")
        headers = {"Authorization": "Bearer " + token}
        case = self.api("cases", "POST", {"name": "A", "classification": "Other"}, 201)["id"]
        self.assertFalse(self.api(**headers)["activity"])
        self.assertEqual(self.api("cases/" + case + "/report", **headers)["case"]["name"], "A")
        self.api("cases/" + case, status=403, **headers)
        self.api("cases/" + case + "/report", "PUT", {}, 403, **headers)
        self.api("inspect/reputation", "POST", {}, 403, **headers)
        self.api("labs", "POST", {}, 403, **headers)
        provision(self.path, "review", "revoke")
        self.api(status=401, **headers)

    def test_analyst_attribution(self):
        token = provision(self.path, "alex", "analyst")
        headers = {"Authorization": "Bearer " + token}
        case = self.api("cases", "POST", {"name": "A", "classification": "Other"}, 201, **headers)["id"]
        self.api("cases/" + case + "/evidence", "POST", b"sample", 201,
                 **headers, **{"X-Origin": "Device", "X-Filename": "sample.txt"})
        with database(self.path) as db:
            self.assertNotEqual(db.execute("SELECT digest FROM accounts").fetchone()[0], token)
            self.assertEqual(db.execute("SELECT actor FROM custody LIMIT 1").fetchone()[0], "alex")
        self.assertEqual(self.api()["activity"][0]["actor"], "alex")
        with self.assertRaises(ValueError):
            provision(self.path, "alex", "reviewer")
