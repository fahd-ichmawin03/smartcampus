# SCRUM-36 · Recherche et suivi des services

Dans **Mes demandes**, **Traitement des demandes** ou **Annonces**, saisir quelques mots et ouvrir **Filtres** pour les combiner avec un type ou une catégorie, un statut et une période. Le nombre de résultats se met à jour pendant la saisie. En cas de liste vide, **Réinitialiser** enlève les critères. **Actualiser** relance la recherche en les conservant.

- L’étudiant peut copier la référence, consulter l’historique et répondre à une demande de précision. Après un dépôt, la liste revient à la première page et ouvre la nouvelle demande. Les justificatifs restent en lecture seule.
- Un agent habilité peut prendre en charge une demande soumise depuis la liste. Un changement de statut peut retirer la demande des résultats filtrés. Le message de confirmation indique le nouveau statut.
- Les lecteurs peuvent copier le titre et le contenu d’une annonce. Seuls les auteurs disposent du filtre de statut dans **Mes annonces**. La copie requiert un navigateur autorisant le presse-papiers sur HTTPS ou localhost.

[Aperçu étudiant](suivi.png) · [Traitement agent](agent.png) · [Annonces](annonces.png) · [Affichage mobile](mobile.png)

## Mise à jour

Appliquer les migrations avec `python -m backend.manage_auth init-db` avant de lancer la nouvelle API. La migration `07_announcement_dates.sql` enregistre la date de création des nouvelles annonces. Les anciens brouillons sans date restent en fin de liste et sont exclus dès qu’une borne de date est renseignée.

## API de recherche

`GET /api/search/{scope}` utilise la session Bearer. Les routes de consultation et de modification existantes restent disponibles.

| Valeur de `scope` | Données accessibles |
| --- | --- |
| `requests` | Demandes de l’étudiant connecté |
| `processing` | Demandes des types attribués à l’agent. Une absence d’habilitation ou un type demandé hors de son périmètre entraîne un refus HTTP 403. |
| `announcements` | Annonces publiées pour le rôle connecté |
| `my-announcements` | Annonces de l’agent connecté, y compris ses brouillons et archives |

Exemple de recherche des conventions de stage soumises pendant le mois de décembre

```http
GET /api/search/requests?q=stage&status=Soumise&start=2026-12-01&end=2026-12-31&sort=recent&page=1&size=5
```

| Paramètre | Comportement |
| --- | --- |
| `q` | Texte littéral de 160 caractères maximum. La recherche ignore la casse et les accents français courants. Elle porte sur la référence, le type et la description des demandes, ainsi que l’e-mail étudiant pour les agents. Pour les annonces, elle couvre le titre, le texte et la catégorie. |
| `category` | Code du type de demande ou identifiant de catégorie d’annonce renvoyé dans `categories` |
| `status` | Libellé exact du statut dans la liste concernée |
| `start`, `end` | Dates ISO inclusives, heure de Casablanca. Date de dépôt pour une demande, date de publication ou à défaut de création pour une annonce. Une période inversée renvoie HTTP 422. |
| `sort` | `recent` par défaut ou `oldest`. À date égale, l’identifiant départage les résultats dans le même sens. |
| `page`, `size` | Première page par défaut, 5 résultats par page. Le portail propose 5, 10 ou 20 et l’API accepte de 1 à 50. |
| `snapshot` | Horodatage avec fuseau renvoyé par la première recherche, à transmettre aux pages suivantes en conservant les mêmes critères. |

La réponse contient `items`, `total`, `page`, `pages`, `size`, `snapshot` et `categories`. Les catégories proposées proviennent des données accessibles avant application des filtres. Une recherche vide retourne `items: []`, `total: 0` et la page 1. Une page trop élevée revient à la dernière page disponible.

La borne `snapshot` exclut les dépôts et publications plus récents pendant la navigation. Une actualisation ou un changement de filtre renouvelle cette borne. Les modifications de statut, d’audience et d’habilitation sont prises en compte à chaque requête et peuvent changer les résultats.

## Vérification

Définir `TEST_DATABASE_URL` pour une base PostgreSQL de test où le rôle peut créer un schéma. À la racine du dépôt, dans un environnement Python dédié, exécuter les commandes suivantes sous Windows.

```powershell
python -m pip install -r backend/requirements-test.txt
python -m unittest discover -s tests -v
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
node --test frontend/tests/agendaDates.test.js
python -m pip install playwright
python -m playwright install chromium
python tests/ui/search_browser.py -v
```

Les tests de navigateur chargent le build React et transmettent les requêtes à FastAPI dans un schéma PostgreSQL isolé. Ils couvrent la pagination au clavier, la recherche sans résultat, la largeur de 320 pixels, le dépôt après filtrage, la lecture seule des pièces, la prise en charge, le retrait d’une habilitation et la publication d’une annonce.
