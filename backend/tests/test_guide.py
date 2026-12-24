from support import LocalServer


class GuideTest(LocalServer):
    def test_preferences_and_empty_state(self):
        self.assertEqual(self.api()["guide"], "new")
        self.assertEqual(self.api()["totals"], {"indicators": 0, "high": 0, "events": 0})
        self.api("cases", "POST", {"name": "Existing", "classification": "Other"}, 201)
        self.assertEqual(self.api()["guide"], "existing")
        for state in ["skipped", "active", "finished"]:
            self.api("guide", "PUT", {"state": state})
            self.assertEqual(self.api()["guide"], state)
        self.api("guide", "PUT", {"state": "other"}, 422)
        self.api("guide", "PUT", {"state": "active", "name": "Another"}, 422)
        self.assertEqual(self.api()["guide"], "finished")
        self.assertFalse(self.api()["analyses"])
