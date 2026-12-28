"""SCRUM-40. Run from the repository root with a locally loaded Minikube image."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import secrets
import socket
import subprocess
from threading import Barrier
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
CODE = "attestation-scolarite"


def trace(message):
    print(datetime.now(timezone.utc).isoformat(timespec="seconds"), message, flush=True)


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def http(port, path, token=None, body=None, expected=200, method=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    data = None if body is None else json.dumps(body).encode()
    request = Request(f"http://127.0.0.1:{port}/api/{path}", data=data, headers=headers, method=method)
    try:
        response = urlopen(request, timeout=15)
    except HTTPError as error:
        response = error
    with response:
        status = response.status
        payload = response.read()
    if expected is None:
        return status
    check(status == expected, f"{path}: HTTP {status}, attendu {expected}")
    return json.loads(payload) if payload else None


class Cluster:
    def __init__(self, namespace_prefix="scrum40"):
        self.namespace = namespace_prefix + "-" + secrets.token_hex(5)
        self.command = ["kubectl", "--context", "minikube", "-n", self.namespace]

    def kubectl(self, *args, stdin=None):
        result = subprocess.run(self.command + list(args), input=stdin, capture_output=True,
                                encoding="utf-8", timeout=240)
        if result.returncode:
            # Manifest input and command output can contain temporary credentials.
            raise RuntimeError(f"kubectl {args[0]} failed: {result.stderr[:500]}")
        return result.stdout.strip()

    def pods(self):
        items = json.loads(self.kubectl("get", "pods", "-l", "app=smartcampus", "-o", "json"))["items"]
        return sorted(p["metadata"]["name"] for p in items if not p["metadata"].get("deletionTimestamp")
                      and any(c["type"] == "Ready" and c["status"] == "True" for c in p["status"].get("conditions", [])))

    def deploy(self, image):
        secret = {"apiVersion": "v1", "kind": "Secret", "metadata": {"name": "smartcampus-secret"},
                  "stringData": {"POSTGRES_PASSWORD": secrets.token_urlsafe(32)}}
        self.kubectl("create", "-f", "-", stdin=json.dumps(secret))
        for name in ("configmap", "postgres", "service"):
            self.kubectl("create", "-f", str(ROOT / "k8s" / (name + ".yaml")))
        manifest = self.kubectl("set", "image", "--local", "-f", str(ROOT / "k8s/deployment.yaml"),
                                "api=" + image, "-o", "json")
        self.kubectl("create", "-f", "-", stdin=manifest)
        self.kubectl("rollout", "status", "deployment/smartcampus", "--timeout=180s")

    def sql(self, query, database="smartcampus"):
        return self.kubectl("exec", "-i", "deployment/smartcampus-postgres", "--", "psql", "-XAtq",
                            "-v", "ON_ERROR_STOP=1", "-U", "smartcampus", "-d", database, stdin=query)

    @contextmanager
    def forward(self, name, *, resource="pod", remote_port=8080):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        process = subprocess.Popen(self.command + ["port-forward", "--address=127.0.0.1", resource + "/" + name,
                                    f"{port}:{remote_port}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            deadline = time.monotonic() + 30
            while process.poll() is None and time.monotonic() < deadline:
                try:
                    if http(port, "database-check", expected=None) == 200:
                        break
                except (URLError, OSError):
                    pass
                time.sleep(.2)
            else:
                raise RuntimeError("Port-forward indisponible pour " + name)
            yield port
        finally:
            if process.poll() is None:
                process.terminate()
            process.wait(timeout=10)

    def restore(self):
        # The namespace, PostgreSQL instance and both databases belong to this run.
        self.kubectl("exec", "deployment/smartcampus-postgres", "--", "sh", "-ec",
                     "umask 077; trap 'rm -f /tmp/recette.dump' EXIT; "
                     "pg_dump -U smartcampus -Fc smartcampus -f /tmp/recette.dump; "
                     "createdb -U smartcampus recette_restore; "
                     "pg_restore -U smartcampus --single-transaction --exit-on-error "
                     "-d recette_restore /tmp/recette.dump")


def exercise(cluster, a, b, seed_local=None):
    password = secrets.token_urlsafe(24)
    seed = """
