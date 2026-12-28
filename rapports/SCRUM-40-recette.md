# PV de recette SmartCampus · SCRUM-40

Le 28 décembre 2026, les six scénarios du cahier des charges révisé ont réussi sur trois pods FastAPI et une base PostgreSQL 17.12 dédiés à la recette. Le cluster Minikube utilisait Kubernetes v1.37.0. La branche est issue de `main` au commit `44e33ac`. L’image exécutée, qui comprend la correction F03, portait l’identifiant `sha256:c93823f552c22c72b000a109baccc9f40a4171a1f513b87e6a6a87b401bb9323`.

## Observations

| Scénario | Contrôle et résultat |
| --- | --- |
| T01 · Connexion et alerte F03 | Trois échecs consécutifs ont créé une alerte. Le quatrième a laissé le total à une. Après reconnexion, une nouvelle série a porté le total à deux. Les comptes inactifs et inconnus ont reçu le même refus, sans session ni alerte supplémentaire. |
| T02 · Session et droits | La deuxième réplique a renvoyé 401 après déconnexion sur la première, puis 401 après expiration. L’accès étudiant aux comptes administratifs a renvoyé 403. |
| T03 · Profil et annonces | Le profil correspondait au compte connecté. Deux publications ont permis de vérifier ordre décroissant, filtre par catégorie, audience et retrait après archivage. Le second agent a reçu 404 en tentant une modification. |
| T04 · Cycle du dossier | Le premier dossier a parcouru cinq étapes, avec vérification des commentaires, des auteurs et de la chronologie. Le second a été rejeté avec son motif après prise en charge. |
| T05 · Isolation et concurrence | Un dépôt vide a reçu 422. Un autre étudiant et un agent sans habilitation ont reçu 404. Deux transitions simultanées sur des pods distincts ont donné 200 et 409. L’état final a refusé une nouvelle transition. Les deux dossiers et les huit entrées d’historique attendus ont été retrouvés. |
| T06 · Notifications | Les deux étudiants ont reçu respectivement sept et deux notifications, les deux agents trois et zéro. Une tentative de marquage par un autre destinataire a reçu 404. Le marquage autorisé a ramené le compteur du propriétaire de sept à six. |

## Traces d’exécution

Heures UTC du 28 décembre 2026, namespace `scrum40-cc83972892`.

| Heure | Observation |
| --- | --- |
| 00:16:55 | Trois pods prêts, suffixes `4hslz`, `pnkdz` et `rwxcz`, pour le ReplicaSet `smartcampus-585d97d5c`. |
| 00:17:17–00:17:23 | Scénarios T01 à T06 réussis via deux connexions HTTP dirigées vers des pods distincts. |
| 00:17:36 | Après suppression de `4hslz`, le pod survivant a servi le dossier avec la session existante. Le pod de remplacement `8rlvf` a servi le même dossier et son historique avec ce jeton. |
| 00:17:38 | Archive `pg_dump -Fc` restaurée par `pg_restore --single-transaction --exit-on-error` dans une base vide distincte. Relecture SQL et comparaison de toutes les colonnes des huit lignes de `request_history` avec la source, dans l’ordre des dossiers et des versions. Huit lignes identiques. |

## Non-régression et reproduction

- 76 tests backend réussis sur PostgreSQL local.
- 12 parcours navigateur réussis sur le build React avec FastAPI et PostgreSQL, dont la connexion au clavier, le profil, la déconnexion et le retour arrière.
- Build de production Vite réussi.

La [procédure de reproduction](../README.md#recette-de-continuité-scrum-40) utilise les manifests du dépôt et crée ses propres données fictives à chaque exécution. La recette vérifie la perte d’un pod API sur un cluster à un nœud. La restauration vérifie l’intégrité de l’historique dans une autre base du même serveur de test.
