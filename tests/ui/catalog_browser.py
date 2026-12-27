import unittest

from playwright.sync_api import expect

from browser_case import BrowserCase


class CatalogBrowserTests(BrowserCase):
    def test_admin_changes_service_and_downloads_report_on_mobile(self):
        self.submit()
        self.page.set_viewport_size({"width": 375, "height": 812})
        self.visit(self.admin, "/admin/catalogue")
        expect(self.page.get_by_role("heading", name="Catalogue des services")).to_be_visible()
        self.page.locator("summary").filter(has_text="Attestation de scolarité").press("Enter")
        self.page.get_by_label("Délai cible en jours calendaires").first.fill("7")
        self.page.get_by_label("Ouvert aux nouveaux dépôts").first.uncheck()
        self.button("Enregistrer le service").press("Enter")
        expect(self.page.locator("summary").filter(has_text="Inactif")).to_contain_text("7 j")
        expect(self.page.get_by_role("cell", name="Soumise")).to_be_visible()
        with self.page.expect_download() as downloaded:
            self.button("Exporter en CSV").press("Enter")
        self.assertEqual(downloaded.value.suggested_filename, "volumes-services.csv")
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"))
        self.assertEqual(self.call("GET", "requests/types", self.student), [])


if __name__ == "__main__":
    unittest.main()
