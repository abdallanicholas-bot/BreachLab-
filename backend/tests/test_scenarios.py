from datetime import UTC, datetime
from unittest.mock import patch
from breachlab.exercises import simulate
from breachlab.labs import Topology
from support import LocalServer
from test_labs import template


class ScenarioTest(LocalServer):
    def test_saved_network(self):
        lab=template()
        path="labs/"+self.api("labs","POST",lab,201)["id"]
        goal={"source":"A","target":"C","title":"Test lesson","service":"Files","allow":True,
              "require_hardening":False,"events":["Classroom check"],"objective":"Keep access"}
        key=self.api(path+"/scenarios","POST",{"revision":1,"scenario":"Custom","goal":goal},201)["id"]
        lab["topology"]["nodes"][1]["blocked"]=["Files"]
        self.api(path,"PUT",{**lab,"revision":1})
        for _ in range(2):
            self.api(path+"/scenarios/"+key+"/replay","POST",status=201)
        a,b=self.api(path+"/runs")["runs"]
        self.assertEqual(a["result"],b["result"])
        self.assertTrue(a["result"]["completed"])
        self.assertEqual(self.api(path+"/scenarios")[0]["goal"]["objective"],"Keep access")
        self.api(path+"/runs","POST",{"scenario":"Custom","revision":2,"goal":goal},201)
        result=self.api(path+"/runs")["runs"][0]["result"]
        self.assertFalse(result["completed"])
        self.assertIn(445,[e.get("port") for e in result["events"]])

    def test_synthetic(self):
        g=Topology.model_validate(template()["topology"])
        g.nodes[2].services=["Web","Identity"]
        with patch("socket.socket",side_effect=AssertionError),patch("subprocess.Popen",side_effect=AssertionError):
            t=datetime.now(UTC)
            for name in ("Web incident","Suspicious sign-ins","Phishing incident"):
                result=simulate(g,name,t)
                self.assertEqual(result,simulate(g,name,t))
                self.assertTrue(all(e["simulated"] for e in result["events"]))
                self.assertFalse(result["completed"])
            g.nodes[2].hardened=True
            self.assertTrue(simulate(g,"Suspicious sign-ins",t)["completed"])
            g.nodes[2].isolated=True
            self.assertTrue(simulate(g,"Web incident",t)["completed"])
