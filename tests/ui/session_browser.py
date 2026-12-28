import secrets
import unittest

from playwright.sync_api import expect

from browser_case import BrowserCase
from backend.auth import hash_password
from backend.database import connect


class SessionBrowserTests(BrowserCase):
    def test_login_profile_logout_and_back_navigation(self):
        password = secrets.token_urlsafe(24)
        with connect() as db:
            db.execute("UPDATE auth_users SET password_hash=%s WHERE id=%s",
                       (hash_password(password), self.student_id))
        self.page.goto("https://smartcampus.test/profil")
        self.page.get_by_label("E-mail").fill("student@example.org")
        self.page.get_by_label("Mot de passe").fill(password)
        self.button("Se connecter").press("Enter")
        expect(self.page.get_by_role("heading", name="Mon profil")).to_be_visible()
        expect(self.page.locator("main dd").first).to_have_text("student@example.org")
        self.page.get_by_role("link", name="Retour à mon espace").click()
        self.button("Se déconnecter").click()
        self.page.go_back()
        expect(self.page.get_by_role("heading", name="Connexion")).to_be_visible()
        expect(self.page.get_by_role("heading", name="Mon profil")).to_have_count(0)


if __name__ == "__main__":
    unittest.main()
