# BDE-Vote — Charte graphique et design system

Direction : **Moderne universitaire**. Valeurs : confiance, transparence, neutralité, sérieux démocratique.
Tout le style est centralisé dans `static/css/bde.css` (variables CSS + surcharges Bootstrap 5). Aucun style en ligne.

## Identité
| Élément | Valeur |
|---|---|
| Titres | Space Grotesk (variable 300-700) |
| Texte et interfaces | Manrope (variable 200-800) ; chiffres des données en Manrope gras |
| Bleu institutionnel | `#174EA6` (liens, boutons, accents) |
| Bleu nuit | `#142D4E` (en-tête, titres, filets forts) |
| Bleu lumineux | `#2F6FEB` (survol des boutons, focus, grands chiffres, barres de progression) |
| Bleu clair | `#EAF1FC` (bandeaux de titre, survols, tableaux) |
| Fond / surface | `#F4F6FA` / `#FFFFFF` |
| Texte | `#172033` |
| Texte secondaire | `#64748B` officiel → **`#586A82` utilisé** (voir contrastes) |
| Bordures | `#DFE5ED` (fines) · `#AEBACD` (fortes, dérivée) |
| États | succès `#1E7B4B` · erreur `#B3261E` · alerte `#FFF1CC` sur `#5A3B00` |

### Contrastes mesurés (WCAG AA = 4,5:1 pour le texte courant)
| Combinaison | Ratio | Décision |
|---|---|---|
| Texte `#172033` / fond `#F4F6FA` | 15,0:1 | ✔ |
| Blanc / bleu `#174EA6` | 7,9:1 | ✔ |
| Blanc / bleu lumineux `#2F6FEB` | 4,6:1 | ✔ (boutons au survol) |
| Texte secondaire officiel `#64748B` / blanc | 4,8:1 | ✔ sur surface blanche |
| `#64748B` / fond `#F4F6FA` | **4,4:1** | ✘ → remplacé par le dérivé `#586A82` (5,1:1) |
| `#64748B` / bleu clair `#EAF1FC` | **4,2:1** | ✘ → idem |
| Bleu lumineux `#2F6FEB` / fond | **4,2:1** | ✘ en petit texte → réservé aux grands chiffres, focus, barres (éléments non textuels ou grands) |
| Bleu lumineux `#2F6FEB` / bleu nuit | **3,0:1** | ✘ → texte accent sur nuit : dérivé `#8FB3F5` (6,6:1) |

Polices **auto-hébergées** (`static/fonts/`, sous-ensembles latin + latin-ext : accents français, œ, ç). Licence **SIL OFL 1.1**
(usage, embarquement et redistribution libres ; textes de licence fournis dans le dossier). Repli : Segoe UI, system-ui, Arial.

## Échelle typographique
| Usage | Police | Taille | Graisse | Interligne |
|---|---|---|---|---|
| h1 | Space Grotesk | 1,75 → 2,5 rem (fluide) | 700 | 1,15 |
| h2 | Space Grotesk | 1,35 → 1,75 rem | 700 | 1,15 |
| h3 / h4 | Space Grotesk | 1,25 / 1,05 rem | 700 | 1,15 |
| Corps | Manrope | 1 rem | 450 | 1,65 |
| Petit texte | Manrope | 0,875 rem | 450 | 1,5 |
| Étiquette de section | Space Grotesk | 0,75 rem, capitales, +0,12 em | 700 | — |
| Chiffres (participation, scores, comptes à rebours) | Manrope, chiffres tabulaires (police des données numériques : le « 1 » de Space Grotesk prêtait à confusion) | 2,25 → 3,25 rem | 800 | 1 |

Longueur de ligne limitée à 68 caractères. Espacement négatif léger (-0,015 em) sur les titres.

## Espacements, formes
Base 0,25 rem : 0,25 · 0,5 · 1 · 1,5 · 2,5 · 4 rem. **Un seul rayon (3 px)**, aucun dégradé, aucune ombre portée.
La hiérarchie vient de la typographie, des filets (2 px bleu nuit en tête de section, 1 px entre lignes) et de l'espace blanc.

