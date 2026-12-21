import unittest
from concurrent.futures import ThreadPoolExecutor

from pydantic import ValidationError

from backend.database import connect
from backend.routes.requests import Submission
from campus_case import CampusCase


class SubmissionValidation(unittest.TestCase):
    def test_description(self):
        for value in [" ", "a" * 5001, "a\x00b"]:
            with self.assertRaises(ValidationError):
                Submission(type_code="test", description=value)


class SubmissionTests(CampusCase):
    def test_types_and_identity(self):
        with connect() as db:
            db.execute("INSERT INTO request_types VALUES ('old','Ancien',false) ON CONFLICT DO NOTHING")
        types = self.call("GET", "requests/types", self.student)
        self.assertEqual([item["code"] for item in types], [self.code])
        self.call("GET", "requests", {}, 401)
        data = {"description": "Test", "type_code": self.code}
        for code in ("old", "unknown"):
            self.call("POST", "requests", self.student, 422, dict(data, type_code=code))
        for headers in (self.admin, self.agent):
            self.call("POST", "requests", headers, 403, data)
        self.call("POST", "requests", self.student, 422, dict(data, student_id=self.other_id))

    def test_concurrent_submissions_and_privacy(self):
        with ThreadPoolExecutor(3) as pool:
            items = list(pool.map(lambda _: self.submit(), range(3)))
        self.assertEqual(len({item["reference"] for item in items}), 3)
        self.assertEqual(len(self.call("GET", "requests", self.student)), 3)
        self.assertFalse(self.call("GET", "requests", self.other))
        path = f"requests/{items[0]['id']}"
        self.call("GET", path, self.other, 404)
        self.call("GET", path, self.admin, 403)
        detail = self.call("GET", path, self.student)
        self.assertEqual(detail["history"][0]["status"], "Soumise")
        self.assertEqual(detail["student_id"], self.student_id)
