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
        page.get_by_text("Planned module").wait_for()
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
