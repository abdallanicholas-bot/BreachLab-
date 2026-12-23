import os
import unittest

from support import LocalServer


@unittest.skipUnless(os.environ.get("BREACHLAB_BROWSER"), "Set BREACHLAB_BROWSER to run Chromium")
class BrowserTest(LocalServer):
    def setUp(self):
        super().setUp()
        from playwright.sync_api import sync_playwright

        playwright = sync_playwright().start()
        self.addCleanup(playwright.stop)
        browser = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        self.addCleanup(browser.close)
        self.page = browser.new_page()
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
