from backend.database import connect
from campus_case import CampusCase


class DashboardTests(CampusCase):
    def dashboard(self, headers):
        return self.call("GET", "dashboard", headers)

    def test_session_and_empty_dashboard(self):
        self.call("GET", "dashboard", {}, 401)
        response = self.client.get("/api/dashboard", headers=self.student)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(response.json(), {
            "requests_by_status": {}, "requests": [], "unread_count": 0,
            "announcement_count": 0, "announcements": [],
        })
        with connect() as db:
            db.execute("UPDATE auth_sessions SET expires_at = now() WHERE user_id = %s", (self.student_id,))
        self.call("GET", "dashboard", self.student, 401)

    def test_student_ownership_and_staff_permissions(self):
        items = [self.submit() for _ in range(4)]
        with connect() as db:
            db.execute("INSERT INTO request_types(code, label) VALUES ('other', 'Autre service')")
        other = self.call("POST", "requests", self.other, 201, {"type_code": "other", "description": "Privé"})
        student = self.call("GET", "dashboard?role=Administrateur", self.student)
        self.assertEqual(student["requests_by_status"], {"Soumise": 4})
        self.assertEqual([r["id"] for r in student["requests"]], [i["id"] for i in items[:0:-1]])
        self.assertNotIn("accounts", student)
        self.assertEqual([r["id"] for r in self.dashboard(self.other)["requests"]], [other["id"]])
        agent = self.dashboard(self.agent)
        self.assertNotIn("accounts", agent)
        self.assertEqual(agent["requests_by_status"], {"Soumise": 4})
        self.assertEqual([r["id"] for r in agent["requests"]], [i["id"] for i in items[:3]])
        self.assertEqual(self.dashboard(self.colleague)["requests_by_status"], {})
        self.call("PUT", f"admin/accounts/{self.agent_id}/request-permissions/{self.code}",
                  self.admin, 204, {"enabled": False})
        revoked = self.dashboard(self.agent)
        self.assertEqual(revoked["requests"], [])
        self.assertEqual(revoked["requests_by_status"], {})

    def test_processing_queue_and_personal_unread_count(self):
        item = self.submit()
        self.assertEqual(self.dashboard(self.agent)["unread_count"], 1)
        self.assertEqual(self.dashboard(self.student)["unread_count"], 0)
        path = f"agent/requests/{item['id']}/actions"
        self.call("POST", path, self.agent, 200, {"action": "start", "version": 1})
        self.assertEqual(self.dashboard(self.agent)["requests"][0]["status"], "En cours")
        self.call("POST", path, self.agent, 200, {"action": "complete", "version": 2})
        self.assertEqual(self.dashboard(self.agent)["requests"], [])
        self.assertEqual(self.dashboard(self.agent)["requests_by_status"], {"Complétée": 1})
        self.assertEqual(self.dashboard(self.student)["unread_count"], 2)
        notice = self.call("GET", "notifications", self.student)[0]
        self.call("PUT", f"notifications/{notice['id']}/read", self.student, 204)
        self.assertEqual(self.dashboard(self.student)["unread_count"], 1)
        self.assertEqual(self.dashboard(self.other)["unread_count"], 0)

    def test_published_audience_total_and_latest_three(self):
        cat = self.call("POST", "announcements/categories", self.agent, 201, {"label": "Campus"})
        for i in range(7):
            entry = self.call("POST", "announcements", self.agent, 201, {
                "title": str(i), "body": "Contenu", "category_id": cat["id"],
                "audience": ["Administrateur" if i == 5 else "Étudiant"],
            })
            path = f"announcements/{entry['id']}"
            if i != 6:
                self.call("POST", path + "/publish", self.agent, 200, {"version": 1})
            if i == 4:
                self.call("POST", path + "/archive", self.agent, 200, {"version": 2})
        student = self.dashboard(self.student)
        self.assertEqual(student["announcement_count"], 4)
        self.assertEqual([a["title"] for a in student["announcements"]], ["3", "2", "1"])
        self.assertEqual(self.dashboard(self.agent)["announcement_count"], 0)
        self.assertEqual(self.dashboard(self.admin)["announcement_count"], 1)

    def test_admin_only_gets_aggregates_for_accounts_and_requests(self):
        self.submit()
        with connect() as db:
            db.execute("UPDATE auth_users SET is_active = false WHERE id = %s", (self.other_id,))
        data = self.dashboard(self.admin)
        self.assertEqual(data["requests_by_status"], {"Soumise": 1})
        self.assertEqual(data["requests"], [])
        self.assertIn({"role": "Étudiant", "total": 2, "active": 1}, data["accounts"])
        self.assertEqual(sum(row["total"] for row in data["accounts"]), 5)
        self.assertNotIn("example.org", str(data))
