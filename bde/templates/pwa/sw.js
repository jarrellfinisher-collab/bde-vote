/* BDE-Vote — service worker (version {{ version }})
 *
 * RÈGLES DE SÉCURITÉ (secret du vote, données personnelles) :
 *  - AUCUNE page HTML n'est jamais mise en cache : les navigations passent toujours par le réseau.
 *    Bulletins, choix, résultats, pages d'administration, données personnelles : jamais stockés.
 *  - Seuls sont mis en cache : les fichiers statiques publics (/static/) et une page « hors connexion »
 *    générique, sans aucune donnée personnelle.
 *  - Les requêtes autres que GET (dont le vote) ne sont jamais interceptées : le vote exige le serveur.
 */
const VERSION = "bde-vote-{{ version }}";
const CACHE_STATIQUE = VERSION + "-statique";
const PAGE_HORS_LIGNE = "{% url 'pwa_hors_ligne' %}";
const PRECACHE = [
  PAGE_HORS_LIGNE,
{% for url in precache %}  "{{ url }}",
{% endfor %}];

self.addEventListener("install", (event) => {
  // Pas de skipWaiting automatique : la mise à jour s'applique quand l'utilisateur la demande (bandeau).
  event.waitUntil(caches.open(CACHE_STATIQUE).then((cache) => cache.addAll(PRECACHE)));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((cles) => Promise.all(cles.filter((c) => c.startsWith("bde-vote-") && c !== CACHE_STATIQUE).map((c) => caches.delete(c))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("message", (event) => {
  if (event.data && event.data.type === "SKIP_WAITING") self.skipWaiting();
});

self.addEventListener("fetch", (event) => {
  const requete = event.request;
  if (requete.method !== "GET") return;                 // jamais le vote (POST) ni aucune écriture
  const url = new URL(requete.url);
  if (url.origin !== self.location.origin) return;

  // Navigation : réseau uniquement ; hors connexion, page générique (jamais une page déjà vue)
  if (requete.mode === "navigate") {
    event.respondWith(fetch(requete).catch(() => caches.match(PAGE_HORS_LIGNE)));
    return;
  }
  // Fichiers statiques publics : cache d'abord, rafraîchi en arrière-plan
  if (url.pathname.startsWith("/static/")) {
    event.respondWith(
      caches.open(CACHE_STATIQUE).then((cache) =>
        cache.match(requete).then((enCache) => {
          const reseau = fetch(requete).then((reponse) => {
            if (reponse && reponse.ok) cache.put(requete, reponse.clone());
            return reponse;
          }).catch(() => enCache);
          return enCache || reseau;
        })
      )
    );
  }
  // Tout le reste (API, pages, manifest…) : non intercepté, comportement normal du navigateur.
});
