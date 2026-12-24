from test_evidence import EvidenceServer


class WorkflowTest(EvidenceServer):
    def test_correlation(self):
        q={"kind":"Domain","value":"Example.test","context":"Reported domain"}
        item=self.api("cases/new/indicators","POST",q)
        self.upload(b"Subject: Warning\r\n\r\nhttps://example.test/","note.eml")
        path="cases/"+item["case"]
        self.api(path+"/indicators","POST",q,409)
        w=self.api(path+"/workflow")
        self.assertEqual(w["items"][0]["others"][0]["id"],self.case)
        self.assertEqual(len(w["guides"]),5)
        data={"name":"Phishing","steps":[True,False,False,False,False],"findings":"Preserved","revision":0}
        self.api(path+"/workflow","PUT",data)
        self.api(path+"/workflow","PUT",data,409)
        report=self.api(path+"/report")
        self.assertEqual(report["workflow"]["progress"][0]["findings"],"Preserved")
        self.assertEqual(report["workflow"]["items"][0]["context"],"Reported domain")
        self.assertEqual(self.api(path+"/graph")["rows"][0]["label"],"example.test")
        self.api("cases/new/indicators","POST",{"kind":"IP","value":"bad"},422)
        self.assertEqual(len(self.api()["cases"]),2)
