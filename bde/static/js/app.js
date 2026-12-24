(function () {
  'use strict';
  function pret(fn) {
    if (document.readyState !== 'loading') { fn(); } else { document.addEventListener('DOMContentLoaded', fn); }
  }
  function pad(n) { return n < 10 ? '0' + n : '' + n; }

  pret(function () {
    // Afficher / masquer le mot de passe
    document.querySelectorAll('[data-toggle-password]').forEach(function (b) {
      b.addEventListener('click', function () {
        var champ = document.getElementById(b.getAttribute('data-toggle-password'));
        if (!champ) { return; }
        var visible = champ.type === 'text';
        champ.type = visible ? 'password' : 'text';
        b.setAttribute('aria-pressed', String(!visible));
        b.textContent = visible ? 'Afficher' : 'Masquer';
      });
    });

    // Comptes à rebours
    var compteurs = document.querySelectorAll('[data-countdown]');
    function tic() {
      var maintenant = Date.now();
      compteurs.forEach(function (el) {
        var cible = Date.parse(el.getAttribute('data-countdown'));
        if (isNaN(cible)) { return; }
        var d = Math.max(0, Math.floor((cible - maintenant) / 1000));
        if (d === 0) { el.textContent = 'maintenant (actualisez la page)'; return; }
        var j = Math.floor(d / 86400), h = Math.floor(d % 86400 / 3600), m = Math.floor(d % 3600 / 60), s = d % 60;
        el.textContent = (j > 0 ? j + ' j ' : '') + pad(h) + ':' + pad(m) + ':' + pad(s);
      });
    }
    if (compteurs.length) { tic(); setInterval(tic, 1000); }

    // Page hors connexion : bouton « Réessayer »
    document.querySelectorAll('[data-recharger]').forEach(function (b) {
      b.addEventListener('click', function () { window.location.reload(); });
    });

    // ---- PWA : service worker, mises à jour, installation ----
    var zone = document.getElementById('zone-installation');
    var estStandalone = window.matchMedia('(display-mode: standalone)').matches || window.navigator.standalone === true;
    if ('serviceWorker' in navigator && window.isSecureContext) {
      var demandeMaj = false;
      var banniere = document.getElementById('maj-disponible');
      var afficherMaj = function (reg) {
        if (!banniere) { return; }
        banniere.hidden = false;
        banniere.querySelector('[data-mise-a-jour]').addEventListener('click', function () {
          demandeMaj = true;
          if (reg.waiting) { reg.waiting.postMessage({ type: 'SKIP_WAITING' }); }
        });
      };
      navigator.serviceWorker.register('/sw.js', { scope: '/' }).then(function (reg) {
        if (reg.waiting && navigator.serviceWorker.controller) { afficherMaj(reg); }
        reg.addEventListener('updatefound', function () {
          var nouveau = reg.installing;
          if (!nouveau) { return; }
          nouveau.addEventListener('statechange', function () {
            if (nouveau.state === 'installed' && navigator.serviceWorker.controller) { afficherMaj(reg); }
          });
        });
      }).catch(function () { /* l'application fonctionne sans service worker */ });
      // Rechargement uniquement quand l'utilisateur a demandé la mise à jour (jamais pendant un vote)
      navigator.serviceWorker.addEventListener('controllerchange', function () {
        if (demandeMaj) { window.location.reload(); }
      });
    }
    var invite = null;
    window.addEventListener('beforeinstallprompt', function (e) {
      e.preventDefault(); invite = e;
      var bouton = document.getElementById('installer-app');
      if (zone && bouton && !estStandalone) { zone.hidden = false; bouton.hidden = false; }
    });
    var boutonInstaller = document.getElementById('installer-app');
    if (boutonInstaller) {
      boutonInstaller.addEventListener('click', function () {
        if (!invite) { return; }
        invite.prompt();
        invite.userChoice.then(function () { invite = null; boutonInstaller.hidden = true; });
      });
    }
    var ios = /iphone|ipad|ipod/i.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
    var aideIos = document.getElementById('aide-ios');
    if (ios && !estStandalone && zone && aideIos) { zone.hidden = false; aideIos.hidden = false; }

    // Impression (affiche d'accès, procès-verbal)
    document.querySelectorAll('[data-print]').forEach(function (b) {
      b.addEventListener('click', function () { window.print(); });
    });

    // Copier le lien d'accès
    document.querySelectorAll('[data-copy]').forEach(function (b) {
      b.addEventListener('click', function () {
        var cible = document.getElementById(b.getAttribute('data-copy'));
        if (cible && navigator.clipboard) {
          navigator.clipboard.writeText(cible.textContent.trim()).then(function () { b.textContent = 'Lien copié'; });
        }
      });
    });
  });
})();
