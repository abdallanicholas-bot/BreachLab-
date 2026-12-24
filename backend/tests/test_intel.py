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
        import ssl
        from cryptography import x509
        from cryptography.hazmat.primitives.serialization import Encoding
        der = ssl.create_default_context().get_ca_certs(binary_form=True)[0]
        pem = x509.load_der_x509_certificate(der).public_bytes(Encoding.PEM).decode()
        data = self.api("intel/certificate","POST",{"pem":pem})
        self.assertEqual(len(data["value"]),64)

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
