# BDE-Vote — Rapport de revue de code et de sécurité

**Périmètre examiné** : l'ensemble du dépôt (`bde_vote`, `comptes`, `elections`, `campagnes`, `vote`, `resultats`, gabarits, migrations, tests).
**Moyens** : lecture du code, 84 tests automatisés exécutés sur **PostgreSQL 16**, analyse statique `bandit`, `manage.py check --deploy`,
essai de mutation sur la protection contre le double vote.
**Non vérifié** : rendu dans un navigateur, MySQL, envoi réel d'e-mails, déploiement réel.

## Constats corrigés lors de cette revue
| Niveau | Constat | Preuve | Correction | Test |
|---|---|---|---|---|
| ÉLEVÉ | Identifiants de bulletins séquentiels : l'ordre des bulletins reproduit l'ordre des votes, rapprochable d'un horodatage externe | `vote/models.py` (BigAutoField) | UUID aléatoire ; migration `0002` qui refuse de s'exécuter si des bulletins existent | `test_identifiants_de_bulletins_non_sequentiels` |
| ÉLEVÉ | L'interface d'administration Django permettait de modifier le calendrier, les fiches et programmes (ou supprimer une liste) après l'ouverture du vote | `elections/admin.py`, `campagnes/admin.py` | Lecture seule / suppression refusée dès que l'élection n'est plus en préparation | `VerrouAdminDjangoTests` |
| MOYEN | Pas de test de votes simultanés alors que c'est une exigence | — | `VoteSimultaneTests` ; la suppression du verrou fait échouer le test (6 ≠ 1) | idem |
| MOYEN | `demo_data --force` pouvait créer, hors mode debug, un superutilisateur au mot de passe connu | `comptes/management/commands/demo_data.py` | Option `--force` supprimée : commande réservée à `DJANGO_DEBUG=True` | `DemoDataTests` |
| FAIBLE | Tests de rôles incomplets (directeur/étudiant sur les pages d'administration, admin/directeur non inscrits qui votent) | — | Tests ajoutés | `RolesTests` |

## Points vérifiés sans défaut
Double vote et vote hors période (contrôle dans la transaction) · éligibilité · choix validé côté serveur (liste validée de l'élection ou vote blanc) ·
résultats masqués avant clôture, même pour l'administrateur · CSRF (testé) · redirection `next` validée par Django · pas de SQL brut (ORM) ·
XSS (auto-échappement des gabarits, CSP sans script ni style en ligne) · IDOR (objets filtrés par élection/propriétaire) ·
fichiers téléversés (signature PDF, image validée, noms aléatoires, servis par des vues contrôlées) · fixation de session (Django) ·
`bandit` : 1 alerte faible (générateur pseudo-aléatoire de la commande de démonstration, sans enjeu de sécurité).

## Risques résiduels et points ouverts
| Niveau | Risque | Recommandation |
|---|---|---|
| ÉLEVÉ (hors code) | Les journaux du serveur web / proxy (heure + adresse IP + session de la requête de vote) et l'ordre physique des lignes en base peuvent aider à rapprocher un électeur de son bulletin | Ne pas journaliser les requêtes `POST /vote/` avec identité, restreindre l'accès à la base et aux sauvegardes, chiffrer les sauvegardes ; évaluation indépendante avant usage réel |
| MOYEN | Un administrateur système ayant accès direct à PostgreSQL voit les inscriptions et les bulletins (le secret repose sur l'absence de lien, pas sur du chiffrement) | Séparer les rôles d'exploitation ; limiter les accès |
| MOYEN | Le verrouillage de connexion et la limitation d'envoi d'e-mails utilisent le cache mémoire (par processus) et l'adresse `REMOTE_ADDR` : derrière un proxy, toutes les requêtes semblent venir de la même IP | Redis partagé et transmission fiable de l'IP cliente (configuration du proxy) |
| MOYEN | Décisions métier V-01 à V-06 prises par défaut | Les faire valider (voir `CONCEPTION.md`) |
| FAIBLE | Pas de double authentification pour l'administrateur ; anciens logos/PDF remplacés restent sur le disque ; Excel `.xls` non pris en charge | À traiter selon le besoin |

## Conclusion
Le projet est **prêt pour des tests supplémentaires** (recette fonctionnelle, vérification visuelle, MySQL le cas échéant).
Il n'est **pas prêt pour une élection réelle** sans évaluation indépendante et durcissement de l'exploitation (journaux, accès base, sauvegardes).


## Conformité aux 12 skills backend (revue complémentaire)
| Skill | Constat | Action / preuve |
|---|---|---|
| 01 Architecte | Dépendances circulaires entre applications : `comptes` dépendait d'`elections` (accueil, signaux), `elections` de `campagnes` | `comptes` redevient un socle sans dépendance : accueil/aide déplacés dans `bde_vote/views.py` (couche de composition), signaux d'audit déplacés dans `elections/signals.py`. Reste **une** dépendance déclarée `elections` → `campagnes`, via `apps.get_model` dans `elections/services.py` (règle d'ouverture du vote). |
| 02 Django | Conventions respectées ; configuration sensible par variables d'environnement | `check --deploy` sans alerte |
| 03 Base de données | Contraintes d'unicité, `PROTECT`, UUID des bulletins | `ModelesTests`, `test_anonymat_du_modele` |
| 04 RBAC | Contrôle côté serveur + par objet | `RolesTests`. La gestion des étudiants se fait par import/retrait de la liste électorale ; la désactivation d'un compte passe par l'administration Django (pas d'écran dédié). |
| 05 Moteur d'élection | La logique sensible était dans les vues | **Services métier** : `vote/services.py` (vote), `elections/services.py` (statuts, tableau de bord), `campagnes/services.py` (décisions de validation) ; vues allégées. `ServicesTests` |
| 06 Secret du vote | Voir `CONCEPTION.md` §5 | UUID, aucun horodatage, journal sans vote |
| 07 Optimisation ORM | N+1 recherchés par test (nombre de requêtes identique avec 2 ou 17 listes) ; `EXPLAIN ANALYZE` du dépouillement sur 20 000 bulletins : 3,3 ms avec l'index existant sur `election_id` | `RequetesSQLTests` ; **aucun index ajouté** (aucun besoin mesuré) ; N+1 corrigé sur l'accueil du directeur (`select_related("programme")`) |
| 08 Formulaires | Validation serveur, messages en français | `FormulairesTests` (dates incohérentes, mot de passe faible, nom en double, compte admin) |
| 09 Audit sécurité | Voir sections précédentes | — |
| 10 Tests | Scénarios obligatoires tous couverts | voir `CONCEPTION.md` §3 ; ajouts : vote après clôture par l'horaire, migrations synchronisées, concurrence |
| 11 Migrations | Aller-retour `migrate vote 0001` puis `migrate` vérifié sur PostgreSQL ; migration `0002` protégée contre la perte de bulletins | test `test_modeles_et_migrations_synchronises` |
| 12 Revue de code | Code mort supprimé (propriété `etapes` en double, imports inutilisés) | `pyflakes` |

## Incident de revue à connaître
Le dépôt contenait des fichiers que je n'avais pas écrits (journal d'audit, procès-verbal, notifications e-mail, commande de démonstration, réglages `BDE_NOM`).
En ajoutant le bandeau d'élection, j'ai **écrasé par erreur `bde_vote/context.py`**, qui contenait une fonction `branding` déclarée dans les réglages. Je l'ai
reconstituée à partir des réglages (`BDE_NOM`, `BDE_ETABLISSEMENT`) ; si l'original faisait autre chose, il faut le restaurer depuis votre copie.


## Mise à jour — durcissement de l'exploitation
| Risque résiduel d'origine | État | Détail |
|---|---|---|
| Journaux web / proxy / base pouvant relier un électeur à son bulletin | **Atténué** | Filtre de journalisation, Gunicorn sans journal d'accès, exemple Nginx excluant `/vote/`. Reste : équipements hors de votre contrôle, ordre physique des lignes en base (voir `EXPLOITATION.md` §6). |
| Accès direct à la base | **Atténué** | Rôles PostgreSQL à privilèges réduits (bulletins immuables pour l'application, rapport sans accès aux données sensibles), testés sur PostgreSQL 16. Un DBA super-utilisateur garde tous les droits. |
| Sauvegardes | **Traité** | Sauvegarde et restauration chiffrées, testées (clé erronée et fichier altéré refusés). |
| Cache en mémoire par processus / IP derrière un proxy | **Traité** | `REDIS_URL` et `DJANGO_TRUSTED_PROXIES` (lecture de `X-Forwarded-For` non falsifiable). Redis non testé dans l'environnement. |
| Pas de double authentification administrateur | **Traité** | TOTP + codes de secours + anti-rejeu + limitation des essais. |
| Évaluation indépendante | **Ouvert** | À commander ; dossier à lui remettre décrit dans `EXPLOITATION.md` §5. |


## Vérification en navigateur réel (Chromium headless)
- **Responsive** : 19 pages × 11 largeurs × 4 profils. Défauts trouvés puis corrigés : débordement de 12 px sur mobile (gouttières `g-5` de Bootstrap), libellés des chiffres clés trop longs à 320 px, textes de 10,9 px (étiquettes), lien « Lire le programme » masqué sur mobile (information importante), valeurs de tableaux empilés alignées à droite et peu lisibles. Résultat final : aucun débordement ni erreur console.
- **PWA** : 13 vérifications (service worker, contenu du cache limité à `/static/` et `/hors-ligne/`, hors connexion sans donnée personnelle, POST de vote impossible hors ligne, installabilité Chrome sans erreur, manifeste, icônes, métadonnées Apple, mise à jour).
- **Erreur de méthode corrigée** : un premier audit a affiché « 0 problème » alors qu'il n'avait audité aucune page (liste de pages non transmise). Il a été refait en vérifiant le nombre de pages parcourues (19).
- **Palette** : la couleur secondaire officielle `#64748B` ne respecte pas le contraste AA sur le fond de la charte (4,4:1) ; un dérivé plus foncé est utilisé (voir `CHARTE_GRAPHIQUE.md`).
- Non vérifié : Safari / Firefox / WebKit (seul Chromium a été utilisé), appareils physiques iPhone/Android, installation réelle sur l'écran d'accueil.
