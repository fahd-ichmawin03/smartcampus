# SCRUM-37 · Centre de notifications

Dans **Notifications**, choisir **Toutes**, **Non lues** ou **Lues**, puis sélectionner le type de notification. Les filtres se combinent. Sur mobile, le menu donne accès au même centre.

- Le compteur du menu et la carte de l’accueil indiquent le total des notifications non lues du compte. Le compteur de l’onglet **Non lues** tient compte du type sélectionné.
- **Marquer comme lue** permet de lire une notification sans ouvrir le dossier ou l’annonce. **Tout marquer comme lu** s’applique à l’ensemble du compte, même si des filtres masquent certaines notifications. Une indication le rappelle quand d’autres types contiennent des messages non lus.
- Cliquer sur la carte ou activer son titre au clavier marque la notification comme lue et ouvre le dossier ou l’annonce. Une carte sans destination disponible passe simplement à l’état **Lue**. Si l’enregistrement échoue, le centre affiche l’erreur et permet de réessayer. **Retour aux notifications** ramène à la liste.
- Le centre se met à jour après une action, au retour dans l’onglet et toutes les 60 secondes lorsque l’onglet est visible. **Actualiser** conserve les filtres et ne recharge pas la page. En cas d’erreur, une nouvelle tentative permet de vérifier l’état enregistré.
- Sur l’accueil, dans **Annonces** et dans **Mes annonces**, cliquer sur une carte ouvre une fenêtre de lecture. **Fermer** ou la touche Échap ramène à la carte en conservant les filtres et la page. Les boutons de copie, de modification, de publication et d’archivage restent indépendants.
- Les notifications restent internes au portail. Aucun e-mail ni SMS n’est envoyé.

[Étudiant](student.png) · [Mobile](mobile.png) · [Agent](agent.png) · [Administration](admin.png) · [Dossier ouvert](dossier.png) · [Lecture d’une annonce](annonce.png)

## Mise en service

Exécuter `python -m backend.manage_auth init-db` avec la configuration PostgreSQL de l’application avant de lancer la nouvelle API. La migration `08_notification_links.sql` ajoute deux références facultatives et un index pour le compteur. Les anciennes notifications restent consultables dans **Informations**. Elles conservent leur état de lecture et restent sans lien, faute d’identifiant fiable.

Les nouvelles notifications de demande et de publication reçoivent la référence dans la transaction de l’opération d’origine. La liste contrôle à nouveau les droits du destinataire. Si l’habilitation a été retirée ou que la publication est archivée, le message indique que la cible est indisponible et le lien disparaît. Même en suivant un ancien lien, l’API de destination vérifie les droits en vigueur.

## API

Les routes utilisent la session Bearer et déduisent le destinataire de cette session.

| Méthode et chemin | Résultat |
| --- | --- |
| `GET /api/notifications` | Liste personnelle par identifiant décroissant. Chaque élément porte le type `request`, `announcement` ou `info` et les informations de la cible autorisée, le cas échéant. |
| `GET /api/notifications/unread-count` | Champ `unread_count` du compte. Le tableau de bord utilise la même requête de comptage. |
| `PUT /api/notifications/{id}/read` | HTTP 204 pour une notification du compte, HTTP 404 si elle est absente ou appartient à autrui. |
| `PUT /api/notifications/read-all` | HTTP 204. Seules les notifications encore non lues du compte reçoivent une date de lecture. |
| `GET /api/search/announcements?item_id={id}` | Recherche de la publication dans l’audience du compte. Une annonce inaccessible donne une liste vide. |

Une session expirée entraîne une réponse HTTP 401 et un retour à la connexion. La lecture individuelle et la lecture groupée préservent la première date de lecture.

## Tests

Définir `TEST_DATABASE_URL` sur une base PostgreSQL de test où le rôle peut créer un schéma. Depuis la racine du projet, utiliser un environnement Python dédié et exécuter les commandes suivantes sous Windows.

```powershell
python -m pip install -r backend/requirements-test.txt
python -m unittest discover -s tests -v
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
node --test frontend/tests/agendaDates.test.js
python -m pip install playwright
python -m playwright install chromium
python -m unittest discover -s tests/ui -p "*_browser.py" -v
```

Les tests Chromium utilisent le build React et le client FastAPI dans un schéma PostgreSQL isolé. Ils vérifient les filtres à 320 pixels, la lecture au clavier, les compteurs, l’isolation des destinataires, les liens après révocation, la reprise après erreur réseau, la mise à jour sans navigation et l’expiration de session.
