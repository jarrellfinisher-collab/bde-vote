from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from comptes.models import Utilisateur
from elections.models import Election, InscriptionElectorale
from vote.tests import BaseCas

CSV = ("matricule;nom;prenom;email;filiere\n"
       "N001;Diop;Awa;awa@x.sn;Info\nN002;Ndiaye;Moussa;moussa@x.sn;Gestion\n"
       "bad matricule!;X;Y;y@x.sn;Z\nN003;Fall;Fatou;;Info\nN001;Doublon;Awa;awa@x.sn;Info\n")


class ImportTests(BaseCas):
    def setUp(self):
        Election.objects.filter(pk=self.election.pk).update(statut=Election.Statut.PREPARATION)

    def test_import_csv(self):
        self.connecter("ADM1", "MotDePasse-Admin1")
        f = SimpleUploadedFile("e.csv", CSV.encode("utf-8"), content_type="text/csv")
        r = self.client.post(reverse("elections:importer", args=[self.election.pk]), {"fichier": f})
        self.assertEqual(r.status_code, 200)
        rap = r.context["rapport"]
        self.assertEqual((rap.comptes_crees, len(rap.erreurs)), (2, 3))
        u = Utilisateur.objects.get(matricule="N001")
        self.assertFalse(u.has_usable_password())
        self.assertTrue(InscriptionElectorale.objects.filter(election=self.election, electeur=u).exists())

    def test_import_interdit_aux_non_admin(self):
        self.connecter("ETU0", "MotDePasse-Etu000")
        self.assertEqual(self.client.get(reverse("elections:importer", args=[self.election.pk])).status_code, 403)

    def test_extension_refusee(self):
        self.connecter("ADM1", "MotDePasse-Admin1")
        f = SimpleUploadedFile("e.exe", b"MZ")
        r = self.client.post(reverse("elections:importer", args=[self.election.pk]), {"fichier": f})
        self.assertEqual(r.context["rapport"] if "rapport" in (r.context or {}) else None, None)

    def test_activation_par_email_compte_importe(self):
        from django.core import mail
        Utilisateur.objects.create_user("N777", None, nom="Z", prenom="Z", email="z@x.sn")
        self.client.post(reverse("comptes:activation"), {"email": "z@x.sn"})
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("/comptes/activation/", mail.outbox[0].body)

    def test_ouverture_exige_une_liste_validee(self):
        from campagnes.models import Candidature
        Candidature.objects.filter(election=self.election).update(statut="en_attente")
        self.connecter("ADM1", "MotDePasse-Admin1")
        self.client.post(reverse("elections:statut", args=[self.election.pk, "ouvrir"]))
        self.election.refresh_from_db()
        self.assertEqual(self.election.statut, Election.Statut.PREPARATION)


class ConnexionTests(BaseCas):
    def test_verrouillage_apres_echecs(self):
        for _ in range(5):
            self.client.post(reverse("comptes:connexion"), {"username": "ETU0", "password": "faux"})
        r = self.client.post(reverse("comptes:connexion"), {"username": "ETU0", "password": "MotDePasse-Etu000"})
        self.assertEqual(r.status_code, 429)

    def test_changement_mdp_obligatoire(self):
        Utilisateur.objects.filter(matricule="ETU2").update(doit_changer_mdp=True)
        self.connecter("ETU2", "MotDePasse-Etu002")
        r = self.client.get(reverse("accueil"))
        self.assertRedirects(r, reverse("comptes:changer_mdp"))

    def test_en_tetes_securite(self):
        r = self.client.get(reverse("comptes:connexion"))
        self.assertIn("default-src 'self'", r["Content-Security-Policy"])
        self.assertEqual(r["X-Frame-Options"], "DENY")


