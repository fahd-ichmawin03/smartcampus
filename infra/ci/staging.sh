#!/usr/bin/env bash
set -euo pipefail
# Préconditions : déploiements, PVC, secrets de lecture et sauvegarde validés par l'équipe.
: "${KUBECONFIG:?}" "${STAGING_CONTEXT:?}" "${REGISTRY:?}" "${GIT_COMMIT:?}"
ns=smartcampus-staging
k() { kubectl --context "$STAGING_CONTEXT" -n "$ns" --request-timeout=130s "$@"; }
test "$(kubectl config current-context)" = "$STAGING_CONTEXT"
test "$(k get deployment smartcampus -o jsonpath='{.spec.replicas}')" = 3
test "$(k get pvc smartcampus-postgres-data -o jsonpath='{.status.phase}')" = Bound
api=$(k get deploy smartcampus -o jsonpath='{.spec.template.spec.containers[0].image}')
web=$(k get deploy smartcampus-frontend -o jsonpath='{.spec.template.spec.containers[0].image}')
test -n "$api" && test -n "$web" || exit 1
ready() {
    k rollout status deploy/smartcampus --timeout=120s &&
    k rollout status deploy/smartcampus-frontend --timeout=120s &&
    k get --raw "/api/v1/namespaces/$ns/services/smartcampus-frontend:80/proxy/api/database-check" | grep -q '"success"' &&
    k get --raw "/api/v1/namespaces/$ns/services/smartcampus-frontend:80/proxy/" | grep -q 'id="root"'
}
ready
rollback() {
    trap - ERR
    set +e
    k get deploy,pods -o name > evidence/diagnostic.txt
    k set image deployment/smartcampus api="$api"
    k set image deployment/smartcampus-frontend frontend="$web"
    if ready; then echo 'Santé rétablie'; else echo 'Intervention opérateur requise'; fi
    exit 1
}
trap rollback ERR
k set image deployment/smartcampus api="$REGISTRY/$API_IMAGE"
k set image deployment/smartcampus-frontend frontend="$REGISTRY/$FRONTEND_IMAGE"
ready || rollback
