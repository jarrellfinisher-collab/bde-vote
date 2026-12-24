# BDE-Vote — Application web progressive (PWA)

## Ce qui est fourni
| Élément | Fichier / adresse |
|---|---|
| Manifeste | `/manifest.webmanifest` (mode `standalone`, couleurs de la charte, icônes 192 et 512 px, icône « maskable ») |
| Service worker | `/sw.js` (servi à la racine, portée `/`, version calculée à partir des fichiers précachés) |
| Icônes | `static/img/icons/` (générées par `scripts/generer_icones.py`), `apple-touch-icon` 180 px |
| Métadonnées Apple | `apple-mobile-web-app-capable`, titre, barre d'état, encoche (`viewport-fit=cover`, marges `env(safe-area-inset-*)`) |
| Page hors connexion | `/hors-ligne/` (générique, **sans aucune donnée personnelle**) |
| Mises à jour | bandeau « Une nouvelle version est disponible » → bouton « Mettre à jour » (jamais de rechargement automatique, en particulier pendant un vote) |
| Invitation à installer | bouton « Installer l'application » (Chrome, Edge, Android) ; sur iPhone/iPad, indication « Partager puis Sur l'écran d'accueil » |

## Ce qui n'est JAMAIS mis en cache
Le service worker ne stocke **aucune page HTML** : bulletins, choix, résultats (publiés ou non), pages d'administration, espace personnel, tout passe toujours par le réseau.
Seuls sont conservés les fichiers statiques publics (`/static/` : CSS, JS, polices, logos) et la page hors connexion.
Les requêtes autres que `GET` (donc **le vote**) ne sont jamais interceptées : **voter exige le serveur**, sans file d'attente hors ligne.
Vérifié en navigateur réel : après navigation dans l'espace étudiant, le cache contient 12 entrées, toutes sous `/static/` ou `/hors-ligne/`.

## Installer l'application
- **Android (Chrome), Windows/macOS (Chrome, Edge)** : bouton « Installer l'application » en bas de page, ou menu du navigateur → « Installer ».
- **iPhone / iPad (Safari)** : Partager → « Sur l'écran d'accueil » (Safari ne propose pas d'invite automatique).

## Prérequis de production
HTTPS obligatoire (les navigateurs refusent les service workers hors HTTPS, sauf `localhost`). Le serveur doit servir `/sw.js` et `/manifest.webmanifest` à la racine (c'est le cas via Django).

## Limites
Pas de notifications push, pas de synchronisation hors ligne (volontaire pour le secret du vote). L'installation sur iOS dépend de la version de Safari.
