# Livraison contrôlée SmartCampus

GitHub → checkout du SHA → Python + PostgreSQL 17 isolé → Docker API + Node 22 (npm ci, tests du calendrier, Vite, Nginx) → Compose et Chromium → TP7 → npm audit et Trivy → approbation sur main → registre privé → staging.

## Reproduction

Utiliser un agent Linux éphémère avec Bash, Git, Python 3.13, venv et client Docker. Installer Pipeline, Git, Credentials Binding, Timestamper et Pipeline Input Step. Configurer un job Multibranch sur un agent **réservé aux changements revus** sans secrets de livraison pour les PR. Ne jamais exécuter une PR externe non vérifiée sur ce moteur. Le TP7 emploie des noms fixes, réserver un moteur docker-ci par exécuteur ou sérialiser tous les jobs qui le partagent. Ne jamais publier 2375. Prévoir de l’espace pour Chromium, les images et la base des vulnérabilités. Les téléchargements et un registre peuvent consommer du réseau et du stockage facturables.

Le Jenkinsfile historique reste sur main. Dans le job de validation, sélectionner la branche, PUBLISH et STAGING décochés. Comparer la révision affichée à la tête de PR. Contrôler les artefacts evidence/tests.json et ui.json (total, skipped, failed), portal.txt, release.txt (SHA et identifiants locaux) et rapports de scan. Un identifiant local est le digest de configuration de l’image. Les digests du registre sont enregistrés seulement après push.

Depuis une copie propre sur cet agent, sans fichier .env, lancer dans Bash

```bash
set -eu
export DOCKER_HOST=tcp://docker-ci:2375
export GIT_COMMIT=$(git rev-parse HEAD)
export API_IMAGE=smartcampus:${GIT_COMMIT:0:12} FRONTEND_IMAGE=smartcampus-frontend:${GIT_COMMIT:0:12}
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements-test.txt
bash infra/test-postgres.sh
bash infra/ci/images.sh
bash infra/ci/portal.sh
(cd infra/tp-ansible && bash ci.sh)
bash infra/ci/security.sh
```

La base PostgreSQL de tests et le projet Compose ont une durée limitée à chaque script. Le client Compose 27.5 est fourni par Docker CLI dans le réseau du démon distant. Les fichiers sont copiés sans monter le poste. Le navigateur utilise la boucle locale du conteneur Nginx. T01 à T06 utilisent la même API dans cette recette. Pour la preuve inter-répliques et la restauration suivre SCRUM-40 dans le README racine. La présence de secrets réels dans le workspace est interdite.

## Politique et livraison

Un échec ou test ignoré bloque la suite. npm audit couvre le lockfile, Trivy contrôle les dépendances système et applicatives des deux images. Toute alerte HIGH ou CRITICAL bloque, sans exception. Une panne de registre ou de téléchargement de la base bloque aussi, avec diagnostic distinct. Vérifier la connectivité et rejouer. Ne pas masquer les alertes. Un build interrompu brutalement peut laisser un projet orphelin. Vérifier les labels Compose et l’état du lab avant une intervention ciblée.

Pour publier, réserver un job de confiance à main avec paramètres par défaut désactivés. Définir REGISTRY (hôte privé et organisation, sans protocole) et sc-registry (identifiant et secret de robot limité au push de ces dépôts). Activer les tags immuables au registre. Pour STAGING, ajouter kubectl, STAGING_CONTEXT et sc-staging (fichier kubeconfig, compte de service restreint au namespace smartcampus-staging, lecture PVC et services/proxy, lecture des pods, get/watch/patch des deux déploiements). Préparer en amont les manifests k8s dans ce namespace dédié, le secret de base, les imagePullSecrets, trois répliques et un PVC Bound. Le pipeline met à jour les images sous approbation et conserve les commandes de migration existantes.

Avant approbation, valider les migrations rétrocompatibles, pg_dump et restauration hors ligne sur base vide. Le script refuse un contexte inattendu. Vérifier les deux rollouts, la sonde DB et le HTML. En échec, il réapplique les références antérieures et vérifie la santé, puis échoue. Pour une reprise manuelle utiliser kubectl --context CONTEXTE -n smartcampus-staging set image deployment/smartcampus api=IMAGE_PRECEDENTE et la même opération pour smartcampus-frontend, conteneur frontend, puis rollout status sur chaque déploiement. Ne jamais supprimer le PVC. La restauration SQL exige une décision DBA séparée. Aucun déploiement ni rollback réel n'est attesté sans cluster staging autorisé.
