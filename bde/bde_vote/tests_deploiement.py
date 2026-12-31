"""Tests du déploiement : DATABASE_URL, mode démonstration, redirection HTTPS, bandeau."""
from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from django.urls import reverse

from bde_vote.dburl import parse_database_url
from elections.models import Election


def lancer(*args):
    sortie = StringIO()
    call_command(*args, stdout=sortie)
    return sortie.getvalue()


class DatabaseUrlTests(TestCase):
    def test_url_neon_avec_ssl_et_caracteres_speciaux(self):
        c = parse_database_url("postgresql://bde_user:p%40ss%2Fw0rd@ep-cool-123.eu-central-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require&inconnu=x")
        self.assertEqual((c["USER"], c["PASSWORD"], c["HOST"], c["NAME"], c["PORT"]), ("bde_user", "p@ss/w0rd", "ep-cool-123.eu-central-1.aws.neon.tech", "neondb", "5432"))
        self.assertEqual(c["OPTIONS"], {"sslmode": "require", "channel_binding": "require"})  # options inconnues ignorées
        self.assertNotIn("DISABLE_SERVER_SIDE_CURSORS", c)

    def test_connexion_poolee_desactive_les_curseurs_serveur(self):
        c = parse_database_url("postgres://u:p@ep-x-pooler.neon.tech:6543/db")
        self.assertTrue(c["DISABLE_SERVER_SIDE_CURSORS"])
        self.assertEqual(c["PORT"], "6543")

    def test_urls_invalides_refusees(self):
        for url in ("mysql://u:p@h/db", "postgresql://u:p@h", "postgresql:///db", "n'importe quoi"):
            with self.assertRaises(ValueError, msg=url):
                parse_database_url(url)


class ModeDemonstrationTests(TestCase):
    @override_settings(DEBUG=False, BDE_DEMO=False)
    def test_refuse_en_production_normale(self):
        for commande in ("demo_data", "simuler_vote"):
            with self.assertRaises(CommandError):
                lancer(commande)
        self.assertFalse(Election.objects.exists())

    @override_settings(DEBUG=False, BDE_DEMO=True)
    def test_autorise_sur_un_site_de_demonstration_et_idempotent(self):
        lancer("demo_data", "--ouvert", "--si-absente")
        self.assertEqual(Election.objects.count(), 1)
        self.assertIn("rien à faire", lancer("demo_data", "--ouvert", "--si-absente"))
        self.assertEqual(Election.objects.count(), 1)
        self.assertIn("simulé", lancer("simuler_vote", "--taux", "10"))

    @override_settings(DEBUG=False, BDE_DEMO=True)
    def test_comptes_demo_visibles_dans_aide_uniquement(self):
        self.assertNotContains(self.client.get(reverse("accueil")), "Site de démonstration")
        self.assertContains(self.client.get(reverse("aide")), "Comptes de démonstration")
        with override_settings(BDE_DEMO=False):
            self.assertNotContains(self.client.get(reverse("aide")), "Comptes de démonstration")

    @override_settings(SECURE_SSL_REDIRECT=True)
    def test_redirection_https_sauf_page_de_sante(self):
        self.assertEqual(self.client.get("/aide/").status_code, 301)
        self.assertEqual(self.client.get(reverse("pwa_hors_ligne")).status_code, 200)
        self.assertEqual(self.client.get("/aide/", secure=True).status_code, 200)


class IndexationTests(TestCase):
    @override_settings(BDE_DEMO=True)
    def test_site_de_demo_non_indexable(self):
        r = self.client.get("/robots.txt")
        self.assertEqual(r.content.decode(), "User-agent: *\nDisallow: /\n")
        page = self.client.get(reverse("accueil"))
        self.assertEqual(page["X-Robots-Tag"], "noindex, nofollow, noarchive")
        self.assertContains(page, 'name="robots" content="noindex')

    @override_settings(BDE_DEMO=False)
    def test_site_normal_exclut_seulement_les_zones_privees(self):
        corps = self.client.get("/robots.txt").content.decode()
        self.assertNotIn("Disallow: /\n", corps)
        for zone in ("/vote/", "/resultats/", "/gestion-django/"):
            self.assertIn(f"Disallow: {zone}", corps)
        self.assertNotIn("X-Robots-Tag", self.client.get(reverse("accueil")))
