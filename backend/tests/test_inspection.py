import io
import zipfile
from unittest.mock import patch

from support import LocalServer


class InspectionTest(LocalServer):
    def test_inert_file(self):
        raw = io.BytesIO()
        with zipfile.ZipFile(raw, "w") as z:
            z.writestr("../example.exe", b"harmless data")
        result = self.api("inspect/file", "POST", raw.getvalue(), **{"X-Filename": "photo.jpg"})
        self.assertEqual(result["detected"], "ZIP")
        self.assertEqual(len(result["flags"]), 3)
        self.assertEqual(self.api()["evidence_count"], 0)

    def test_url(self):
        self.api("inspect/url", "POST", {"url": "file:///tmp/example"}, 422)
        item = self.api("inspect/url", "POST", {"url": "https://u@example.test:9292/a?next=test"})
        self.assertEqual(item["host"], "example[.]test")
        self.assertEqual(len(item["flags"]), 3)

    @patch.dict("os.environ", {"BREACHLAB_VT_KEY": "test"})
    @patch("breachlab.inspection.http.client.HTTPSConnection")
    def test_opt_in_and_quota(self, client):
        result = client.return_value.getresponse.return_value
        result.status = 200
        result.read.return_value = b'{"data":{"attributes":{"last_analysis_stats":{"malicious":1,"suspicious":0}}}}'
        data = {"kind": "files", "value": "a"*64, "consent": True}
        self.api("inspect/reputation", "POST", {**data, "consent": False}, 403)
        self.api("inspect/reputation", "POST", {**data, "value": "x/path"}, 422)
        client.assert_not_called()
        for _ in range(4):
            self.assertEqual(self.api("inspect/reputation", "POST", data)["malicious"], 1)
        self.api("inspect/reputation", "POST", data, 429)
        self.assertEqual(client.call_count, 4)
