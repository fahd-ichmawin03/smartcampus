# Mesures SmartCampus

Nginx → FastAPI → PostgreSQL. Prometheus interroge directement chaque instance sur le réseau privé. Grafana lit Prometheus. Le client HTTP reçoit X-Request-ID, généré par le serveur. Aucun identifiant externe n’est repris. Les métriques par méthode, gabarit FastAPI et classe de réponse excluent le corps, les paramètres et les URL brutes. Les 404 inconnues partagent unmatched. Les logs d'accès bruts sont désactivés pour les commandes du projet. Les événements de sécurité métier sont inchangés.

## Démarrage local dédié

Depuis la racine d’une copie propre, renseigner POSTGRES_PASSWORD et GRAFANA_PASSWORD hors dépôt, générés pour cet environnement uniquement. Réserver PORTAL_PORT et les ports locaux 19090 et 13000. Vérifier que le projet sc-observe est libre puis exécuter

```bash
export PORTAL_PORT=18082
export API_IMAGE=sc-observe-api:local FRONTEND_IMAGE=sc-observe-ui:local
docker compose -p sc-observe -f compose.yaml -f infra/monitor/compose.yaml up -d --build --wait
docker compose -p sc-observe -f compose.yaml -f infra/monitor/compose.yaml ps
```

Ouvrir http://127.0.0.1:13000/d/sc-api avec le compte admin local et son mot de passe éphémère. Vérifier /targets et /alerts sur http://127.0.0.1:19090. Le port Prometheus sans authentification est réservé au poste de confiance. Pour arrêter ce seul projet utiliser les mêmes options avec down sans suppression de volume. Le profil optionnel par fichier complémentaire utilise des montages locaux. Sur un moteur distant, provisionner ces fichiers sur le moteur ou via ConfigMap.

## Kubernetes de recette

Le déploiement conserve trois répliques. La sonde de démarrage laisse trois minutes aux migrations. GET /health/live est indépendant de PostgreSQL. GET /health/ready limite la connexion à 2 s et la requête à 1,5 s. /api/database-check reste disponible pour les clients historiques. Les métriques sont désactivées par défaut. Activer SC_METRICS=1 uniquement sur des API isolées, après restriction réseau au collecteur et aux clients internes autorisés. Ne jamais publier le port API directement. Le proxy frontend refuse /metrics.

```bash
kubectl --context minikube -n smartcampus-staging get pods -l app=smartcampus
kubectl --context minikube -n smartcampus-staging get endpointslices
kubectl --context minikube -n smartcampus-staging port-forward deployment/smartcampus 18081:8080
```

Avec un Prometheus déjà approuvé, découvrir les pods par le label app=smartcampus, port http, namespace de test seulement. Remplacer la découverte DNS Compose, charger alerts.yml et importer campus.json avec la source campus. Agréger les rates des compteurs et les buckets par le avant de calculer les quantiles. Une seule cible derrière un Service répartiteur ne suffit pas.

## Diagnostic

* ApiDown pendant une minute. Examiner la découverte, le réseau et /health/live.
* DatabaseUnavailable. Chercher les réponses 503 de readiness, puis vérifier PostgreSQL, ses connexions et le PVC.
* Errors au-dessus de 1 %. Regrouper par route et rechercher la corrélation dans les logs JSON.
* SlowReads. Vérifier p95, contention et index. Le seuil porte sur les GET et peut inclure les sondes.
* Restart. Le changement de process_start_time_seconds détecte une reprise sur une cible stable. Pour des pods remplacés, compléter avec kube-state-metrics. Aucune notification externe configurée.

## Contrôles

Depuis infra/monitor exécuter promtool test rules rules-test.yml. Les cinq alertes ont passé ce contrôle sur Prometheus v3.5.0 avec deux séries de latence. Les deux tests Python contrôlent les routes, le masquage, les identifiants et la séparation des sondes. La suite de 79 tests PostgreSQL est passée. La [capture Grafana du 28 décembre 2026](grafana.png) montre les six panneaux pendant un contrôle isolé avec des requêtes vers /health/ready sur la révision 198dd9b. La campagne k6 a été exécutée séparément.

Depuis la racine de l’agent CI, utiliser DOCKER_HOST=tcp://docker-ci:2375 et API_IMAGE pointant sur l’image testée puis bash infra/monitor/load.sh. La cible api est fixe, sur un réseau privé temporaire. Le compte étudiant synthétique est créé dans une base PostgreSQL 17 vide. Une session partagée, un GET profil, un GET administration interdit, puis une seconde de pause par itération. D’abord 1 utilisateur pendant 5 s puis 10 pendant 60 s. p95 des lectures < 500 ms, erreurs 5xx < 1 %, zéro contournement RBAC. Ce sont les critères locaux approuvés, sans engagement de service.

## PV du 28 décembre 2026

Sur le poste Windows 11 i5 16 Go, Docker CI, une instance API, PostgreSQL 17 et k6 1.2.3. Sources SCRUM-43 issues de f39dd25, avant commit du PV. Image API sha256:180e8d11a2cfc914ce3ebe50af6ba5d26de01ed1377b7bcaa1dec3d7d063341b. Résumés bruts dans k6.ndjson, dans l'ordre des essais.

| Utilisateurs | Requêtes avec login | req/s | p50 / p95 / p99 lecture en ms | 403 attendus | 5xx | Ruptures RBAC |
|---|---:|---:|---|---:|---:|---:|
| 1 | 11 | 1,87 | 21,01 / 28,97 / 30,55 | 5 | 0 | 0 |
| 10 | 1121 | 18,30 | 32,38 / 75,56 / 92,73 | 560 | 0 | 0 |

Seuils respectés pour ce scénario seulement. CPU et mémoire non échantillonnés. Les valeurs fails des métriques Rate personnalisées comptent les booléens faux, le taux d'erreurs est le champ rate. Les conteneurs de charge et le réseau ont été retirés.
