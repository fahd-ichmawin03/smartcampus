from backend.database import connect
from campus_case import CampusCase


class NotificationTests(CampusCase):
    def count(self, actor, expected):
        for path in ("notifications/unread-count", "dashboard"):
            self.assertEqual(self.call("GET", path, actor)["unread_count"], expected)
        inbox = self.call("GET", "notifications", actor)
        self.assertEqual(sum(n["read_at"] is None for n in inbox), expected)

    def test_read_all_is_scoped_and_preserves_read_times(self):
        with connect() as db:
            for uid in (self.student_id, self.student_id, self.other_id):
                db.execute("INSERT INTO notifications(recipient_id, message) VALUES (%s, 'Info')", (uid,))
        self.count(self.student, 2)
        old = self.call("GET", "notifications", self.student)[0]
        self.assertEqual(old["kind"], "info")
        self.assertIsNone(old["request_id"])
        self.call("PUT", f"notifications/{old['id']}/read", self.student, 204)
        stamp = self.call("GET", "notifications", self.student)[0]["read_at"]
        self.count(self.student, 1)
        for _ in range(2):
            self.call("PUT", "notifications/read-all", self.student, 204)
            self.count(self.student, 0)
            self.count(self.other, 1)
            self.assertEqual(self.call("GET", "notifications", self.student)[0]["read_at"], stamp)

    def test_request_target_rechecked_after_revocation(self):
        item = self.submit()
        notice = self.call("GET", "notifications", self.agent)[0]
        self.assertEqual(notice["kind"], "request")
        self.assertEqual(notice["request_id"], item["id"])
        path = f"agent/requests/{item['id']}"
        self.call("POST", path + "/actions", self.agent, 200, {"action": "start", "version": 1})
        self.assertEqual(self.call("GET", "notifications", self.student)[0]["request_id"], item["id"])
        self.call("GET", f"requests/{item['id']}", self.other, 404)
        self.count(self.other, 0)
        with connect() as db:
            db.execute("DELETE FROM agent_request_permissions WHERE agent_id = %s", (self.agent_id,))
        hidden = self.call("GET", "notifications", self.agent)[0]
        self.assertIsNone(hidden["request_id"])
        self.assertNotIn(item["reference"], str(hidden))
        self.call("GET", path, self.agent, 404)

    def test_announcement_target_is_limited_to_current_audience_and_status(self):
        category = self.call("POST", "announcements/categories", self.agent, 201, {"label": "Info"})
        item = self.call("POST", "announcements", self.agent, 201, {
            "title": "Réunion", "body": "Salle A", "category_id": category["id"], "audience": ["Étudiant"],
        })
        path = f"announcements/{item['id']}"
        self.call("POST", path + "/publish", self.agent, 200, {"version": 1})
        notice = self.call("GET", "notifications", self.student)[0]
        self.assertEqual(notice["announcement_id"], item["id"])
        target = f"search/announcements?item_id={item['id']}"
        self.assertEqual(self.call("GET", target, self.student)["items"][0]["title"], "Réunion")
        self.assertEqual(self.call("GET", target, self.admin)["items"], [])
        self.call("POST", path + "/archive", self.agent, 200, {"version": 2})
        self.assertIsNone(self.call("GET", "notifications", self.student)[0]["announcement_id"])
        self.assertEqual(self.call("GET", target, self.student)["items"], [])

    def test_expired_session_cannot_read_or_write(self):
        self.submit()
        with connect() as db:
            uid, = db.execute("SELECT id FROM notifications WHERE recipient_id = %s", (self.agent_id,)).fetchone()
            db.execute("UPDATE auth_sessions SET expires_at = now() WHERE user_id = %s", (self.agent_id,))
        for method, path in [("GET", "notifications"), ("GET", "notifications/unread-count"),
                             ("PUT", f"notifications/{uid}/read"), ("PUT", "notifications/read-all")]:
            self.call(method, path, self.agent, 401)
        with connect() as db:
            self.assertIsNone(db.execute("SELECT read_at FROM notifications WHERE id = %s", (uid,)).fetchone()[0])

    def test_recipient_only_and_idempotent_read(self):
        with connect() as db:
            uid, = db.execute(
                "INSERT INTO notifications(recipient_id, message) VALUES (%s, 'Info') RETURNING id",
                (self.student_id,),
            ).fetchone()
        path = f"notifications/{uid}/read"
        self.call("GET", "notifications", {}, 401)
        for headers in (self.admin, self.other, self.agent):
            self.assertEqual(self.call("GET", "notifications", headers), [])
            self.call("PUT", path, headers, 404)
        self.assertIsNone(self.call("GET", "notifications", self.student)[0]["read_at"])
        self.call("PUT", path, self.student, 204)
        first = self.call("GET", "notifications", self.student)[0]["read_at"]
        self.assertTrue(first)
        self.call("PUT", path, self.student, 204)
        self.assertEqual(first, self.call("GET", "notifications", self.student)[0]["read_at"])
