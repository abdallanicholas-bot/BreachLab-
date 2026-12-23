from pathlib import Path

from breachlab.watchlist import matches, read_indicators
from support import LocalServer
from test_labs import template


class AdvancedTest(LocalServer):
    def test_offline_lookup(self):
        filename = Path(self.path.parent) / "feed.txt"
        filename.write_text("# test\nhttps://Example.test/path\n" + "b" * 64)
        feed = read_indicators(filename)
        self.assertTrue(matches("example[.]test", feed))
        self.assertFalse(matches("other.example.test", feed))
        self.assertTrue(matches("B" * 64, feed))
        filename.write_text("not a host")
        with self.assertRaises(ValueError):
            read_indicators(filename)

    def test_custom_goal_replay(self):
        lab = self.api("labs", "POST", template(), 201)["id"]
        path = f"labs/{lab}/runs"
        config = {"scenario": "Custom", "revision": 1, "goal": {
            "title": "Keep files available", "source": "A", "target": "C", "service": "Files",
            "allow": True, "require_hardening": True}}
        self.api(path, "POST", config, 201)
        self.assertFalse(self.api(path)["runs"][0]["result"]["completed"])
        change = template()
        change["topology"]["nodes"][2]["hardened"] = True
        self.api("labs/" + lab, "PUT", {**change, "revision": 1})
        self.api(path, "POST", {**config, "revision": 2}, 201)
        self.assertTrue(self.api(path)["runs"][0]["result"]["completed"])
        config["goal"]["target"] = "unknown"
        self.api(path, "POST", {**config, "revision": 2}, 422)
