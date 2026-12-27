# SCRUM-34 · Portail enseignant

**Matrice proposée, en attente de validation par l’établissement.** Chaque groupe correspond à un cours et à un ensemble de comptes explicitement affectés. Deux groupes d’un même cours ont des ressources distinctes. L’inscription à un cours ne donne aucun accès aux autres groupes.

## Droits proposés

| Rôle | Groupes | Ressources du groupe | Agenda et annonces |
| --- | --- | --- | --- |
| Enseignant | Ses affectations uniquement | Lecture et publication dans ses groupes | Agenda Campus et Enseignant, annonces publiées pour Enseignant |
| Étudiant | Ses inscriptions uniquement | Lecture dans ses groupes | Agenda Campus et Étudiant, annonces publiées pour Étudiant |
| Agent administratif | Aucun | Aucun accès | Gestion des annonces, dont le ciblage Enseignant. Agenda Campus et Agent administratif |
| Administrateur | Création des groupes, attribution et retrait des membres | Aucun accès au contenu | Gestion de ses événements et lecture selon les droits de l’agenda. Annonces publiées pour Administrateur |

Les audiences des annonces et du calendrier restent définies par rôle. Utiliser **Cours et groupes** pour réserver un contenu à un groupe précis. Les notifications restent personnelles. Un enseignant ne peut ni gérer les comptes ni traiter les demandes administratives.

## Mise en service sur une base de test

1. Suivre le [guide de démarrage](../../README.md). Exécuter `python -m backend.manage_auth init-db` ou `docker compose exec api python -m backend.manage_auth init-db` après reconstruction de l’image. La migration rejouable `05_teaching.sql` étend les contraintes de rôle et d’audience, puis crée les tables des groupes, affectations et ressources. Elle ne crée aucun compte ni aucune affectation.
2. Dans **Gestion des comptes**, créer un compte actif de rôle **Enseignant** et un compte **Étudiant**. La commande `python -m backend.manage_auth create-user enseignant@example.org --role Enseignant` permet aussi de créer un enseignant.
3. Avec le compte administrateur, ouvrir **Cours et groupes** sur `/cours`, créer un cours avec un nom de groupe, puis cocher les membres. Chaque changement est immédiat. Décocher un membre révoque son accès dès la prochaine requête. Changer son rôle ou désactiver son compte supprime ses affectations et ses sessions.
4. Avec le compte enseignant, ouvrir **Mes groupes**, sélectionner le groupe, puis **Publier une ressource**. Saisir un titre et un texte, avec un lien HTTPS facultatif sans identifiants. Vérifier les droits sur le site externe avant publication. Les copies déjà consultées et les documents hébergés ailleurs restent indépendants du portail.
5. Avec le compte étudiant, contrôler la publication en lecture seule. Vérifier qu’un second groupe sans affectation reste absent de la liste.

## API

Toutes les routes nécessitent une session Bearer active. Le serveur déduit le compte et le rôle de la session. Les réponses sont servies avec `Cache-Control: no-store`.

| Route | Action |
| --- | --- |
| `GET /api/groups` | Lister ses groupes et les nombres de ressources |
| `GET /api/groups/{id}/resources` | Lire les ressources du groupe, de la plus récente à la plus ancienne |
| `POST /api/groups/{id}/resources` | Publier avec `title` (160 caractères maximum), `body` (5 000 maximum) et éventuellement `url` |
| `GET /api/admin/groups` | Lister les groupes et les identifiants de leurs membres |
| `POST /api/admin/groups` | Créer un groupe avec `course` et `name`. Un doublon renvoie 409 |
| `PUT /api/admin/groups/{id}/members/{user_id}` | Affecter un compte enseignant ou étudiant actif |
| `DELETE /api/admin/groups/{id}/members/{user_id}` | Retirer l’affectation |

Une session manquante ou invalide entraîne une réponse 401. La lecture et la publication de ressources hors groupe renvoient 403, y compris si l’identifiant du groupe est inconnu. L’auteur perd lui aussi l’accès quand son affectation est retirée.

## Vérifier

Définir `TEST_DATABASE_URL` sur une instance PostgreSQL de test. Les tests utilisent des schémas isolés.

```sh
python -m unittest discover -s tests -v
node --test frontend/tests/agendaDates.test.js
npm --prefix frontend run build
```

Le fichier `tests/test_courses.py` couvre notamment les refus 403, le retrait d’accès, la migration, les changements de rôle et le ciblage des annonces et du calendrier. Pour la recette visuelle, comparer le [tableau de bord](dashboard.png), les [ressources](courses.png), la [vue mobile](mobile.png) et les [affectations](groups.png).
