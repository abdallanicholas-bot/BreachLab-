import json
import os
from pathlib import Path
from unittest import skipUnless

from test_evidence import EvidenceServer


class TimelineTest(EvidenceServer):
    def setUp(self):
        super().setUp()
        self.path_api = "cases/" + self.case + "/events"

    def test_correlation_and_filters(self):
        self.upload(b"timestamp,user,message,category\n2026-03-12T08:12:11-04:00,alex,Document opened,File", "e.csv")
        self.upload(b'{"timestamp":"2026-03-12T12:13:11Z","user":"alex","category":"Process","message":"created"}', "f.json")
        self.upload(b"Mar 12 12:11:12 dev sshd[1]: login for alex\nNo recorded date")
        self.assertEqual(self.api(self.path_api, "POST")["added"], 4)
        self.assertEqual(self.api(self.path_api, "POST")["added"], 0)
        page = self.api(self.path_api)
        self.assertIsNone(page["rows"][-1]["stamp"])
        item = self.api(self.path_api + "?category=File&q=document")["rows"][0]
        self.assertIn("12:12:11", item["stamp"])
        self.assertIn("-04:00", item["original"])
        self.assertTrue(self.api(self.path_api + "/" + str(item["id"]))["related"])
        self.assertEqual(self.api(self.path_api + "?start=2026-03-12T12:13")["total"], 1)

    def test_paging(self):
        data = [{"time": "2026-01-01T00:00:00Z", "message": str(i)} for i in range(10000)]
        self.upload(json.dumps(data).encode(), "bulk.json")
        self.assertEqual(self.api(self.path_api, "POST")["added"], 10000)
        self.assertEqual(len(self.api(self.path_api + "?offset=9960")["rows"]), 40)

    @skipUnless(os.getenv("BREACHLAB_TEST_EVTX"), "Provide a small authorized EVTX fixture")
    def test_evtx(self):
        self.upload(Path(os.environ["BREACHLAB_TEST_EVTX"]).read_bytes(), "fixture.evtx")
        self.assertGreater(self.api(self.path_api, "POST")["added"], 0)
        self.assertTrue(self.api(self.path_api)["rows"][0]["stamp"])
