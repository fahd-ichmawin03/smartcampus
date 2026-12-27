"""Run after building frontend/dist, with Playwright and TEST_DATABASE_URL."""
import unittest

from playwright.sync_api import expect

from browser_case import BrowserCase
from backend.database import connect


class SearchBrowserTests(BrowserCase):
    def test_combined_search_pagination_and_reset(self):
        for _ in range(6):
            self.submit()
        self.call("POST", "requests", self.other, 201, {"type_code": self.code, "description": "Privé"})
        self.visit(self.student, "/demandes")
        p = self.page
        expect(p.locator("article")).to_have_count(5)
        self.button("Page suivante").press("Enter")
        expect(p.locator("article")).to_have_count(1)
        self.button("Filtres").click()
        p.locator(".search-fields select").first.select_option(self.code)
        p.locator(".search-fields select").last.select_option("Soumise")
        p.locator(".query-field input").fill("inscription")
        expect(p.locator(".search-count")).to_contain_text("6 résultats")
        expect(p.locator(".pagination")).to_contain_text("Page 1 sur 2")
        p.locator(".query-field input").fill("Privé")
        expect(p.locator(".empty")).to_contain_text("Aucune demande")
        self.button("Réinitialiser").click()
        expect(p.locator("article")).to_have_count(5)
        p.set_viewport_size({"width": 320, "height": 740})
        self.assertTrue(p.evaluate("document.documentElement.scrollWidth <= innerWidth"))

    def test_new_submission_resets_search_and_locks_files(self):
        first = self.submit()
        self.visit(self.student, "/demandes")
        p = self.page
        p.get_by_label("Trier par date").select_option("oldest")
        p.locator(".query-field input").fill("introuvable")
        expect(p.locator(".empty")).to_be_visible()
        p.locator("summary").click()
        p.locator("textarea[name=description]").fill("Nouveau dossier")
        self.button("Soumettre ma demande").click()
        expect(p.locator(".query-field input")).to_have_value("")
        expect(p.locator("article").first).to_contain_text("Nouveau dossier")
        expect(p.locator("article .file-lock")).to_contain_text("lecture seule")
        expect(p.locator("article input[type=file]")).to_have_count(0)
        p.get_by_label("Trier par date").select_option("oldest")
        expect(p.locator("article").first).to_contain_text(first["reference"])

    def test_quick_start_history_and_revoked_permissions(self):
        self.submit()
        self.visit(self.agent, "/traitement")
        self.button("Prendre en charge").click()
        expect(self.page.locator(".timeline li")).to_have_count(2)
        expect(self.page.locator(".timeline [aria-current=step]")).to_contain_text("En cours")
        with connect() as db:
            db.execute("DELETE FROM agent_request_permissions WHERE agent_id = %s", (self.agent_id,))
        self.button("Actualiser").click()
        expect(self.page.get_by_role("alert")).to_contain_text("habilitation")
        expect(self.page.locator("article")).to_have_count(0)

    def test_publication_and_category(self):
        category = self.call("POST", "announcements/categories", self.agent, 201, {"label": "Campus"})
        self.call("POST", "announcements", self.agent, 201, {
            "category_id": category["id"], "title": "Réunion", "body": "Amphi A", "audience": ["Étudiant"],
        })
        self.visit(self.agent, "/annonces")
        self.button("Mes annonces").click()
        self.button("Réunion").click()
        expect(self.page.get_by_role("dialog", name="Réunion")).to_contain_text("Brouillon")
        self.button("Fermer").click()
        self.button("Publier").click()
        expect(self.page.locator("article")).to_contain_text("Publiée")
        expect(self.page.get_by_role("dialog")).to_have_count(0)
        self.visit(self.student, "/annonces")
        self.button("Filtres").click()
        self.page.locator(".search-fields select").select_option(label="Campus")
        self.page.locator(".query-field input").fill("reunion")
        expect(self.page.locator("article h2")).to_have_text("Réunion")
        self.button("Réunion").press("Enter")
        expect(self.page.get_by_role("dialog", name="Réunion")).to_contain_text("Amphi A")
        self.page.keyboard.press("Escape")
        expect(self.button("Réunion")).to_be_focused()
        expect(self.page.locator(".query-field input")).to_have_value("reunion")
        expect(self.page.locator(".search-fields select")).to_have_value(str(category["id"]))

    def test_announcement_cards_dashboard_and_mobile(self):
        category = self.call("POST", "announcements/categories", self.agent, 201, {"label": "Stages"})
        item = self.call("POST", "announcements", self.agent, 201, {
            "category_id": category["id"], "title": "Forum", "body": "Bâtiment B", "audience": ["Étudiant"],
        })
        self.call("POST", f"announcements/{item['id']}/publish", self.agent, 200, {"version": 1})
        p = self.page
        p.set_viewport_size({"width": 320, "height": 740})
        self.visit(self.student, "/")
        p.locator(".announcement-card").click(position={"x": 15, "y": 19})
        dialog = p.get_by_role("dialog", name="Forum")
        expect(dialog).to_contain_text("Bâtiment B")
        self.button("Fermer").click()
        p.get_by_role("link", name="Toutes les annonces").click()
        self.button("Copier l’annonce").click()
        expect(dialog).to_have_count(0)
        p.locator(".announcement-card").click(position={"x": 10, "y": 10})
        expect(dialog).to_contain_text("Bâtiment B")
        self.assertTrue(dialog.evaluate("el => el.scrollWidth <= el.clientWidth"))
        self.button("Fermer").click()
        expect(dialog).to_have_count(0)


if __name__ == "__main__":
    unittest.main()
