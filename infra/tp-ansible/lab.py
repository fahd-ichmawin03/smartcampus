"""Orchestration locale du TP7. Aucun secret ne transite par Windows."""
from pathlib import Path
import json
import os
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
TF = ROOT / "terraform"
ANS = ROOT / "ansible"
PROOF = ROOT.parents[1] / "rapports" / "tp7-ansible"
LOG = PROOF / "logs"
LOG.mkdir(parents=True, exist_ok=True)
CTRL = "smartcampus-ansible-controller"
NET = "smartcampus-tp7"
HOSTS = ("web1", "web2")
os.environ.update(TF_INPUT="0", TF_IN_AUTOMATION="1", CHECKPOINT_DISABLE="1")
os.environ["PATH"] += os.pathsep + r"C:\Tools\Terraform"


def run(*args, log=None, stdin=None, allow=False, quiet=False):
    result = subprocess.run(args, cwd=TF, input=stdin, capture_output=True, encoding="utf-8", errors="replace")
    out = result.stdout.replace("\r", "")
    txt = out + result.stderr.replace("\r", "")
    if log:
        with (LOG / (log + ".txt")).open("a", encoding="utf8") as f:
            f.write("$ " + subprocess.list2cmdline(args) + "\n" + txt + f"\n[exit {result.returncode}]\n")
    if not quiet:
        print(txt[-900:], flush=True)
    if result.returncode and not allow:
        raise RuntimeError(f"{args[0]} {args[1]} : code {result.returncode}")
    return out


def inside(*args, **kwargs):
    return run("docker", "exec", "-i", CTRL, *args, **kwargs)


def check_plan(file, destroy=False):
    doc = json.loads(run("terraform", "show", "-json", file, quiet=True))
    target = {"docker_network.tp7": NET, "docker_image.noeud": "smartcampus-noeud:tp7",
              **{f'docker_container.web["{h}"]': h for h in HOSTS}}
    action = "delete" if destroy else "create"
    changes = {r["address"]: r["change"] for r in doc["resource_changes"]}
    if set(target) != set(changes):
        raise RuntimeError("Périmètre du plan inattendu")
    for key, name in target.items():
        item = changes[key]
        state = item["before" if destroy else "after"]
        if state["name"] != name or item["actions"] != [action]:
            raise RuntimeError("Action ou nom inattendu")
        if name in HOSTS:
            if any(port["ip"] != "127.0.0.1" for port in state["ports"]):
                raise RuntimeError("Port non local")
            if destroy:
                real = run("docker", "inspect", "-f", "{{.Id}}", name, quiet=True).strip()
                if real != state["id"] or state["image"] != changes["docker_image.noeud"]["before"]["image_id"]:
                    raise RuntimeError("Identité de conteneur incorrecte")
        print(key, name, action, flush=True)


def inventory(log):
    output = run("terraform", "output", "-raw", "inventaire", log=log)
    if not all(f"{h} ansible_host={h} ansible_port=22" in output for h in HOSTS):
        raise RuntimeError("Inventaire inattendu")
    ini = ANS / "inventaire" / "hosts.ini"
    ini.parent.mkdir(exist_ok=True)
    ini.write_text(output.strip()+"\n", encoding="utf8", newline="\n")
    networks = json.loads(run("docker", "inspect", "-f", "{{json .NetworkSettings.Networks}}", CTRL, quiet=True))
    if NET not in networks:
        run("docker", "network", "connect", NET, CTRL, log=log)
    keys = []
    for host in HOSTS:
        for _ in range(20):
            pub = run("docker", "exec", host, "cat", "/etc/ssh/ssh_host_ed25519_key.pub", quiet=True, allow=True)
            if pub.startswith("ssh-ed25519 "):
                break
            time.sleep(1)
        else:
            raise RuntimeError("Clé hôte absente")
        keys.append(host + " " + " ".join(pub.split()[:2]))
    inside("sh", "-ec", "umask 077; cat > /secrets/known_hosts; chmod 600 /secrets/known_hosts",
           stdin="\n".join(keys)+"\n")


def provision(rebuild=False):
    log = "21_reconstruction" if rebuild else "04_terraform_apply"
    if rebuild:
        run("terraform", "plan", "-no-color", "-out=tfplan-new", log=log)
    file = "tfplan-new" if rebuild else "tfplan"
    check_plan(file)
    run("terraform", "apply", "-no-color", file, log=log)
    run("docker", "ps", "--filter", "network="+NET, "--format",
        "table {{.Names}}\t{{.Status}}\t{{.Ports}}", log=log if rebuild else "05_serveurs_docker")
    inventory(log if rebuild else "07_inventaire_ansible")
    for host in HOSTS:
        inside("ssh", "-o", "StrictHostKeyChecking=yes", "-o", "UserKnownHostsFile=/secrets/known_hosts",
               "-i", "/secrets/id_ed25519", "deploy@"+host,
               "hostname; whoami; if command -v nginx; then exit 1; else echo 'Nginx absent'; fi",
               log=log if rebuild else "06_connexion_ssh")
    inside("ansible-inventory", "--graph", log=log if rebuild else "07_inventaire_ansible")
    inside("ansible", "all", "-m", "ping", log=log if rebuild else "08_ansible_ping")
    inside("ansible", "web", "-m", "command", "-a", "cat /etc/os-release", log=log if rebuild else "08b_ubuntu")


def destroy():
    check_plan("tfplan-destroy", True)
    run("docker", "network", "disconnect", NET, CTRL, log="21a_destruction")
    run("terraform", "apply", "-no-color", "tfplan-destroy", log="21a_destruction")
    if run("terraform", "state", "list", log="21a_destruction").strip():
        raise RuntimeError("État non vide")


if __name__ == "__main__":
    command = sys.argv[1]
    if command == "inventory":
        inventory("inventaire")
    elif command == "destroy":
        destroy()
    elif command in ("create", "rebuild"):
        provision(command == "rebuild")
    elif command == "check":
        check_plan("tfplan")
    elif command == "preview-destroy":
        run("terraform", "plan", "-no-color", "-destroy", "-out=tfplan-destroy", log="21a_plan_destruction")
        check_plan("tfplan-destroy", True)
    else:
        raise SystemExit("Commande inconnue")
