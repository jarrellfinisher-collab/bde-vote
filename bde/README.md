# BDE-Vote — élections du Bureau des Étudiants (Django 5.2)

Application web de vote en ligne : l'administration organise le scrutin, chaque liste publie son programme via son
Directeur de campagne, les étudiants votent une seule fois, de façon anonyme.

**Stack** : Python 3.12 · Django 5.2 · PostgreSQL (ou MySQL) · Bootstrap 5.3 (embarqué dans `static/`, aucun CDN).

## Installation

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # puis adapter (clé secrète, base de données…)
docker compose up -d            # PostgreSQL de développement (facultatif)
python manage.py migrate
python manage.py createsuperuser   # crée un compte au rôle « Administrateur »
python manage.py runserver
```
MySQL : `DB_ENGINE=mysql` + `pip install mysqlclient`. SQLite (`DB_ENGINE=sqlite`) est réservé aux tests rapides.
Tests : `python manage.py test` (84 tests, exécutés avec succès sur PostgreSQL 16 : double vote, votes simultanés, anonymat, plage horaire, droits, import, CSRF, verrouillage de l'administration…). Le test de votes simultanés ne s'exécute que sur PostgreSQL. `DB_ENGINE=sqlite` reste possible pour des essais rapides.
Simulation rapide d'une élection (développement uniquement, `DJANGO_DEBUG=True`) :
```powershell
python manage.py simuler_vote --publier              # démo créée si absente, 75 % votent, clôture, publication, résultats affichés
python manage.py simuler_vote --recommencer --taux 60 # repart d'une démonstration neuve, vote encore ouvert (60 % ont voté)
python manage.py simuler_vote --taux 100 --publier   # tout le monde vote
python manage.py demo_data --ouvert --reinitialiser  # seulement les données, sans vote
```
Comptes de démonstration : `ADMIN01`, `DIR01`-`DIR03`, `ETU001`-`ETU040`, mot de passe `Demo-Passw0rd!`. Les votes simulés passent par le service de vote réel (mêmes règles, aucun lien électeur/bulletin, aucune trace au journal).
Durcissement : double authentification administrateur (TOTP), journaux sans trace des votes, rôles PostgreSQL à privilèges réduits, sauvegardes chiffrées (`scripts/`), `REDIS_URL`, `DJANGO_TRUSTED_PROXIES` — voir `docs/EXPLOITATION.md`. Guide PostgreSQL sous Windows : `docs/POSTGRESQL_WINDOWS.md`.
Logo du DIT (en-tête, pied de page, application mobile) : `docs/LOGO_DIT.md`. Comptes, création de compte et scénario de démonstration : `docs/SCENARIO_DEMONSTRATION.md`. Mise en ligne gratuite (démo) : `docs/DEPLOIEMENT_RENDER_NEON.md` (`render.yaml`, `build.sh`, variable `DATABASE_URL`, mode `BDE_DEMO`). PWA installable : `docs/PWA.md`. Tests en navigateur réel (responsive, PWA) : `tests_navigateur/LISEZMOI.md`.
Documentation : `docs/CONCEPTION.md` (modèle, états, exigences, secret du vote), `docs/AUDIT.md` (revue de sécurité), `docs/CHARTE_GRAPHIQUE.md`.

## Interface et accès
- **Page d'accueil publique** (`/`) : présentation, étape en cours, compte à rebours, garanties ; raccourcis `/connexion/`, `/inscription/`, `/aide/`.
- **Créer mon compte** (`/inscription/`) : l'étudiant saisit son matricule + l'e-mail communiqué à l'administration ;
  s'ils correspondent à la liste importée, il reçoit un lien pour choisir son mot de passe (réponse identique dans tous les cas, 5 demandes / 10 min / IP).
- **Affiche d'accès** (admin → élection → *Lien d'accès et QR code*) : QR code + lien, imprimable.
- Design conforme à la charte « Moderne universitaire » (voir `docs/CHARTE_GRAPHIQUE.md`) : Space Grotesk + Manrope, bleus `#174EA6` / `#142D4E`, fond `#F4F6FA`, tableaux, sans dégradés ni icônes décoratives ; frise d'étapes du scrutin, bulletin sobre, confirmation du vote avant enregistrement,
  tableau de bord admin (check-list, participation par filière, journal d'audit, procès-verbal avec empreinte SHA-256), page d'aide / FAQ.

## Déroulement d'une élection
1. **Admin** : *Élections → Nouvelle élection* (calendrier campagne / vote).
2. **Admin** : *Importer les électeurs* (CSV `;`/`,` ou `.xlsx`, colonnes `matricule, nom, prenom, email, filiere`).
   Les comptes sont créés sans mot de passe ; chaque étudiant clique sur « Première connexion » et reçoit un lien
   d'activation par e-mail (en dev, le lien s'affiche dans la console).
3. **Admin** : *Enregistrer une liste* → crée la liste et le compte du Directeur (mot de passe temporaire à changer à la 1re connexion).
4. **Directeur** : complète la fiche (nom, slogan, logo, membres), rédige le programme (PDF facultatif) et le soumet.
5. **Admin** : valide / refuse les candidatures, valide ou demande la correction des programmes.
6. **Admin** : *Ouvrir le vote* → fiches, programmes et liste électorale verrouillés ; vote possible dans la plage horaire.
7. **Admin** : *Clôturer* → dépouillement + export CSV → *Publier les résultats*.

## Sécurité mise en œuvre
- **Secret du vote** : `Bulletin` n'a aucun lien vers l'électeur ni horodatage ; la participation est tracée séparément (`a_vote`).
  Le vote s'effectue dans une transaction avec verrou de ligne (`select_for_update`) : impossible de voter deux fois.
- **Règles métier côté serveur** : inscrit sur la liste, plage horaire, statut ouvert, liste validée, choix contrôlé.
  Aucun résultat avant la clôture (même pour l'admin) ; résultats visibles des électeurs seulement après publication.
- **Contrôle d'accès par rôle** (403 sinon) et par objet (un directeur ne touche que sa liste, un programme non validé reste privé).
- Authentification : mots de passe hachés (PBKDF2), 10 caractères minimum, verrouillage 15 min après 5 échecs,
  changement obligatoire du mot de passe temporaire, sessions de 2 h, déconnexion en POST.
- CSRF sur tous les formulaires, cookies `HttpOnly`/`Secure`/`SameSite`, HTTPS + HSTS en production,
  CSP stricte (aucun script ou style inline), `X-Frame-Options: DENY`, `nosniff`, pas de cache des pages connectées.
- Téléversements : extension + contenu vérifiés (signature `%PDF-`, image validée par Pillow, SVG interdit), taille limitée,
  noms aléatoires, stockage hors du dossier statique, téléchargement via des vues contrôlées.
- Import : taille et nombre de lignes limités, validation ligne par ligne, transaction atomique ; export CSV protégé contre l'injection de formules.
- `DJANGO_SECRET_KEY` obligatoire hors mode debug ; l'interface `/gestion-django/` est personnalisable (`DJANGO_ADMIN_URL`).

## Déploiement (bonus)
```bash
DJANGO_DEBUG=False DJANGO_SECRET_KEY=... DJANGO_ALLOWED_HOSTS=vote.example.sn \
DJANGO_CSRF_TRUSTED_ORIGINS=https://vote.example.sn DJANGO_BEHIND_PROXY=True \
python manage.py collectstatic --noinput && gunicorn bde_vote.wsgi
```
Placer Nginx/Caddy en frontal (TLS). Avec plusieurs processus, configurer un cache partagé (Redis) pour le verrouillage de connexion.
