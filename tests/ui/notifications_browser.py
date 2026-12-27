"""Exercise the built portal with isolated PostgreSQL sessions."""
import unittest

from playwright.sync_api import expect

from browser_case import BrowserCase
from backend.database import connect


class NotificationBrowserTests(BrowserCase):
    def publish(self):
        category = self.call("POST", "announcements/categories", self.agent, 201, {"label": "Agenda"})
        article = self.call("POST", "announcements", self.agent, 201, {
            "title": "Forum du campus", "body": "Rendez-vous à 14 h", "category_id": category["id"],
            "audience": ["Étudiant"],
        })
        self.call("POST", f"announcements/{article['id']}/publish", self.agent, 200, {"version": 1})

    def test_mobile_filters_read_all_and_dashboard_count(self):
        p = self.page
        p.set_viewport_size({"width": 320, "height": 740})
        item = self.submit()
        self.call("POST", f"agent/requests/{item['id']}/actions", self.agent, 200, {"action": "start", "version": 1})
        self.publish()
        self.visit(self.student, "/notifications")
        expect(p.locator(".notice")).to_have_count(2)
        self.assertTrue(p.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        p.get_by_role("button", name="Non lues").click()
        p.get_by_label("Type de notification").select_option("request")
        expect(p.locator(".notice")).to_have_count(1)
        p.get_by_role("button", name="Marquer comme lue").press("Enter")
        expect(p.locator(".empty")).to_contain_text("Aucune notification")
        expect(p.locator(".notice-toolbar .nav-count")).to_have_text("0")
        expect(p.locator("dialog .nav-count")).to_contain_text("1")
        expect(p.locator(".notice-hint")).to_be_visible()
        self.button("Tout marquer comme lu").click()
        expect(p.locator(".notice-toolbar .nav-count")).to_have_text("0")
        expect(self.button("Tout marquer comme lu")).to_be_disabled()
        self.button("Voir toutes les notifications").click()
        expect(p.locator(".notice-state")).to_have_text(["Lue", "Lue"])
        self.button("Ouvrir le menu").click()
        p.locator('dialog a[href="/"]').last.click()
        expect(p.locator('.metric[href="/notifications"] strong')).to_have_text("0")
        self.assertEqual(self.call("GET", "notifications/unread-count", self.other)["unread_count"], 1)

    def test_deep_links_and_revoked_access(self):
        p = self.page
        item = self.submit()
        self.visit(self.agent, "/notifications")
        expect(p.locator(".notice")).to_have_count(1)
        expect(p.locator(".notice a")).to_have_count(0)
        p.locator(".notice").click(position={"x": 26, "y": 26})
        expect(p.locator(".request-card")).to_contain_text(item["reference"])
        expect(p.locator("aside .nav-count")).to_have_count(0)
        stamp = self.call("GET", "notifications", self.agent)[0]["read_at"]
        self.assertIsNotNone(stamp)
        p.get_by_role("link", name="Retour aux notifications").click()
        title = p.locator(".notice h2 button")
        expect(title).to_be_visible()
        expect(p.locator(".notice-state")).to_have_text("Lue")
        with connect() as db:
            db.execute("DELETE FROM agent_request_permissions WHERE agent_id = %s", (self.agent_id,))
        title.click()
        expect(p.get_by_role("alert")).to_contain_text("introuvable")
        expect(p.locator(".request-card")).to_have_count(0)
        self.assertEqual(self.call("GET", "notifications", self.agent)[0]["read_at"], stamp)
        p.go_back()
        expect(p.locator(".notice")).to_contain_text("indisponible")
        expect(title).to_have_count(0)
        self.publish()
        self.visit(self.student, "/notifications")
        self.button("Forum du campus").press("Enter")
        expect(p.locator("article")).to_contain_text("Rendez-vous à 14 h")
        self.assertEqual(self.call("GET", "notifications/unread-count", self.student)["unread_count"], 0)
        self.assertEqual(self.call("GET", "notifications/unread-count", self.other)["unread_count"], 1)

    def test_mobile_card_click_persists_read_and_recovers_from_error(self):
        p = self.page
        p.set_viewport_size({"width": 390, "height": 800})
        self.publish()
        with connect() as db:
            db.execute("INSERT INTO notifications(recipient_id, message) VALUES (%s, 'Information')",
                       (self.student_id,))
        self.visit(self.student, "/notifications")
        expect(p.locator(".notice-toolbar .nav-count")).to_have_text("2")
        p.locator(".notice").first.click(position={"x": 22, "y": 22})
        expect(p.locator(".notice-state")).to_have_text(["Lue", "Non lue"])
        expect(p.locator(".notice-toolbar .nav-count")).to_have_text("1")
        p.get_by_role("button", name="Non lues").click()
        expect(p.locator(".notice")).to_have_count(1)
        p.route("**/api/notifications/*/read", lambda route: route.abort(), times=1)
        p.locator(".notice").click(position={"x": 22, "y": 22})
        expect(p.get_by_role("alert")).to_contain_text("indisponible")
        expect(p.locator(".notice-state")).to_have_text("Non lue")
        p.locator(".notice").click(position={"x": 22, "y": 22})
        expect(p.locator("article")).to_contain_text("Rendez-vous à 14 h")
        expect(p.locator("dialog .nav-count")).to_have_count(0)
        p.get_by_role("link", name="Retour aux notifications").click()
        expect(p.locator(".notice-state")).to_have_text(["Lue", "Lue"])
        p.reload()
        expect(p.locator(".notice-toolbar .nav-count")).to_have_text("0")
        p.get_by_role("button", name="Non lues").click()
        expect(p.locator(".empty")).to_contain_text("Toutes vos notifications ont été lues")

    def test_error_retry_refresh_without_navigation_and_expired_session(self):
        p = self.page
        self.submit()
        self.visit(self.agent, "/notifications")
        expect(p.locator("aside .nav-count")).to_contain_text("1")
        p.evaluate("window.samePage = true")
        p.route("**/api/notifications/read-all", lambda route: route.abort(), times=1)
        self.button("Tout marquer comme lu").click()
        expect(p.get_by_role("alert")).to_contain_text("indisponible")
        expect(p.locator(".notice-state")).to_have_text("Non lue")
        self.submit()
        self.button("Actualiser").click()
        expect(p.locator(".notice")).to_have_count(2)
        expect(p.get_by_role("alert")).to_have_count(0)
        self.submit()
        p.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        expect(p.locator(".notice")).to_have_count(3)
        expect(p.locator("aside .nav-count")).to_contain_text("3")
        self.assertTrue(p.evaluate("window.samePage"))
        p.route("**/api/notifications", lambda route: route.abort(), times=1)
        self.button("Tout marquer comme lu").click()
        expect(p.get_by_role("alert")).to_contain_text("Lecture enregistrée")
        self.button("Actualiser").click()
        expect(p.locator(".notice-toolbar .nav-count")).to_have_text("0")
        with connect() as db:
            db.execute("UPDATE auth_sessions SET expires_at = now() WHERE user_id = %s", (self.agent_id,))
        self.button("Actualiser").click()
        expect(p.locator("#email")).to_be_visible()
        expect(p.get_by_role("alert")).to_contain_text("session a expiré")
        expect(p.locator(".notice")).to_have_count(0)
        self.assertIsNone(p.evaluate("sessionStorage.getItem('smartcampus.session')"))


if __name__ == "__main__":
    unittest.main()
