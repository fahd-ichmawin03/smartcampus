import json
import os
from unittest.mock import patch

from pydantic import ValidationError
from backend.database import connect
from backend.si import Batch, Demo
from campus_case import CampusCase


class IntegrationTests(CampusCase):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, SC_SI_DEMO="1"))
        with connect() as db:
            db.execute("TRUNCATE si_links,si_runs,course_groups CASCADE")

    def preview(self):
        return self.call("POST", "admin/si/preview", self.admin)

    def apply(self, entry, status=200):
        return self.call("POST", "admin/si/apply", self.admin, status,
                         {"preview": entry["id"], "confirm": True})

    def test_dry_run_and_replay(self):
        entry = self.preview()
        self.assertEqual(entry["report"]["created"], 6)
        with connect() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM si_links").fetchone()[0], 0)
        self.assertEqual(self.apply(entry)["report"]["created"], 6)
        self.apply(entry, 409)
        self.assertEqual(self.apply(self.preview())["report"]["unchanged"], 6)
        with connect() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM auth_users WHERE NOT is_active").fetchone()[0], 2)
            self.assertEqual(db.execute("SELECT count(*) FROM course_members").fetchone()[0], 2)
        history = self.call("GET", "admin/si", self.admin)["history"]
        self.assertNotIn("@", json.dumps(history))
        self.assertNotIn("fingerprint", json.dumps(history))

    def test_authorization(self):
        with connect() as db:
            db.execute("UPDATE auth_users SET role='Enseignant' WHERE id=%s", (self.other_id,))
        for user in (self.other, self.agent, self.student):
            self.call("GET", "admin/si", user, 403)
            self.call("POST", "admin/si/preview", user, 403)
            self.call("POST", "admin/si/apply", user, 403,
                      {"preview": "00000000-0000-0000-0000-000000000000", "confirm": True})
        with patch.dict(os.environ, SC_SI_DEMO="0"):
            self.assertFalse(self.call("GET", "admin/si", self.admin)["enabled"])
            self.call("POST", "admin/si/preview", self.admin, 404)

    def test_concurrent_change_and_update(self):
        one, two = self.preview(), self.preview()
        self.apply(one)
        self.assertEqual(self.apply(two)["report"]["rejected"], 1)
        batch = Demo().fetch()
        batch.events[0].title = "Atelier déplacé"
        with patch.object(Demo, "fetch", return_value=batch):
            self.assertEqual(self.apply(self.preview())["report"]["updated"], 1)
            self.assertEqual(self.preview()["report"]["unchanged"], 6)

    def test_conflict_never_promotes(self):
        with connect() as db:
            db.execute("UPDATE auth_users SET email=%s WHERE id=%s", (Demo().fetch().people[1].email, self.agent_id))
        rejected = self.preview()
        self.assertEqual(rejected["report"]["rejected"], 1)
        self.apply(rejected, 409)
        with connect() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM si_links").fetchone()[0], 0)
            self.assertEqual(db.execute("SELECT role FROM auth_users WHERE id=%s", (self.agent_id,)).fetchone()[0],
                             "Agent administratif")

    def test_invalid_mapping(self):
        data = Demo().fetch().model_dump()
        for field, value in (("role", "Administrateur"), ("key", "S01"), ("email", "bad")):
            with self.assertRaises(ValidationError):
                Batch.model_validate({**data, "people": [data["people"][0], {**data["people"][1], field: value}]})
        with patch.object(Demo, "fetch", side_effect=OSError("private-marker")):
            self.assertNotIn("private-marker", json.dumps(self.preview()))
