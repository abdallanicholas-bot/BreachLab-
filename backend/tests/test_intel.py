import json
from unittest.mock import patch
from support import LocalServer


class IntelTest(LocalServer):
    def test_local(self):
        with patch("http.client.HTTPSConnection") as net:
            item = self.api("intel/analyze","POST",{"value":"https://examp1e.test/?token=hidden",
                         "kind":"URL","expected":"example.test","redirects":["https://other.test"]})
            self.assertIn("Possible lookalike",[f["title"] for f in item["findings"]])
            self.assertTrue(all(f["source"] and f["confidence"] for f in item["findings"]))
            self.assertEqual(self.api("intel/analyze","POST",{"kind":"IP","value":"2001:db8::1"})["facts"]["Family"],"IPv6")
            self.api("intel/analyze","POST",{"kind":"IP","value":"invalid"},422)
            self.api("intel/certificate","POST",{"pem":"bad"},422)
            net.assert_not_called()

    def test_public_certificate(self):
        from datetime import UTC, datetime
        from cryptography import x509
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        from cryptography.hazmat.primitives.serialization import Encoding
        # A synthetic, expired leaf. Do not depend on the host's CA store.
        key = Ed25519PrivateKey.generate()
        name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "lesson.test")])
        cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).serial_number(1)
                .public_key(key.public_key()).not_valid_before(datetime(2020, 1, 1, tzinfo=UTC))
                .not_valid_after(datetime(2021, 1, 1, tzinfo=UTC))
                .add_extension(x509.SubjectAlternativeName([x509.DNSName("lesson.test")]), critical=False)
                .sign(key, None))
        pem = cert.public_bytes(Encoding.PEM).decode()
        data = self.api("intel/certificate","POST",{"pem":pem})
        self.assertEqual(len(data["value"]),64)
        self.assertEqual(data["facts"]["DNS"], "lesson.test")
        self.assertEqual(data["findings"][0]["title"], "Outside validity dates")

    @patch.dict("os.environ",{"BREACHLAB_VT_KEY":"mock","BREACHLAB_ABUSEIPDB_KEY":"mock"})
    @patch("http.client.HTTPSConnection")
    def test_lookup(self, net):
        path = "inspect/lookup"
        q = {"kind":"Domain","value":"example.test","provider":"VirusTotal","consent":True}
        self.api(path,"POST",{**q,"consent":False},403)
        self.api(path,"POST",{**q,"kind":"IP","value":"::1"},422)
        self.api(path,"POST",{**q,"kind":"URL","value":"https://me:secret@example.test"},422)
        net.assert_not_called()
        reply = net.return_value.getresponse.return_value
        reply.status=200
        reply.read.return_value=json.dumps({"data":{"attributes":{"last_analysis_stats":{"suspicious":1,"malicious":0},
                "last_dns_records":[{"type":"A","value":"192.0.2.1"}],"registrar":"Example"}}}).encode()
        self.assertEqual(self.api(path,"POST",q)["facts"]["DNS A"],"192.0.2.1")
        self.assertEqual(self.api(path,"POST",q)["source"],"Cached")
        self.assertEqual(net.call_count,1)
        reply.status=429
        self.api(path,"POST",{**q,"refresh":True},429)
        q.update(kind="IP",value="8.8.8.8",provider="AbuseIPDB")
        reply.status=200
        reply.read.return_value=b'{"data":{}}'
        self.api(path,"POST",q,502)
        reply.read.return_value=b'{"data":{"ipAddress":"8.8.8.8","abuseConfidenceScore":5,"totalReports":1}}'
        self.assertEqual(self.api(path,"POST",q)["facts"]["totalReports"],"1")
        reply.status=404
        self.assertFalse(self.api(path,"POST",{**q,"kind":"URL","provider":"VirusTotal","value":"https://example.test"})["found"])
