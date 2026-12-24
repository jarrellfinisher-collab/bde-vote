from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from campagnes.models import Candidature, Programme
from elections.models import Election
from vote.tests import BaseCas


class ProgrammeTests(BaseCas):
    def setUp(self):
        Election.objects.filter(pk=self.election.pk).update(statut=Election.Statut.PREPARATION)
        from django.utils import timezone
        from datetime import timedelta
        Election.objects.filter(pk=self.election.pk).update(debut_vote=timezone.now() + timedelta(days=2),
                                                             fin_vote=timezone.now() + timedelta(days=3))

    def test_programme_invisible_avant_validation(self):
        p = self.l1.programme
        p.resume, p.axes, p.statut = "SECRET-RESUME", "axe1", Programme.Statut.SOUMIS
        p.save()
        self.connecter("ETU0", "MotDePasse-Etu000")
        self.assertNotContains(self.client.get(reverse("campagnes:detail", args=[self.l1.pk])), "SECRET-RESUME")
        p.statut = Programme.Statut.VALIDE
        p.save()
        self.assertContains(self.client.get(reverse("campagnes:detail", args=[self.l1.pk])), "SECRET-RESUME")

    def test_etudiant_ne_voit_pas_liste_non_validee(self):
        self.connecter("ETU0", "MotDePasse-Etu000")
        self.assertEqual(self.client.get(reverse("campagnes:detail", args=[self.l3.pk])).status_code, 403)

    def test_directeur_ne_modifie_pas_la_liste_d_un_autre(self):
        self.connecter("DIR1", "MotDePasse-Dir001")
        self.assertEqual(self.client.get(reverse("campagnes:programme", args=[self.l2.pk])).status_code, 404)

    def test_soumission_puis_validation_admin(self):
        self.connecter("DIR1", "MotDePasse-Dir001")
        self.client.post(reverse("campagnes:programme", args=[self.l1.pk]),
                         {"resume": "R", "axes": "A", "action": "soumettre"})
        self.l1.programme.refresh_from_db()
        self.assertEqual(self.l1.programme.statut, Programme.Statut.SOUMIS)
        # le directeur ne peut pas se valider lui-même
        self.client.post(reverse("campagnes:gerer", args=[self.l1.pk]), {"action": "prog_valider"})
        self.l1.programme.refresh_from_db()
        self.assertEqual(self.l1.programme.statut, Programme.Statut.SOUMIS)
        self.client.logout(); self.connecter("ADM1", "MotDePasse-Admin1")
        self.client.post(reverse("campagnes:gerer", args=[self.l1.pk]), {"action": "prog_valider"})
        self.l1.programme.refresh_from_db()
        self.assertEqual(self.l1.programme.statut, Programme.Statut.VALIDE)

    def test_programme_verrouille_quand_vote_ouvert(self):
        Election.objects.filter(pk=self.election.pk).update(statut=Election.Statut.OUVERT)
        self.connecter("DIR1", "MotDePasse-Dir001")
        self.client.post(reverse("campagnes:programme", args=[self.l1.pk]),
                         {"resume": "PIRATE", "axes": "x", "action": "soumettre"})
        self.l1.programme.refresh_from_db()
        self.assertNotEqual(self.l1.programme.resume, "PIRATE")

    def test_pdf_falsifie_refuse(self):
        self.connecter("DIR1", "MotDePasse-Dir001")
        faux = SimpleUploadedFile("x.pdf", b"<html>pas un pdf</html>", content_type="application/pdf")
        self.client.post(reverse("campagnes:programme", args=[self.l1.pk]),
                         {"resume": "R", "axes": "A", "action": "brouillon", "document": faux})
        self.l1.programme.refresh_from_db()
        self.assertFalse(self.l1.programme.document)

    def test_modification_programme_valide_le_repasse_en_brouillon(self):
        p = self.l1.programme
        p.statut = Programme.Statut.VALIDE; p.save()
        self.connecter("DIR1", "MotDePasse-Dir001")
        self.client.post(reverse("campagnes:programme", args=[self.l1.pk]), {"resume": "Nouveau", "axes": "a", "action": "brouillon"})
        p.refresh_from_db()
        self.assertEqual(p.statut, Programme.Statut.BROUILLON)
