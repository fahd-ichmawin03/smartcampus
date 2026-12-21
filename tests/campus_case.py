import secrets
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from fastapi.testclient import TestClient

from backend.auth import Role, token_digest
from backend.database import connect
from backend.main import app
from backend.manage_auth import init_db
from test_auth import IsolatedPostgresTests


class CampusCase(IsolatedPostgresTests):
    code = "attestation-scolarite"

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        init_db()
        init_db()

    def setUp(self):
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        with connect() as db:
            db.execute("TRUNCATE auth_users CASCADE")
            for name, role in (("student", Role.STUDENT), ("other", Role.STUDENT),
                               ("agent", Role.STAFF), ("colleague", Role.STAFF), ("admin", Role.ADMIN)):
                token = secrets.token_urlsafe()
                uid, = db.execute(
                    "INSERT INTO auth_users(email, role, password_hash) VALUES (%s,%s,%s) RETURNING id",
                    (name + "@example.org", role.value, secrets.token_hex()),
                ).fetchone()
                db.execute(
                    "INSERT INTO auth_sessions VALUES (%s,%s,now() + interval '1 hour')",
                    (token_digest(token), uid),
                )
                setattr(self, name, {"Authorization": "Bearer " + token})
                setattr(self, name + "_id", uid)
            db.execute("INSERT INTO agent_request_permissions VALUES (%s,%s)", (self.agent_id, self.code))

    def call(self, method, path, headers, status=200, data=None):
        result = self.client.request(method, "/api/" + path, headers=headers, json=data)
        self.assertEqual(result.status_code, status, result.text)
        if result.content:
            return result.json()

    def race(self, path, headers, data, second=None):
        barrier = Barrier(2)

        def send(actor):
            barrier.wait(timeout=5)
            return self.client.post("/api/" + path, headers=actor, json=data).status_code

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(send, [headers, second or headers])), [200, 409])

    def submit(self):
        return self.call("POST", "requests", self.student, 201,
                         {"type_code": self.code, "description": "Pour mon inscription"})
