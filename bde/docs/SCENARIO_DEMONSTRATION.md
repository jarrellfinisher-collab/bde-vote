# BDE-Vote — Comptes, création de compte et scénario de démonstration

## 1. Comment chaque profil obtient son compte
| Profil | Création | Première connexion |
|---|---|---|
| **Administrateur** | en ligne de commande par l'exploitant : `python manage.py createsuperuser` (jamais depuis le site) | matricule + mot de passe (2FA en production) |
| **Directeur de campagne** | par l'administrateur : *Élection → Enregistrer une liste* (matricule, nom, prénom, e-mail, **mot de passe temporaire**) | connexion avec le mot de passe temporaire, **changement obligatoire** immédiat |
| **Étudiant** | par l'administrateur : *Élection → Importer les électeurs* (fichier CSV ou Excel : `matricule, nom, prenom, email, filiere`). Les comptes sont créés **sans mot de passe** | l'étudiant ouvre **« Créer mon compte »**, saisit son **matricule + l'e-mail enregistré**, reçoit un lien, choisit son mot de passe, puis se connecte |

Pourquoi pas d'inscription libre ? Seuls les étudiants figurant sur la liste électorale peuvent voter : le compte ne peut donc être activé que si le couple matricule + e-mail correspond à la liste importée. La réponse du site est identique que le compte existe ou non (pas de fuite d'information), et les demandes sont limitées (5 par 10 minutes).
« Mot de passe oublié » utilise le même mécanisme.

## 2. Sur le site de démonstration
- Comptes déjà activés (mot de passe `Demo-Passw0rd!`) : `ADMIN01`, `DIR01`-`DIR03`, `ETU001`-`ETU040`.
- Comptes **à activer** pour montrer « Créer mon compte » : `NEW01`, `NEW02`, `NEW03` avec les e-mails `new01@example.sn`, `new02@example.sn`, `new03@example.sn`.
- Aucun e-mail réel n'est livré sur le site de démonstration : le **lien d'activation s'affiche à l'écran** (mode `BDE_DEMO` uniquement). Hors démonstration, il n'apparaît que dans l'e-mail.
- `simuler_vote` ne fait jamais voter `NEW01-03` : ils restent disponibles pour la démonstration.

## 3. Scénario de 5 minutes pour le jury
1. **Accueil** : présenter le scrutin, le calendrier, les garanties (1 min).
2. **Créer mon compte** : `NEW01` + `new01@example.sn` → lien affiché → choisir un mot de passe → connexion (1 min).
3. **Vote** : « Voter maintenant » → choisir une liste → page de vérification → confirmer → « Votre vote est enregistré » (1 min). Montrer qu'un second essai est refusé.
4. **Administrateur** (`ADMIN01`) : participation en direct (sans aucun résultat), liste électorale, journal d'audit (aucune trace de vote) (1 min).
5. **Clôture** puis **publication** : résultats, export CSV, procès-verbal (1 min).

Remise à zéro avant un nouvel essai : `python manage.py simuler_vote --recommencer --taux 40` (voir `docs/DEPLOIEMENT_RENDER_NEON.md`).
