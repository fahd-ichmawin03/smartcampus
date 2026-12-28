"""Deploy the portal in a disposable Minikube namespace and verify a frontend rollback."""
import argparse
import json
import secrets

from acceptance_cluster import Cluster, ROOT, check, trace
from ui.portal_smoke import smoke

FRONTEND = "deployment/smartcampus-frontend"
DATABASE = "deployment/smartcampus-postgres"


def run(api_image, frontend_image):
    cluster = Cluster("scrum41")
    cluster.kubectl("create", "namespace", cluster.namespace)
    trace("Namespace de recette " + cluster.namespace)
    try:
        cluster.deploy(api_image)
        check(len(cluster.pods()) == 3, "Trois répliques API prêtes attendues")
        cluster.kubectl("create", "-f", str(ROOT / "k8s/frontend.yaml"))
        cluster.kubectl("set", "image", FRONTEND, "frontend=" + frontend_image)
        cluster.kubectl("rollout", "status", FRONTEND, "--timeout=180s")

        email = "smoke@example.org"
        password = secrets.token_urlsafe(24)
        seed = ("from sys import stdin; from backend.auth import hash_password; from backend.database import connect; "
                "db=connect(); db.execute('INSERT INTO auth_users(email,password_hash) VALUES (%s,%s)', "
                "('smoke@example.org',hash_password(stdin.read().strip()))); db.commit(); db.close()")
        cluster.kubectl("exec", "-i", "deployment/smartcampus", "--", "python", "-c", seed, stdin=password)
        with cluster.forward("smartcampus-frontend", resource="service", remote_port=80) as port:
            smoke(f"http://127.0.0.1:{port}", email, password)
        trace("Portail, navigation et profil OK sur le service frontend")

        # A failing upstream must keep the previous replica serving throughout an update.
        initial = json.loads(cluster.kubectl("get", FRONTEND, "-o", "json"))["spec"]["template"]["spec"]
        cluster.kubectl("set", "env", FRONTEND, "API_UPSTREAM=127.0.0.1:1")
        generation = cluster.kubectl("get", FRONTEND, "-o", "jsonpath={.metadata.generation}")
        cluster.kubectl("wait", "--for=jsonpath={.status.observedGeneration}=" + generation,
                        FRONTEND, "--timeout=90s")
        cluster.kubectl("wait", "--for=jsonpath={.status.updatedReplicas}=1", FRONTEND, "--timeout=90s")
        with cluster.forward("smartcampus-frontend", resource="service", remote_port=80) as port:
            smoke(f"http://127.0.0.1:{port}", email, password)
        cluster.kubectl("rollout", "undo", FRONTEND)
        cluster.kubectl("rollout", "status", FRONTEND, "--timeout=180s")
        restored = json.loads(cluster.kubectl("get", FRONTEND, "-o", "json"))["spec"]["template"]["spec"]
        check(initial == restored, "La configuration précédente du frontend doit être restaurée")
        trace("Rollback OK, configuration de la révision précédente restaurée")

        claim = "pvc/smartcampus-postgres-data"
        volume = cluster.kubectl("get", claim, "-o", "jsonpath={.spec.volumeName}")
        check(bool(volume), "Volume PostgreSQL non lié")
        cluster.kubectl("rollout", "restart", DATABASE)
        cluster.kubectl("rollout", "status", DATABASE, "--timeout=180s")
        check(cluster.kubectl("get", claim, "-o", "jsonpath={.spec.volumeName}") == volume, "Volume différent")
        cluster.kubectl("rollout", "status", FRONTEND, "--timeout=180s")
        with cluster.forward("smartcampus-frontend", resource="service", remote_port=80) as port:
            smoke(f"http://127.0.0.1:{port}", email, password)
        trace("Compte et profil relus après remplacement du pod PostgreSQL sur le même volume")
    finally:
        cluster.kubectl("delete", "namespace", cluster.namespace, "--timeout=180s")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-image", required=True)
    parser.add_argument("--frontend-image", required=True)
    args = parser.parse_args()
    run(args.api_image, args.frontend_image)
