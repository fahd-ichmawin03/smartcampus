import csv
from io import StringIO

from campus_case import CampusCase


class CatalogTests(CampusCase):
    root = "admin/catalog"
    service = {"code": "pret", "label": "Prêt", "category_id": 1, "target_days": 3, "is_active": True}

    def test_admin_only_and_validated_settings(self):
        for actor in (self.agent, self.student):
            self.call("GET", self.root, actor, 403)
            self.call("GET", self.root + "/volumes.csv", actor, 403)
            self.call("POST", self.root + "/types", actor, 403, self.service)
            self.call("POST", self.root + "/categories", actor, 403, {"name": "Mobilité"})
        for days in (0, -1, 366, True, 1.5):
            self.call("POST", self.root + "/types", self.admin, 422, dict(self.service, target_days=days))
        self.call("POST", self.root + "/types", self.admin, 422, dict(self.service, category_id=9999))
        category = self.call("POST", self.root + "/categories", self.admin, 201, {"name": "Mobilité"})
        body = dict(self.service, category_id=category["id"])
        self.call("POST", self.root + "/types", self.admin, 201, body)
        self.call("POST", self.root + "/types", self.admin, 409, body)
        self.assertIn("pret", [row["code"] for row in self.call("GET", "requests/types", self.student)])

    def test_deactivation_preserves_history_permissions_and_aggregate_export(self):
        first = self.submit()
        self.submit()
        form = {"label": "=Test", "target_days": 10, "category_id": 1, "is_active": False, "version": 1}
        path = self.root + "/types/" + self.code
        self.call("PUT", path, self.agent, 403, form)
        self.call("PUT", path, self.admin, 204, form)
        self.call("PUT", path, self.admin, 409, form)
        self.assertNotIn(self.code, [r["code"] for r in self.call("GET", "requests/types", self.student)])
        self.call("POST", "requests", self.student, 422, {"type_code": self.code, "description": "Essai"})
        self.assertEqual(self.call("GET", f"requests/{first['id']}", self.student)["reference"], first["reference"])
        action = f"agent/requests/{first['id']}/actions"
        decision = {"version": 1, "action": "start"}
        self.call("POST", action, self.admin, 403, decision)
        self.call("POST", action, self.colleague, 404, decision)
        self.call("POST", action, self.agent, 200, decision)
        report = self.call("GET", self.root, self.admin)["volumes"]
        self.assertEqual([(r["status"], r["total"]) for r in report if r["code"] == self.code],
                         [("En cours", 1), ("Soumise", 1)])
        result = self.client.get("/api/" + self.root + "/volumes.csv", headers=self.admin)
        self.assertEqual(result.status_code, 200)
        rows = list(csv.reader(StringIO(result.content.decode("utf-8-sig")), delimiter=";"))
        self.assertEqual(rows[0], ["Code", "Type", "Statut", "Demandes"])
        self.assertIn([self.code, "'=Test", "Soumise", "1"], rows)
        self.assertNotIn(first["reference"], result.text)
        self.call("PUT", path, self.admin, 204, dict(form, version=2, is_active=True))
        self.submit()
