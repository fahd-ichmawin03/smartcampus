import unittest

from fastapi import HTTPException

from backend.database import connect
from backend.routes.processing import TRANSITIONS, transition
from campus_case import CampusCase


class WorkflowTests(unittest.TestCase):
    def test_every_forbidden_transition(self):
        for status in ("Soumise", "En cours", "En attente de précision", "Complétée", "Rejetée"):
            for action, (source, _) in TRANSITIONS.items():
                if source != status:
                    with self.subTest(status=status, action=action), self.assertRaises(HTTPException) as error:
                        transition(None, {}, {"status": status, "version": 1}, action, 1, None)
                    self.assertEqual(error.exception.status_code, 409)


class ProcessingTests(CampusCase):
    def setUp(self):
        super().setUp()
        self.item = self.submit()
        self.path = f"requests/{self.item['id']}"
        self.actions = "agent/" + self.path + "/actions"

    def act(self, action, version, status=200, comment=None):
        return self.call("POST", self.actions, self.agent, status,
                         dict(action=action, version=version, comment=comment))

    def test_grant_changes_access_without_relogin(self):
        path = f"admin/accounts/{self.colleague_id}/request-permissions/{self.code}"
        for enabled, expected in ((True, 200), (False, 404)):
            self.call("PUT", path, self.admin, 204, {"enabled": enabled})
            self.call("GET", "agent/" + self.path, self.colleague, expected)

    def test_agent_permissions_and_revocation(self):
        with connect() as db:
            db.execute("INSERT INTO request_types VALUES ('autre','Autre',false)")
            db.execute("INSERT INTO agent_request_permissions VALUES (%s,'autre')", (self.colleague_id,))
        self.call("GET", "agent/requests", self.student, 403)
        self.call("GET", "agent/requests", self.admin, 403)
        self.assertEqual(self.call("GET", "agent/requests", self.colleague), [])
        self.call("GET", "agent/" + self.path, self.colleague, 404)
        self.call("POST", self.actions, self.colleague, 404, dict(action="start", version=1))
        self.assertEqual(len(self.call("GET", "agent/requests", self.agent)), 1)
        self.call("GET", "agent/" + self.path, self.agent)
        with connect() as db:
            db.execute("DELETE FROM agent_request_permissions WHERE agent_id = %s", (self.agent_id,))
        self.act("start", 1, 404)

    def test_clarification_and_rejection(self):
        self.act("complete", 1, 409)
        self.act("start", 1)
        self.act("clarify", 2, 422)
        self.act("clarify", 2, 200, "Quelle année ?")
        self.act("start", 3, 409)
        self.act("reply", 3, 422, "Fausse réponse")
        payload = dict(version=3, comment="2026")
        self.call("POST", self.path + "/reply", self.other, 404, payload)
        self.call("POST", self.path + "/reply", self.agent, 403, payload)
        self.race(self.path + "/reply", self.student, payload)
        self.act("complete", 2, 409)
        for comment in (None, "   "):
            self.act("reject", 4, 422, comment)
        self.act("reject", 4, 200, "Hors délai")
        self.act("complete", 5, 409)
        events = self.call("GET", self.path, self.student)["history"]
        self.assertEqual([event["status"] for event in events],
                         ["Soumise", "En cours", "En attente de précision", "En cours", "Rejetée"])
        self.assertEqual([event["comment"] for event in events],
                         [None, None, "Quelle année ?", "2026", "Hors délai"])
        self.assertEqual(events[3]["actor_id"], self.student_id)
        with connect() as db:
            counts = dict(db.execute("SELECT recipient_id, count(*) FROM notifications GROUP BY recipient_id"))
        self.assertEqual(counts, {self.student_id: 3, self.agent_id: 2})

    def test_concurrent_agents_complete_once(self):
        with connect() as db:
            db.execute("INSERT INTO agent_request_permissions VALUES (%s,%s)", (self.colleague_id, self.code))
        self.race(self.actions, self.agent, dict(version=1, action="start"), self.colleague)
        self.assertEqual(self.act("complete", 2)["status"], "Complétée")
        self.act("reject", 3, 409, "Erreur")
        self.assertEqual(len(self.call("GET", self.path, self.student)["history"]), 3)

    def test_notification_failure_rolls_back_transition_and_history(self):
        with connect() as db:
            db.execute("ALTER TABLE notifications ADD CONSTRAINT blocked CHECK (false) NOT VALID")
        try:
            self.act("start", 1, 503)
            detail = self.call("GET", self.path, self.student)
            self.assertEqual(detail["status"], "Soumise")
            self.assertEqual(len(detail["history"]), 1)
        finally:
            with connect() as db:
                db.execute("ALTER TABLE notifications DROP CONSTRAINT blocked")
