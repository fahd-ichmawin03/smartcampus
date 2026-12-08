# SmartCampus

Projet réalisé dans le cadre du module DevOps. Le frontend React permet de se connecter à l’espace privé. Le backend FastAPI expose la documentation interactive sur `/docs`.

## Démarrer avec Docker Compose

Dans PowerShell, saisir le mot de passe PostgreSQL de manière masquée, puis démarrer les services et initialiser le schéma.

```powershell
$dbSecret = Read-Host "Mot de passe PostgreSQL" -AsSecureString
$env:POSTGRES_PASSWORD = [System.Net.NetworkCredential]::new('', $dbSecret).Password
docker compose up -d --build
docker compose exec api python -m backend.manage_auth init-db
docker compose exec api python -m backend.manage_auth create-user personne@example.org
Invoke-RestMethod http://localhost:8080/api/database-check
Remove-Item Env:POSTGRES_PASSWORD
```

`create-user` demande le mot de passe du compte deux fois, sans écho. Utiliser au moins 12 caractères. Pour toute nouvelle commande Compose, renseigner à nouveau `POSTGRES_PASSWORD` dans le terminal. Si le volume PostgreSQL existe déjà, saisir le mot de passe actuellement configuré sur le rôle. La variable d’environnement initialise uniquement un volume neuf.

La commande `init-db` met aussi à jour une base du sprint 1. Les comptes existants reçoivent le rôle « Étudiant ». Pour un nouveau compte, `create-user` utilise ce même rôle par défaut. Pour choisir un rôle, ajouter par exemple `--role "Agent administratif"` ou `--role "Administrateur"` à la commande.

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
| `GET /api/database-check` | Vérifier la connexion PostgreSQL et obtenir le nom de la base. |

Les mots de passe sont hachés avec scrypt et un sel aléatoire. PostgreSQL conserve l’empreinte des jetons et enregistre un événement dans `auth_security_events` au troisième échec consécutif pour un e-mail. Une connexion réussie remet le compteur à zéro.

## Gérer les habilitations des agents

Après la mise à jour, exécuter `python -m backend.manage_auth init-db` sur la base de l’application pour créer le catalogue des types de demandes et les habilitations. Dans **Gestion des comptes**, l’administrateur coche ou décoche un type de demande pour un agent administratif. Chaque changement est enregistré immédiatement. Un changement de rôle qui retire le rôle d’agent administratif supprime ses habilitations. Le traitement des demandes relève du sprint 3.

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
kubectl --context minikube apply -f k8s/
kubectl --context minikube rollout status deployment/smartcampus-postgres
kubectl --context minikube rollout restart deployment/smartcampus
kubectl --context minikube rollout status deployment/smartcampus
kubectl --context minikube exec deployment/smartcampus -- python -m backend.manage_auth init-db
kubectl --context minikube exec -it deployment/smartcampus -- python -m backend.manage_auth create-user personne@example.org
kubectl --context minikube port-forward service/smartcampus 8080:80
```

Le schéma s’initialise une seule fois pour la base partagée. Les services peuvent également utiliser une chaîne de connexion `DATABASE_URL` fournie par leur environnement.

## Exécuter les tests

```powershell
python -m pip install -r backend/requirements-test.txt
python -m unittest discover -s tests -v
```

Pour inclure les tests d’intégration, définir `TEST_DATABASE_URL` dans le terminal avec la chaîne de connexion d’une base PostgreSQL de test accessible, puis relancer la commande. Le rôle doit pouvoir créer un schéma. La suite crée un schéma isolé et le supprime après les tests.