## Composition des pages
Le rythme de page vient d'aplats pleins en alternance (bleu nuit, bleu institutionnel, teinte `#E8EEF8`, blanc), jamais de dégradé :
bandeau d'élection (bleu) sur toutes les pages connectées, bandeau de titre pleine largeur (teinte + filet bleu), chiffres clés réels en grand,
parcours numéroté, tableaux à en-tête bleu nuit, bandeau d'action « Le vote est ouvert », écran de connexion partagé (aplat nuit / formulaire),
pied de page en trois colonnes. Les chiffres affichés viennent de la base de données.

## Composants
Boutons (primaire bleu, secondaire contour, succès/danger pour les actions de scrutin, états hover/active/focus/disabled) ·
champs de formulaire (bordure 1 px, focus bleu + contour) · tableaux (filet nuit, en-têtes en capitales, ligne survolée teintée) ·
étiquettes d'état (rectangulaires, capitales) · frise des étapes du scrutin (numérotée, sans icône) · messages (bandeau gauche coloré) ·
bulletin de vote (liste de lignes identiques, sélection par bandeau bleu) · fiche clé/valeur (`dl.fiche`) · barres de progression natives `<progress>`.

## Vérification par rapport aux directives
| Directive | Application |
|---|---|
| Pas de cartes systématiques | Données en **tableaux**, sections séparées par des filets. Un seul type de panneau blanc (formulaires, récapitulatif du vote). |
| Pas de dégradés décoratifs | Aucun. Bandes pleines `#142D4E`. |
| Pas de violet dominant | Aucun violet. |
| Pas d'icônes partout | **Aucune icône** (texte seul). Seul glyphe : « ✓ » dans la frise. |
| Pas de multiplication des arrondis | Rayon unique 3 px. |
| Pas d'ombres fortes | Aucune ombre portée (deux étiquettes ont un filet intérieur de 1 px). |
| Graphiques non décoratifs | Barres `<progress>` uniquement pour la participation et les résultats (données réelles). |
| Pas de fausses statistiques | Tous les chiffres viennent de la base ; l'accueil public n'en affiche aucun. |
| Pas de photos génériques | Aucune photo. |
| Typographie constante | Space Grotesk + Manrope sur toutes les pages (`bde.css` chargé par `base.html`). |
| Neutralité entre listes | Mêmes dimensions de logo/initiale, même gabarit ; ordre alphabétique en consultation, **aléatoire sur le bulletin**. |
| Responsive, accessible | Navigation repliable, tableaux défilants, focus visible, lien d'évitement, `aria-current` sur la frise, libellés de formulaire, `prefers-reduced-motion`. |

Contrastes calculés (WCAG) : texte/fond 12,4:1 · texte discret/fond 5,4:1 · blanc/bleu institutionnel 7,8:1 · blanc/bleu nuit 13,9:1 ·
lien bleu/fond 7,3:1 · blanc/vert 5,3:1 · blanc/rouge 6,5:1 (tous ≥ 4,5:1).

## Responsive (vérifié en navigateur réel)
19 pages × 11 largeurs (320 à 1920 px) × 4 profils : aucun débordement horizontal, aucun texte inférieur à 11,5 px, aucune erreur console (`tests_navigateur/`).
Sur téléphone, la mise en page est pensée pour **limiter le défilement vertical** sans retirer d'information :
- les tableaux deviennent des **fiches en grille** (titre, puis 2 à 3 champs côte à côte, puis actions) au lieu d'un champ par ligne ;
- le parcours « en quatre étapes » et les garanties de l'accueil se **font glisser** horizontalement (cartes à demi visibles, indication « Faites glisser ») ;
- les boutons principaux sont **côte à côte** ; les fiches clé/valeur gardent libellé et valeur sur la même ligne ;
- rythme resserré (bandeaux, marges, pied de page), chiffres clés en 2×2.
Hauteur de l'accueil à 390 px : 4 719 → 3 448 px ; page d'une élection (administrateur) : 4 419 → 2 869 px.

## Écarts et limites connus
- Le rendu a été relu à partir de captures d'écran fournies par l'utilisateur (accueil, espace étudiant, vote, administration, version mobile) ; les autres pages (résultats, fiche de liste, journal, procès-verbal) n'ont pas été relues visuellement.
- PWA : voir `docs/PWA.md`.
- Pas de mode sombre : il s'écarterait de la palette imposée (fond `#F4F6FA`).
- Quelques composants Bootstrap non utilisés (fenêtres modales, menus déroulants) conservent leurs réglages par défaut.
