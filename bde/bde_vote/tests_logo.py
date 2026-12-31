"""Affichage du logo institutionnel et prise en charge hors connexion."""
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from .context import logo_dit


class LogoDitTests(TestCase):
    @patch("bde_vote.context.logo_dit", return_value=None)
    def test_sans_logo(self, _logo):
        r = self.client.get(reverse("accueil"))
        self.assertEqual(r.status_code, 200)
        self.assertNotContains(r, 'class="logo-dit')
        self.assertContains(r, "Dakar Institute of Technology")
        self.assertNotIn("logo-dit", self.client.get(reverse("pwa_sw")).content.decode())

    @patch("bde_vote.context.logo_dit", return_value="img/dit/logo-dit.png")
    def test_logo_clair_en_entete_et_en_pied_de_page(self, _logo):
        r = self.client.get(reverse("accueil"))
        self.assertContains(r, "img/dit/logo-dit-clair.png", count=2)
        self.assertContains(r, 'alt="Dakar Institute of Technology"', count=2)
        self.assertIn("img/dit/logo-dit-clair.png", self.client.get(reverse("pwa_sw")).content.decode())

    @patch("bde_vote.context.finders.find", return_value=None)
    def test_detection_sans_fichier(self, _find):
        self.assertIsNone(logo_dit())
