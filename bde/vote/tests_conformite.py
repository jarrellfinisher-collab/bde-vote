"""Tests de conformité aux skills backend : modèles, formulaires, migrations, services, requêtes SQL."""
from datetime import timedelta

from django.core.management import call_command
from django.db import IntegrityError, connection, transaction
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from campagnes.forms import CandidatureCreationForm
from campagnes.models import Candidature, Programme
from comptes.models import Role, Utilisateur
from elections.forms import ElectionForm
from elections.models import Election, InscriptionElectorale
from elections import services as services_elections
from campagnes import services as services_campagnes
from vote import services as services_vote
from vote.models import Bulletin
from vote.tests import BaseCas, creer_election


class MigrationsTests(TestCase):
    def test_modeles_et_migrations_synchronises(self):
        """Aucune migration manquante : les modèles correspondent aux migrations."""
        call_command("makemigrations", check=True, dry_run=True, verbosity=0)


class ModelesTests(BaseCas):
    def test_inscription_unique_par_election(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            InscriptionElectorale.objects.create(election=self.election, electeur=self.etudiants[0])

    def test_un_directeur_par_liste_et_nom_unique(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Candidature.objects.create(election=self.election, nom="Liste A2", directeur=self.dir1)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Candidature.objects.create(election=self.election, nom="Liste A", directeur=self.intrus)

    def test_proprietes_de_calendrier(self):
        e = creer_election(statut=Election.Statut.PREPARATION, debut=2, fin=5)
        self.assertTrue(e.programmes_modifiables)
        self.assertFalse(e.vote_en_cours)
        e.statut = Election.Statut.OUVERT
        self.assertFalse(e.programmes_modifiables)

    def test_matricule_normalise_en_majuscules(self):
        u = Utilisateur.objects.create_user("abc123", None, nom="X", prenom="Y", email="x@x.sn")
        self.assertEqual(u.matricule, "ABC123")
        self.assertFalse(u.has_usable_password())


class FormulairesTests(BaseCas):
    def _donnees(self, **kw):
        d = {"nom": "Nouvelle Liste", "slogan": "", "directeur_matricule": "NEWDIR", "directeur_nom": "N",
             "directeur_prenom": "D", "directeur_email": "n@x.sn", "directeur_mdp": "MotDePasse-Fort-123"}
        d.update(kw)
        return d

    def test_election_dates_incoherentes_refusees(self):
        m = timezone.now()
        f = ElectionForm({"titre": "T", "annee_universitaire": "2025-2026",
                          "debut_campagne": (m + timedelta(days=5)).strftime("%Y-%m-%dT%H:%M"),
                          "fin_campagne": (m + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M"),
                          "debut_vote": (m + timedelta(days=6)).strftime("%Y-%m-%dT%H:%M"),
                          "fin_vote": (m + timedelta(days=7)).strftime("%Y-%m-%dT%H:%M")})
        self.assertFalse(f.is_valid())

    def test_creation_liste_valide_et_mot_de_passe_faible_refuse(self):
        Election.objects.filter(pk=self.election.pk).update(statut=Election.Statut.PREPARATION)
        self.election.refresh_from_db()
        self.assertTrue(CandidatureCreationForm(self._donnees(), election=self.election).is_valid())
        faible = CandidatureCreationForm(self._donnees(directeur_mdp="12345678"), election=self.election)
        self.assertFalse(faible.is_valid())
        self.assertIn("directeur_mdp", faible.errors)

    def test_nom_de_liste_en_double_et_compte_admin_refuses(self):
        f = CandidatureCreationForm(self._donnees(nom="liste a"), election=self.election)
        self.assertIn("nom", f.errors if not f.is_valid() else {})
        f = CandidatureCreationForm(self._donnees(directeur_matricule="ADM1"), election=self.election)
        self.assertIn("directeur_matricule", f.errors if not f.is_valid() else {})


class ServicesTests(BaseCas):
    def test_vote_apres_la_cloture_par_l_horaire(self):
        Election.objects.filter(pk=self.election.pk).update(fin_vote=timezone.now() - timedelta(minutes=1))
        with self.assertRaises(services_vote.VoteRefuse) as ctx:
            services_vote.enregistrer_vote(self.election.pk, self.etudiants[0], "blanc")
        self.assertEqual(ctx.exception.code, "ferme")
        self.assertEqual(Bulletin.objects.count(), 0)

    def test_service_vote_refuse_non_inscrit_double_vote_et_choix_invalide(self):
        for utilisateur, code, choix in ((self.intrus, "non_inscrit", "blanc"),
                                         (self.etudiants[0], "choix_invalide", "999999"),
                                         (self.etudiants[0], "choix_invalide", str(self.l3.pk)),
                                         (self.etudiants[0], "choix_invalide", "1 OR 1=1")):
            with self.assertRaises(services_vote.VoteRefuse) as ctx:
                services_vote.enregistrer_vote(self.election.pk, utilisateur, choix)
            self.assertEqual(ctx.exception.code, code)
        services_vote.enregistrer_vote(self.election.pk, self.etudiants[0], str(self.l1.pk))
        with self.assertRaises(services_vote.VoteRefuse) as ctx:
            services_vote.enregistrer_vote(self.election.pk, self.etudiants[0], "blanc")
        self.assertEqual(ctx.exception.code, "deja_vote")
        self.assertEqual(Bulletin.objects.count(), 1)

    def test_service_statuts_enchainement_obligatoire(self):
        e = creer_election(statut=Election.Statut.PREPARATION, debut=2, fin=5)
        self.assertFalse(services_elections.changer_statut(e.pk, "clore").ok)       # pas avant l'ouverture
        self.assertFalse(services_elections.changer_statut(e.pk, "publier").ok)
        self.assertFalse(services_elections.changer_statut(e.pk, "ouvrir").ok)      # aucune liste validée / électeurs
        e2 = self.election
        self.assertTrue(services_elections.changer_statut(e2.pk, "clore").ok)
        self.assertFalse(services_elections.changer_statut(e2.pk, "clore").ok)      # pas deux fois
        self.assertTrue(services_elections.changer_statut(e2.pk, "publier").ok)
        self.assertFalse(services_elections.changer_statut(e2.pk, "ouvrir").ok)     # jamais de retour en arrière

    def test_service_decision_refusee_apres_ouverture(self):
        d = services_campagnes.decider(self.l1.pk, "valider")
        self.assertFalse(d.ok)  # l'élection de test est ouverte : validations closes


class RequetesSQLTests(BaseCas):
    """Pas de requêtes N+1 : le nombre de requêtes ne dépend pas du nombre de listes."""

    def _nb_requetes(self, url):
        with CaptureQueriesContext(connection) as ctx:
            self.assertEqual(self.client.get(url).status_code, 200)
        return len(ctx)

    def _ajouter_listes(self, n, depart=0):
        for i in range(depart, depart + n):
            d = Utilisateur.objects.create_user(f"NDIR{i}", None, role=Role.DIRECTEUR, nom="D", prenom="X", email=f"d{i}@x.sn")
            c = Candidature.objects.create(election=self.election, nom=f"Liste N{i}", directeur=d, statut="validee")
            Programme.objects.create(candidature=c, statut="valide")

    def test_pas_de_n_plus_un(self):
        self.connecter("ADM1", "MotDePasse-Admin1")
        pages = [reverse("elections:detail", args=[self.election.pk]), reverse("campagnes:liste", args=[self.election.pk]),
                 reverse("elections:liste")]
        avant = [self._nb_requetes(u) for u in pages]
        self._ajouter_listes(15)
        apres = [self._nb_requetes(u) for u in pages]
        self.assertEqual(avant, apres, f"requêtes avant={avant} après={apres}")
        self.client.logout(); self.connecter("DIR1", "MotDePasse-Dir001")
        a = self._nb_requetes(reverse("accueil"))
        self._ajouter_listes(5, depart=100)
        self.assertEqual(a, self._nb_requetes(reverse("accueil")))
