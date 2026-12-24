import hashlib
import json
import os
import unittest

from support import LocalServer


@unittest.skipUnless(os.environ.get("BREACHLAB_BROWSER"), "Set BREACHLAB_BROWSER to run Chromium")
class BrowserTest(LocalServer):
    @classmethod
    def setUpClass(cls):
        from playwright.sync_api import sync_playwright

        playwright = sync_playwright().start()
        cls.addClassCleanup(playwright.stop)
        cls.browser = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        super().setUp()
        self.page = self.browser.new_page()
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(5000)
        self.errors = []
        self.page.on("pageerror", lambda e: self.errors.append(str(e)))
        self.page.on("request", lambda r: self.errors.append(r.url) if not r.url.startswith(self.url + "/") else None)
        self.page.on("console", lambda e: self.errors.append(e.text) if e.type == "error" else None)
        self.page.goto(self.url + "/#key=" + self.key)
        self.page.get_by_role("heading", name="Workspace overview").wait_for()

    def tearDown(self):
        self.assertFalse(self.errors)

    def test_navigation_and_lock(self):
        page = self.page
        self.assertNotIn(self.key, page.url)
        page.reload()
        page.get_by_role("link", name="Cyber Range").click()
        page.get_by_label("Lab name").wait_for()
        page.set_viewport_size({"width": 375, "height": 760})
        page.get_by_role("button", name="Toggle navigation").click()
        page.get_by_role("link", name="Dashboard", exact=True).click()
        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), 375)
        page.get_by_role("button", name="Toggle navigation").click()
        page.get_by_role("button", name="Lock workspace").click()
        page.get_by_role("heading", name="Unlock workspace").wait_for()
        self.assertIsNone(page.evaluate("sessionStorage.getItem('breachlab-key')"))
        page.get_by_label("Launch key").fill(self.key)
        page.get_by_role("button", name="Unlock").click()
        page.get_by_role("heading", name="Workspace overview").wait_for()

    def test_case_workflow(self):
        page = self.page
        page.get_by_role("link", name="New investigation").click()
        page.get_by_label("Case name").fill("Mailbox inquiry")
        page.get_by_label("Analyst notes").fill("Review headers")
        page.get_by_role("button", name="Create investigation").click()
        page.get_by_role("link", name="Mailbox inquiry").click()
        self.assertEqual(page.get_by_label("Analyst notes").input_value(), "Review headers")
        page.get_by_role("combobox", name="Status").select_option("Closed")
        page.get_by_role("button", name="Save changes").click()
        page.get_by_text("Closed", exact=True).filter(visible=True).first.wait_for()
        page.get_by_role("searchbox").fill("unrelated")
        page.get_by_text("No investigations match these filters.").wait_for()
        page.get_by_role("link", name="Settings").click()
        page.get_by_label("Timestamp display").select_option("UTC")
        page.get_by_label("Table density").select_option("Compact")
        page.get_by_role("button", name="Save preferences").click()
        page.get_by_text("Preferences saved.").wait_for()
        page.reload()
        self.assertEqual(page.get_by_label("Timestamp display").input_value(), "UTC")
        page.get_by_role("link", name="Dashboard", exact=True).click()
        page.get_by_role("table").get_by_text("Mailbox inquiry").wait_for()

    def test_message_to_case(self):
        page = self.page
        page.get_by_role("link", name="Analyze email").click()
        page.get_by_text("Load training email").click()
        page.get_by_role("button", name="Analyze email").click()
        page.get_by_text("Reported authentication", exact=True).wait_for()
        page.set_viewport_size({"width": 375, "height": 760})
        page.get_by_role("button", name="Headers").click()
        page.get_by_role("searchbox").fill("received")
        page.get_by_text("from relay.example.test by gateway.example.invalid").wait_for()
        page.get_by_role("button", name="URLs").click()
        page.get_by_text("hxxp://192[.]0[.]2[.]10/lesson").wait_for()
        page.get_by_role("button", name="Attachments").click()
        page.get_by_text("lesson.txt", exact=True).wait_for()
        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), 375)
        with page.expect_download() as download:
            page.get_by_role("button", name="Export JSON").click()
        report = json.loads(download.value.path().read_bytes())
        self.assertEqual(report["result"]["authentication"]["spf"], ["fail"])
        self.assertNotIn("raw", report)
        page.get_by_label("Investigation name").fill("Training case")
        page.get_by_role("button", name="Create and link").click()
        page.get_by_role("heading", name="Training case").wait_for()
        page.reload()
        page.get_by_role("link", name="[Training] Review an unusual message").click()
        page.get_by_role("link", name="Training case").wait_for()

    def test_inert_eml_upload(self):
        page = self.page
        raw = (b"From: demo@example.test\r\nSubject: HTML message\r\nContent-Type: text/html\r\n\r\n"
               b'<a href="https://example.invalid/view">Review</a><img src="https://example.invalid/pixel">'
               b'<script>window.executed = true</script>')
        page.get_by_role("link", name="Analyze email").click()
        page.locator("input[type=file][accept]").set_input_files({
            "name": "message.eml", "mimeType": "message/rfc822", "buffer": raw,
        })
        page.get_by_role("button", name="Analyze email").click()
        page.get_by_text(hashlib.sha256(raw).hexdigest(), exact=True).wait_for()
        page.get_by_role("button", name="Body").click()
        self.assertEqual(page.locator("pre").inner_text(), "Review")
        self.assertFalse(page.evaluate("window.executed"))
        page.get_by_role("button", name="URLs").click()
        self.assertEqual(page.locator(".detail a, .detail img, .detail script").count(), 0)
        page.get_by_text("hxxps://example[.]invalid/pixel").wait_for()

    def test_standalone(self):
        page = self.page
        page.get_by_role("link", name="Analyze email").click()
        page.get_by_text("Inspect a URL or file separately").click()
        page.get_by_label("URL to inspect").fill("https://example.test/passive")
        page.get_by_role("button", name="Inspect URL").click()
        page.get_by_text("hxxps://example[.]test/passive", exact=True).wait_for()
        page.get_by_label("Inspect a file").set_input_files({
            "name": "picture.jpg", "mimeType": "image/jpeg", "buffer": b"%PDF-1.0"})
        page.get_by_text("Signature differs from extension").wait_for()

    def test_inventory(self):
        self.api("cases", "POST", {"name": "Device review", "classification": "Other"}, 201)
        p = self.page
        p.reload()
        p.get_by_role("link", name="Forensics").click()
        p.get_by_label("Source file").set_input_files({"name": "events.log", "mimeType": "text/plain",
                                                   "buffer": b"2026-05-01T10:00:00Z File created"})
        p.get_by_label("Acquired from").fill("Workstation")
        p.get_by_role("button", name="Import evidence").click()
        p.locator("summary").filter(has_text="events.log").click()
        p.get_by_role("button", name="Verify SHA-256").click()
        p.locator("summary").get_by_text("Verified").wait_for()
        p.get_by_label("Custody note").fill("Rechecked")
        p.get_by_role("button", name="Append note").click()
        p.get_by_text("Rechecked", exact=True).wait_for()

    def test_timeline(self):
        case = self.api("cases", "POST", {"name": "Log review", "classification": "Other"}, 201)["id"]
        self.api("cases/" + case + "/evidence", "POST", b"2026-01-01T00:00:00Z Process pid=111", 201,
                 **{"X-Filename": "events.log", "X-Origin": "test"})
        p = self.page
        p.reload()
        p.get_by_role("link", name="Forensics").click()
        p.get_by_role("button", name="Timeline", exact=True).click()
        p.get_by_role("button", name="Build timeline").click()
        p.get_by_text("Process pid=111", exact=True).click()
        p.get_by_text("Possible relationships").wait_for()
        p.get_by_role("button", name="Process tree").click()
        p.locator(".processes").get_by_text("PID 111", exact=False).wait_for()

    def test_lab_editor(self):
        p = self.page
        p.get_by_role("link", name="Cyber Range").click()
        p.get_by_label("Lab name").fill("North office")
        p.get_by_label("Device type").select_option("Router")
        p.get_by_role("button", name="Add device").click()
        p.get_by_label("Connect to").select_option(index=1)
        p.get_by_text("Connect devices").click()
        p.get_by_role("button", name="Save lab").click()
        p.get_by_text("Save copy").wait_for()
        p.reload()
        p.locator(".device").last.wait_for()
        self.assertEqual(p.locator(".device").count(), 5)
        self.assertEqual(p.locator(".wire").count(), 4)
        p.locator(".device").nth(2).click()
        p.get_by_label("Firewall policy").select_option("Block crossing")
        p.get_by_text("Save copy").click()
        p.get_by_text("North office · copy", exact=True).first.wait_for(state="attached")
        self.assertEqual(len(self.api()["labs"]), 2)

    def test_replay(self):
        p = self.page
        p.get_by_role("link", name="Cyber Range").click()
        p.get_by_role("button", name="Save lab").click()
        p.get_by_role("button", name="Run exercise").click()
        p.get_by_text("Changes needed").wait_for()
        p.get_by_label("Isolate device").check()
        p.get_by_role("button", name="Save lab").click()
        p.get_by_role("button", name="Run exercise").click()
        p.locator(".lesson .tag").get_by_text("Objective complete").wait_for()

    def test_full_handoff_and_pdf(self):
        p = self.page
        p.get_by_role("link", name="Cyber Range").click()
        p.get_by_role("button", name="Save lab").click()
        p.get_by_role("button", name="Run exercise").click()
        p.get_by_role("button", name="Investigate run").click()
        p.get_by_text("Evidence inventory · 2").wait_for()
        p.get_by_text("Case report →").click()
        p.get_by_text("Edit narrative").click()
        p.get_by_label("Confirmed observations").fill("Synthetic exercise reviewed.")
        p.get_by_role("button", name="Save report").click()
        p.get_by_text("Report saved.").wait_for()
        p.reload()
        p.get_by_text("Synthetic exercise reviewed.").wait_for()
        self.assertIn("[Simulation]", p.locator("article").inner_text())
        self.assertTrue(p.pdf().startswith(b"%PDF"))
        with p.expect_download() as result:
            p.get_by_role("button", name="Export JSON").click()
        self.assertEqual(len(json.loads(result.value.path().read_bytes())["evidence"]), 2)

    def test_reviewer(self):
        from breachlab.accounts import provision
        key = provision(self.path, "caseviewer", "reviewer")
        self.api("cases", "POST", {"name": "Review only", "classification": "Other"}, 201)
        p = self.page
        p.get_by_role("button", name="Lock workspace").click()
        p.get_by_label("Launch key").fill(key)
        p.get_by_role("button", name="Unlock").click()
        p.get_by_text("Review only", exact=True).filter(visible=True).first.wait_for()
        self.assertEqual(p.get_by_text("Edit narrative").count(), 0)
        self.assertEqual(p.get_by_role("navigation").count(), 0)
        p.get_by_role("button", name="Export text").wait_for()

    def test_custom_and_graph(self):
        p = self.page
        p.get_by_role("link", name="Cyber Range").click()
        p.get_by_role("button", name="Save lab").click()
        p.get_by_role("combobox", name="Exercise", exact=True).select_option("Custom")
        p.get_by_role("combobox", name="Workstation").select_option(index=1)
        p.get_by_role("combobox", name="Server", exact=True).select_option(index=1)
        p.get_by_role("button", name="Run exercise").click()
        p.get_by_text("Load this goal").click()
        p.get_by_role("button", name="Investigate run").click()
        p.get_by_role("button", name="Timeline", exact=True).click()
        p.locator(".chronology button").first.click()
        p.locator(".graph-point").first.click()
        p.get_by_role("heading", name="Event 2", exact=True).wait_for()

    def test_intelligence(self):
        p=self.page
        p.get_by_role("link",name="Threat Intelligence").click()
        p.get_by_label("Domain to inspect").fill("examp1e.test")
        p.get_by_label("Expected domain").fill("example.test")
        p.get_by_text("Analyze locally").click()
        p.get_by_role("heading",name="Possible lookalike").wait_for()

    def test_inventory_review(self):
        p=self.page
        p.get_by_role("link",name="Threat Intelligence").click()
        p.get_by_label("Domain to inspect").fill("Example.test")
        p.get_by_text("Analyze locally").click()
        p.get_by_text("Save to inventory").click()
        p.get_by_label("Analyst observation").fill("Case lead")
        p.get_by_text("Save review").click()
        p.get_by_text("Case lead",exact=False).first.wait_for()
        p.get_by_text("Indicator inventory").click()
        p.get_by_role("link",name="example.test").wait_for()

    def test_graph(self):
        p=self.page
        p.get_by_role("link",name="Cyber Range").click()
        p.get_by_role("button",name="Save lab").click()
        p.get_by_role("button",name="Run exercise").click()
        p.get_by_role("button", name="Investigate run").click()
        p.get_by_role("button",name="Graph",exact=True).click()
        p.get_by_label("Node type").select_option("Event")
        p.get_by_role("button",name="Explore Event").first.click()
        p.get_by_role("button",name="Open in timeline").click()
        p.get_by_text("Possible relationships").wait_for()

    def test_playbook(self):
        p=self.page
        p.get_by_role("link",name="Threat Intelligence").click()
        p.get_by_label("Domain to inspect").fill("example.test")
        p.get_by_text("Analyze locally").click()
        p.get_by_text("Link to a case").click()
        p.get_by_text("Save case link").click()
        p.get_by_label("Playbook findings").fill("Triage recorded")
        p.get_by_text("Save progress").click()
        p.locator(".case-leads").get_by_text("Triage recorded").wait_for()
        p.get_by_text("Case report →").click()
        p.locator("article").get_by_text("Triage recorded").wait_for()

    def test_scenario_versions(self):
        p=self.page
        p.get_by_role("link",name="Cyber Range").click()
        p.get_by_role("button",name="Save lab").click()
        p.get_by_role("combobox",name="Exercise",exact=True).select_option("Custom")
        p.get_by_role("combobox",name="Workstation",exact=True).select_option(index=1)
        p.get_by_role("combobox",name="Server",exact=True).select_option(index=1)
        p.get_by_label("Additional synthetic observations").fill("Reviewed sample")
        p.get_by_text("Save scenario version").click()
        p.get_by_text("Replay saved network").click()
        p.locator(".entry").get_by_text("Reviewed sample",exact=False).wait_for()


    def test_guided_case(self):
        p = self.page
        p.get_by_text("Skip guide").click()
        p.get_by_text("Guide hidden.", exact=False).wait_for()
        p.reload()
        p.get_by_role("link", name="Settings").click()
        p.get_by_text("Restart guided case").click()
        p.get_by_text("1 / 5 · Inspect a message").wait_for()
        self.assertFalse(self.api()["analyses"])
        p.get_by_role("button", name="Analyze email").click()
        p.get_by_label("Investigation name").fill("Lesson")
        p.get_by_role("button", name="Create and link").click()
        p.get_by_text("Review sources").click()
        p.locator(".evidence summary").first.click()
        p.get_by_role("button", name="Verify SHA-256").click()
        p.locator("summary").get_by_text("Verified").wait_for()
        p.get_by_role("link", name="Practice containment").click()
        device = p.locator(".device").first
        start = device.get_attribute("transform")
        device.press("ArrowRight")
        self.assertNotEqual(start, device.get_attribute("transform"))
        p.get_by_role("button", name="Save lab").click()
        p.get_by_role("button", name="Run exercise").click()
        p.get_by_text("Changes needed").wait_for()
        p.get_by_label("Isolate device").check()
        p.get_by_role("button", name="Save lab").click()
        p.get_by_role("button", name="Run exercise").click()
        p.locator(".lesson .tag").get_by_text("Objective complete").wait_for()
        p.get_by_label("File this run in").select_option(index=1)
        p.get_by_role("button", name="Investigate run").click()
        p.get_by_text("Case report →").click()
        p.get_by_text("Edit narrative").click()
        p.get_by_label("Confirmed observations").fill("Training message and simulated activity.")
        p.get_by_role("button", name="Save report").click()
        p.get_by_text("Report saved.").wait_for()
        p.get_by_text("Finish guide").click()
        p.get_by_text("Guide completed.").wait_for()
        self.assertEqual(self.api()["guide"], "finished")
        self.assertGreater(self.api()["totals"]["indicators"], 0)
        self.assertGreater(self.api()["totals"]["events"], 0)
