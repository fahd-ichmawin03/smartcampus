"""Run after building frontend/dist, with Playwright and TEST_DATABASE_URL."""
import os
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from campus_case import CampusCase


class BrowserCase(CampusCase):
    def setUp(self):
        super().setUp()
        engine = sync_playwright().start()
        self.addCleanup(engine.stop)
        browser = engine.chromium.launch(executable_path=os.getenv("PLAYWRIGHT_CHROMIUM_EXECUTABLE"))
        self.addCleanup(browser.close)
        self.page = browser.new_page(locale="fr-FR", timezone_id="America/Los_Angeles")
        self.page.route("https://smartcampus.test/**", self.serve)

    def serve(self, route):
        # Use the built React application and forward API calls into the real isolated FastAPI test client.
        request = route.request
        path = request.url.removeprefix("https://smartcampus.test")
        if path.startswith("/api/"):
            response = self.client.request(request.method, path, content=request.post_data_buffer,
                                           headers=request.headers)
            route.fulfill(status=response.status_code, body=response.content,
                          content_type=response.headers.get("content-type", "application/json"))
        elif path.startswith("/assets/"):
            route.fulfill(path=ROOT / "frontend/dist/assets" / Path(path).name)
        else:
            route.fulfill(path=ROOT / "frontend/dist/index.html")

    def visit(self, actor, path):
        self.page.goto("https://smartcampus.test/")
        self.page.evaluate("key => sessionStorage.setItem('smartcampus.session', key)",
                           actor["Authorization"].split()[1])
        self.page.goto("https://smartcampus.test" + path)

    def button(self, name):
        return self.page.get_by_role("button", name=name, exact=True)
