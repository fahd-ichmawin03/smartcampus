from unittest.mock import patch

from playwright.sync_api import expect
from browser_case import BrowserCase


class IntegrationBrowser(BrowserCase):
    @patch.dict("os.environ", SC_SI_DEMO="1")
    def test_admin_preview_and_apply(self):
        self.page.set_viewport_size({"width": 390, "height": 844})
        self.visit(self.admin, "/admin/comptes")
        self.button("Prévisualiser la synchronisation").click()
        apply = self.button("Appliquer la synchronisation")
        expect(apply).to_be_disabled()
        self.page.get_by_label("Je confirme", exact=False).check()
        apply.click()
        expect(self.page.get_by_text("Synchronisation terminée.")).to_be_visible()
        self.button("Prévisualiser la synchronisation").click()
        expect(self.page.locator(".si-preview")).to_contain_text("6 inchangés")
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"))
