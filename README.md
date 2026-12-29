# SmartCampus

[Démo SI et prérequis institutionnels](docs/SCRUM-44/README.md)

[Mesures et charge de recette](docs/SCRUM-43/README.md)

[CI, recette et livraison staging](docs/SCRUM-42/README.md) · [Audit Jenkins nº 13](docs/SCRUM-42/audit-jenkins.md)

Projet réalisé dans le cadre du module DevOps. Le frontend React permet de se connecter à l’espace privé. Le backend FastAPI expose la documentation interactive sur `/docs`.

## Démarrer avec Docker Compose

Avec Docker Desktop démarré et `POSTGRES_PASSWORD` fourni par votre fichier local `.env` ou le terminal, une commande lance le portail React, FastAPI et PostgreSQL.

```powershell
docker compose up -d --build
```

Ouvrir [SmartCampus](http://localhost:8080). Le portail, les appels `/api` et [la documentation API](http://localhost:8080/docs) partagent cette adresse. Au démarrage, l’API initialise le schéma et applique les migrations. Le volume `postgres_data` conserve les données. Pour un volume existant, utiliser le mot de passe PostgreSQL déjà configuré.

Pour un premier compte, exécuter `docker compose exec api python -m backend.manage_auth create-user personne@example.org` et saisir le mot de passe du compte à l’invite. Garder les secrets dans l’environnement local. Le port publié se règle avec `PORTAL_PORT` (8080 par défaut), la destination du proxy avec `API_UPSTREAM` (par défaut `api:8080`). Les images peuvent être nommées avec `FRONTEND_IMAGE` et `API_IMAGE`.

La commande `init-db` met aussi à jour une base du sprint 1. Les comptes existants reçoivent le rôle « Étudiant ». Pour un nouveau compte, `create-user` utilise ce même rôle par défaut. Pour choisir un rôle, ajouter par exemple `--role "Enseignant"`, `--role "Agent administratif"` ou `--role "Administrateur"` à la commande.

## Lancer le frontend en développement

Depuis la racine du dépôt, avec Node.js 22.12 ou ultérieur et le backend en écoute sur le port 8080, lancer dans un deuxième terminal PowerShell :

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Ouvrir [SmartCampus](http://localhost:5173). Vite transmet les appels `/api` à FastAPI sur `127.0.0.1:8080`. La commande `npm.cmd run build` produit la version compilée dans `frontend/dist/`.

## Utiliser l’API

| Méthode et route | Utilisation |
| --- | --- |
| `POST /api/login` | Envoyer un JSON avec `email` et `password`. Une connexion réussie fournit un jeton Bearer valable huit heures. Une tentative avec des identifiants incorrects ou un compte inactif reçoit un `401`. |
| `GET /api/me` | Envoyer `Authorization: Bearer <jeton>` pour obtenir l’identifiant, l’e-mail et le rôle du compte actif. |
| `POST /api/logout` | Envoyer le même en-tête. L’API révoque la session et renvoie `204`. Répéter la requête avec le même jeton renvoie aussi `204`. |
| `GET /api/dashboard` | Avec la session Bearer, charger la [synthèse par rôle](#tableau-de-bord-par-rôle) et les trois dernières annonces visibles. |
| `GET /api/notifications` et `GET /api/notifications/unread-count` | [Centre de notifications](docs/SCRUM-37/README.md), liens autorisés et nombre de notifications non lues du compte connecté. |
| `PUT /api/notifications/{id}/read` et `PUT /api/notifications/read-all` | Marquer une notification ou toutes les notifications du compte comme lues. |
| `GET /api/search/{scope}` | [Recherche et suivi des services](docs/SCRUM-36/README.md) avec filtres, tri et pagination selon les droits de la session. |
| `GET /api/agenda` et `GET /api/agenda/export.ics` | [Agenda de démonstration](docs/SCRUM-33/README.md) et export des événements visibles sur la période filtrée. |
| `POST /api/agenda` et `PUT /api/agenda/{id}` | Créer ou modifier un événement selon les droits de démonstration. |
| `GET /api/groups` et `GET, POST /api/groups/{id}/resources` | [Cours et ressources par groupe](docs/SCRUM-34/README.md). La publication est réservée aux enseignants affectés. |
| `GET, POST /api/admin/groups` et `PUT, DELETE /api/admin/groups/{id}/members/{user_id}` | Créer des groupes et attribuer ou retirer les accès depuis l’espace administrateur. |
| `POST /api/requests/with-attachments` | Soumettre la demande avec les justificatifs sélectionnés dans une seule transaction. L’envoi sans pièce utilise toujours `POST /api/requests`. |
| `GET /api/requests/{id}/attachments` | Lister les justificatifs transmis à la soumission. Voir la [configuration de la conservation](docs/SCRUM-35/README.md). |
| `GET /api/requests/{id}/attachments/{uuid}` | Télécharger une pièce en tant que propriétaire ou agent habilité. |
| `GET /api/database-check` | Vérifier la connexion PostgreSQL et obtenir le nom de la base. |

Les mots de passe sont hachés avec scrypt et un sel aléatoire. PostgreSQL conserve l’empreinte des jetons et enregistre un événement dans `auth_security_events` au troisième échec consécutif pour un e-mail. Une connexion réussie remet le compteur à zéro.

## Tableau de bord par rôle

Après connexion, la page `/` charge `GET /api/dashboard`. Le serveur déduit le rôle et l’identité de la session. Les paramètres de l’URL ne changent pas le périmètre. Exécuter `python -m backend.manage_auth init-db` avant d’utiliser les services pédagogiques.

| Rôle | Répartition des demandes | Raccourci principal et aperçu |
| --- | --- | --- |
| Étudiant | Ses propres demandes | **Mes demandes** affiche le total et donne accès au dépôt. L’aperçu liste les trois derniers dossiers. |
| Enseignant | Aucune demande administrative | **Mes groupes** ouvre les cours attribués et leurs ressources. |
| Agent administratif | Tous les états des types habilités | **À traiter** compte les demandes soumises et en cours. La file montre les trois plus anciennes de ces demandes. Les dossiers qui attendent une précision restent dans le graphique. |
| Administrateur | Totaux du campus par état, sans dossiers individuels | **Comptes actifs** ouvre la gestion des comptes. La synthèse indique les effectifs actifs et totaux par rôle. |

Les compteurs d’annonces couvrent toutes les publications destinées au rôle, même si seules les trois plus récentes sont affichées. Les notifications non lues sont personnelles. Chaque barre est accompagnée du libellé et de l’effectif correspondant. **Actualiser** recharge les données et permet de réessayer après une erreur. Aucun indicateur n’est affiché pendant le chargement ou si le service est indisponible.

Pour vérifier la séparation des données, définir `TEST_DATABASE_URL` sur une base de test et exécuter `python -m unittest discover -s tests -p "test_dashboard.py" -v`. Pour la vérification dans le navigateur, déposer une demande, contrôler la file avec puis sans habilitation et vérifier que la synthèse administrateur ne montre aucun détail individuel. Tester également les raccourcis au clavier et l’affichage mobile.

## Gérer les habilitations des agents

Après la mise à jour, exécuter `python -m backend.manage_auth init-db` sur la base de l’application pour créer le catalogue des types de demandes et les habilitations. Dans **Gestion des comptes**, l’administrateur coche ou décoche un type de demande pour un agent administratif. Chaque changement est enregistré immédiatement. Un changement de rôle qui retire le rôle d’agent administratif supprime ses habilitations.

## Mettre à jour une installation pour le Sprint 3

Conserver le volume PostgreSQL et son mot de passe puis relancer `docker compose up -d --build`. Les migrations de `backend/migrations` s’exécutent par ordre de nom dans la transaction de `init-db`. Ouvrir [le portail](http://localhost:8080) dans des sessions distinctes pour vérifier les droits.

| Espace | Opérations |
| --- | --- |
| Annonces | Chaque utilisateur voit les publications destinées à son rôle. Dans **Mes annonces**, un agent crée une catégorie ou réutilise une catégorie partagée. Il peut renommer ses catégories, modifier ses annonces, publier un brouillon et archiver une annonce. La publication fixe l’audience. L’archivage est définitif. |
| Mes demandes | L’étudiant choisit un type actif, fournit une description et obtient une référence unique. Il consulte son historique et peut répondre à une demande de précision. |
| Justificatifs | Si la durée de conservation est configurée, l’étudiant peut joindre des PDF, JPEG ou PNG uniquement avant l’envoi. Les pièces passent en lecture seule dès la soumission. L’agent habilité peut les télécharger. |
| Traitement des demandes | L’agent habilité pour le type prend en charge la demande soumise. Il peut ensuite demander une précision, compléter le dossier ou le rejeter avec un motif. Seule la réponse de l’étudiant propriétaire remet une demande en attente dans l’état « En cours ». Les états « Complétée » et « Rejetée » sont définitifs. |
| Notifications | Chaque destinataire consulte ses messages et les marque comme lus. Le dépôt et la réponse préviennent les agents actifs habilités. Les décisions des agents préviennent l’étudiant. La publication prévient les comptes actifs de l’audience. |

Le rôle administrateur conserve la gestion des comptes et des habilitations. Il ne donne aucun droit de traitement des dossiers. Pour fermer un type aux nouveaux dépôts, passer son champ `request_types.is_active` à `false` dans PostgreSQL. Les dossiers existants restent accessibles.

Les modifications d’annonce et les actions sur une demande exigent la dernière valeur de `version`. Après un conflit HTTP 409, cliquer sur **Actualiser** et relire le dossier. Chaque action, son historique et les notifications associées sont validés ensemble.

## Déployer sur Minikube

Ces commandes supposent un cluster Minikube démarré et utilisent son espace de noms courant. Si `smartcampus-secret` existe déjà avec le mot de passe du rôle PostgreSQL, passer directement à la construction de l’image.

```powershell
$dbSecret = Read-Host "Mot de passe PostgreSQL" -AsSecureString
@{
    apiVersion = 'v1'
    kind = 'Secret'
    metadata = @{ name = 'smartcampus-secret' }
    type = 'Opaque'
    data = @{
        POSTGRES_PASSWORD = [Convert]::ToBase64String(
            [Text.Encoding]::UTF8.GetBytes([System.Net.NetworkCredential]::new('', $dbSecret).Password)
        )
    }
} | ConvertTo-Json -Depth 4 -Compress | kubectl --context minikube create -f -
Remove-Variable dbSecret
```

```powershell
minikube image build -t smartcampus:1.0 .
minikube image build -t smartcampus-frontend:1.0 ./frontend
kubectl --context minikube apply -f k8s/
kubectl --context minikube rollout status deployment/smartcampus-postgres
kubectl --context minikube rollout restart deployment/smartcampus
kubectl --context minikube rollout status deployment/smartcampus
kubectl --context minikube rollout restart deployment/smartcampus-frontend
kubectl --context minikube rollout status deployment/smartcampus-frontend
kubectl --context minikube exec -it deployment/smartcampus -- python -m backend.manage_auth create-user personne@example.org
kubectl --context minikube port-forward service/smartcampus-frontend 8080:80
```

Ouvrir [le portail](http://localhost:8080). Le service frontend est interne au cluster. Nginx relaie les appels vers le service FastAPI du même namespace. Le déploiement API conserve ses trois répliques et PostgreSQL son volume persistant. Sur un cluster avec un autre domaine DNS, adapter `API_UPSTREAM` dans le Deployment frontend. Pour une exposition publique, placer un Ingress HTTPS devant le seul service frontend, avec le nom DNS et le secret TLS de l’environnement.

### Livraison et retour arrière

Utiliser un tag distinct par version pour conserver les images précédentes dans le registre ou dans Minikube. Après avoir chargé le nouveau tag, appliquer la mise à jour et attendre sa disponibilité.

```powershell
kubectl --context minikube set image deployment/smartcampus-frontend frontend=smartcampus-frontend:<nouveau-tag>
kubectl --context minikube rollout status deployment/smartcampus-frontend
```

Depuis le portail publié, exécuter le smoke test avec Python, Playwright, Chromium et les variables locales `SMOKE_EMAIL` et `SMOKE_PASSWORD` d’un compte de recette. Le test ouvre un lien direct, se connecte et recharge le profil via le proxy.

```powershell
python tests/ui/portal_smoke.py http://localhost:8080
```

Pour reproduire la recette complète dans un namespace temporaire avec les images chargées dans Minikube, lancer `python tests/acceptance_portal.py --api-image smartcampus:1.0 --frontend-image smartcampus-frontend:1.0`. Le script crée son compte de test, vérifie la disponibilité du portail pendant une révision défectueuse, exécute le rollback et relit le profil après remplacement du pod PostgreSQL.

Pour restaurer la révision frontend précédente puis vérifier à nouveau le portail, exécuter les commandes suivantes. Si le port-forward s’arrête pendant le remplacement de son pod, le relancer.

```powershell
kubectl --context minikube rollout undo deployment/smartcampus-frontend
kubectl --context minikube rollout status deployment/smartcampus-frontend
python tests/ui/portal_smoke.py http://localhost:8080
```

## Exécuter les tests

```powershell
python -m pip install -r backend/requirements-test.txt
python -m unittest discover -s tests -v
```

Pour inclure les tests d’intégration, définir `TEST_DATABASE_URL` dans le terminal avec la chaîne de connexion d’une base PostgreSQL de test accessible, puis relancer la commande. Le rôle doit pouvoir créer un schéma. La suite crée un schéma isolé et le supprime après les tests.

Dans Jenkins, injecter `TEST_DATABASE_URL` comme variable secrète du job pour inclure les tests PostgreSQL. Sans cette variable, la suite signale les tests ignorés. Pour vérifier la compilation du portail, exécuter `npm.cmd --prefix frontend ci` puis `npm.cmd --prefix frontend run build` sur Windows.


## Salles et réservations (SCRUM-38)

Appliquer `python -m backend.manage_auth init-db`. Depuis **Salles et réservations** (`/salles`), un administrateur renseigne le nom, la capacité, les équipements et les conditions d’accessibilité de chaque salle du campus. Le catalogue démarre vide.

Tout utilisateur connecté peut rechercher un créneau en heure de Casablanca et demander une salle pour un nombre de participants compris entre 1 et sa capacité. Une demande réserve immédiatement le créneau. Deux réservations peuvent se suivre à la même minute. Une annulation libère la salle. Le calendrier journalier permet de consulter les statuts et l’historique.

Le propriétaire consulte et annule ses réservations. Seul un agent administratif habilité pour la salle peut confirmer une demande. Cet agent peut également consulter ou annuler les réservations de cette salle. Le propriétaire et les agents habilités reçoivent les changements de statut dans le centre de notifications. Les autres utilisateurs voient uniquement la disponibilité du créneau.

Un opérateur PostgreSQL peut attribuer une salle à un agent existant avec `psql` en renseignant les variables `room_name` et `agent_email` puis en exécutant la requête suivante. Vérifier qu’une ligne a été insérée lors d’une première habilitation.

```sql
INSERT INTO room_agents (room_id, agent_id)
SELECT r.id, u.id FROM rooms r CROSS JOIN auth_users u
WHERE r.name = :'room_name' AND u.email = :'agent_email'
  AND u.role = 'Agent administratif' AND u.is_active
ON CONFLICT DO NOTHING;
```

Pour retirer cette habilitation, supprimer la ligne correspondante dans `room_agents`. Les droits du calendrier et des opérations sont relus à chaque appel API.


## Catalogue administratif (SCRUM-39)

Après `python -m backend.manage_auth init-db`, ouvrir **Catalogue des services** avec un compte administrateur. Les types existants apparaissent dans **Général**, avec un délai à définir. Les dépôts existants et leurs habilitations restent consultables selon les règles habituelles.

Créer une catégorie puis ajouter un type, ou ouvrir un type existant pour modifier son nom, sa catégorie, son délai cible et son ouverture aux dépôts. Le code reste stable. Le délai cible est exprimé en jours calendaires entiers, de 1 à 365. Un type inactif disparaît du formulaire étudiant et l’API bloque les nouveaux dépôts, y compris avec pièces jointes. Les agents déjà habilités peuvent terminer les dossiers en cours. Le lien **Gérer les habilitations des agents** ouvre la gestion des comptes existante.

**Suivi des demandes** et **Exporter en CSV** présentent les volumes par type et par statut, tous dossiers confondus. Un type sans dossier affiche zéro. Le CSV utilise UTF-8 et le séparateur point-virgule. Le catalogue exige le rôle administrateur. Le traitement individuel exige le rôle agent et une habilitation pour le type concerné.


## Recette de continuité (SCRUM-40)

Depuis la racine du dépôt, avec Python 3, Docker Desktop et le profil Minikube local démarrés, construire une image de la révision à vérifier. Utiliser un tag propre à cette révision.

```powershell
$tag = "smartcampus:recette-$(git rev-parse --short HEAD)"
docker build -t $tag .
minikube -p minikube image load $tag
python tests/acceptance_cluster.py --image $tag
```

La commande crée un namespace temporaire et applique les manifests du dépôt avec trois répliques API et sa propre instance PostgreSQL. Elle exécute T01 à T06 sur deux pods distincts, supprime un pod API puis relit le dossier et sa session sur le pod de remplacement. Elle crée ensuite une archive PostgreSQL au format personnalisé avec `pg_dump -Fc`, la restaure avec `pg_restore --single-transaction --exit-on-error` dans la base vide `recette_restore` et compare toutes les colonnes des huit lignes d’historique avec la source. Le namespace et son volume de test sont supprimés à la fin. Les traces horodatées et le code de sortie permettent de consigner le résultat dans le [PV de recette](rapports/SCRUM-40-recette.md).

Pour le parcours navigateur de connexion, compiler le frontend puis exécuter `python tests/ui/session_browser.py -v` dans l’environnement de tests avec Playwright, Chromium et `TEST_DATABASE_URL`.
