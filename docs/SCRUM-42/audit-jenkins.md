# SCRUM-42 · Audit du 28 décembre 2026

| Vérification | [SmartCampus-Pipeline nº 13](http://localhost:8081/job/SmartCampus-Pipeline/13/) | Référence GitHub récupérée le 28 décembre |
|---|---|---|
| SHA | 24f0591ed15074cecdd9f95fb40e8f835a609a28 (PR 20) | f5344a17a60d74d5bebb241c66c3ab45c18cc594 (PR 25), douze commits plus loin |
| Date UTC | 27 décembre 17 h 08 min 33 s | 28 décembre 11 h 56 min 33 s |
| Origine | Lancement manuel, branche main | Dernier main lors de l’audit |
| Étapes | Installation Python, tests, image API et TP7 | Jenkinsfile identique, sources différentes |
| Résultat | SUCCESS, 185,219 s. 68 tests en 55,965 s. Sur chaque nœud, second passage ok=9, changed=0, failed=0, unreachable=0. Quatre ressources détruites. | Validation séparée des scripts sur Docker CI, 76 tests PostgreSQL 17 avant ajout du contrôle T07. Aucun build de PR attesté. |
| Preuve | build.xml, log et configuration du job lus dans le conteneur. Aucun répertoire d’artefacts archivé. | git fetch --prune origin, rev-list et diff du Jenkinsfile. |
| Livraison | Pas de publication, build React, recette Chromium, scan ou déploiement Kubernetes | Valider la nouvelle chaîne par job dédié avant fusion. |

Le job historique lit Jenkinsfile sur */main avec GitHubPushTrigger. L’API anonyme répond 403. Aucun changement du job ni du choix de branche. Le Jenkinsfile utilise agent any. L’agent Linux dispose de Python et du client Docker, sans Compose, kubectl, Node ni Trivy natifs. Jenkins écoute sur 8081. Le moteur dédié 29.9.2 utilise le réseau privé docker-ci, sans publication du port 2375. L’accès non chiffré au démon est puissant. Réserver ce réseau aux agents de confiance.

Windows build 26300, Git 2.46.2, Docker Desktop client et moteur 29.2.0, Compose 5.0.2, kubectl 1.34.1, contexte minikube arrêté, Terraform 1.17.3. Le lab TP7 a été rejoué isolément sur Docker CI avec ses outils embarqués. Aucun démarrage du cluster de développement. Aucun accès de publication ou de déploiement staging attesté. L’opérateur doit créer un job de validation restreint sans credentials de publication, puis contrôler le SHA du checkout et ses artefacts.
