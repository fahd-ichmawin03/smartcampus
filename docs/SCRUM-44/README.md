# Connecteurs du campus · Démonstration locale uniquement

Aucun accès au SI réel de l’école. Le fournisseur Demo lit backend/si_demo.json. La version 1 du contrat est [campus-v1.schema.json](campus-v1.schema.json), générée depuis Batch.model_json_schema(). La validation métier vérifie aussi l’unicité des clés, les références, les intervalles et les heures ambiguës à Casablanca.

```text
Annuaire fictif ─┐
Groupes fictifs ─┼→ Source.fetch → Batch v1 → aperçu transactionnel → confirmation administrateur
Agenda fictif ───┘                              ↓                           ↓
                                           si_runs                si_links et tables métier
```

## Démonstration sur une copie de recette

Dans une base dédiée, disposer d’un administrateur de test créé avec backend.manage_auth. Utiliser des images propres à cette démo et une valeur temporaire de POSTGRES_PASSWORD hors Git. Vérifier que le projet et le port sont libres. Depuis la racine, dans PowerShell

```powershell
$env:SC_SI_DEMO='1'
$env:PORTAL_PORT='18144'
$env:API_IMAGE='sc-demo-si-api:local'
$env:FRONTEND_IMAGE='sc-demo-si-ui:local'
docker compose -p sc-demo-si up --build -d --wait
```

Ouvrir http://localhost:18144/admin/comptes. Lancer l’aperçu. Sur une base vierge il annonce deux comptes inactifs, un groupe, deux adhésions et un événement. Confirmer dans les cinq minutes. Un nouvel aperçu annonce six éléments inchangés. Les comptes créés ont un secret aléatoire aussitôt haché et ne peuvent pas ouvrir de session. Aucun changement des habilitations ou suppression automatique. Pour désactiver mettre SC_SI_DEMO à 0 et recréer uniquement le service api de ce projet. Les données de test restent en base. Arrêter par docker compose -p sc-demo-si stop.

Les routes /api/admin/si (GET), /preview et /apply (POST sous ce préfixe) exigent une session administrateur active vérifiée en transaction. Le corps d’application contient preview (UUID de l’aperçu) et confirm (true). Le verrou PostgreSQL sérialise les imports. L’aperçu utilise un point de sauvegarde annulé, seuls le journal technique et les séquences PostgreSQL peuvent avancer. L’application consomme une fois l’aperçu du même administrateur, contrôle la source et recompte les opérations. En conflit le lot entier est refusé. Le compteur rejected porte sur les lots. En cas de panne de base, réponse 503 et reprise manuelle avec nouvel aperçu. Aucun retry réseau pour une lecture locale.

## Cartographie et hypothèses à confirmer pour F15 et RG06

| Domaine et autorité pressentie | Correspondance et droits | Fréquence envisagée et incidents |
|---|---|---|
| Annuaire, DSI | clé externe stable vers auth_users.id. Aucun rattachement automatique par adresse, aucune promotion. | Quotidien en lecture, conflit de rôle ou d’adresse à arbitrer par la DSI. |
| Scolarité, responsable pédagogique | course_groups et course_members, uniquement les identités importées. Nom du groupe géré par la source, ajouts seuls. | Avant semestre puis quotidien. Liste incomplète ou révocation à traiter manuellement. |
| Planning, service des études | agenda_events, début et fin locaux convertis avec Africa/Casablanca, audience étudiant ou enseignant. | Horaire envisagé. Modification concurrente de version rejetée. |
| IdP, DSI | couple issuer et sub vers compte actif déjà associé. Droits décidés localement. | À chaque connexion. Refuser issuer, audience ou signature invalides. |

Toutes les fréquences sont proposées. Le mode actuel est manuel. Demander les dictionnaires officiels, la politique de conservation, les responsables de traitement, les règles de révocation et de récupération, le texte validé de F15 et RG06, le bac à sable, les comptes autorisés et les accords de sécurité. Aucun transfert avant validation.

## Contrat SSO futur

[Configuration indicative](oidc.example.json). Aucun endpoint de connexion SSO actif. backend/si_identity.py teste seulement le rattachement d’un sujet fourni par un vérificateur simulé. Un véritable IdP local n’a pas été provisionné dans le budget disque disponible. Conserver l’authentification locale. Un client maintenu tel qu’Authlib devra échanger un code unique avec PKCE S256 et redirect URI exacte sous HTTPS. Découverte et JWKS depuis l’issuer préautorisé uniquement. Vérifier signature avec algorithmes autorisés, issuer exact, audience, azp si nécessaire, expiration, nonce et state liés à la session, à usage unique. Ne jamais accepter de rôle déclaré par le navigateur. Rejeter les sujets non liés, désactivés et collisions. Vérifier rotation JWKS, rejeu, erreur réseau et horloge en bac à sable avant d’ouvrir la connexion. Pour les seules lectures distantes, prévoir deux nouvelles tentatives temporisées au maximum en cas de panne transitoire.

La récupération des comptes institutionnels revient au service d’identité. Pour les comptes locaux, faire valider un canal hors bande, réponse uniforme, limitation de débit, jeton à usage unique de courte durée stocké sous forme d’empreinte, révocation des sessions et journal sans jeton. Aucun courriel ni changement de mot de passe réel dans cette livraison.
