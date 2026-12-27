# SCRUM-33 · Agenda du campus

L’agenda de démonstration affiche les événements enregistrés dans PostgreSQL via FastAPI. Une note sous le calendrier identifie les événements de démonstration et les entrées ICS portent le préfixe « [Démo] ». Aucune source institutionnelle n’est connectée. L’établissement doit encore valider la source des emplois du temps, le fuseau et les droits de publication avant toute mise en service.

## Essai sur une base de démonstration

Utiliser la configuration locale décrite dans le [README principal](../../README.md). Installer les dépendances dans l’environnement Python de test et désigner une base isolée par `DATABASE_URL`. Les migrations sont rejouables.

```sh
python -m pip install -r backend/requirements-test.txt
python -m backend.manage_auth init-db
python -m backend.manage_auth create-user admin@example.org --role Administrateur
python -m backend.seed_agenda admin@example.org
```

Si un administrateur actif existe déjà, omettre la création et indiquer son e-mail à la dernière commande. Le remplissage facultatif ajoute huit exemples pour la semaine en cours à Casablanca. Une nouvelle exécution la même semaine conserve les entrées existantes et les modifications. La migration seule ne crée aucun événement. Avec Compose, reconstruire le service API pour installer les dépendances puis lancer les commandes Python dans le conteneur.

## Utilisation et droits proposés

Ouvrir **Agenda** dans le menu ou accéder à `/agenda`. La vue **Mois** donne le détail du jour sélectionné. **Semaine** va du lundi au dimanche et **Liste** affiche les événements du mois dans l’ordre chronologique. Un événement sur plusieurs jours apparaît chaque jour concerné et une seule fois dans la liste ou l’export. Les filtres par titre ou lieu, type et audience se combinent. **Exporter en ICS** reprend toute la période filtrée, y compris en vue mensuelle où le détail montre un seul jour.

Le filtre **Audience** propose « Campus » et le rôle du compte pour les étudiants, les enseignants et les agents. Les administrateurs disposent de toutes les audiences pour retrouver aussi les événements qu’ils ont créés. « Toutes les audiences » regroupe uniquement les événements autorisés pour le rôle actuel.

| Audience | Comptes autorisés à consulter et exporter |
| --- | --- |
| Campus | Tous les comptes actifs connectés |
| Étudiant, Enseignant, Agent administratif ou Administrateur | Le rôle choisi et l’administrateur auteur |
| Privé | L’administrateur auteur uniquement, y compris entre administrateurs |

Seul un administrateur peut créer un événement. Par défaut le formulaire propose « Privé ». Seul l’administrateur auteur peut modifier l’entrée. La version empêche d’écraser une modification concurrente. En cas de conflit, fermer le formulaire et actualiser. Un fichier déjà téléchargé reste une copie indépendante.

## Contrat de l’API

Le client transmet son jeton de session dans l’en-tête `Authorization`. Le serveur applique les droits avant la recherche et l’export. Les réponses d’agenda indiquent `Cache-Control: no-store`.

- `GET /api/agenda?start=2026-01-01&end=2026-02-01` renvoie `demo`, `timezone` et `events`. Les dates délimitent une période de 1 à 62 jours, début inclus et fin exclue. Les événements qui chevauchent la période sont inclus. Les paramètres facultatifs `q`, `kind` et `audience` précisent les filtres.
- `GET /api/agenda/export.ics` accepte les mêmes paramètres. Les horaires sont convertis en UTC et l’identifiant du calendrier reste stable pour chaque événement.
- `POST /api/agenda` accepte `title`, `location`, `kind` (Cours, Examen ou Événement), `audience`, `starts_at` et `ends_at`. Saisir les dates locales au format `AAAA-MM-JJTHH:mm` sans décalage. Le serveur interprète ces heures dans `Africa/Casablanca` et refuse les heures ambiguës ou inexistantes. PostgreSQL conserve les instants en `timestamptz` et les réponses JSON incluent le décalage local.
- `PUT /api/agenda/{id}` reprend ces champs et la `version` lue. Une version périmée donne un conflit 409. L’API refuse les autres rôles avec 403 et ne révèle pas à un administrateur les entrées privées d’un autre auteur.

## Vérifications

Définir `TEST_DATABASE_URL` sur une base PostgreSQL de test pour inclure les tests d’intégration.

```sh
python -m unittest discover -s tests -v
node --test frontend/tests/agendaDates.test.js
npm --prefix frontend ci
npm --prefix frontend run build
```

Pour la recette, comparer les vues avec les trois rôles, puis exporter un examen filtré et contrôler son horaire. Créer un événement privé, vérifier son absence pour un autre compte et modifier son horaire. Contrôler aussi les états vide et erreur, le changement de mois, le clavier et les petits écrans.
