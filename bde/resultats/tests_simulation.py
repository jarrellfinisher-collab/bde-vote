"""Tests de la commande de simulation rapide (développement)."""
from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from django.urls import reverse

from elections.models import Election, InscriptionElectorale, JournalAudit
from vote.models import Bulletin


def lancer(*args):
    sortie = StringIO()
    call_command(*args, stdout=sortie)
    return sortie.getvalue()


@override_settings(DEBUG=True)
class SimulationTests(TestCase):
    def test_simulation_respecte_le_taux_et_ne_laisse_aucune_trace(self):
        lancer("simuler_vote", "--graine", "1", "--taux", "50")
        e = Election.objects.get()
        total = InscriptionElectorale.objects.filter(election=e).count()
        self.assertEqual(Bulletin.objects.count(), round(total * 0.5))
        self.assertEqual(InscriptionElectorale.objects.filter(a_vote=True).count(), Bulletin.objects.count())
        self.assertFalse(JournalAudit.objects.filter(action__icontains="vote").exists())   # aucun journal de vote
        self.assertEqual({f.name for f in Bulletin._meta.get_fields()}, {"id", "election", "candidature"})  # toujours anonyme

    def test_relancer_ne_depasse_pas_le_taux_et_ne_revote_pas(self):
        lancer("simuler_vote", "--graine", "2", "--taux", "40")
        n = Bulletin.objects.count()
        lancer("simuler_vote", "--graine", "3", "--taux", "40")
        self.assertEqual(Bulletin.objects.count(), n)
        lancer("simuler_vote", "--graine", "4", "--taux", "100")
        # 100 % des comptes ACTIVÉS : les 3 comptes NEW01-03 (sans mot de passe) restent disponibles pour la démonstration
        self.assertEqual(Bulletin.objects.count(), InscriptionElectorale.objects.count() - 3)

    def test_publication_complete_et_resultats_visibles(self):
        sortie = lancer("simuler_vote", "--graine", "5", "--publier")
        e = Election.objects.get()
        self.assertEqual(e.statut, Election.Statut.PUBLIE)
        self.assertIn("voix", sortie)
        self.client.login(username="ADMIN01", password="Demo-Passw0rd!")
        self.assertEqual(self.client.get(reverse("resultats:voir", args=[e.pk])).status_code, 200)

    def test_sans_cloture_les_resultats_restent_masques(self):
        sortie = lancer("simuler_vote", "--graine", "6")
        self.assertIn("masqués", sortie)
        self.assertNotIn("voix  ", sortie)

    def test_recommencer_repart_de_zero(self):
        lancer("simuler_vote", "--graine", "7", "--publier")
        lancer("simuler_vote", "--graine", "8", "--recommencer", "--taux", "30")
        e = Election.objects.get()
        self.assertEqual(e.statut, Election.Statut.OUVERT)
        self.assertEqual(Bulletin.objects.count(), round(InscriptionElectorale.objects.count() * 0.3))

    def test_graine_identique_resultats_identiques(self):
        def tirage():
            lancer("simuler_vote", "--recommencer", "--graine", "9", "--taux", "100")
            return sorted(Bulletin.objects.values_list("candidature__nom", flat=True), key=lambda x: (x is None, x))
        self.assertEqual(tirage(), tirage())

    def test_taux_invalide_refuse(self):
        with self.assertRaises(CommandError):
            lancer("simuler_vote", "--taux", "150")


class SimulationHorsDeveloppementTests(TestCase):
    @override_settings(DEBUG=False)
    def test_refusee_hors_mode_debug(self):
        with self.assertRaises(CommandError):
            lancer("simuler_vote")
        self.assertEqual(Bulletin.objects.count(), 0)
