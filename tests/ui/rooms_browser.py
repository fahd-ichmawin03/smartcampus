import unittest
from datetime import datetime, timedelta

from playwright.sync_api import expect

from browser_case import BrowserCase
from backend.routes.agenda import CAMPUS


class RoomsBrowserTests(BrowserCase):
    def test_mobile_booking_and_cancellation(self):
        room = {"name": "Salle des ateliers", "capacity": 12, "equipment": "Écran", "accessibility": "Ascenseur"}
        self.call("POST", "rooms", self.admin, 201, room)
        self.page.set_viewport_size({"width": 375, "height": 812})
        self.visit(self.student, "/salles")
        day = (datetime.now(CAMPUS) + timedelta(days=2)).date().isoformat()
        self.page.get_by_label("Date", exact=True).fill(day)
        self.button("Afficher le créneau").press("Enter")
        self.button("Demander la salle Salle des ateliers").press("Enter")
        expect(self.page.get_by_role("status").filter(has_text="Demande enregistrée")).to_be_visible()
        self.page.get_by_text("Historique", exact=True).click()
        expect(self.page.get_by_role("listitem").filter(has_text="Demandée")).to_be_visible()
        self.button("Annuler la réservation").press("Enter")
        expect(self.button("Demander la salle Salle des ateliers")).to_be_enabled()
        expect(self.page.get_by_role("listitem").filter(has_text="Annulée")).to_be_visible()
        self.assertTrue(self.page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"))


if __name__ == "__main__":
    unittest.main()
