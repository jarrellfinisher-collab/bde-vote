"""Tests PWA : manifest, service worker, icônes, page hors connexion, accès pendant les contrôles 2FA / mot de passe."""
import json
from pathlib import Path

from django.conf import settings
from django.test import override_settings
from django.urls import reverse
from PIL import Image

from vote.tests import BaseCas


class PwaTests(BaseCas):
    def test_manifeste_valide_et_installable(self):
        r = self.client.get(reverse("pwa_manifest"))
        self.assertEqual(r.status_code, 200)
        self.assertIn("manifest+json", r["Content-Type"])
        m = json.loads(r.content)
        self.assertEqual((m["display"], m["start_url"], m["scope"], m["lang"]), ("standalone", "/", "/", "fr"))
        self.assertEqual((m["theme_color"], m["background_color"]), ("#142D4E", "#F4F6FA"))
        tailles = {(i["sizes"], i["purpose"]) for i in m["icons"]}
        self.assertTrue({("192x192", "any"), ("512x512", "any"), ("512x512", "maskable")} <= tailles)

    def test_icones_existent_avec_les_bonnes_dimensions(self):
        dossier = Path(settings.BASE_DIR) / "static" / "img" / "icons"
        for nom, taille in (("icon-192.png", 192), ("icon-512.png", 512), ("icon-maskable-512.png", 512), ("apple-touch-icon.png", 180)):
            self.assertEqual(Image.open(dossier / nom).size, (taille, taille), nom)

    def test_service_worker_entetes_et_regles_de_securite(self):
        r = self.client.get(reverse("pwa_sw"))
        self.assertEqual(r.status_code, 200)
        self.assertIn("javascript", r["Content-Type"])
        self.assertEqual(r["Service-Worker-Allowed"], "/")
        self.assertIn("no-cache", r["Cache-Control"])
        js = r.content.decode()
        self.assertIn('requete.method !== "GET"', js)          # le vote (POST) n'est jamais intercepté
        self.assertIn('requete.mode === "navigate"', js)       # navigations : réseau uniquement
        self.assertEqual(js.count("cache.put("), 1)            # une seule écriture en cache ...
        self.assertLess(js.index('url.pathname.startsWith("/static/")'), js.index("cache.put("))  # ... réservée à /static/
        for interdit in ("/vote/", "/resultats/", "/elections/", "/gestion-django/"):
            self.assertNotIn(interdit, js.split("self.addEventListener(\"install\"")[0].split("PRECACHE = [")[1])

    def test_page_hors_ligne_sans_donnee_personnelle(self):
        self.connecter("ETU0", "MotDePasse-Etu000")
        r = self.client.get(reverse("pwa_hors_ligne"))
        self.assertEqual(r.status_code, 200)
        for perso in ("ETU0", "E0", "Etu", self.election.titre, "Déconnexion"):
            self.assertNotContains(r, perso)

    def test_gabarit_declare_manifest_et_metadonnees_apple(self):
        r = self.client.get(reverse("accueil"))
        for attendu in ('rel="manifest"', 'rel="apple-touch-icon"', 'apple-mobile-web-app-capable', 'viewport-fit=cover'):
            self.assertContains(r, attendu)

    @override_settings(BDE_2FA_ADMIN=True)
    def test_ressources_pwa_accessibles_pendant_le_controle_2fa(self):
        self.connecter("ADM1", "MotDePasse-Admin1")
        self.assertEqual(self.client.get(reverse("elections:liste")).status_code, 302)   # 2FA exigée ailleurs
        for nom in ("pwa_sw", "pwa_manifest", "pwa_hors_ligne"):
            self.assertEqual(self.client.get(reverse(nom)).status_code, 200, nom)       # mais pas de redirection ici

    def test_ressources_pwa_accessibles_pendant_le_changement_de_mot_de_passe(self):
        from comptes.models import Utilisateur
        Utilisateur.objects.filter(matricule="ETU1").update(doit_changer_mdp=True)
        self.connecter("ETU1", "MotDePasse-Etu001")
        self.assertEqual(self.client.get(reverse("accueil")).status_code, 302)
        for nom in ("pwa_sw", "pwa_manifest", "pwa_hors_ligne"):
            self.assertEqual(self.client.get(reverse(nom)).status_code, 200, nom)
