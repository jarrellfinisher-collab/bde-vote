# Tests en navigateur réel (optionnels)

Ils complètent les tests Django : ils pilotent un vrai Chromium (sans interface) pour vérifier ce que les tests Python ne voient pas.

| Script | Vérifie |
|---|---|
| `audit_responsive.mjs` | 19 pages × 11 largeurs (320, 360, 375, 390, 414, 480, 768, 1024, 1280, 1440, 1920 px) × 4 profils : **aucun débordement horizontal**, aucun texte < 11,5 px, aucune erreur console ni réponse HTTP ≥ 400 ; captures d'écran à 390 et 1440 px |
| `pwa.mjs` | service worker actif, **contenu du cache (uniquement `/static/` et `/hors-ligne/`)**, page hors connexion sans donnée personnelle, vote (POST) impossible hors ligne, installabilité Chrome, manifeste et icônes, métadonnées Apple, détection et application d'une mise à jour |

## Installation (une fois)
```powershell
mkdir navigateur; cd navigateur; npm init -y
npm install puppeteer-core @sparticuz/chromium
```
(Copier ensuite les scripts `.mjs` dans ce dossier, ou ajuster `NODE_PATH`.)

## Lancement
Terminal 1 : le serveur avec des données de démonstration
```powershell
$env:DJANGO_DEBUG="True"; $env:BDE_2FA_ADMIN="False"
python manage.py migrate; python manage.py demo_data --ouvert
python manage.py runserver 8777 --noreload
```
Terminal 2 :
```powershell
$env:ROLES = Get-Content tests_navigateur/roles.json -Raw
node audit_responsive.mjs
$env:SRV_PID = "<PID du serveur>"; node pwa.mjs
```
`ROLES` décrit les profils, pages et identifiants de démonstration. Un audit qui ne liste aucune page ne prouve rien : vérifiez que le rapport affiche bien les pages auditées.
