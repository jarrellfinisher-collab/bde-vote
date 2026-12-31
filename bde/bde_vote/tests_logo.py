"""Logo institutionnel : affiché seulement s'il a été déposé ; jamais d'erreur s'il est absent."""
from pathlib import Path

from django.conf import settings
from django.test import TestCase
from django.urls import reverse
from PIL import Image


class LogoDitTests(TestCase):
    dossier = Path(settings.BASE_DIR) / "static" / "img" / "dit"
    fichier = dossier / "logo-dit.png"

    def tearDown(self):
        self.fichier.unlink(missing_ok=True)

    def test_sans_logo_le_site_fonctionne_et_n_affiche_pas_de_balise_vide(self):
        self.fichier.unlink(missing_ok=True)
        r = self.client.get(reverse("accueil"))
        self.assertEqual(r.status_code, 200)
        self.assertNotContains(r, 'class="logo-dit')
        self.assertContains(r, "Dakar Institute of Technology")        # le nom de l'établissement reste affiché en texte

    def test_avec_logo_il_apparait_en_entete_et_au_pied_de_page(self):
        self.dossier.mkdir(parents=True, exist_ok=True)
        Image.new("RGBA", (600, 240), (35, 124, 120, 255)).save(self.fichier)   # image de test, PAS le vrai logo
        r = self.client.get(reverse("accueil"))
        self.assertContains(r, "img/dit/logo-dit.png", count=2)           # en-tête + pied de page
        self.assertContains(r, 'alt="Dakar Institute of Technology"', count=2)

    def test_service_worker_precache_le_logo_seulement_s_il_existe(self):
        self.fichier.unlink(missing_ok=True)
        self.assertNotIn("logo-dit", self.client.get(reverse("pwa_sw")).content.decode())
        self.dossier.mkdir(parents=True, exist_ok=True)
        Image.new("RGBA", (300, 120), (0, 0, 0, 255)).save(self.fichier)
        self.assertIn("img/dit/logo-dit.png", self.client.get(reverse("pwa_sw")).content.decode())
