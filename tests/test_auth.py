import os
import secrets
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import psycopg
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.conninfo import make_conninfo

from backend.auth import (
    INVALID_CREDENTIALS, SESSION_SECONDS, hash_password, password_matches, require_admin, router,
)
from backend.database import DatabaseNotConfigured, connect
from backend.main import app
from backend.manage_auth import init_db, main as manage_auth


admin_test_app = FastAPI()


@admin_test_app.get("/admin", dependencies=[Depends(require_admin)])
def admin_operation():
    return {"ok": True}


class AuthTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def test_password_hashes_are_salted(self):
        password = secrets.token_urlsafe()
        first = hash_password(password)
        second = hash_password(password)
        self.assertNotEqual(first, second)
        self.assertTrue(password_matches(password, first))
        self.assertFalse(password_matches(secrets.token_urlsafe(), first))

    def test_invalid_body_and_missing_token(self):
        self.assertEqual(self.client.post("/api/login", json={"email": "test@example.org"}).status_code, 422)
        invalid_password = secrets.token_urlsafe() * 30
        response = self.client.post("/api/login", json={"email": "test@example.org", "password": invalid_password})
        self.assertEqual(response.status_code, 422)
        self.assertNotIn(invalid_password, response.text)
        self.assertEqual(self.client.get("/api/me").status_code, 401)
        self.assertEqual(self.client.post("/api/logout").status_code, 401)

    def test_admin_requires_session(self):
        with TestClient(admin_test_app) as client:
            self.assertEqual(client.get("/admin").status_code, 401)

    def test_database_errors(self):
        payload = {"email": "test@example.org", "password": secrets.token_urlsafe()}
        for error in (DatabaseNotConfigured, psycopg.OperationalError):
            with (
                self.subTest(error=error),
                patch("backend.auth.connect", side_effect=error),
                patch("backend.main.connect", side_effect=error),
            ):
                self.assertEqual(self.client.post("/api/login", json=payload).status_code, 503)
                headers = {"Authorization": "Bearer test-token"}
                self.assertEqual(self.client.get("/api/me", headers=headers).status_code, 503)
                self.assertEqual(self.client.post("/api/logout", headers=headers).status_code, 503)
                self.assertEqual(self.client.get("/api/database-check").status_code, 503)


@unittest.skipUnless(os.getenv("TEST_DATABASE_URL"), "TEST_DATABASE_URL requis")
class IsolatedPostgresTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        url = os.environ["TEST_DATABASE_URL"]
        schema = f"auth_test_{secrets.token_hex(8)}"

        def change_schema(statement):
            with psycopg.connect(url, connect_timeout=5) as db:
                db.execute(sql.SQL(statement).format(sql.Identifier(schema)))

        change_schema("CREATE SCHEMA {}")
        cls.addClassCleanup(change_schema, "DROP SCHEMA {} CASCADE")
        test_url = make_conninfo(url, options=f"-c search_path={schema}")
        env = patch.dict(os.environ, DATABASE_URL=test_url)
        env.start()
        cls.addClassCleanup(env.stop)


class MigrationTests(IsolatedPostgresTests):
    def test_existing_user_can_login_after_migration(self):
        email = "existing@example.org"
        password = secrets.token_urlsafe()
        digest = hash_password(password)
        with connect() as db:
            db.execute("""CREATE TABLE auth_users (
                id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                email text NOT NULL UNIQUE, password_hash text NOT NULL,
                is_active boolean NOT NULL DEFAULT true)""")
            user_id, = db.execute(
                "INSERT INTO auth_users (email, password_hash) VALUES (%s, %s) RETURNING id",
                (email, digest),
            ).fetchone()
        init_db()
        init_db()
        with connect() as db:
            self.assertEqual(
                db.execute("SELECT id, password_hash, role FROM auth_users").fetchall(),
                [(user_id, digest, "Étudiant")],
            )
        with TestClient(app) as client:
            response = client.post("/api/login", json={"email": email, "password": password})
            self.assertEqual(response.status_code, 200, response.text)


