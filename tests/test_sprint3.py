from backend.database import connect
from backend.manage_auth import init_db
from campus_case import CampusCase


class SprintThreeTests(CampusCase):
    def messages(self, user):
        return [notice["message"] for notice in self.call("GET", "notifications", user)]

    def test_publication_targets_only_active_audience(self):
        with connect() as db:
            db.execute("UPDATE auth_users SET is_active = false WHERE id = %s", (self.other_id,))
        category = self.call("POST", "announcements/categories", self.agent, 201, {"label": "Rentrée"})
        announcement = self.call("POST", "announcements", self.agent, 201, {
            "title": "Inscription", "body": "Dossier à déposer", "category_id": category["id"],
            "audience": ["Étudiant"],
        })
        self.assertEqual(self.messages(self.student), [])
        self.call("POST", f"announcements/{announcement['id']}/publish", self.agent, 200, {"version": 1})
        with connect() as db:
            db.execute("UPDATE auth_users SET is_active = true WHERE id = %s", (self.other_id,))
        self.assertIn("Inscription", self.messages(self.student)[0])
        for actor in (self.other, self.agent, self.admin):
            self.assertEqual(self.messages(actor), [])

    def test_request_notifications_survive_reinitialization(self):
        item = self.submit()
        path = f"requests/{item['id']}"
        actions = "agent/" + path + "/actions"
        self.assertIn(item["reference"], self.messages(self.agent)[0])
        self.call("POST", actions, self.agent, 200, {"action": "start", "version": 1})
        self.call("POST", actions, self.agent, 200, {
            "action": "clarify", "version": 2, "comment": "Pour quelle année ?",
        })
        self.call("POST", path + "/reply", self.student, 200, {"version": 3, "comment": "2026"})
        self.call("POST", actions, self.agent, 200, {"action": "complete", "version": 4})
        init_db()
        self.assertIn("Réponse", self.messages(self.agent)[0])
        self.assertEqual(len(self.messages(self.student)), 3)
        self.assertIn("Complétée", self.messages(self.student)[0])
        self.assertEqual(len(self.call("GET", path, self.student)["history"]), 5)
        for actor in (self.other, self.colleague, self.admin):
            self.assertEqual(self.messages(actor), [])
