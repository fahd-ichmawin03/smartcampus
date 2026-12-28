# SmartCampus • PV intermédiaire de recette du 28 décembre 2026

**Décision proposée : livraison bloquée.** Les trois PR sont en brouillon, à relire dans l'ordre 26 → 27 → 28. Elles ciblent main et sont cumulatives. Valider chaque différence par rapport à la branche précédente. Ne pas utiliser la réussite de Jenkins nº 13 pour fermer SCRUM-27.

| Ticket | Branche et PR | Révision de code | Livrable et validations | Statut proposé |
|---|---|---|---|---|
| SCRUM-42 | [feature/SCRUM-42-cicd-avancee](https://github.com/fahd-ichmawin03/smartcampus/pull/26) | f39dd250bd735375c314ec140181c5be4135eb17 | CI, tests isolés, garde-fous, staging optionnel. 77 tests backend, 2 Node, 12 Chromium, T01–T06 et TP7. Trivy en échec. [Audit](SCRUM-42/audit-jenkins.md) | En cours |
| SCRUM-43 | [feature/SCRUM-43-observabilite](https://github.com/fahd-ichmawin03/smartcampus/pull/27) | 87f6a5e96bd95da6c15177fc1145e270603b6fc1 | 79 tests, 5 règles validées, [PV et mesures](SCRUM-43/README.md). Déploiement cluster à confirmer | En cours |
| SCRUM-44 | [feature/SCRUM-44-integration-si](https://github.com/fahd-ichmawin03/smartcampus/pull/28) | 198dd9b1b55a86a734d5383f58af175d7c3ce48e | [SI de démonstration](SCRUM-44/README.md), 85 tests backend, 2 Node et 13 Chromium. OIDC simulé uniquement | En cours |
| SCRUM-27 | Recette liée aux trois PR | 198dd9b1b55a | T01–T07 fonctionnels sur le laboratoire. Jenkins sur le SHA de fusion, cluster et restauration à confirmer | Ne pas clôturer |

## Revue des trois brouillons

Les trois branches ciblent `main`. Pour voir uniquement les changements de chaque ticket, ouvrir les comparaisons suivantes avant la première fusion.

1. [CI/CD depuis main](https://github.com/fahd-ichmawin03/smartcampus/compare/main...feature/SCRUM-42-cicd-avancee). Contrôler les conditions de publication et le blocage en cas d’échec.
2. [Observabilité depuis SCRUM-42](https://github.com/fahd-ichmawin03/smartcampus/compare/feature/SCRUM-42-cicd-avancee...feature/SCRUM-43-observabilite). Vérifier les métriques, le filtrage des journaux et les alertes.
3. [SI depuis SCRUM-43](https://github.com/fahd-ichmawin03/smartcampus/compare/feature/SCRUM-43-observabilite...feature/SCRUM-44-integration-si). Vérifier l’accès administrateur, le mode désactivé par défaut et le second aperçu sans modification.

## Comparaison Jenkins

| Preuve | [SmartCampus-Pipeline nº 13](http://localhost:8081/job/SmartCampus-Pipeline/13/) | Recette finale de branche |
|---|---|---|
| Date et SHA | 27 décembre 2026, 17 h 08 UTC, 24f0591ed15074cecdd9f95fb40e8f835a609a28 | 28 décembre, 198dd9b1b55a86a734d5383f58af175d7c3ce48e |
| Exécution | Manuelle, SUCCESS, 185,219 s, 68 tests en 55,965 s | Scripts exécutés dans le conteneur Jenkins sur Docker CI, hors ordonnanceur. Aucun numéro de build ni durée Jenkins pour la branche |
| Étapes | Installation, tests PostgreSQL, image API, TP7 | Compilation React, PostgreSQL 17, Compose, Nginx, Chromium, npm audit, Trivy. TP7 rejoué séparément sur le main initial |
| Artefacts | Log et build.xml, aucune archive de release observée | Rapports de la recette, résumés ci-dessous, images locales. Aucun push de registre ni déploiement staging |

Le [build Jenkins nº 14](http://localhost:8081/job/SmartCampus-Pipeline/14/) a terminé en SUCCESS sur `origin/main` au SHA `f5344a17a60d74d5bebb241c66c3ab45c18cc594`, 12 commits après le nº 13. La console confirme 76 tests en 71,602 s, la construction Docker et l’étape TP7 Terraform et Ansible. La validation Jenkins du nouveau pipeline de la PR nº 26 reste ouverte.

Pour la démonstration académique sur VM Azure, Cherif a écarté la correction des alertes Trivy et la recette Kubernetes du périmètre. Le verdict du scan et les contrôles Kubernetes en attente restent consignés ci-dessous pour la livraison.

## Exécution et preuves

Le laboratoire utilise un moteur Docker CI privé, un projet Compose temporaire, PostgreSQL 17, les migrations du dépôt et des données synthétiques. Les comptes de tests sont séparés des comptes utilisateur. Les 85 tests ont été exécutés sur les sources ayant donné le commit 198dd9b. Le build des images et la recette du portail ont utilisé une archive Git de ce commit. Pour réduire la place disque, le lanceur Chromium de la dernière recette réutilisait la couche Playwright 1.55 déjà construite, complétée par prometheus-client 0.22.1 et le nouveau backend. Le job complet à partir de zéro reste à vérifier.

| Scénario | Attendu et observation | Verdict |
|---|---|---|
| T01 | Deux séries de refus génériques 401 et deux alertes F03, sans alerte liée aux identifiants inconnus | PASS |
| T02 | Session révoquée et expirée refusées 401. Administration interdite 403. Test inter-pods réservé au cluster | PASS fonctionnel |
| T03 | Profil, catégories, publication, filtrage, audience, auteur et archivage vérifiés | PASS |
| T04 et T05 | Parcours accepté et rejeté avec 5 et 3 entrées, concurrence 200/409 et accès croisés 404 | PASS |
| T06 | Notifications étudiants 7 et 2, agents 3 et 0. Lecture étrangère refusée 404 | PASS |
| T07 · F14 | Création 201, doublon en majuscules avec espaces 409, attribution et retrait effectifs 200/404 sans reconnexion, changement de rôle, désactivation, deux sessions invalidées à chaque fois, login désactivé 401 et modification non autorisée 403 | PASS |
| Portail | 13 tests Chromium sans échec ni omission, dont confirmation SI sur fenêtre mobile. Connexion et rechargement du profil via Nginx. Les autres tests navigateur réutilisent FastAPI TestClient | PASS |
| Non-régression | Étudiant, enseignant, agent et administrateur, annonces, dossiers, habilitations, notifications, agenda, groupe, salles et conflits. 85 tests, zéro omission, zéro échec | PASS |
| Test négatif CI | Une copie éphémère du lanceur PostgreSQL avec test volontairement en échec a bloqué la commande suivante. Aucun push du défaut. La propagation dans un job PR reste à vérifier | PASS script |
| Sécurité | npm audit PASS. Trivy 0.69.3 code 42 pour les deux images finales. 82 HIGH et 5 CRITICAL (Pillow) dans l’API, 9 HIGH dans le frontend. Le premier essai final a manqué de place dans le cache mémoire, puis le scan standard a abouti | FAIL |
| Kubernetes | Minikube arrêté lors de l’audit. Aucun cluster de staging autorisé ni compte de service fourni. Continuité inter-répliques, restauration et rollback non rejoués | BLOCKED |

T01–T06 reprennent [exercise](../tests/acceptance_cluster.py) sur une même API via le proxy, puis [portal_smoke](../tests/ui/portal_smoke.py). T07 suit la définition communiquée par Cherif, cahier révisé p. 5. Voir [lifecycle et permissions](../tests/test_auth.py) et [droits effectifs](../tests/test_processing.py). Voir aussi [synchro SI](../tests/test_si.py) et [parcours mobile](../tests/ui/integration_browser.py).

[Résultats JSON expurgés avec les compteurs et alertes par paquet](SCRUM-44/validation.json).

Le 28 décembre, Prometheus a confirmé `up=1` et Grafana a renvoyé HTTP 200 pour le tableau `sc-api`. La [capture des six panneaux](SCRUM-43/grafana.png) correspond à des sondes de disponibilité sur Docker CI avec la version 198dd9b. Les mesures de charge k6 proviennent d’une exécution distincte.

## Images locales et exploitation

| Tag local | Identifiant de configuration Docker sha256 |
|---|---|
| smartcampus:f39dd250bd73 | 537aac2bedbcd96345497d14f437323b4c0fff1f4ebb277ecc5a9898fd986cc1 |
| smartcampus-frontend:f39dd250bd73 | 947b8830a606c366a1fe830b65f47e2ae985410fbecc619c9d042eef024ae3d5 |
| smartcampus:198dd9b1b55a | aadb5f9253e8bbd7cf7bbe1243155e758c199bb25e15363a28275a7705abfa8b |
| smartcampus-frontend:198dd9b1b55a | d5874f7534690ac31a03d406cea8187fc1a11d8228ad0b7554c2570d32d7335e |

```text
GitHub → Jenkins → PostgreSQL 17 + Node 22 → API et Nginx → Compose/Chromium
     → TP7 → npm/Trivy → approbation main → registre privé → staging
                           (bloqué)                      ↓
Grafana ← Prometheus ← /metrics privé de chaque API ← santé et rollback
```

Le [guide de livraison](SCRUM-42/README.md) décrit le rollback. Vérifier préalablement les sauvegardes et migrations. Une remise aux images antérieures ne restaure pas les données. Les [mesures brutes k6](SCRUM-43/k6.ndjson) ont été prises sur la version observabilité avant ajout du SI. À 10 utilisateurs, 60 s, p50/p95/p99 de 32,38/75,56/92,73 ms, 18,30 req/s, 560 refus administratifs attendus, aucun 5xx ni rupture RBAC. Le SI est désactivé par défaut. L’adaptateur OIDC ne crée aucune session. Aucun accès institutionnel réel n’a été utilisé.

## Suite de la recette et mises à jour Jira

1. Cherif, consigner les trois lignes du tableau comme commentaires des tickets 42 à 44, avec les liens de PR, statut En cours. Ajouter à SCRUM-27 les résultats T01–T07 et maintenir ouvert. Le connecteur ne donne pas accès au site Jira de Fahd. Ne modifier ni SCRUM-4 ni les sprints.
2. Équipe CI, examiner les résultats Trivy par paquet, corriger les images de base et valider la compatibilité de Pillow avant toute montée majeure. Relancer les scans et les tests. Aucun seuil abaissé. Créer un job Multibranch de confiance selon le guide, sans credentials de publication pour les branches. Conserver PUBLISH et STAGING désactivés.
3. Cherif et Fahd, relire les PR cumulatives dans l’ordre, sans fusion automatique. Une fois la première validée, cliquer Ready for review et demander la revue. Après chaque fusion autorisée, réaligner la suivante sur main, contrôler le diff et rejouer les tests. Relever le SHA du build de fusion et son rapport. Aucun passage à Terminé avant validation.
4. Exploitant, préparer le registre privé et le namespace smartcampus-staging, les secrets temporaires et droits minimaux. Sur un Minikube dédié et autorisé avec les images chargées, exécuter les procédures SCRUM-40 et SCRUM-41 du README racine. Vérifier 3 répliques, restauration PostgreSQL et rollback en namespace éphémère. DSI, valider F15/RG06 et le contrat SSO avant toute intégration réelle.

## Soutenance de dix minutes

0–1 min Jira et dépendances des PR. 1–3 min comparer Jenkins 13 avec la recette et présenter le blocage Trivy. 3–4 min montrer les deux images du SHA. 4–5 min présenter les sondes et le plan de rollback sans annoncer de déploiement. 5–7 min décrire les alertes, les quantiles et le contrôle RBAC. 7–8 min dérouler la gestion des habilitations. 8–10 min afficher le mode SI fictif, confirmer un aperçu, refaire un aperçu sans changement, expliquer les limites SSO.
