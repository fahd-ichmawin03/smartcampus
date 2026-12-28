#!/usr/bin/env bash
set -euo pipefail
[[ ${DOCKER_HOST:-} == tcp://docker-ci:2375 ]] || exit 2
source .venv/bin/activate
unset DATABASE_URL TEST_DATABASE_URL
mkdir -p evidence
POSTGRES_PASSWORD=$(python -c 'import secrets; print(secrets.token_hex(24))')
export POSTGRES_PASSWORD
db=$(docker run -d --rm -e POSTGRES_PASSWORD -p 5432 postgres:17)
trap 'docker stop -t 3 "$db" >/dev/null' EXIT
port=$(docker inspect -f '{{(index (index .NetworkSettings.Ports "5432/tcp") 0).HostPort}}' "$db")
for i in {1..60}; do
    if docker exec "$db" pg_isready -h 127.0.0.1 -U postgres >/dev/null; then break; fi
    sleep 1
done
export TEST_DATABASE_URL="postgresql://postgres:$POSTGRES_PASSWORD@docker-ci:$port/postgres"
python infra/ci/suite.py tests "test_*.py"