class PostgresAuthTests(IsolatedPostgresTests):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        init_db()

    def setUp(self):
        self.email = f"{secrets.token_hex(8)}@example.org"
        self.password = secrets.token_urlsafe()
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        with connect() as db:
            db.execute(
                "INSERT INTO auth_users (email, password_hash) VALUES (%s, %s)",
                (self.email, hash_password(self.password)),
            )

    def login(self, password=None, email=None):
        return self.client.post(
            "/api/login", json={"email": email or self.email, "password": password or self.password}
        )

    def test_valid_login_and_logout_across_clients(self):
        login = self.login(email=f" {self.email.upper()} ")
        self.assertEqual(login.status_code, 200, login.text)
        self.assertEqual(login.json()["expires_in"], SESSION_SECONDS)
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        other_app = FastAPI()
        other_app.include_router(router)
        with TestClient(other_app) as other_client:
            self.assertEqual(other_client.get("/api/me", headers=headers).json()["email"], self.email)
            logout = other_client.post("/api/logout", headers=headers)
        self.assertEqual(logout.status_code, 204)
        self.assertEqual(logout.content, b"")
        self.assertEqual(self.client.get("/api/me", headers=headers).status_code, 401)
        self.assertEqual(self.client.post("/api/logout", headers=headers).status_code, 204)

    def test_profile_returns_current_account_and_requires_valid_session(self):
        with connect() as db:
            user_id, = db.execute(
                "UPDATE auth_users SET role = 'Agent administratif' WHERE email = %s RETURNING id",
                (self.email,),
            ).fetchone()
        token = self.login().json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        profile = self.client.get("/api/me", headers=headers)
        self.assertEqual(profile.status_code, 200, profile.text)
        self.assertEqual(profile.json(), {
            "id": user_id, "email": self.email, "role": "Agent administratif",
        })
        self.assertEqual(profile.headers["Cache-Control"], "no-store")
        self.assertEqual(self.client.get("/api/me").status_code, 401)
        self.assertEqual(self.client.post("/api/logout", headers=headers).status_code, 204)
        self.assertEqual(self.client.get("/api/me", headers=headers).status_code, 401)

    def test_three_consecutive_failures_and_reset(self):
        wrong = secrets.token_urlsafe()

        def assert_events(expected):
            with connect() as db:
                rows = db.execute(
                    "SELECT event_type FROM auth_security_events WHERE email = %s", (self.email,)
                ).fetchall()
            self.assertEqual(rows, [("three_consecutive_login_failures",)] * expected)

        self.assertEqual(self.login(wrong).json()["detail"], INVALID_CREDENTIALS)
        self.assertEqual(self.login(wrong).status_code, 401)
        assert_events(0)
        self.assertEqual(self.login().status_code, 200)
        with ThreadPoolExecutor(max_workers=3) as pool:
            responses = list(pool.map(self.login, [wrong] * 3))
        self.assertEqual([response.status_code for response in responses], [401] * 3)
        assert_events(1)
        self.assertEqual(self.login(wrong).status_code, 401)
        assert_events(1)

    def test_expired_session_and_inactive_or_unknown_account(self):
        token = self.login().json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        with connect() as db:
            db.execute(
                """UPDATE auth_sessions SET expires_at = now()
                   WHERE user_id = (SELECT id FROM auth_users WHERE email = %s)""",
                (self.email,),
            )
        self.assertEqual(self.client.get("/api/me", headers=headers).status_code, 401)

        active_token = self.login().json()["access_token"]
        with connect() as db:
            db.execute("UPDATE auth_users SET is_active = false WHERE email = %s", (self.email,))
        self.assertEqual(
            self.client.get("/api/me", headers={"Authorization": f"Bearer {active_token}"}).status_code,
            401,
        )
        for email in (self.email, "unknown@example.org"):
            response = self.login(email=email)
            self.assertEqual(response.status_code, 401)
            self.assertEqual(response.json()["detail"], INVALID_CREDENTIALS)

    def test_database_check_is_preserved(self):
        response = self.client.get("/api/database-check")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "success")
        self.assertTrue(response.json()["database"])

    def test_admin_checks_current_database_role(self):
        headers = {"Authorization": f"Bearer {self.login().json()['access_token']}"}
        with TestClient(admin_test_app) as client:
            self.assertEqual(client.get("/admin", headers={"Authorization": "Bearer invalid"}).status_code, 401)
            for role, expected in (("Administrateur", 200), ("Agent administratif", 403), ("Étudiant", 403)):
                with self.subTest(role=role):
                    with connect() as db:
                        db.execute("UPDATE auth_users SET role = %s WHERE email = %s", (role, self.email))
                    self.assertEqual(self.client.get("/api/me", headers=headers).json()["role"], role)
                    self.assertEqual(client.get("/admin?role=Administrateur", headers=headers).status_code, expected)
            with connect() as db:
                db.execute("UPDATE auth_users SET is_active = false WHERE email = %s", (self.email,))
            self.assertEqual(client.get("/admin", headers=headers).status_code, 401)
            with connect() as db:
                db.execute("UPDATE auth_users SET is_active = true WHERE email = %s", (self.email,))
                db.execute("""UPDATE auth_sessions SET expires_at = now()
                              WHERE user_id = (SELECT id FROM auth_users WHERE email = %s)""", (self.email,))
            self.assertEqual(client.get("/admin", headers=headers).status_code, 401)

    def test_admin_account_lifecycle(self):
        base = "/api/admin/accounts"
        email = f"{secrets.token_hex(8)}@example.org"
        data = {"email": email, "password": self.password, "role": "Étudiant"}
        def session(email):
            return {"Authorization": "Bearer " + self.login(email=email).json()["access_token"]}

        admin = session(self.email)
        self.assertEqual(self.client.post(base, json=data, headers=admin).status_code, 403)
        self.assertEqual(self.client.get(base).status_code, 401)
        with connect() as db:
            db.execute("UPDATE auth_users SET role = 'Administrateur' WHERE email = %s", (self.email,))
        created = self.client.post(base, json=data, headers=admin)
        self.assertEqual(created.status_code, 201, created.text)
        path = f"{base}/{created.json()['id']}"
        duplicate = self.client.post(base, json=dict(data, email="  " + email.upper() + " "), headers=admin)
        self.assertEqual(duplicate.status_code, 409)
        self.assertIn(email, [u["email"] for u in self.client.get(base, headers=admin).json()])
        invalid = self.client.post(base, json=dict(data, role="inconnu"), headers=admin)
        self.assertEqual(invalid.status_code, 422)
        self.assertNotIn(self.password, invalid.text)
        for role, active in [("Agent administratif", True), ("Agent administratif", False)]:
            sessions = [session(email), session(email)]
            update = {"role": role, "is_active": active}
            self.assertEqual(self.client.put(path, headers=sessions[0], json=update).status_code, 403)
            self.assertEqual(self.client.put(path, headers=admin, json=update).status_code, 204)
            for headers in sessions:
                self.assertEqual(self.client.get("/api/me", headers=headers).status_code, 401)
        self.assertEqual(self.login(email=email).status_code, 401)
        self.assertEqual(self.client.put(path, headers=admin, json=dict(update, is_active=True)).status_code, 204)
        self.assertEqual(self.login(email=email).status_code, 200)
        self.assertEqual(self.client.get("/api/me", headers=sessions[0]).status_code, 401)

    def test_admin_manages_permissions_by_request_type(self):
        code = "attestation-scolarite"
        with connect() as db:
            agent_id, = db.execute(
                """INSERT INTO auth_users (email, password_hash, role)
                   VALUES (%s, %s, 'Agent administratif') RETURNING id""",
                (f"{secrets.token_hex(8)}@example.org", hash_password(self.password)),
            ).fetchone()
        headers = {"Authorization": "Bearer " + self.login().json()["access_token"]}
        base = f"/api/admin/accounts/{agent_id}"
        path = f"{base}/request-permissions/{code}"
        self.assertEqual(self.client.put(path, json={"enabled": True}).status_code, 401)
        self.assertEqual(self.client.put(path, headers=headers, json={"enabled": True}).status_code, 403)
        with connect() as db:
            db.execute("UPDATE auth_users SET role = 'Administrateur' WHERE email = %s", (self.email,))

        types = self.client.get("/api/admin/request-types", headers=headers)
        self.assertEqual(types.status_code, 200, types.text)
        self.assertIn({"code": code, "label": "Attestation de scolarité"}, types.json())

        def check_permissions(expected):
            accounts = self.client.get("/api/admin/accounts", headers=headers).json()
            agent = next(account for account in accounts if account["id"] == agent_id)
            self.assertEqual(agent["request_permissions"], expected)

        for enabled in (True, True, False, False, True):
            response = self.client.put(path, headers=headers, json={"enabled": enabled})
            self.assertEqual(response.status_code, 204, response.text)
            check_permissions([code] if enabled else [])

        invalid = self.client.put(base + "/request-permissions/inconnu", headers=headers, json={"enabled": True})
        self.assertEqual(invalid.status_code, 404)
        self.assertEqual(self.client.put(path, headers=headers, json={"enabled": "true"}).status_code, 422)
        update = self.client.put(base, headers=headers, json={"role": "Étudiant", "is_active": True})
        self.assertEqual(update.status_code, 204)
        check_permissions([])
        self.assertEqual(self.client.put(path, headers=headers, json={"enabled": True}).status_code, 409)

    def test_database_rejects_invalid_role(self):
        for role, error in (("Inconnu", psycopg.errors.CheckViolation), (None, psycopg.errors.NotNullViolation)):
            with self.subTest(role=role), self.assertRaises(error), connect() as db:
                db.execute("UPDATE auth_users SET role = %s WHERE email = %s", (role, self.email))

    def test_create_user_with_role(self):
        email = f"{secrets.token_hex(8)}@example.org"
        with (
            patch.object(sys, "argv", ["manage_auth", "create-user", email, "--role", "Agent administratif"]),
            patch("backend.manage_auth.getpass", return_value=self.password),
        ):
            manage_auth()
        with connect() as db:
            self.assertEqual(db.execute("SELECT role FROM auth_users WHERE email = %s", (email,)).fetchone(),
                             ("Agent administratif",))

    def test_create_user_command(self):
        email = f"{secrets.token_hex(8)}@example.org"
        with (
            patch.object(sys, "argv", ["manage_auth", "create-user", email.upper()]),
            patch("backend.manage_auth.getpass", return_value=self.password),
        ):
            manage_auth()
            with self.assertRaises(SystemExit) as duplicate:
                manage_auth()
        self.assertEqual(duplicate.exception.code, 1)
        self.assertEqual(self.login(email=email).status_code, 200)
        with connect() as db:
            self.assertEqual(db.execute("SELECT role FROM auth_users WHERE email = %s", (email,)).fetchone(),
                             ("Étudiant",))
