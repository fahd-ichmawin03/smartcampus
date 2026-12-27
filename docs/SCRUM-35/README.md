# SCRUM-35 · Justificatifs des demandes

**La politique de conservation reste à valider par l’établissement.** La configuration livrée désactive les nouveaux dépôts. Les valeurs utilisées dans les tests et les captures sont réservées aux données fictives.

## Droits et parcours

| Compte | Consulter et télécharger | Déposer |
| --- | --- | --- |
| Étudiant propriétaire de la demande | Oui, jusqu’à expiration | Oui, sur une demande ouverte et si la durée est configurée |
| Agent habilité pour le type de demande | Oui, tant que l’habilitation est active et la pièce disponible | Non |
| Autre étudiant, agent sans habilitation, administrateur, enseignant | Non | Non |

Dans **Mes demandes**, ouvrir **Déposer une demande**, choisir le type puis saisir la description. Dans **Justificatifs**, choisir un ou plusieurs fichiers. Vérifier les noms et tailles, puis utiliser **Retirer** pour corriger la sélection. Les fichiers restent dans le navigateur jusqu’au clic sur **Soumettre ma demande**. L’envoi sans pièce reste possible.

Le serveur valide les fichiers puis enregistre la demande, l’historique, les pièces, leur journal et les notifications dans une seule transaction PostgreSQL. Un fichier refusé ou une erreur de stockage empêche la création de tout le dossier. L’étudiant peut corriger sa sélection sans ressaisir sa description.

Après l’envoi, cliquer sur **Consulter** pour compléter une demande ouverte. Choisir un fichier puis cliquer sur **Ajouter le justificatif**. Le nom, la taille et la date limite de téléchargement apparaissent sous le formulaire. Chaque téléchargement passe par l’API authentifiée. L’agent accède aux pièces depuis **Traitement des demandes**. La clôture conserve l’accès aux pièces non expirées et bloque tout nouvel ajout.

## Installation et conservation

1. Installer les dépendances avec `python -m pip install -r backend/requirements.txt`, puis exécuter `python -m backend.manage_auth init-db` avant le démarrage de l’API. Avec Compose, reconstruire l’image API, exécuter `docker compose run --rm api python -m backend.manage_auth init-db` puis `docker compose up -d api`. La migration rejouable `06_attachments.sql` crée les tables et les index.
2. Garder `ATTACHMENT_RETENTION_DAYS` vide jusqu’à la décision de l’établissement. Pour une recette isolée avec de faux documents, une valeur temporaire de `7` permet de tester le dépôt. Utiliser un entier de 1 à 9 999 jours sans zéro initial. Une valeur absente ou invalide désactive les dépôts. La lecture des pièces déjà conservées reste possible jusqu’à leur échéance.
3. Après validation, définir cette variable dans l’environnement de l’API, dans l’environnement Compose ou dans `smartcampus-config` sur Kubernetes. Recréer le conteneur ou redémarrer le déploiement pour appliquer le changement.

À chaque dépôt, PostgreSQL calcule une échéance fixe à partir de la date du dépôt et du nombre de périodes de 24 heures configuré. Un changement de configuration s’applique aux dépôts suivants. Les requêtes excluent immédiatement les pièces expirées. Au démarrage puis toutes les heures, l’API lance la suppression des pièces expirées et inscrit les purges dans le journal. En cas d’indisponibilité de PostgreSQL, elle signale l’échec puis réessaie au cycle suivant.

Les fichiers sont enregistrés dans `request_attachments.content` en `bytea`, dans le volume persistant PostgreSQL. Aucun répertoire public ne les expose. Les opérations de dépôt, de téléchargement et de purge enregistrent dans `attachment_events` les identifiants de demande, de pièce et d’acteur, l’action et l’horodatage. Les purges automatiques n’ont pas d’acteur utilisateur. Chaque écriture du journal partage la transaction de l’opération. Le journal exclut le nom et le contenu des pièces.

**Décisions en attente** — confirmer la durée après dépôt, les modalités de purge, la conservation du journal et le traitement des sauvegardes. La purge vise les documents de la base active. Les événements du journal sont conservés séparément, sans purge automatique dans cette version. Les sauvegardes et les fichiers téléchargés restent indépendants de cette purge.

## Formats et API

La limite proposée est de cinq pièces actives par demande et 5 242 880 octets par fichier. La limite de taille est vérifiée pendant la lecture, y compris sans `Content-Length`. Le serveur vérifie l’extension, le type MIME et le contenu avec Pillow ou pikepdf. Les images JPEG et PNG doivent être statiques et ne pas dépasser 16 millions de pixels. Les PDF doivent avoir au moins une page et ne peuvent être chiffrés ou contenir de pièce jointe intégrée. Aucun antivirus n’est inclus.

Les noms ont une seule extension et au plus 120 caractères. Les lettres, chiffres, espaces, parenthèses, apostrophes, tirets et traits de soulignement sont acceptés. Les chemins, caractères de contrôle et noms de périphériques réservés sont rejetés. Le nom ne sert jamais de chemin de stockage.

| Route | Contrat |
| --- | --- |
| `GET /api/requests/attachments/policy` | Renvoie les limites et la durée de conservation au formulaire étudiant |
| `POST /api/requests/with-attachments` | Corps `multipart/form-data` avec `type_code`, `description`, `file_count` et un champ `files` par pièce. Le nombre annoncé doit correspondre aux fichiers reçus. Renvoie 201 avec la demande créée |
| `POST /api/requests` | Envoi JSON habituel pour une demande sans pièce, même quand les dépôts sont désactivés |
| `GET /api/requests/{id}/attachments` | Renvoie les métadonnées des pièces visibles, les limites, la durée et l’état d’ouverture de la demande |
| `POST /api/requests/{id}/attachments` | Corps binaire brut, en-tête `X-Filename` encodé avec `encodeURIComponent` et `Content-Type` parmi `application/pdf`, `image/jpeg`, `image/png`. Renvoie 201 avec l’identifiant et l’échéance |
| `GET /api/requests/{id}/attachments/{uuid}` | Force le téléchargement avec `Content-Disposition: attachment`, `nosniff` et `Cache-Control: private, no-store` |

Ces routes utilisent le jeton Bearer de la session. Une session invalide reçoit 401, un rôle interdit 403, une demande inaccessible ou une pièce absente ou expirée 404. Une demande clôturée ou un quota atteint donne 409. Les erreurs de taille, de format et de nom donnent respectivement 413, 415 et 422. L’absence de durée lors d’un dépôt ou une panne de stockage donne 503.

## Vérification

Avec `TEST_DATABASE_URL` pointant vers une instance PostgreSQL de test, exécuter les commandes suivantes depuis la racine.

```sh
python -m pip install -r backend/requirements-test.txt
python -m unittest discover -s tests -v
node --test frontend/tests/agendaDates.test.js
npm --prefix frontend run build
```

Les tests de `tests/test_attachments.py` couvrent la persistance, les droits, le retrait d’habilitation, les formats, la taille, les noms, les dépôts concurrents, l’expiration, la purge et l’annulation transactionnelle en cas d’erreur du journal.

Consulter le formulaire avant envoi [sur ordinateur](submission.png) et [sur mobile](submission-mobile.png), puis les vues [étudiant](student.png), [agent habilité](agent.png) et [mobile](mobile.png).