class AccesEtInscriptionTests(BaseCas):
    def test_accueil_public(self):
        r = self.client.get(reverse("accueil"))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "BDE 2026")
        self.assertContains(r, "Créer mon compte")
        self.assertNotContains(r, "Liste A")  # aucune liste ni résultat exposés publiquement

    def test_pages_publiques(self):
        for nom in ("aide", "comptes:connexion", "comptes:inscription", "comptes:activation"):
            self.assertEqual(self.client.get(reverse(nom)).status_code, 200)
        self.assertEqual(self.client.get("/connexion/").status_code, 302)

    def test_inscription_bon_couple_matricule_email(self):
        from django.core import mail
        Utilisateur.objects.create_user("N900", None, nom="Sy", prenom="Ali", email="ali@x.sn")
        r = self.client.post(reverse("comptes:inscription"), {"matricule": "n900", "email": "ALI@x.sn"})
        self.assertRedirects(r, reverse("comptes:activation_envoyee"))
        self.assertEqual(len(mail.outbox), 1)

    def test_inscription_mauvais_email_ou_inconnu_meme_reponse_sans_mail(self):
        from django.core import mail
        Utilisateur.objects.create_user("N901", None, nom="Sy", prenom="Ali", email="ali@x.sn")
        for donnees in ({"matricule": "N901", "email": "autre@x.sn"}, {"matricule": "ZZZ999", "email": "ali@x.sn"}):
            r = self.client.post(reverse("comptes:inscription"), donnees)
            self.assertRedirects(r, reverse("comptes:activation_envoyee"))
        self.assertEqual(len(mail.outbox), 0)

    def test_inscription_exclut_les_administrateurs(self):
        from django.core import mail
        self.client.post(reverse("comptes:inscription"), {"matricule": "ADM1", "email": "a@x.sn"})
        self.assertEqual(len(mail.outbox), 0)

    def test_limitation_des_demandes(self):
        for _ in range(5):
            self.client.post(reverse("comptes:inscription"), {"matricule": "X", "email": "x@x.sn"})
        r = self.client.post(reverse("comptes:inscription"), {"matricule": "X", "email": "x@x.sn"})
        self.assertEqual(r.status_code, 429)

    def test_qr_code_reserve_a_l_admin(self):
        url = reverse("elections:acces", args=[self.election.pk])
        self.connecter("ETU0", "MotDePasse-Etu000")
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.logout(); self.connecter("ADM1", "MotDePasse-Admin1")
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "data:image/svg+xml")

    def test_pages_connectees_se_rendent(self):
        self.connecter("ADM1", "MotDePasse-Admin1")
        for nom, args in (("accueil", []), ("elections:liste", []), ("elections:detail", [self.election.pk]),
                          ("campagnes:liste", [self.election.pk]), ("campagnes:detail", [self.l1.pk]),
                          ("elections:electeurs", [self.election.pk])):
            self.assertEqual(self.client.get(reverse(nom, args=args), follow=True).status_code, 200, nom)
        self.client.logout(); self.connecter("ETU0", "MotDePasse-Etu000")
        self.assertEqual(self.client.get(reverse("accueil")).status_code, 200)
        self.assertContains(self.client.get(reverse("vote:voter", args=[self.election.pk])), "Continuer")


class VerrouAdminDjangoTests(BaseCas):
    """L'administration Django ne doit pas permettre de contourner le verrouillage du scrutin."""

    def test_calendrier_en_lecture_seule_quand_vote_ouvert(self):
        self.connecter("ADM1", "MotDePasse-Admin1")
        r = self.client.get(reverse("admin:elections_election_change", args=[self.election.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertNotContains(r, 'name="debut_vote_0"')

    def test_liste_et_programme_verrouilles_quand_vote_ouvert(self):
        self.connecter("ADM1", "MotDePasse-Admin1")
        r = self.client.post(reverse("admin:campagnes_candidature_delete", args=[self.l1.pk]), {"post": "yes"})
        self.assertEqual(r.status_code, 403)
        r = self.client.get(reverse("admin:campagnes_programme_change", args=[self.l1.programme.pk]))
        self.assertNotContains(r, 'name="resume"')

    def test_election_en_preparation_reste_modifiable(self):
        Election.objects.filter(pk=self.election.pk).update(statut=Election.Statut.PREPARATION)
        self.connecter("ADM1", "MotDePasse-Admin1")
        r = self.client.get(reverse("admin:elections_election_change", args=[self.election.pk]))
        self.assertContains(r, 'name="debut_vote_0"')
