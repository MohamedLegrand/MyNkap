// Service worker MyNkap (PWA).
//
// Règles de cache volontairement prudentes pour une application financière :
// - les appels API (/api/...) et toute requête vers un autre domaine (backend,
//   Google Sign-In, paiement) ne passent JAMAIS par le cache : un solde ou une
//   transaction affichés doivent toujours venir du serveur ;
// - navigation (pages) : réseau d'abord, repli sur la coquille de l'app en
//   cache si hors ligne — l'app s'ouvre au lieu d'afficher l'erreur du
//   navigateur ;
// - /assets/* (fichiers Vite au nom haché, donc immuables) : cache d'abord ;
// - autres fichiers statiques (icônes, images, polices) : cache puis mise à
//   jour en arrière-plan.
//
// Incrémenter VERSION invalide tous les caches de la version précédente.
const VERSION = 'v1';
const CACHE_COQUILLE = `mynkap-coquille-${VERSION}`;
const CACHE_STATIQUE = `mynkap-statique-${VERSION}`;
const COQUILLE = ['/', '/manifest.webmanifest', '/icons/icon-192.png', '/logo-mynkap.svg'];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_COQUILLE).then((cache) => cache.addAll(COQUILLE)).then(() => self.skipWaiting()),
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((cles) =>
        Promise.all(
          cles
            .filter((cle) => cle.startsWith('mynkap-') && cle !== CACHE_COQUILLE && cle !== CACHE_STATIQUE)
            .map((cle) => caches.delete(cle)),
        ),
      )
      .then(() => self.clients.claim()),
  );
});

const mettreEnCache = (nomCache, requete, reponse) => {
  if (reponse && reponse.ok && reponse.type === 'basic') {
    const copie = reponse.clone();
    caches.open(nomCache).then((cache) => cache.put(requete, copie));
  }
  return reponse;
};

self.addEventListener('fetch', (event) => {
  const requete = event.request;
  if (requete.method !== 'GET') return;

  const url = new URL(requete.url);
  if (url.origin !== self.location.origin) return;
  if (url.pathname.startsWith('/api/')) return;

  if (requete.mode === 'navigate') {
    event.respondWith(
      fetch(requete)
        .then((reponse) => mettreEnCache(CACHE_COQUILLE, '/', reponse))
        .catch(() => caches.match('/', { cacheName: CACHE_COQUILLE })),
    );
    return;
  }

  if (url.pathname.startsWith('/assets/')) {
    event.respondWith(
      caches.match(requete).then(
        (enCache) => enCache || fetch(requete).then((reponse) => mettreEnCache(CACHE_STATIQUE, requete, reponse)),
      ),
    );
    return;
  }

  event.respondWith(
    caches.match(requete).then((enCache) => {
      const reseau = fetch(requete)
        .then((reponse) => mettreEnCache(CACHE_STATIQUE, requete, reponse))
        .catch(() => enCache);
      return enCache || reseau;
    }),
  );
});