from backend.auth import hash_password, Role
from backend.database import connect
from sys import stdin
with connect() as db:
    digest = hash_password(stdin.read())
    for name, role in [('student', Role.STUDENT), ('other', Role.STUDENT), ('staff', Role.STAFF),
                       ('peer', Role.STAFF), ('inactive', Role.STUDENT)]:
        uid, = db.execute('INSERT INTO auth_users(email,role,password_hash,is_active) VALUES (%s,%s,%s,%s) RETURNING id',
                          (name+'@example.org', role.value, digest, name != 'inactive')).fetchone()
        if name == 'staff':
            db.execute('INSERT INTO agent_request_permissions VALUES (%s,%s)', (uid,'attestation-scolarite'))
"""
    if seed_local:
        seed_local(password)
    else:
        cluster.kubectl("exec", "-i", "deployment/smartcampus", "--", "python", "-c", seed, stdin=password)

    def login(name, port=a, secret=password, expected=200):
        return http(port, "login", body={"email": name + "@example.org", "password": secret}, expected=expected)

    student = login("student")["access_token"]
    wrong = secrets.token_urlsafe(24)
    alert_query = "SELECT count(*) FROM auth_security_events WHERE event_type='three_consecutive_login_failures'"
    for series in (1, 2):
        for i in range(4 if series == 1 else 3):
            refusal = login("student", (a, b)[i % 2], wrong, 401)
            check(int(cluster.sql(alert_query)) == series - int(i < 2), "Seuil F03 incorrect")
        login("student", b)
    for name in ("inactive", "unknown"):
        for _ in range(3):
            check(login(name, b, password, 401) == refusal, "Refus non générique")
    check(cluster.sql(alert_query) == "2", "Alerte pour un compte inconnu ou inactif")
    check(cluster.sql("SELECT count(*) FROM auth_sessions s JOIN auth_users u ON s.user_id=u.id "
                      "WHERE u.email <> 'student@example.org'") == "0", "Session inattendue")
    trace("T01 OK · deux séries, deux alertes F03 ; 401 générique")

    other = login("other")["access_token"]
    http(a, "logout", other, method="POST", expected=204)
    http(b, "me", other, expected=401)
    other = login("other")["access_token"]
    cluster.sql("UPDATE auth_sessions SET expires_at=now() WHERE user_id="
                "(SELECT id FROM auth_users WHERE email='other@example.org')")
    http(b, "me", other, expected=401)
    http(b, "admin/accounts", student, expected=403)
    other = login("other")["access_token"]
    trace("T02 OK · révocation 401, expiration 401, administration 403")

    staff = login("staff")["access_token"]
    peer = login("peer")["access_token"]
    profile = http(b, "me", student)
    check(profile["email"] == "student@example.org", "Profil différent")
    announcements = []
    for label in ("A", "B"):
        category = http(a, "announcements/categories", staff, {"label": label}, 201)["id"]
        body = {"title": label, "body": "Annonce de recette", "category_id": category, "audience": ["Étudiant"]}
        item = http(a, "announcements", staff, body, 201)["id"]
        http(b, f"announcements/{item}", peer, {**body, "version": 1}, 404, "PUT")
        http(b, f"announcements/{item}/publish", staff, {"version": 1})
        announcements.append(item)
        filtered = http(b, f"search/announcements?category={category}", student)
        check([r["id"] for r in filtered["items"]] == [item], "Filtre de catégorie incorrect")
    check([x["id"] for x in http(b, "announcements", student)] == announcements[::-1], "Ordre des annonces")
    check(http(b, "announcements", peer) == [], "Audience incorrecte")
    for item in announcements:
        http(a, f"announcements/{item}/archive", staff, {"version": 2})
    check(http(b, "announcements", student) == [], "Archive visible")
    trace("T03 OK · profil, publication, ordre, audience, auteur et archivage")

    payload = {"type_code": CODE, "description": "Dossier de recette"}
    http(a, "requests", student, {**payload, "description": ""}, 422)
    records = [http(a, "requests", student, payload, 201) for _ in range(2)]
    first, second = [f"requests/{r['id']}" for r in records]
    http(b, first, other, expected=404)
    http(b, "agent/" + first, peer, expected=404)
    action = "agent/" + first + "/actions"
    http(b, action, peer, {"action": "start", "version": 1}, 404)
    barrier = Barrier(2)

    def compete(port):
        barrier.wait(timeout=5)
        return http(port, action, staff, {"action": "start", "version": 1}, None)

    with ThreadPoolExecutor(2) as pool:
        check(sorted(pool.map(compete, (a, b))) == [200, 409], "Transition concurrente incorrecte")
    http(b, action, staff, {"action": "clarify", "version": 2, "comment": "Année ?"})
    http(a, first + "/reply", student, {"version": 3, "comment": "2026"})
    http(b, action, staff, {"action": "complete", "version": 4})
    http(a, action, staff, {"action": "complete", "version": 5}, 409)
    second_action = "agent/" + second + "/actions"
    http(a, second_action, staff, {"action": "start", "version": 1})
    http(b, second_action, staff, {"action": "reject", "version": 2, "comment": "Hors délai"})
    detail = http(b, first, student)
    history = detail["history"]
    expected_states = ["Soumise", "En cours", "En attente de précision", "En cours", "Complétée"]
    check([h["status"] for h in history] == expected_states, "Historique incomplet")
    check([h["comment"] for h in history] == [None, None, "Année ?", "2026", None], "Messages incorrects")
    staff_id = http(a, "me", staff)["id"]
    check([h["actor_id"] for h in history] == [profile["id"], staff_id, staff_id, profile["id"], staff_id],
          "Auteurs incorrects")
    dates = [datetime.fromisoformat(h["occurred_at"]) for h in history]
    check(dates == sorted(dates), "Dates incohérentes")
    rejected = http(b, second, student)["history"]
    check(rejected[-1]["status"] == "Rejetée" and rejected[-1]["comment"] == "Hors délai", "Rejet incorrect")
    check(len(http(a, "requests", student)) == 2, "Dépôt partiel")
    trace("T04/T05 OK · historiques 5 et 3 étapes ; course HTTP 200/409 ; accès croisés 404")

    inbox = http(b, "notifications", student)
    check(len(inbox) == 7 and len(http(a, "notifications", other)) == 2, "Notifications étudiants")
    check(len(http(a, "notifications", staff)) == 3 and not http(b, "notifications", peer), "Notifications agents")
    mark = f"notifications/{inbox[0]['id']}/read"
    http(a, mark, other, method="PUT", expected=404)
    http(b, mark, student, method="PUT", expected=204)
    check(http(a, "notifications/unread-count", student)["unread_count"] == 6, "Lecture non persistée")
    trace("T06 OK · notifications étudiants 7/2, agents 3/0 ; lecture croisée 404")
    return student, first, detail


def main(image):
    cluster = Cluster()
    cluster.kubectl("create", "namespace", cluster.namespace)
    trace("Namespace de recette " + cluster.namespace)
    try:
        cluster.deploy(image)
        pods = cluster.pods()
        check(len(pods) == 3, "Trois pods prêts requis")
        trace("Pods prêts " + ", ".join(pods))
        with ExitStack() as stack:
            a, b = [stack.enter_context(cluster.forward(pod)) for pod in pods[:2]]
            student, path, detail = exercise(cluster, a, b)
            cluster.kubectl("delete", "pod", pods[0], "--wait=false")
            check(http(b, path, student) == detail, "Perte du dossier sur le pod survivant")
            deadline = time.monotonic() + 120
            while time.monotonic() < deadline:
                current = cluster.pods()
                new = set(current) - set(pods)
                if len(current) == 3 and len(new) == 1:
                    break
                time.sleep(1)
            else:
                raise RuntimeError("Le pod de remplacement n’est pas prêt")
            replacement, = new
            with cluster.forward(replacement) as port:
                check(http(port, path, student) == detail, "Session ou historique perdu après remplacement")
            trace(f"Continuité OK · {pods[0]} supprimé, {replacement} prêt, session et historique relus")
        query = """SELECT json_agg(row_to_json(h) ORDER BY request_id, version) FROM request_history h"""
        original = json.loads(cluster.sql(query))
        check(len(original) == 8, "Historique source incomplet")
        cluster.restore()
        check(json.loads(cluster.sql(query, "recette_restore")) == original, "Historique restauré différent")
        trace("Restauration OK · pg_dump -Fc, pg_restore sur recette_restore, 8/8 lignes identiques")
    finally:
        cluster.kubectl("delete", "namespace", cluster.namespace, "--timeout=180s")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", required=True, help="Image SmartCampus déjà chargée dans Minikube")
    main(parser.parse_args().image)
