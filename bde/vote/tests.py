import io
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from campagnes.models import Candidature, Programme
from comptes.models import Role, Utilisateur
from elections.models import Election, InscriptionElectorale
from vote.models import Bulletin


def creer_election(statut=Election.Statut.OUVERT, debut=-1, fin=2):
    maintenant = timezone.now()
    return Election.objects.create(
        titre="BDE 2026", annee_universitaire="2025-2026",
        debut_campagne=maintenant - timedelta(days=10), fin_campagne=maintenant - timedelta(days=5),
        debut_vote=maintenant + timedelta(hours=debut), fin_vote=maintenant + timedelta(hours=fin), statut=statut)


class BaseCas(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = Utilisateur.objects.create_superuser("ADM1", "MotDePasse-Admin1", nom="A", prenom="Ad", email="a@x.sn")
        cls.election = creer_election()
        cls.dir1 = Utilisateur.objects.create_user("DIR1", "MotDePasse-Dir001", role=Role.DIRECTEUR, nom="D", prenom="Un", email="d1@x.sn")
        cls.dir2 = Utilisateur.objects.create_user("DIR2", "MotDePasse-Dir002", role=Role.DIRECTEUR, nom="D", prenom="Deux", email="d2@x.sn")
        cls.l1 = Candidature.objects.create(election=cls.election, nom="Liste A", directeur=cls.dir1, statut="validee")
        cls.l2 = Candidature.objects.create(election=cls.election, nom="Liste B", directeur=cls.dir2, statut="validee")
        cls.l3 = Candidature.objects.create(election=cls.election, nom="Liste C", directeur=cls.admin, statut="en_attente")
        for l in (cls.l1, cls.l2, cls.l3):
            Programme.objects.create(candidature=l)
        cls.etudiants = []
        for i in range(3):
            u = Utilisateur.objects.create_user(f"ETU{i}", "MotDePasse-Etu00%d" % i, nom=f"E{i}", prenom="Etu", email=f"e{i}@x.sn")
            InscriptionElectorale.objects.create(election=cls.election, electeur=u)
            cls.etudiants.append(u)
        cls.intrus = Utilisateur.objects.create_user("INTRUS", "MotDePasse-Intrus1", nom="I", prenom="I", email="i@x.sn")

    def setUp(self):
        from django.core.cache import cache
        cache.clear()  # compteurs anti force brute isolés entre les tests

    def connecter(self, matricule, mdp):
        self.assertTrue(self.client.login(username=matricule, password=mdp))


class VoteTests(BaseCas):
    def url(self):
        return reverse("vote:voter", args=[self.election.pk])

    def test_vote_unique_et_definitif(self):
        self.connecter("ETU0", "MotDePasse-Etu000")
        self.client.post(self.url(), {"choix": str(self.l1.pk), "action": "confirmer"})
        self.client.post(self.url(), {"choix": str(self.l2.pk), "action": "confirmer"})
        self.assertEqual(Bulletin.objects.count(), 1)
        self.assertEqual(Bulletin.objects.get().candidature, self.l1)
        self.assertTrue(InscriptionElectorale.objects.get(electeur=self.etudiants[0]).a_vote)

    def test_sans_confirmation_rien_n_est_enregistre(self):
        self.connecter("ETU0", "MotDePasse-Etu000")
        r = self.client.post(self.url(), {"choix": str(self.l1.pk)})
        self.assertContains(r, "Je confirme mon vote")
        self.assertEqual(Bulletin.objects.count(), 0)
        self.assertFalse(InscriptionElectorale.objects.get(electeur=self.etudiants[0]).a_vote)

    def test_vote_blanc(self):
        self.connecter("ETU1", "MotDePasse-Etu001")
        self.client.post(self.url(), {"choix": "blanc", "action": "confirmer"})
        self.assertIsNone(Bulletin.objects.get().candidature)

    def test_non_inscrit_refuse(self):
        self.connecter("INTRUS", "MotDePasse-Intrus1")
        self.assertEqual(self.client.post(self.url(), {"choix": "blanc", "action": "confirmer"}).status_code, 403)
        self.assertEqual(Bulletin.objects.count(), 0)

    def test_candidature_non_validee_refusee(self):
        self.connecter("ETU0", "MotDePasse-Etu000")
        self.client.post(self.url(), {"choix": str(self.l3.pk), "action": "confirmer"})
        self.assertEqual(Bulletin.objects.count(), 0)

    def test_hors_plage_horaire(self):
        Election.objects.filter(pk=self.election.pk).update(debut_vote=timezone.now() + timedelta(hours=1))
        self.connecter("ETU0", "MotDePasse-Etu000")
        self.client.post(self.url(), {"choix": "blanc", "action": "confirmer"})
        self.assertEqual(Bulletin.objects.count(), 0)

    def test_vote_ferme_si_non_ouvert(self):
        Election.objects.filter(pk=self.election.pk).update(statut=Election.Statut.CLOS)
        self.connecter("ETU0", "MotDePasse-Etu000")
        self.client.post(self.url(), {"choix": "blanc", "action": "confirmer"})
        self.assertEqual(Bulletin.objects.count(), 0)

    def test_anonymat_du_modele(self):
        champs = {f.name for f in Bulletin._meta.get_fields()}
        self.assertEqual(champs, {"id", "election", "candidature"})

    def test_anonyme_redirige_vers_connexion(self):
        self.assertEqual(self.client.get(self.url()).status_code, 302)

    def test_csrf_actif(self):
        from django.test import Client
        c = Client(enforce_csrf_checks=True)
        c.login(username="ETU0", password="MotDePasse-Etu000")
        self.assertEqual(c.post(self.url(), {"choix": "blanc", "action": "confirmer"}).status_code, 403)


class ResultatsTests(BaseCas):
    def test_aucun_resultat_avant_cloture(self):
        for matricule, mdp in (("ADM1", "MotDePasse-Admin1"), ("ETU0", "MotDePasse-Etu000")):
            self.client.logout()
            self.connecter(matricule, mdp)
            self.assertEqual(self.client.get(reverse("resultats:voir", args=[self.election.pk])).status_code, 403)

    def test_depouillement_et_publication(self):
        for l in (self.l1, self.l1, self.l2, None):
            Bulletin.objects.create(election=self.election, candidature=l)
        Election.objects.filter(pk=self.election.pk).update(statut=Election.Statut.CLOS)
        url = reverse("resultats:voir", args=[self.election.pk])
        self.connecter("ETU0", "MotDePasse-Etu000")
        self.assertEqual(self.client.get(url).status_code, 403)  # clos mais non publié
        self.client.logout(); self.connecter("ADM1", "MotDePasse-Admin1")
        rep = self.client.get(url)
        self.assertEqual(rep.status_code, 200)
        self.assertEqual(rep.context["r"]["gagnantes"], [self.l1])
        self.assertEqual(rep.context["r"]["blancs"], 1)
        self.assertEqual(self.client.get(reverse("resultats:export", args=[self.election.pk])).status_code, 200)
        Election.objects.filter(pk=self.election.pk).update(statut=Election.Statut.PUBLIE)
        self.client.logout(); self.connecter("ETU0", "MotDePasse-Etu000")
        self.assertEqual(self.client.get(url).status_code, 200)
        self.client.logout(); self.connecter("INTRUS", "MotDePasse-Intrus1")
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_changement_statut_admin_seulement(self):
        self.connecter("ETU0", "MotDePasse-Etu000")
        r = self.client.post(reverse("elections:statut", args=[self.election.pk, "clore"]))
        self.assertEqual(r.status_code, 403)
        self.election.refresh_from_db()
        self.assertEqual(self.election.statut, Election.Statut.OUVERT)


class SecretDuScrutinTests(BaseCas):
    def test_identifiants_de_bulletins_non_sequentiels(self):
        import uuid
        for _ in range(3):
            Bulletin.objects.create(election=self.election, candidature=self.l1)
        ids = list(Bulletin.objects.values_list("id", flat=True))
        self.assertTrue(all(isinstance(i, uuid.UUID) for i in ids))

    def test_aucune_trace_du_vote_dans_le_journal(self):
        from elections.models import JournalAudit
        self.connecter("ETU0", "MotDePasse-Etu000")
        self.client.post(reverse("vote:voter", args=[self.election.pk]), {"choix": "blanc", "action": "confirmer"})
        self.assertEqual(Bulletin.objects.count(), 1)
        self.assertFalse(JournalAudit.objects.filter(action__icontains="vote").exists())
        self.assertFalse(JournalAudit.objects.filter(matricule_acteur="ETU0").exists())

    def test_inscription_electorale_sans_horodatage(self):
        champs = {f.name for f in InscriptionElectorale._meta.get_fields()}
        self.assertFalse({"date", "date_vote", "created", "horodatage"} & champs)


class RolesTests(BaseCas):
    def test_directeur_et_etudiant_sans_acces_administration(self):
        pages = [reverse("elections:liste"), reverse("elections:creer"), reverse("elections:journal"),
                 reverse("elections:importer", args=[self.election.pk]),
                 reverse("campagnes:creer", args=[self.election.pk]),
                 reverse("elections:acces", args=[self.election.pk])]
        for matricule, mdp in (("DIR1", "MotDePasse-Dir001"), ("ETU0", "MotDePasse-Etu000")):
            self.client.logout(); self.connecter(matricule, mdp)
            for url in pages:
                self.assertEqual(self.client.get(url).status_code, 403, f"{matricule} {url}")
            r = self.client.post(reverse("campagnes:gerer", args=[self.l1.pk]), {"action": "valider"})
            self.assertEqual(r.status_code, 403)

    def test_etudiant_ne_peut_pas_gerer_une_liste(self):
        self.connecter("ETU0", "MotDePasse-Etu000")
        self.assertEqual(self.client.get(reverse("campagnes:fiche", args=[self.l1.pk])).status_code, 403)

    def test_directeur_non_inscrit_et_admin_ne_votent_pas(self):
        for matricule, mdp in (("DIR1", "MotDePasse-Dir001"), ("ADM1", "MotDePasse-Admin1")):
            self.client.logout(); self.connecter(matricule, mdp)
            r = self.client.post(reverse("vote:voter", args=[self.election.pk]), {"choix": "blanc", "action": "confirmer"})
            self.assertEqual(r.status_code, 403)
        self.assertEqual(Bulletin.objects.count(), 0)


import threading
import unittest

from django.db import connection, connections
from django.test import Client, TransactionTestCase


@unittest.skipUnless(connection.vendor == "postgresql", "Test de concurrence : nécessite PostgreSQL (verrous de ligne).")
class VoteSimultaneTests(TransactionTestCase):
    """Plusieurs requêtes de vote simultanées du même électeur ne doivent produire qu'UN bulletin."""

    def setUp(self):
        self.election = creer_election()
        directeur = Utilisateur.objects.create_user("DIRC", "MotDePasse-DirC001", role=Role.DIRECTEUR, nom="D", prenom="C", email="d@x.sn")
        self.liste = Candidature.objects.create(election=self.election, nom="Liste A", directeur=directeur, statut="validee")
        self.etudiant = Utilisateur.objects.create_user("ETUC", "MotDePasse-EtuC001", nom="C", prenom="C", email="c@x.sn")
        InscriptionElectorale.objects.create(election=self.election, electeur=self.etudiant)

    def test_votes_simultanes(self):
        url = reverse("vote:voter", args=[self.election.pk])
        nb = 6
        barriere = threading.Barrier(nb)
        codes, erreurs = [], []

        def tentative():
            try:
                client = Client()
                client.login(username="ETUC", password="MotDePasse-EtuC001")
                barriere.wait(timeout=20)
                codes.append(client.post(url, {"choix": str(self.liste.pk), "action": "confirmer"}).status_code)
            except Exception as exc:  # pragma: no cover
                erreurs.append(exc)
            finally:
                connections.close_all()

        fils = [threading.Thread(target=tentative) for _ in range(nb)]
        [f.start() for f in fils]
        [f.join(timeout=60) for f in fils]
        self.assertEqual(erreurs, [])
        self.assertEqual(Bulletin.objects.count(), 1)
        self.assertEqual(InscriptionElectorale.objects.filter(a_vote=True).count(), 1)
