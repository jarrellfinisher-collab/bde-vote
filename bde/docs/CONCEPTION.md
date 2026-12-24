# BDE-Vote — Conception

Document de conception rédigé à partir du dossier universitaire et des instructions du projet. Il décrit le modèle de données, les états,
les règles métier, les transactions et l'analyse du secret du vote. Le code livré le met en œuvre (cinq applications Django).

## 1. Acteurs et permissions
| Fonction | Administrateur | Directeur de campagne | Étudiant |
|---|:-:|:-:|:-:|
| Créer / modifier une élection, fixer le calendrier | ✔ | | |
| Importer la liste électorale (CSV / Excel .xlsx) | ✔ | | |
| Enregistrer une liste + créer le compte du directeur | ✔ | | |
| Valider / refuser candidatures et programmes | ✔ | | |
| Ouvrir, clôturer le vote, publier les résultats | ✔ | | |
| Suivre la participation (compteurs), journal d'audit, procès-verbal | ✔ | | |
| Compléter la fiche de sa liste (nom, slogan, logo, membres) | | ✔ (avant l'ouverture) | |
| Rédiger / soumettre / corriger son programme | | ✔ (avant l'ouverture) | |
| Consulter les listes et **programmes validés** | ✔ (tout) | ✔ (sa liste + validées) | ✔ (validées) |
| Voter (une fois, ou vote blanc) | | si inscrit | si inscrit |
| Résultats | après clôture | après publication | après publication |

Les droits sont vérifiés **côté serveur** (décorateur `role_requis`, contrôle d'objet dans chaque vue, 403 sinon).

## 2. Modèle de données
```mermaid
erDiagram
    UTILISATEUR ||--o{ INSCRIPTION_ELECTORALE : "est inscrit"
    ELECTION ||--o{ INSCRIPTION_ELECTORALE : "liste électorale"
    ELECTION ||--o{ CANDIDATURE : "présente"
    UTILISATEUR ||--o{ CANDIDATURE : "dirige (directeur)"
    CANDIDATURE ||--|| PROGRAMME : "possède"
    CANDIDATURE ||--o{ MEMBRE : "compte"
    ELECTION ||--o{ BULLETIN : "contient"
    CANDIDATURE |o--o{ BULLETIN : "reçoit (NULL = vote blanc)"
    UTILISATEUR |o--o{ JOURNAL_AUDIT : "acteur"
    ELECTION |o--o{ JOURNAL_AUDIT : "concerne"

    UTILISATEUR { string matricule UK; string nom; string prenom; string email; string filiere; string role; bool is_active; bool doit_changer_mdp }
    ELECTION { string titre; string annee_universitaire; datetime debut_campagne; datetime fin_campagne; datetime debut_vote; datetime fin_vote; string statut }
    INSCRIPTION_ELECTORALE { bool a_vote }
    CANDIDATURE { string nom; string slogan; image logo; string statut; string motif_refus }
    PROGRAMME { text resume; text axes; pdf document; string statut; string commentaire_admin }
    MEMBRE { string nom_complet; string poste }
    BULLETIN { uuid id PK }
    JOURNAL_AUDIT { datetime date; string matricule_acteur; string action; string detail; ip ip }
```
**Il n'existe volontairement aucune relation entre `UTILISATEUR` (ou `INSCRIPTION_ELECTORALE`) et `BULLETIN`.**

### Contraintes d'intégrité
- `Utilisateur.matricule` unique, normalisé en majuscules ; rôle ∈ {admin, directeur, étudiant}.
- `InscriptionElectorale` : unicité (élection, électeur) → pas de doublon ; électeur en `PROTECT`.
- `Candidature` : unicité (élection, nom) et (élection, directeur) ; `Programme` en OneToOne.
- `Bulletin` : `PROTECT` vers élection et candidature (aucun suffrage supprimé en cascade) ; `candidature = NULL` ⇔ vote blanc.
- `Election.clean()` : campagne < fin campagne ≤ début vote < fin vote ; année universitaire `AAAA-AAAA+1`.

### États
```mermaid
stateDiagram-v2
    direction LR
    state "Élection" as E {
        [*] --> Preparation
        Preparation --> Ouvert : ouvrir (≥1 liste validée, liste électorale non vide)
        Ouvert --> Clos : clôturer
        Clos --> Publie : publier
    }
```
- **Candidature** : en attente → validée | refusée ; toute modification de la fiche la remet « en attente ».
- **Programme** : brouillon → soumis → validé | à corriger → brouillon… ; toute modification le remet en « brouillon ».
- Fiches, programmes et liste électorale sont **verrouillés** dès que l'élection n'est plus en préparation (ou que l'heure d'ouverture du vote est passée).

## 3. Règles métier et exigences
Origine : **D** = dossier universitaire · **P** = proposition supplémentaire · **V** = décision prise par défaut, **à faire valider** par vous.

| Id | Règle | Origine | Test automatisé |
|---|---|:-:|---|
| EX-01 | Seuls les inscrits sur la liste électorale votent | D | `test_non_inscrit_refuse`, `test_directeur_non_inscrit_et_admin_ne_votent_pas` |
| EX-02 | Un seul vote par étudiant, définitif | D | `test_vote_unique_et_definitif` |
| EX-03 | Vote uniquement dans la plage horaire et vote ouvert | D | `test_hors_plage_horaire`, `test_vote_ferme_si_non_ouvert` |
| EX-04 | Vote blanc possible | D | `test_vote_blanc` |
| EX-05 | Programme visible seulement après validation | D | `test_programme_invisible_avant_validation` |
| EX-06 | Programme non modifiable une fois le vote ouvert | D | `test_programme_verrouille_quand_vote_ouvert`, `test_liste_et_programme_verrouilles_quand_vote_ouvert` |
| EX-07 | Vote secret : identité et bulletin séparés | D | `test_anonymat_du_modele`, `test_identifiants_de_bulletins_non_sequentiels`, `test_aucune_trace_du_vote_dans_le_journal` |
| EX-08 | Aucun résultat avant la clôture | D | `test_aucun_resultat_avant_cloture` |
| EX-09 | Contrôle d'accès par rôle | D | `test_directeur_et_etudiant_sans_acces_administration`, `test_changement_statut_admin_seulement` |
| EX-10 | Votes simultanés : un seul bulletin valide | P (consigne qualité) | `VoteSimultaneTests` (PostgreSQL) |
| EX-11 | Création de compte étudiant par matricule + e-mail de la liste importée | P | `test_inscription_*` |
| EX-12 | Confirmation du vote avant enregistrement | P | `test_sans_confirmation_rien_n_est_enregistre` |
| EX-13 | Journal d'audit (jamais les votes), procès-verbal avec empreinte SHA-256, QR code d'accès | P | `test_aucune_trace_du_vote_dans_le_journal`, `test_qr_code_reserve_a_l_admin` |
| V-01 | Les résultats clos mais non publiés ne sont visibles que de l'administrateur | V | `test_depouillement_et_publication` |
| V-02 | Pourcentages calculés sur l'ensemble des votants (blancs compris) ; égalité signalée sans départage | V | `test_depouillement_et_publication` |
| V-03 | Un directeur de campagne peut voter s'il figure sur la liste électorale ; un administrateur ne vote pas | V | `test_directeur_non_inscrit_et_admin_ne_votent_pas` |
| V-04 | Un directeur par liste, une liste par directeur et par élection | V | contrainte base de données |
| V-05 | Ouverture possible avant l'heure de début ; le vote ne s'ouvre réellement qu'à l'heure fixée | V | `test_hors_plage_horaire` |
| V-06 | Verrouillage de connexion : 5 échecs → 15 min ; mot de passe ≥ 10 caractères | V | `test_verrouillage_apres_echecs` |

## 4. Transactions (PostgreSQL)
- **Vote** : `transaction.atomic()` + `select_for_update()` sur l'inscription de l'électeur ; dans la même transaction : contrôle de `a_vote`,
  nouveau contrôle de la période, création du bulletin, passage de `a_vote` à vrai. Un test avec 6 requêtes simultanées le vérifie ;
  retirer le verrou fait échouer ce test (6 bulletins au lieu d'1 — vérifié par un essai de mutation).
- **Changement de statut** : transaction avec verrou sur l'élection. **Import** de la liste électorale : transaction atomique.

## 5. Secret du vote — analyse
| Point examiné | Constat |
|---|---|
| Clés étrangères | `Bulletin` → élection, liste ; aucune vers un utilisateur ni une inscription. |
| Identifiants | UUID aléatoires (un entier séquentiel aurait révélé l'ordre de dépôt). |
| Horodatages | Aucun sur `Bulletin` ni sur `InscriptionElectorale` (`a_vote` est un booléen). |
| Journal applicatif | Ne consigne jamais un vote ; les connexions d'étudiants ne sont pas consignées (seuls admin/directeurs et échecs de connexion). |
| Administration Django | `Bulletin` et `InscriptionElectorale` non exposés ; calendrier et fiches verrouillés après ouverture. |
| Exports | CSV et procès-verbal : agrégats uniquement. |
| Sauvegardes, journaux du serveur web, accès direct à la base | **Hors du code** : voir risques résiduels (`AUDIT.md`). |

Ce système ne garantit **pas un anonymat absolu** : il supprime les liens techniques triviaux. Une évaluation indépendante est nécessaire avant toute élection réelle.
