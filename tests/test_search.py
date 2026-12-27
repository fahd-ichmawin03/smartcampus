from urllib.parse import urlencode

from backend.database import connect
from campus_case import CampusCase


class SearchTests(CampusCase):
    def search(self, scope="requests", actor=None, code=200, **params):
        return self.call("GET", "search/" + scope + "?" + urlencode(params),
                         self.student if actor is None else actor, code)

    def request(self, description, actor=None):
        return self.call("POST", "requests", actor or self.student, 201,
                         {"type_code": self.code, "description": description})

    def announcement(self, category, title, audience, publish=True):
        item = self.call("POST", "announcements", self.agent, 201, {
            "title": title, "body": "Détail du programme", "category_id": category, "audience": [audience],
        })
        if publish:
            self.call("POST", f"announcements/{item['id']}/publish", self.agent, 200, {"version": 1})
        return item["id"]

    def test_combined_filters_campus_dates_and_literal_search(self):
        first = self.request("Certificat pour un stage à 50%")
        self.request("Autre stage")
        with connect() as db:
            db.execute("UPDATE campus_requests SET created_at = '2026-01-10 23:45:00+00' WHERE id = %s",
                       (first["id"],))
        result = self.search(q="STAGE", status="Soumise", category=self.code,
                             start="2026-01-11", end="2026-01-11")
        self.assertEqual([r["id"] for r in result["items"]], [first["id"]])
        self.assertNotIn("description", result["items"][0])
        self.assertNotIn("search_text", result["items"][0])
        self.assertEqual(self.search(q="%")["total"], 1)
        self.assertEqual(self.search(q=first["reference"], end="2026-01-10")["total"], 0)
        self.assertEqual(self.search(status="Rejetée")["items"], [])

    def test_tied_dates_stable_pages_and_new_rows(self):
        ids = [self.submit()["id"] for _ in range(4)]
        with connect() as db:
            db.execute("UPDATE campus_requests SET created_at = '2025-01-10 10:00+00'")
        first = self.search(size=2)
        self.assertEqual([r["id"] for r in first["items"]], ids[:1:-1])
        newer = self.submit()
        last = self.search(size=2, page=99, snapshot=first["snapshot"])
        self.assertEqual((last["page"], last["pages"], last["total"]), (2, 2, 4))
        self.assertEqual([r["id"] for r in last["items"]], ids[1::-1])
        self.assertEqual(self.search()["items"][0]["id"], newer["id"])
        self.assertEqual([r["id"] for r in self.search(sort="oldest", size=2)["items"]], ids[:2])

    def test_student_isolation_including_totals_and_categories(self):
        private = self.request("Inscription confidentielle", self.other)
        for q in ("", private["reference"], "confidentielle"):
            result = self.search(q=q)
            self.assertEqual((result["total"], result["categories"], result["items"]), (0, [], []))
        self.search(actor=self.agent, code=403)
        self.search(actor=self.admin, code=403)
        self.search(actor={}, code=401)

    def test_agent_permission_checked_on_each_page(self):
        self.submit()
        self.submit()
        self.search("processing", self.student, 403)
        self.search("processing", self.colleague, 403)
        self.search("processing", self.agent, 403, category="autre")
        with connect() as db:
            db.execute("INSERT INTO request_types(code,label) VALUES ('autre','Autre')")
        self.call("POST", "requests", self.student, 201, {"type_code": "autre", "description": "Secret"})
        first = self.search("processing", self.agent, q="student@example.org", size=1)
        self.assertEqual(first["total"], 2)
        self.assertEqual([c["id"] for c in first["categories"]], [self.code])
        self.assertEqual(self.search("processing", self.agent, q="secret")["total"], 0)
        with connect() as db:
            db.execute("DELETE FROM agent_request_permissions WHERE agent_id = %s", (self.agent_id,))
        self.search("processing", self.agent, 403, page=2, snapshot=first["snapshot"])

    def test_publications_drafts_and_categories(self):
        def category(label):
            return self.call("POST", "announcements/categories", self.agent, 201, {"label": label})["id"]
        public, hidden = category("Études"), category("Interne")
        news = self.announcement(public, "Rentrée des classes", "Étudiant")
        self.announcement(hidden, "Planning", "Administrateur")
        draft = self.announcement(hidden, "Projet", "Étudiant", False)
        result = self.search("announcements", q="rentree", status="Publiée", category=public)
        self.assertEqual([item["id"] for item in result["items"]], [news])
        self.assertEqual(result["categories"], [{"id": str(public), "label": "Études"}])
        self.assertEqual(self.search("announcements", q="detail")["total"], 1)
        self.assertEqual(self.search("announcements", category=hidden)["total"], 0)
        self.assertEqual(self.search("announcements", status="Brouillon")["total"], 0)
        self.search("my-announcements", self.student, 403)
        self.assertEqual(self.search("my-announcements", self.colleague)["total"], 0)
        owned = self.search("my-announcements", self.agent, status="Brouillon")
        self.assertEqual([item["id"] for item in owned["items"]], [draft])

    def test_invalid_filters(self):
        for params in ({"start": "2026-03-01", "end": "2026-02-28"}, {"page": 0}, {"size": 51},
                       {"sort": "bad"}, {"status": "Brouillon"}, {"q": "x" * 161}, {"snapshot": "not-a-date"}):
            self.search(code=422, **params)
