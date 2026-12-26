# TP7 • SmartCampus et Ansible

Les deux pages statiques du laboratoire sont accessibles sur [web1](http://127.0.0.1:8084/) et [web2](http://127.0.0.1:8085/). Elles ne lancent ni React, ni FastAPI, ni PostgreSQL. L'état Terraform est propre à ce dossier. Laisser `infra/terraform`, le Jenkinsfile principal et les autres conteneurs intacts.

## Relancer la démonstration existante

Démarrer Docker Desktop en mode Linux. Ouvrir PowerShell à la racine du dépôt.

```powershell
Set-Location infra/tp-ansible
$c = 'smartcampus-ansible-controller'
docker start $c web1 web2
python -B lab.py inventory
docker exec $c ansible all -m ping
docker exec $c ansible-playbook site.yml
docker exec $c ansible-playbook site.yml
curl.exe -fsSI http://127.0.0.1:8084/
curl.exe -fsSI http://127.0.0.1:8085/
```

Le processus principal des nœuds est sshd. Après un arrêt, le playbook redémarre Nginx. Contrôler les lignes X-Serveur et le dernier PLAY RECAP. Pour mettre le laboratoire en pause, utiliser `docker stop web1 web2 smartcampus-ansible-controller`. Conserver le volume `smartcampus-tp7-secrets`, le dossier du projet à son emplacement actuel et l'état local de Terraform.

## Repartir sur un autre poste

Utiliser une copie neuve des sources, PowerShell, Python 3.10 ou supérieur, Terraform 1.x à partir de 1.10, Docker Desktop et Git. Ajouter Terraform au PATH si nécessaire. Chrome est utilisé par les scripts de preuve. Les commandes suivantes supposent des noms et ports disponibles, aucune instance précédente du laboratoire et un moteur Docker de confiance. Ne pas les lancer sur la démonstration existante.

```powershell
Set-Location infra/tp-ansible
docker version
terraform version
python --version
docker ps -a
Get-NetTCPConnection -State Listen | Where-Object LocalPort -In 8084,8085,2221,2222
$c = 'smartcampus-ansible-controller'
docker build -t smartcampus-controller:tp7 controller
```

Le coffre fourni est chiffré avec le mot de passe du volume d'origine. Pour le réutiliser, restaurer ce volume de manière sécurisée. Pour une démonstration indépendante sans ce volume, conserver le coffre original sous un autre nom hors de group_vars et générer un nouveau secret fictif. Le bloc suivant concerne seulement ce second cas.

```powershell
Move-Item -LiteralPath ansible/group_vars/web/vault.yml -Destination ./vault-original.yml.enc -ErrorAction Stop
```

Créer le contrôleur. Le script d'entrée refuse de créer un mot de passe incompatible si le coffre existe encore.

```powershell
docker run -d --name $c --mount "type=bind,source=$PWD,target=/work" --mount "type=volume,source=smartcampus-tp7-secrets,target=/secrets" smartcampus-controller:tp7
docker logs $c
docker exec $c ansible --version
docker exec $c ansible-lint --version
docker exec $c python3 --version
docker cp "${c}:/secrets/id_ed25519.pub" terraform/noeud/cle.pub
```

Si vous avez déplacé le coffre original, exécuter cette commande pour chiffrer une nouvelle valeur. La clé privée et le mot de passe Vault restent dans /secrets.

```powershell
if (!(Test-Path ansible/group_vars/web/vault.yml)) {
    python -B -c "from stages import create_vault; create_vault()"
}
```

## Créer et configurer les deux nœuds

```powershell
Push-Location terraform
terraform init
terraform fmt -check
terraform validate
terraform plan -out=tfplan
terraform show tfplan
Pop-Location
python -B lab.py check
python -B lab.py create
docker exec $c ansible-playbook site.yml --syntax-check
docker exec $c ansible-lint site.yml
docker exec $c ansible-playbook site.yml
docker exec $c ansible-playbook site.yml
docker exec $c ansible web -b -m command -a "stat -c '%a %U' /etc/smartcampus/app.env"
```

Vérifier chaque code de retour avant de continuer. Le plan doit créer uniquement smartcampus-tp7, smartcampus-noeud:tp7, web1 et web2. Le script create vérifie et applique tfplan, exécute docker ps, lit `terraform output -raw inventaire`, écrit hosts.ini en UTF-8, rattache le contrôleur au réseau et collecte les clés d'hôte publiques depuis Docker. Il teste SSH, l'absence initiale de Nginx, le graphe, ping et os-release. Les ports SSH 2221 et 2222 sont réservés au poste. Le contrôleur utilise le DNS Docker et le port 22. Les droits sudo de deploy sont réservés à ce laboratoire.

## Rejouer la progression pédagogique

Pour reproduire le parcours complet, utiliser une copie isolée sur une infrastructure vierge après `lab.py create`, avant le premier passage du rôle. Conserver une copie des sources. Les scripts réécrivent le playbook et les modèles de cette copie. Partir avec le coffre déjà disponible et le même volume. Déplacer le rôle livré en dehors du répertoire Ansible, puis lancer les étapes.

```powershell
Move-Item -LiteralPath ansible/roles/nginx -Destination ./role-original -ErrorAction Stop
Copy-Item etapes/initial.yml ansible/site.yml
python -B verify.py
python -B stages.py personalize role vault
```

verify.py lance syntax-check, lint, check avec diff, l'installation, les captures et la répétition. La simulation initiale peut échouer car le service manque. stages.py reconstruit le playbook intermédiaire à partir de etapes, teste la désactivation de X-Serveur, restaure true, crée le rôle avec ansible-galaxy, contrôle la surcharge puis ajoute les tâches Vault. La dernière étape prépare un plan de destruction sans l'appliquer. Les preuves sont écrites dans ../../rapports/tp7-ansible. Utiliser une copie séparée pour préserver les originaux.

## Reconstruction volontaire du TP7

Cette opération détruit les deux nœuds du laboratoire et leurs modifications locales. Elle a déjà été réalisée une fois. Pour une autre séance, lancer `python -B lab.py preview-destroy` et lire le plan. Vérifier les quatre suppressions du TP7 et les identités avant de poursuivre. La procédure conserve le contrôleur et son volume.

```powershell
python -B lab.py destroy
python -B lab.py rebuild
python -B final_check.py
```

Le script final vérifie le rôle, capture les deux pages, contrôle 750 root et 600 root, exige un second passage sans changement et un plan Terraform vide. La capture automatique suppose Chrome dans Program Files. Les commandes Docker exigent l'accès au moteur local.

## Intégration Jenkins sur Docker CI

Le job SmartCampus-Pipeline suit la branche */main avec le Jenkinsfile racine. Il nécessite un agent Linux avec Bash, Python et venv, le client Docker et un accès au moteur dédié tcp://docker-ci:2375 sur le réseau privé smartcampus-ci. Réserver cet accès aux jobs de confiance. Le job SmartCampus est indépendant.

Le script infra/test-postgres.sh démarre PostgreSQL 16 avec un mot de passe aléatoire et un port éphémère sur le moteur CI. Il renseigne TEST_DATABASE_URL pour les tests Python puis arrête ce conteneur temporaire.

Après la construction de SmartCampus, le stage TP7 lance bash ci.sh depuis infra/tp-ansible. Le script construit le contrôleur, génère une clé temporaire et adapte la connexion du provider dans une copie de la configuration Terraform. Il crée les deux nœuds dans Docker CI, génère leur inventaire, vérifie SSH, la syntaxe et le lint, applique le rôle deux fois et contrôle les réponses HTTP, les permissions et le dernier plan. Il détruit ensuite les ressources du test. Si la destruction échoue, conserver le conteneur Terraform indiqué dans le journal pour récupérer son état.

Le test contrôle la présence de l’en-tête du coffre versionné et utilise un coffre éphémère pour le déploiement. Il ne valide pas le mot de passe du coffre du poste. Aucun secret Jenkins supplémentaire ni agent Windows ne sont requis pour ce stage. La démonstration locale, Minikube et le TP6 restent indépendants. Ne pas rediriger ce script vers Docker Desktop.

## Variante Windows facultative et rapport

Le Jenkinsfile de ce dossier est une proposition non exécutée. Utiliser un agent Windows dédié windows-tp7 avec un espace de travail persistant, Python, Terraform, Docker et le plugin Credentials Binding. Prévoir smartcampus-ssh de type SSH Username with private key pour deploy, clé Ed25519 du laboratoire sans phrase secrète, et vault-pass de type Secret file correspondant au coffre chiffré. Réserver le moteur à ce job de confiance, conserver son état Terraform et protéger son volume de secrets. Ne jamais fournir ces credentials à une branche non approuvée. Le pipeline refuse les plans de remplacement ou destruction. Le Jenkinsfile racine reste indépendant.

Les captures PNG sont des sorties directes de Chrome. Les sorties console sont des journaux texte. Les premiers journaux PowerShell peuvent être en UTF-16, les suivants en UTF-8. Pour recompiler le rapport avec TeX Live, depuis rapports/tp7-ansible, lancer `pdflatex -halt-on-error Rapport_TP7_Ansible_SmartCampus.tex` en gardant le sous-dossier screenshots.
