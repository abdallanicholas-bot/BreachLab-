import json
import sqlite3
from test_evidence import EvidenceServer


class ArtifactTest(EvidenceServer):
    def test_browser_and_registry(self):
        db=sqlite3.connect(":memory:")
        db.executescript("""CREATE TABLE visits(id,url,visit_time,from_visit);
             CREATE TABLE urls(id,url); INSERT INTO urls VALUES(1,'https://example.test/index');
             INSERT INTO visits VALUES(1,1,13411699200000000,0);
             CREATE TABLE downloads(id,target_path,start_time,referrer);
             INSERT INTO downloads VALUES(1,'lesson.txt',13411699200000001,'https://example.test/index');""")
        self.upload(db.serialize(),"History.db")
        db.close()
        reg = 'Windows Registry Editor Version 5.00\r\n[HKEY_LOCAL_MACHINE\\Software\\Uninstall\\Sample]\r\n"DisplayName"="Sample"'
        self.upload(reg.encode("utf-16"),"inventory.reg")
        self.upload(b"invalid","wrong.reg",422)
        self.upload(b"SQLite format 3\x00bad","wrong.db",422)
        path = "cases/"+self.case
        self.assertEqual(self.api(path+"/events","POST")["added"],4)
        r = self.api(path+"/events?category=Browser")
        self.assertEqual(r["total"],2)
        self.assertEqual(json.loads(r["rows"][1]["fields"])["path"],"lesson.txt")
        self.assertEqual(self.api(path+"/events?category=Registry")["total"],2)
        g=self.api(path+"/graph?kind=Domain")["rows"][0]
        self.assertEqual(g["label"],"example.test")
        self.assertIn("Event",[n["kind"] for n in self.api(path+"/graph?node="+g["key"])["rows"]])
        other=self.api("cases","POST",{"name":"Isolated","classification":"Other"},201)["id"]
        self.assertFalse(self.api("cases/"+other+"/graph?node="+g["key"])["rows"])

    def test_account_and_process(self):
        self.upload(b"2026-01-01T00:00:01Z pc sshd: Failed password for alex from 192.0.2.1\n"*3)
        self.upload(b'{"eventid":4720,"user":"sam"}\n{"category":"File","pid":3,"path":"n.txt","action":"Renamed","old_path":"a.txt","process":"editor"}',"f.jsonl")
        path="cases/"+self.case
        self.assertEqual(self.api(path+"/events","POST")["added"],5)
        self.assertEqual(self.api(path+"/accounts/activity")["rows"][0]["actor"],"alex")
        self.assertEqual(self.api(path+"/events?category=Authentication")["total"],4)
        self.assertIn("editor",self.api(path+"/processes")["rows"][0]["fields"])
        self.assertEqual(self.api(path+"/events?q=a.txt")["total"],1)
