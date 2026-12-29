#!/usr/bin/env bash
set -euo pipefail
[[ ${DOCKER_HOST:-} == tcp://docker-ci:2375 ]] || exit 2
: "${API_IMAGE:?}" "${FRONTEND_IMAGE:?}"
mkdir -p evidence
project=sc$(python3 -c 'import secrets; print(secrets.token_hex(8))')
POSTGRES_PASSWORD=$(python3 -c 'import secrets; print(secrets.token_hex(24))')
export POSTGRES_PASSWORD
cli=$(docker run -d --add-host docker-ci:host-gateway -e DOCKER_HOST -e POSTGRES_PASSWORD \
    -e API_IMAGE -e FRONTEND_IMAGE -w /ci docker:27.5-cli sleep infinity)
compose() { docker exec "$cli" docker compose -p "$project" -f compose.yaml -f ci.yaml "$@"; }
browser=
cleanup() {
    rc=$?
    trap - EXIT
    if [[ -n $browser ]]; then docker rm -f "$browser" >/dev/null || rc=1; fi
    compose down --timeout 5 || rc=1
    docker rm -f "$cli" >/dev/null || rc=1
    exit "$rc"
}
trap cleanup EXIT
docker cp compose.yaml "$cli:/ci/compose.yaml"
docker cp infra/ci/compose.yaml "$cli:/ci/ci.yaml"
compose up -d --wait --wait-timeout 150 --no-build
front=$(compose ps -q frontend)
docker build -f infra/ci/browser.Dockerfile -t "sc-browser:${GIT_COMMIT:0:12}" .
browser=$(docker run -d --network "container:$front" --shm-size=512m \
    -e POSTGRES_HOST=db -e POSTGRES_DB=smartcampus -e POSTGRES_PORT=5432 \
    -e POSTGRES_USER=smartcampus -e POSTGRES_PASSWORD -e PYTHONPATH=/app:/app/tests:/app/tests/ui \
    "sc-browser:${GIT_COMMIT:0:12}" sleep infinity)
docker exec "$browser" mkdir -p frontend/dist
docker cp tests "$browser:/app/tests"
docker cp infra/ci "$browser:/app/ci"
docker cp "$front:/usr/share/nginx/html/." - | docker cp - "$browser:/app/frontend/dist"
docker exec "$browser" sh -ec 'export TEST_DATABASE_URL="postgresql://smartcampus:$POSTGRES_PASSWORD@db:5432/smartcampus"; python ci/suite.py tests/ui "*_browser.py"' || {
    docker cp "$browser:/app/evidence/ui.json" evidence/
    exit 1
}
docker cp "$browser:/app/evidence/ui.json" evidence/
docker exec "$browser" python ci/portal.py 2>/dev/null | tee evidence/portal.txt
