from test_evidence import EvidenceServer
from breachlab.observations import backfill


class InventoryTest(EvidenceServer):
    def test_matching(self):
        data=b"From: User@Example.test\r\nSubject: Report\r\n\r\nhttps://example.test/X"
        e=self.upload(data,"first.eml")["evidence_id"]
        other=self.api("cases","POST",{"name":"Later","classification":"Other"},201)["id"]
        self.api("cases/"+other+"/evidence","POST",data,201,**{"X-Filename":"new.eml","X-Origin":"mail"})
        backfill(self.path)
        r=self.api("indicators?kind=Domain&source=Email&evidence="+e)["rows"][0]
        self.assertEqual(len(r["cases"]),2)
        self.assertEqual(r["value"],"example.test")
        path="indicators/"+str(r["id"])
        item=self.api(path)
        self.assertTrue(item["related"])
        self.assertEqual(len(item["sightings"]),4)
        edit={"label":"Review","severity":"High","note":"Investigate","revision":0}
        self.api(path,"PUT",edit)
        self.api(path,"PUT",edit,409)
        self.assertEqual(self.api(path)["notes"][0]["note"],"Investigate")
        self.assertEqual(self.api("indicators?severity=High")["rows"][0]["id"],r["id"])

    def test_manual(self):
        q={"kind":"IP","value":"2001:0DB8:0::1","related":[["Domain","example.test"]]}
        a=self.api("indicators","POST",q,201)["id"]
        self.assertEqual(a,self.api("indicators","POST",{**q,"value":"2001:db8::1"},201)["id"])
        self.api("indicators","POST",{"kind":"IP","value":"nope"},422)
        self.assertEqual(len(self.api("indicators/"+str(a))["related"]),1)
