# Mettre BDE-Vote sur PostgreSQL (Windows / PowerShell)

Testé sur PostgreSQL 16 : migrations, 77 tests automatiques (dont le test de votes simultanés) et scripts d'exploitation.

## 1. Installer PostgreSQL
```powershell
winget install PostgreSQL.PostgreSQL.16
```
(ou l'installateur sur postgresql.org). Notez le mot de passe du compte `postgres` demandé pendant l'installation.
Ajoutez les outils au PATH de la session :
```powershell
$env:Path += ";C:\Program Files\PostgreSQL\16\bin"
psql --version
```

## 2. Créer l'utilisateur et la base
```powershell
psql -U postgres -c "CREATE USER bde_vote WITH PASSWORD 'ChoisissezUnMotDePasseFort' CREATEDB;"
psql -U postgres -c "CREATE DATABASE bde_vote OWNER bde_vote;"
```
`CREATEDB` est nécessaire uniquement pour lancer les tests (Django crée une base temporaire `test_bde_vote`).

## 3. Configurer le projet
Dans le dossier du projet, remplacez le contenu de `.env` par celui de `.env.postgresql` (fourni), en y mettant votre mot de passe :
```
DB_ENGINE=postgresql
DB_NAME=bde_vote
DB_USER=bde_vote
DB_PASSWORD=ChoisissezUnMotDePasseFort
DB_HOST=localhost
DB_PORT=5432
```
puis :
```powershell
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py demo_data --ouvert      # données de démonstration (mode développement uniquement)
python manage.py runserver
```

## 4. Vérifier
```powershell
python manage.py test
```
Attendu : tous les tests passent, **sans** « skipped » (le test de votes simultanés ne s'exécute que sur PostgreSQL).
Si « permission denied to create database » : l'utilisateur n'a pas `CREATEDB` (`psql -U postgres -c "ALTER USER bde_vote CREATEDB;"`).

## 5. Double authentification de l'administrateur
Avec `BDE_2FA_ADMIN=True` (défaut), le premier accès administrateur affiche un QR code à scanner avec une application d'authentification, puis 8 codes de secours **affichés une seule fois**.
Pour un essai rapide en local : `BDE_2FA_ADMIN=False` dans `.env`. Téléphone perdu : `python manage.py reset_2fa MATRICULE`.

## 6. Pour aller plus loin
Rôles à privilèges réduits, sauvegardes chiffrées, Redis, proxy : voir `docs/EXPLOITATION.md`.

## Mot de passe `postgres` inconnu (installation par winget)
`winget install` installe PostgreSQL en mode silencieux : **aucun mot de passe ne vous est demandé**, donc vous ne le connaissez pas
(erreur « authentification par mot de passe échouée pour l'utilisateur postgres »). Essayez d'abord `postgres` ; sinon, réinitialisez-le
dans un PowerShell **ouvert en administrateur** :
```powershell
$bin  = "C:\Program Files\PostgreSQL\16\bin"
$data = "C:\Program Files\PostgreSQL\16\data"
Copy-Item "$data\pg_hba.conf" "$data\pg_hba.conf.sauvegarde"
(Get-Content "$data\pg_hba.conf") -replace 'scram-sha-256','trust' -replace 'md5','trust' | Set-Content "$data\pg_hba.conf"
Restart-Service postgresql-x64-16
& "$bin\psql.exe" -U postgres -h localhost -c "ALTER USER postgres PASSWORD 'NouveauMotDePasse123';"
Copy-Item "$data\pg_hba.conf.sauvegarde" "$data\pg_hba.conf" -Force
Restart-Service postgresql-x64-16
```
Pendant ces quelques secondes, PostgreSQL accepte les connexions locales sans mot de passe : la dernière étape remet la configuration d'origine.
Le nom du service s'affiche avec `Get-Service *postgres*`.

## Problèmes fréquents
| Message | Cause | Solution |
|---|---|---|
| `Connection refused` (port 5432) | Le service PostgreSQL n'est pas démarré | Services Windows → « postgresql-x64-16 » → Démarrer |
| `password authentication failed` | Mauvais `DB_PASSWORD` | Vérifiez `.env` ; `ALTER USER bde_vote PASSWORD '...'` |
| `database "bde_vote" does not exist` | Base non créée | Étape 2 |
| `psql` introuvable | PATH | Étape 1 |
