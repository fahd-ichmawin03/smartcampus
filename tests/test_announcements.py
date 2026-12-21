import unittest

from pydantic import ValidationError

from backend.routes.announcements import Announcement
from backend.database import connect
from campus_case import CampusCase


class AnnouncementValidation(unittest.TestCase):
    def test_invalid_input(self):
        data = dict(title="Campus", body="Info", category_id=1, audience=["Étudiant"])
        for change in ({"audience": []}, {"audience": ["autre"]}, {"body": "  "},
                       {"title": "x" * 161}, {"author_id": 1}, {"body": "a\x00b"}):
            with self.subTest(change=change), self.assertRaises(ValidationError):
                Announcement(**(data | change))


class AnnouncementTests(CampusCase):
    def setUp(self):
        super().setUp()
        self.base = "announcements"
        self.categories = self.base + "/categories"
        category = self.call("POST", self.categories, self.agent, 201, {"label": "Examens"})
        self.form = dict(title="Calendrier", body="Planning", category_id=category["id"],
                         audience=["Étudiant", "Administrateur"])
        self.item = self.call("POST", self.base, self.agent, 201, self.form)
        self.path = f"{self.base}/{self.item['id']}"

    def test_category_permissions(self):
        path = f"{self.categories}/{self.form['category_id']}"
        self.call("POST", self.categories, self.agent, 409, {"label": " examens "})
        self.call("PUT", path, self.colleague, 404, {"label": "Cours"})
        self.call("PUT", path, self.agent, 200, {"label": "Cours"})
        self.assertEqual(self.call("GET", self.categories, self.agent)[0]["label"], "Cours")

    def test_publication_and_archive(self):
        self.call("GET", self.base, {}, 401)
        for headers in [self.student, self.admin]:
            self.call("POST", self.base, headers, 403, self.form)
            self.call("GET", self.base + "?mine=true", headers, 403)
        self.assertFalse(self.call("GET", self.base, self.student))
        self.assertFalse(self.call("GET", self.base + "?mine=true", self.colleague))
        change = dict(self.form, title="Mise à jour", version=1)
        self.call("PUT", self.path, self.colleague, 404, change)
        self.call("POST", self.path + "/archive", self.colleague, 404, {"version": 1})
        self.call("PUT", self.path, self.agent, 200, change)
        self.call("POST", self.path + "/publish", self.agent, 409, {"version": 1})
        self.race(self.path + "/publish", self.agent, {"version": 2})
        for headers in [self.student, self.admin]:
            self.assertEqual(self.call("GET", self.base, headers)[0]["title"], change["title"])
        self.assertFalse(self.call("GET", self.base, self.colleague))
        with connect() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM notifications").fetchone()[0], 3)
        self.call("POST", self.path + "/archive", self.agent, 200, {"version": 3})
        self.assertFalse(self.call("GET", self.base, self.student))
        self.call("PUT", self.path, self.agent, 409, dict(change, version=4))
