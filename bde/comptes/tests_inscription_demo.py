"""Parcours « Créer mon compte » de la démonstration : comptes NEW01-03, lien affiché en mode démo uniquement."""
import re
from io import StringIO

from django.core import mail
from django.core.management import call_command
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from comptes.models import Utilisateur
from elections.models import InscriptionElectorale
from vote.models import Bulletin


def demo():
    call_command("demo_data", "--ouvert", stdout=StringIO())


@override_settings(DEBUG=True)
class ParcoursInscriptionDemoTests(TestCase):
    def setUp(self):
        demo()

    def test_comptes_a_activer_existent_sans_mot_de_passe(self):
        for i in (1, 2, 3):
            u = Utilisateur.objects.get(matricule=f"NEW{i:02d}")
            self.assertFalse(u.has_usable_password())
            self.assertTrue(InscriptionElectorale.objects.filter(electeur=u).exists())

    @override_settings(BDE_DEMO=True)
    def test_parcours_complet_inscription_connexion_et_vote(self):
        c = Client()
        r = c.post(reverse("comptes:inscription"), {"matricule": "new01", "email": "NEW01@example.sn"}, follow=True)
        self.assertContains(r, "Mode démonstration")
        lien = re.search(r'href="(http[^"]*/comptes/activation/[^"]+)"', r.content.decode()).group(1)
        self.assertEqual(len(mail.outbox), 1)                                   # l'e-mail est quand même « envoyé »
        page = c.get(lien.replace("http://testserver", ""), follow=True)       # redirection interne de Django vers le formulaire
        url_formulaire = page.redirect_chain[-1][0] if page.redirect_chain else lien
        r = c.post(url_formulaire, {"new_password1": "Soutenance-2026-xY", "new_password2": "Soutenance-2026-xY"}, follow=True)
        self.assertContains(r, "Votre compte est prêt")
        u = Utilisateur.objects.get(matricule="NEW01")
        self.assertTrue(u.has_usable_password())
        self.assertTrue(c.login(username="NEW01", password="Soutenance-2026-xY"))
        vote = c.post(reverse("vote:voter", args=[InscriptionElectorale.objects.get(electeur=u).election_id]),
                      {"choix": "blanc", "action": "confirmer"})
        self.assertEqual(vote.status_code, 302)
        self.assertEqual(Bulletin.objects.count(), 1)

    @override_settings(BDE_DEMO=False)
    def test_hors_demonstration_aucun_lien_affiche(self):
        r = Client().post(reverse("comptes:inscription"), {"matricule": "NEW01", "email": "new01@example.sn"}, follow=True)
        self.assertNotContains(r, "Mode démonstration")
        self.assertEqual(len(mail.outbox), 1)                                   # seul l'e-mail contient le lien

    @override_settings(BDE_DEMO=True)
    def test_mauvais_couple_matricule_email_aucun_lien_meme_en_demo(self):
        r = Client().post(reverse("comptes:inscription"), {"matricule": "NEW01", "email": "autre@example.sn"}, follow=True)
        self.assertNotContains(r, "Mode démonstration")
        self.assertEqual(len(mail.outbox), 0)

    def test_la_simulation_ne_vote_pas_pour_les_comptes_non_actives(self):
        call_command("simuler_vote", "--taux", "100", stdout=StringIO())
        for i in (1, 2, 3):
            self.assertFalse(InscriptionElectorale.objects.get(electeur__matricule=f"NEW{i:02d}").a_vote)

    def test_reinitialiser_supprime_aussi_les_comptes_a_activer(self):
        call_command("demo_data", "--reinitialiser", "--ouvert", stdout=StringIO())
        self.assertEqual(Utilisateur.objects.filter(matricule__startswith="NEW").count(), 3)
