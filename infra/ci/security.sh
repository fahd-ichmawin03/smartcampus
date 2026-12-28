#!/usr/bin/env bash
set -eu
[[ $DOCKER_HOST == tcp://docker-ci:2375 ]]
mkdir -p evidence
failed=0
check() {
    name=$1
    shift
    if "$@" > "evidence/$name.txt" 2> "evidence/$name.err"; then
        echo "$name PASS"
    else
        rc=$?
        if [[ $rc == 42 ]]; then
            echo "$name FAIL - vulnérabilités"
        else
            echo "$name BLOCKED - erreur outil ou réseau ($rc)"
        fi
        failed=1
    fi
}
npm_check() {
    local id rc=0
    id=$(docker run -d -w /audit node:22-alpine sleep infinity) || return 2
    docker cp frontend/package-lock.json "$id:/audit/" || rc=2
    if [[ $rc == 0 ]]; then
        docker exec "$id" npm audit --audit-level=high --json > evidence/npm.json || rc=$?
    fi
    docker rm -f "$id" >/dev/null || return 2
    [[ $rc == 0 ]] && return 0
    python3 -c 'import json; v=json.load(open("evidence/npm.json"))["metadata"]["vulnerabilities"]; exit(42 if v["high"]+v["critical"] else 2)'
}
check npm npm_check
cache=$(docker volume create)
trap 'docker volume rm "$cache" >/dev/null' EXIT
for img in "$API_IMAGE" "$FRONTEND_IMAGE"; do
    check "trivy-${img/:/-}" docker run --rm -v "$cache:/root/.cache/trivy" --add-host docker-ci:host-gateway -e DOCKER_HOST \
        aquasec/trivy:0.69.3 image --image-src docker --scanners vuln --severity HIGH,CRITICAL \
        --exit-code 42 --no-progress --format json "$img"
done
exit "$failed"
