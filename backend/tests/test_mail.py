import hashlib
import subprocess
import unittest
from email.message import EmailMessage
from unittest.mock import patch

from breachlab.mail.parser import InvalidMessage, parse_message
from breachlab.storage import database
from support import LocalServer


def example():
    msg = EmailMessage()
    msg["From"] = "Service <notice@example.test>"
    msg["To"] = "Analyst <review@example.invalid>"
    msg["Reply-To"] = "other@elsewhere.invalid"
    msg["Subject"] = "Action required · café"
    msg["Authentication-Results"] = "gateway.test; spf=fail smtp.mailfrom=example.test; dkim=pass"
    msg["Authentication-Results"] = "another.test; spf=pass; dmarc=none"
    msg["Received"] = "from relay.test by gateway.test"
    msg.set_content("Review https://example.test/status.")
    msg.add_alternative('<a href="http://192.0.2.1/check">Details</a>'
                        '<img src="//example.test/pixel"><script>window.bad()</script>', subtype="html")
    msg.add_attachment(b"harmless fixture", maintype="application", subtype="octet-stream", filename="test.bin")
    return msg.as_bytes()


class ParserTest(unittest.TestCase):
    def test_mime(self):
        result = parse_message(example())
        self.assertEqual(result["subject"], "Action required · café")
        self.assertIn("Analyst", result["to"])
        self.assertIn("notice@example.test", result["sender"])
        self.assertEqual(result["authentication"], {"spf": ["fail", "pass"], "dkim": ["pass"], "dmarc": ["none"]})
        self.assertEqual(result["assessment"], "Review")
        self.assertEqual(len(result["urls"]), 3)
        self.assertIn("IP address as host", result["urls"][1]["flags"])
        self.assertNotIn("http", str(result))
        self.assertIn("hxxps://example[.]test/status", result["body"])
        self.assertEqual(result["attachments"][0]["sha256"], hashlib.sha256(b"harmless fixture").hexdigest())
        self.assertTrue(any("Reply domain" in finding["title"] for finding in result["findings"]))

    def test_utf8_and_html(self):
        raw = ("Subject: 確認 · résumé\r\nFrom: analyst@example.test\r\nContent-Type: text/html\r\n\r\n"
               "<style>body{color:red}</style><p>こんにちは</p><script>ignore()</script>")
        report = parse_message(raw.encode())
        self.assertEqual(report["subject"], "確認 · résumé")
        self.assertEqual(report["body"], "こんにちは")
        self.assertFalse(report["limitations"])

    def test_active_filename_is_an_indicator(self):
        msg = EmailMessage()
        msg["From"] = "Training <demo@example.test>"
        msg.set_content("Synthetic attachment metadata test")
        msg.add_attachment(b"plain text", maintype="application", subtype="octet-stream", filename="Demo.EXE")
        report = parse_message(msg.as_bytes())
        self.assertEqual(report["assessment"], "Elevated")
        self.assertEqual(report["findings"][0]["title"], "Potentially active attachment")

    def test_limits_and_errors(self):
        for raw in (b"just text", b"Subject: Test\nBroken header", b"To: a\x00b\n\n",
                    b"From: a@b\nContent-Transfer-Encoding: base64\n\n***!",
                    b"From: a@b\nContent-Type: message/rfc822\n\nSubject: nested",
                    b"To: a\n" + b"X: z\n" * 1600):
            with self.subTest(raw=raw[:32]), self.assertRaises(InvalidMessage):
                parse_message(raw)
        clipped = parse_message(b"From: a@b.test\n\n" + b"X" * 140000)
        self.assertTrue(clipped["limitations"])
        self.assertEqual(len(clipped["body"]), 131072)

    def test_authentication_is_reported_only(self):
        raw = b"From: a@b.test\nAuthentication-Results: mx; spf=fail\n\nHello"
        result = parse_message(raw)
        self.assertEqual(result["assessment"], "Review")
        self.assertEqual(len(result["findings"]), 1)
        self.assertEqual(result["authentication"]["dkim"], [])
        self.assertEqual(parse_message(b"From: a@b.test\n\nHi")["assessment"], "No flags")


class AnalysisTest(LocalServer):
    def submit(self, raw, status=201, name="example.eml"):
        return self.api("analyses?source=file", "POST", raw, status,
                        **{"Content-Type": "message/rfc822", "X-Filename": name})

    def test_preservation_and_linking(self):
        raw = example()
        key = self.submit(raw)["id"]
        info = self.api("analyses/" + key)
        self.assertEqual(info["sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(info["size"], len(raw))
        self.assertNotIn("raw", info)
        self.assertEqual(self.api()["evidence_count"], 1)
        case = self.api("cases", "POST", {"name": "Inbox", "classification": "Phishing"}, 201)["id"]
        for _ in range(2):
            self.api(f"analyses/{key}/cases/{case}", "PUT")
        self.assertEqual(self.api("cases/" + case)["analyses"][0]["id"], key)
        self.assertEqual(self.api("analyses/" + key)["cases"], [{"id": case, "name": "Inbox"}])
        self.assertEqual(self.api()["cases"][0]["evidence_count"], 1)
        with database(self.path) as db:
            self.assertEqual(db.execute("SELECT raw FROM evidence").fetchone()[0], raw)
            self.assertEqual(db.execute("SELECT count(*) FROM audit").fetchone()[0], 3)

    def test_create_and_link_is_atomic(self):
        data = {"name": "New", "classification": "Phishing"}
        self.api("cases?analysis_id=missing", "POST", data, 404)
        self.assertEqual(self.api()["cases"], [])
        self.assertEqual(self.api()["activity"], [])
        key = self.submit(example())["id"]
        case = self.api(f"cases?analysis_id={key}", "POST", data, 201)["id"]
        self.assertEqual(self.api("cases/" + case)["analyses"][0]["id"], key)

    def test_failed_integrity_check_rolls_back(self):
        with database(self.path) as db:
            db.execute("""CREATE TRIGGER simulate_storage_error AFTER INSERT ON evidence BEGIN
                          UPDATE evidence SET raw=zeroblob(new.size) WHERE id=new.id;
                          END""")
        self.submit(example(), 500)
        self.assertEqual(self.api()["evidence_count"], 0)
        self.assertEqual(self.api()["analyses"], [])
        self.assertEqual(self.api()["activity"], [])

    def test_rejected_before_storage(self):
        self.submit(b"no headers", 422)
        for name in ["file.pdf", "..%2Fexample.eml", "C:%5Cfile.eml", "a%00.eml"]:
            self.submit(example(), 422, name)
        self.submit(b"x" * (2 * 1024 * 1024 + 1), 413)
        self.api("analyses?source=paste", "POST", example(), 415)
        with patch("breachlab.mail.service.subprocess.run", side_effect=subprocess.TimeoutExpired("parser", 5)):
            self.submit(example(), 422)
        self.assertEqual(self.api()["evidence_count"], 0)
        self.assertEqual(self.api()["activity"], [])
