from backend.database import connect
from campus_case import CampusCase


class NotificationTests(CampusCase):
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
