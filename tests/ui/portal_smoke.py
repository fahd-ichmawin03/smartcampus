"""Smoke test for a deployed portal, using Chromium and a dedicated campus account."""
import argparse
import os
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


def smoke(base_url, email, password):
    base = base_url.rstrip("/")
    origin = urlsplit(base)
    if origin.scheme != "https" and not (
        origin.scheme == "http" and origin.hostname in {"127.0.0.1", "localhost", "::1"}
    ):
        raise ValueError("Utilisez HTTPS ou une URL HTTP de boucle locale.")
    with sync_playwright() as engine:
        browser = engine.chromium.launch(executable_path=os.getenv("PLAYWRIGHT_CHROMIUM_EXECUTABLE"))
        page = browser.new_page(viewport={"width": 390, "height": 844})
        try:
            db = page.request.get(base + "/api/database-check")
            if not db.ok or db.json().get("status") != "success":
                raise AssertionError("PostgreSQL inaccessible depuis le portail")
            if page.request.get(base + "/api/me").status != 401:
                raise AssertionError("Session requise pour /api/me")
            for path in ("/api/route-inconnue", "/assets/introuvable.js"):
                if page.request.get(base + path).status != 404:
                    raise AssertionError("Réponse 404 attendue sur " + path)
            page.goto(base + "/profil")
            page.get_by_label("E-mail").fill(email)
            page.get_by_label("Mot de passe").fill(password)
            with page.expect_response(base + "/api/login", timeout=60000) as login:
                page.get_by_role("button", name="Se connecter").press("Enter")
            if login.value.status != 200:
                raise AssertionError(f"Connexion refusée, HTTP {login.value.status}")
            page.get_by_role("heading", name="Mon profil").wait_for(timeout=30000)
            page.reload()
            expect(page.locator("main dd").first).to_have_text(email)
            page.get_by_role("link", name="Retour à mon espace").click()
            expect(page.locator("main h1")).to_be_visible()
            if page.url.rstrip("/") != base:
                raise AssertionError("Navigation hors du portail")
        finally:
            # Revoke the smoke session even if a later assertion fails.
            if page.url.startswith(base + "/"):
                page.evaluate("""async () => {
                    const token = sessionStorage.getItem('smartcampus.session');
                    if (token) await fetch('/api/logout', {method: 'POST',
                        headers: {Authorization: 'Bearer ' + token}});
                }""")
            browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    args = parser.parse_args()
    smoke(args.url, os.environ["SMOKE_EMAIL"], os.environ["SMOKE_PASSWORD"])
    print("OK · portail, API, PostgreSQL, connexion et rechargement du profil")
