# Mettre BDE-Vote en ligne gratuitement (Render + Neon)

**Site de démonstration pour le jury** : Render héberge le site (gratuit), Neon héberge la base PostgreSQL (gratuit, permanente).
Le déploiement est décrit dans `render.yaml` (Blueprint) et `build.sh`.

> Ce site contient des **comptes de démonstration publics** (`ADMIN01`, `DIR01`, `ETU001`… / mot de passe `Demo-Passw0rd!`).
> Il ne doit **jamais** servir à une vraie élection. Un bandeau le rappelle sur chaque page.

## Ce qui a été vérifié, et ce qui ne l'a pas été
- **Vérifié localement** (PostgreSQL 16, `DEBUG=False`, Gunicorn) : le script de construction, la commande de démarrage, la lecture de `DATABASE_URL`, les migrations, la création de la démo,
  les fichiers statiques (WhiteNoise), la redirection HTTPS derrière un proxy, le refus des hôtes inconnus, l'absence de trace technique sur les erreurs, et un audit navigateur de 19 pages.
- **Non vérifié** : le déploiement réel sur Render et Neon (je n'ai pas de compte chez eux) : suivez les étapes ci-dessous et signalez-moi toute erreur.

## Limites des offres gratuites (vérifiées sur les documentations officielles)
| | Render (site) | Neon (base) |
|---|---|---|
| Veille | s'endort après 15 min sans visite ; ~1 min pour se réveiller | la base se met en veille après 5 min (réveil de quelques secondes) |
| Données | **fichiers téléversés perdus** à chaque redémarrage / redéploiement | 1 Go |
| Carte bancaire | non demandée | non demandée |

Conséquences : **ouvrez le site 2 minutes avant la soutenance** ; les logos et PDF téléversés ne sont pas durables (les listes affichent alors leur initiale) ; les e-mails d'activation s'écrivent dans les journaux Render (pas d'envoi réel).
La base gratuite de Render n'est **pas** utilisée : elle expire 30 jours après sa création.

## Étape 1 — Mettre le code sur GitHub
Installez Git (`winget install Git.Git`) et créez un compte sur github.com, puis un dépôt vide (privé ou public) nommé `bde-vote`.
```powershell
cd C:\Users\LENOVO\Downloads\bde_vote\bde
git init
git config user.name "Votre Nom"
git config user.email "vous@exemple.com"
git add .
git status          # VÉRIFIEZ qu'aucun fichier « .env » n'apparaît dans la liste
git commit -m "BDE-Vote"
git branch -M main
git remote add origin https://github.com/VOTRE_COMPTE/bde-vote.git
git push -u origin main
```
Le fichier `.gitignore` exclut déjà `.env`, `media/`, `db.sqlite3` et `staticfiles/`. **Ne publiez jamais `.env`** (il contient votre clé secrète).

## Étape 2 — Créer la base chez Neon
1. Créez un compte sur neon.com, puis un projet. Choisissez la région **Europe (Frankfurt)**, proche de Render.
2. Cliquez sur **Connect**. Désactivez l'option **Connection pooling** (on veut la connexion directe : le vote utilise des verrous de ligne).
3. Copiez la chaîne de connexion, de la forme
   `postgresql://UTILISATEUR:MOTDEPASSE@ep-xxxx.eu-central-1.aws.neon.tech/neondb?sslmode=require`

## Étape 3 — Créer le site chez Render
1. Créez un compte sur render.com et connectez votre compte GitHub.
2. **New → Blueprint**, choisissez le dépôt `bde-vote`. Render lit `render.yaml`.
3. Il demande la valeur de **DATABASE_URL** : collez la chaîne Neon, puis **Apply**.
4. Attendez la fin de la construction (migrations + création de la démo). L'adresse du site s'affiche (par ex. `https://bde-vote.onrender.com`).

La clé secrète est générée automatiquement. Les variables importantes sont dans `render.yaml` : `BDE_DEMO=True` (site de démonstration), `BDE_2FA_ADMIN=False` (le mot de passe administrateur étant public, la double authentification serait sans objet), `DJANGO_DEBUG=False`.

## Mettre à jour le site après une modification
```powershell
git add .
git commit -m "Mise à jour"
git push
```
Render redéploie automatiquement à chaque `git push`.

## Étape 4 — Essayer
Ouvrez l'adresse (patientez ~1 minute si le site dormait). Connectez-vous avec `ADMIN01`, `DIR01` ou `ETU001` (mot de passe `Demo-Passw0rd!`).

## Remettre la démonstration à zéro (avant la soutenance)
Depuis votre PC, en visant la base Neon :
```powershell
$env:DATABASE_URL = "postgresql://...votre chaîne Neon..."
$env:BDE_DEMO = "True"; $env:DJANGO_DEBUG = "False"; $env:DJANGO_SECRET_KEY = "cle-locale-quelconque"
python manage.py simuler_vote --recommencer --taux 40      # démo neuve : 40 % ont déjà voté, le vote reste ouvert
Remove-Item Env:DATABASE_URL, Env:BDE_DEMO, Env:DJANGO_DEBUG, Env:DJANGO_SECRET_KEY
```
Pour montrer la clôture et les résultats pendant la soutenance, l'administrateur (`ADMIN01`) les fait lui-même sur le site : *Clôturer le vote*, puis *Publier les résultats*.

## Après la soutenance
Supprimez le service sur Render et le projet sur Neon (le site contient des comptes publics).

## Problèmes fréquents
| Symptôme | Cause probable | Solution |
|---|---|---|
| Construction échouée : `DATABASE_URL` | variable absente | Render → service → Environment → ajouter `DATABASE_URL` |
| `password authentication failed` | mot de passe Neon mal copié | recopier la chaîne complète |
| Erreur SSL à la connexion | `?sslmode=require` manquant | utiliser la chaîne telle que fournie par Neon |
| « CSRF verification failed » | accès par une autre adresse que `https://…onrender.com` | utiliser l'adresse HTTPS fournie par Render |
| « Bad Request (400) » | nom d'hôte non autorisé | ajouter votre domaine dans `DJANGO_ALLOWED_HOSTS` (Render fournit son nom automatiquement) |
| Première page très lente | site endormi (offre gratuite) | attendre ~1 minute |

## Sécurité du déploiement : points à connaître
- L'adresse IP des visiteurs n'est pas exploitable derrière Render (chaîne de proxys non garantie par la documentation) : `DJANGO_TRUSTED_PROXIES` reste à 0. Conséquence : la limitation d'envoi d'e-mails d'activation est **partagée par tous les visiteurs** (5 demandes / 10 min).
- Le site de démonstration n'est pas référencé par les moteurs de recherche (`robots.txt`, en-tête et balise `noindex`) : les identifiants publics affichés dans le bandeau ne doivent pas se retrouver dans les résultats de recherche. Cela n'empêche pas quelqu'un qui connaît l'adresse de l'ouvrir.
- Le verrouillage de connexion est actif (par matricule) ; il est donc possible, sur ce site de démonstration, de verrouiller temporairement un compte en saisissant 5 mauvais mots de passe.
- Un vrai site demanderait : `BDE_DEMO=False`, une 2FA active, un SMTP réel, un stockage durable des fichiers, et `docs/EXPLOITATION.md`.
