#!/usr/bin/env bash
set -euo pipefail
[[ $DOCKER_HOST == tcp://docker-ci:2375 ]]
: "${API_IMAGE:?}"
export POSTGRES_PASSWORD=$(python3 -c 'import secrets;print(secrets.token_hex(24))')
export LOAD_PASS=$(python3 -c 'import secrets;print(secrets.token_hex(24))')
net=$(docker network create "sc-bench-$(python3 -c 'import uuid;print(uuid.uuid4().hex)')")
db=
api=
cleanup() {
    if [[ -n $api ]]; then docker rm -f "$api" >/dev/null; fi
    if [[ -n $db ]]; then docker rm -f "$db" >/dev/null; fi
    docker network rm "$net" >/dev/null
}
trap cleanup EXIT
db=$(docker run -d --network "$net" --network-alias db --tmpfs /var/lib/postgresql/data -e POSTGRES_PASSWORD postgres:17)
for i in {1..60}; do
    if docker exec "$db" pg_isready -h 127.0.0.1 -U postgres >/dev/null; then break; fi
    sleep 1
done
api=$(docker run -d --network "$net" --network-alias api -e POSTGRES_PASSWORD -e POSTGRES_USER=postgres \
    -e POSTGRES_DB=postgres -e POSTGRES_PORT=5432 -e POSTGRES_HOST=db -e SC_METRICS=1 \
    "$API_IMAGE" sh -ec 'python -m backend.manage_auth init-db && exec uvicorn backend.main:app --host 0.0.0.0 --port 8080 --no-access-log')
for i in {1..45}; do
    if docker exec "$api" python -c 'from urllib.request import urlopen;urlopen("http://localhost:8080/health/ready")' 2>/dev/null; then break; fi
    sleep 1
done
docker exec -i -e LOAD_PASS "$api" python - <<'PY'
import os
from backend.auth import Role, hash_password
from backend.database import connect
with connect() as db:
    db.execute("INSERT INTO auth_users(email,password_hash,role) VALUES (%s,%s,%s)",
               ("load@example.invalid",hash_password(os.environ["LOAD_PASS"]),Role.STUDENT.value))
PY
for mode in one ten; do
    docker run --rm -i --network "$net" -e LOAD_PASS -e MODE="$mode" grafana/k6:1.2.3 run -q - < infra/monitor/load.js
done
