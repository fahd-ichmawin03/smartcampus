#!/usr/bin/env bash
# Exécuter depuis infra/tp-ansible sur le moteur Docker dédié à Jenkins.
set -euo pipefail
[[ ${DOCKER_HOST:-} == tcp://docker-ci:2375 ]] || exit 2
docker info >/dev/null
for name in web1 web2 smartcampus-tp7 smartcampus-noeud:tp7; do
    if docker inspect "$name" >/dev/null 2>&1; then
        echo "Ressource déjà présente sur Docker CI : $name" >&2
        exit 1
    fi
done

tmp=$(mktemp -d)
ctl=
runner=
tf() { docker exec "$runner" terraform "$@"; }
ans() { docker exec "$ctl" "$@"; }
cleanup() {
    status=$?
    trap - EXIT
    set +e
    if [[ -n $ctl ]]; then docker rm -f "$ctl" >/dev/null || status=1; fi
    if [[ -n $runner ]]; then
        if docker exec "$runner" test -s terraform.tfstate && ! tf destroy -auto-approve -no-color; then
            echo "Nettoyage incomplet. État conservé dans le conteneur $runner" >&2
            status=1
        else
            docker rm -f "$runner" >/dev/null || status=1
        fi
    fi
    rm -rf -- "$tmp"
    exit "$status"
}
trap cleanup EXIT
docker build -t tp7-controller:ci controller
ctl=$(docker run -d --tmpfs /secrets:mode=0700 tp7-controller:ci)
for i in {1..30}; do
    ans test -s /secrets/vault-pass && break
    sleep 1
done
ans test -s /secrets/vault-pass
mkdir -p "$tmp/noeud"
cp terraform/{main.tf,outputs.tf,hosts.tftpl,.terraform.lock.hcl} "$tmp/"
cp terraform/noeud/{Dockerfile,.dockerignore} "$tmp/noeud/"
ans cat /secrets/id_ed25519.pub > "$tmp/noeud/cle.pub"
cat > "$tmp/ci_override.tf" <<'HCL'
provider "docker" {
  host = "tcp://docker-ci:2375"
}
HCL
runner=$(docker run -d -w /tp7 --add-host docker-ci:host-gateway -e TF_INPUT=0 \
    -e CHECKPOINT_DISABLE=1 --entrypoint sh hashicorp/terraform:1.14.3 -c 'sleep infinity')
docker cp "$tmp/." "$runner:/tp7"
tf fmt -check
tf init -input=false -no-color
tf validate -no-color
tf plan -no-color -out=tfplan
tf apply -no-color tfplan
tf output -raw inventaire > "$tmp/hosts.ini"
docker network connect smartcampus-tp7 "$ctl"
ans mkdir -p inventaire group_vars/web
docker cp "$tmp/hosts.ini" "$ctl:/work/ansible/inventaire/hosts.ini"
for path in ansible.cfg .ansible-lint site.yml roles group_vars/web/vars.yml; do
    docker cp "ansible/$path" "$ctl:/work/ansible/$path"
done
grep -q '^\$ANSIBLE_VAULT;' ansible/group_vars/web/vault.yml
ans bash -euo pipefail -c 'python3 -c "import secrets; print(\"db_password: \" + secrets.token_hex(24))" | ansible-vault encrypt --output group_vars/web/vault.yml'
for h in web1 web2; do
    for i in {1..30}; do
        docker exec "$h" test -s /etc/ssh/ssh_host_ed25519_key.pub && break
        sleep 1
    done
    key=$(docker exec "$h" cat /etc/ssh/ssh_host_ed25519_key.pub)
    printf '%s %s\n' "$h" "$key" >> "$tmp/known_hosts"
done
docker exec -i "$ctl" sh -c 'umask 077; cat > /secrets/known_hosts' < "$tmp/known_hosts"
ans ansible-inventory --graph
ans ansible all -m ping
ans ansible-playbook site.yml --syntax-check
ans ansible-lint site.yml
ans ansible-playbook site.yml
ans ansible-playbook site.yml | tee "$tmp/recap"
for h in web1 web2; do
    grep -Eq "^$h +: .*changed=0 +unreachable=0 +failed=0" "$tmp/recap"
    ans curl -fsSI "http://$h/" | grep -F "X-Serveur: $h"
    ans curl -fsS "http://$h/" | grep -Fq "<strong>$h</strong>"
    test "$(docker exec "$h" stat -c '%a %U' /etc/smartcampus/app.env)" = '600 root'
done
tf plan -no-color -detailed-exitcode
