#!/usr/bin/env bash
set -euo pipefail
[[ $DOCKER_HOST == tcp://docker-ci:2375 && $GIT_COMMIT =~ ^[0-9a-f]{40}$ ]]
mkdir -p evidence
printf 'commit=%s\n' "$GIT_COMMIT" > evidence/release.txt
build() {
    local ref=$1 ctx=$2
    if docker image inspect "$ref" >/dev/null 2>&1; then
        test "$(docker inspect -f '{{index .Config.Labels "org.opencontainers.image.revision"}}' "$ref")" = "$GIT_COMMIT"
    else
        docker build --label "org.opencontainers.image.revision=$GIT_COMMIT" -t "$ref" "$ctx"
    fi
    printf '%s %s\n' "$ref" "$(docker image inspect -f '{{.Id}}' "$ref")" | tee -a evidence/release.txt
}
build "$API_IMAGE" .
build "$FRONTEND_IMAGE" frontend
