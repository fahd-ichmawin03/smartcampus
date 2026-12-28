"""Exclusivement sur la base vierge du projet Compose CI."""
import os
import secrets
from backend.auth import hash_password, Role
from backend.database import connect
from acceptance_cluster import exercise
from portal_smoke import smoke


class Database:
    def sql(self, statement):
        with connect() as db:
            cur = db.execute(statement)
            if cur.description:
                return str(cur.fetchone()[0])


def seed(password):
    with connect() as db:
        digest = hash_password(password)
        for name, role in (("student", Role.STUDENT), ("other", Role.STUDENT),
                           ("staff", Role.STAFF), ("peer", Role.STAFF), ("inactive", Role.STUDENT)):
            uid, = db.execute("INSERT INTO auth_users(email,role,password_hash,is_active) "
                              "VALUES (%s,%s,%s,%s) RETURNING id",
                              (name+"@example.org", role.value, digest, name != "inactive")).fetchone()
            if name == "staff":
                db.execute("INSERT INTO agent_request_permissions VALUES (%s,%s)",
                           (uid, "attestation-scolarite"))


if os.environ.get("POSTGRES_HOST") != "db" or os.getenv("DATABASE_URL"):
    raise SystemExit("Base isolée requise")
# Une seule API dans Compose, la variante Kubernetes contrôle les répliques distinctes.
exercise(Database(), 8080, 8080, seed_local=seed)
password = secrets.token_urlsafe(24)
email = "browser@example.invalid"
with connect() as db:
    db.execute("INSERT INTO auth_users(email,role,password_hash) VALUES (%s,%s,%s)",
               (email, Role.STUDENT.value, hash_password(password)))
smoke("http://127.0.0.1:8080", email, password)
print("OK - profil Chromium via Nginx")
