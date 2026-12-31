# Logo du DIT dans BDE-Vote

## Ajouter le logo
1. Obtenez le logo **officiel** auprès du DIT (service communication) et vérifiez ses conditions d'utilisation (usage académique, charte graphique, zone de protection).
2. Déposez le fichier dans `static/img/dit/` sous le nom `logo-dit.svg` (idéal) ou `logo-dit.png` (fond transparent, 600 px de large minimum) ou `logo-dit.webp`.
3. Relancez le serveur. Aucune autre modification de code n'est nécessaire.

## Où il apparaît
| Endroit | Détail |
|---|---|
| En-tête (ordinateur et téléphone) | à côté de « BDE-Vote », sur une **tuile blanche** : le logo n'est jamais recoloré, quelles que soient ses couleurs ; hauteur 34 px (26 px sur téléphone), proportions d'origine, lien vers dit.sn |
| Pied de page | tuile blanche, 44 px de haut |
| Application mobile (PWA) | l'en-tête ci-dessus s'affiche aussi dans l'application installée ; le logo est précaché pour l'affichage hors connexion de la page générique |
| Sans logo déposé | le site fonctionne normalement ; le nom « Dakar Institute of Technology » reste affiché en texte |

## Icône de l'application installée (écran d'accueil du téléphone)
Trois variantes, à choisir selon la charte du DIT :
```powershell
python scripts/generer_icones.py                 # BDE-Vote seul (coche blanche sur bleu) — actuel
python scripts/generer_icones.py --icone mixte   # coche BDE-Vote + logo du DIT en bandeau blanc
python scripts/generer_icones.py --icone dit     # logo du DIT seul sur fond blanc
```
Les variantes `mixte` et `dit` exigent `static/img/dit/logo-dit.png` (le script ne lit pas le SVG : exportez-en un PNG). Le logo est seulement redimensionné proportionnellement.
Après changement : `git add . ; git commit ; git push`, puis désinstaller / réinstaller l'application sur le téléphone (les icônes installées ne se mettent pas à jour toutes seules).

## Règles à respecter
- Ne pas déformer, recadrer, recolorer ni ajouter d'effet au logo ; conserver une zone de protection autour.
- Ne pas laisser croire que BDE-Vote est un service officiel du DIT sans son accord : indiquer « réalisé dans le cadre d'un projet universitaire » si nécessaire.
