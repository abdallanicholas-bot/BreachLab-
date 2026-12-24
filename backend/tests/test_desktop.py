import os
import io
import json
import contextlib
from unittest.mock import patch
from pathlib import Path
from http.client import HTTPConnection
from urllib.parse import urlsplit
import socket
import sys
import subprocess
import tempfile
import unittest


@unittest.skipUnless(os.getenv("BREACHLAB_BROWSER"),"Enable Chromium for launcher tests")
class DesktopTest(unittest.TestCase):
    def test_forensics_worker(self):
        bundle = os.getenv("BREACHLAB_BINARY")
        cmd = [bundle, "--parse-worker"] if bundle else [sys.executable, "-m", "breachlab.mail.worker"]
        raw = b"2026-01-01T00:00:00Z Process pid=182"
        for args in (["validate", "log"], ["log", "2026"]):
            run = subprocess.run([*cmd, *args], input=raw, capture_output=True, timeout=10, check=True)
            result = json.loads(run.stdout)
            self.assertNotIn("error", result)
            if args[0] == "validate":
                self.assertTrue(result["valid"])
            else:
                self.assertIn("pid=182", run.stdout.decode())

    def test_setup_restart_shutdown(self):
        from playwright.sync_api import sync_playwright
        home=tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
            page=browser.new_page()
            page.set_default_timeout(15000)
            root = Path(home.name)
            archive = root / "backup.age"
            for run in range(3):
                location = root if run < 2 else root / "recovered workspace"
                if run == 2:
                    from breachlab import vault
                    vault.enable(root / "workspace.sqlite3", "test evidence passphrase")
                    vault.backup(root / "workspace.sqlite3", archive, "different test backup password")
                bundle=os.getenv("BREACHLAB_BINARY")
                cmd=[bundle] if bundle else [sys.executable,"-m","breachlab.desktop"]
                env={**os.environ,"BREACHLAB_HOME":str(location),"PYTHONIOENCODING":"utf-8"}
                if bundle:
                    env["PATH"]=os.environ.get("SystemRoot","/usr") + ("\\System32" if os.name=="nt" else "/bin")
                    for name in ("VIRTUAL_ENV","PYTHONPATH","PYTHONHOME"):
                        env.pop(name,None)
                with subprocess.Popen([*cmd,"--no-browser"],env=env,stdout=subprocess.PIPE,
                                      stderr=subprocess.PIPE,text=True,encoding="utf-8") as proc:
                    try:
                        link=""
                        for _ in range(6):
                            line=proc.stdout.readline().strip()
                            if not line:
                                break
                            if line.startswith("http://127.0.0.1:"):
                                link=line
                                break
                        if not link:
                            self.fail(proc.stderr.read(1200))
                        address=urlsplit(link)
                        page.goto(link)
                        if run in (0, 2):
                            page.get_by_text("Start setup").click()
                            page.get_by_label("Local analyst name").fill("Operator")
                            if run == 2:
                                page.get_by_text("Restore a backup into a new folder").click()
                                page.get_by_label("Full path to a trusted").fill(str(archive))
                            page.get_by_role("button",name="Privacy and security").click()
                            if run == 2:
                                page.get_by_label("Backup passphrase", exact=True).fill("different test backup password")
                                page.get_by_role("button", name="Open workspace").click()
                                field = page.get_by_label("Evidence passphrase", exact=True)
                                field.wait_for()
                                self.assertEqual(field.input_value(), "")
                                field.fill("test evidence passphrase")
                            page.get_by_role("button",name="Open workspace").click()
                            page.get_by_role("button",name="Launch BreachLab").click()
                        page.get_by_role("heading",name="Workspace overview").wait_for()
                        self.assertFalse(urlsplit(page.url).fragment)
                        conn=HTTPConnection(address.hostname,address.port,timeout=4)
                        conn.request("POST","/api/start",headers={"Authorization":"Bearer "+address.fragment[6:]})
                        self.assertEqual(conn.getresponse().status,401)
                        conn.close()
                        if run==0:
                            page.get_by_role("link",name="Analyze email").click()
                            page.get_by_text("Load training email").click()
                            page.get_by_role("button",name="Analyze email").click()
                            page.get_by_label("Investigation name").fill("Survives restart")
                            page.get_by_text("Create and link").click()
                            page.get_by_role("heading",name="Survives restart").wait_for()
                        else:
                            page.get_by_role("link",name="Survives restart",exact=True).wait_for()
                            if run == 2:
                                page.get_by_role("link", name="Forensics").click()
                                page.locator(".evidence summary").first.click()
                                page.get_by_role("button", name="Verify SHA-256").click()
                                page.locator("summary").get_by_text("Verified").wait_for()
                                page.get_by_label("Source file").set_input_files({
                                    "name": "example.log", "mimeType": "text/plain",
                                    "buffer": b"2026-01-01T00:00:00Z Process pid=182",
                                })
                                page.get_by_label("Acquired from").fill("Training fixture")
                                page.get_by_role("button", name="Import evidence").click()
                                page.locator("summary").filter(has_text="example.log").wait_for()
                                page.get_by_role("button", name="Timeline", exact=True).click()
                                page.get_by_role("button", name="Build timeline").click()
                                page.get_by_text("Process pid=182", exact=True).wait_for()
                        page.once("dialog",lambda d:d.accept())
                        page.get_by_role("button",name="Stop BreachLab").click()
                        self.assertEqual(proc.wait(15),0)
                        with socket.socket() as check:
                            self.assertNotEqual(check.connect_ex(("127.0.0.1",address.port)),0)
                    finally:
                        if proc.poll() is None:
                            proc.terminate()
                            proc.wait(10)
            browser.close()
        self.assertTrue((root / "workspace.sqlite3").is_file())
        self.assertTrue((root / "recovered workspace" / "workspace.sqlite3").is_file())

    def test_default_browser_and_vault(self):
        from breachlab import desktop
        home=tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        observed=[]
        stream=io.StringIO()
        def handler(url,new):
            p=urlsplit(url)
            conn=HTTPConnection(p.hostname,p.port,timeout=30)
            def api(path,key,body=None):
                conn.request("POST","/api/"+path, json.dumps(body).encode() if body else None,
                             headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"})
                response=conn.getresponse()
                return response.status,json.loads(response.read())
            status,session=api("start",p.fragment[6:])
            key=session["key"]
            observed.append(status)
            try:
                observed.append(api("desktop/prepare",key,dict(folder=home.name,analyst="Trusted",
                               password="test vault protection",external=False))[0])
                observed.append(api("desktop/backup",key,{"password":"test backup protection"})[0])
                observed.append(api("inspect/lookup",key,dict(provider="VirusTotal",kind="IP",
                                           value="8.8.8.8",consent=True))[0])
                observed.append(p.fragment[6:] not in stream.getvalue() and key not in stream.getvalue())
            finally:
                api("desktop/stop",key)
                conn.close()
            return True
        with patch.dict(os.environ,{"BREACHLAB_HOME":home.name}), patch("sys.argv",["BreachLab"]), \
             patch("webbrowser.open",side_effect=handler),contextlib.redirect_stdout(stream):
            desktop.main()
        self.assertEqual(observed,[200,200,200,403,True])
