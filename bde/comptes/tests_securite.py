"""Tests du durcissement : double authentification administrateur, IP fiable, journaux sans traces de vote."""
import base64
import logging
from io import StringIO

from django.core.management import call_command
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse

from bde_vote.logging_filters import ExclureRequetesDeVote
from bde_vote.utils import ip_client
from comptes import totp
from comptes.models import Utilisateur
from elections.models import JournalAudit
from vote.tests import BaseCas

SECRET_RFC = base64.b32encode(b"12345678901234567890").decode().rstrip("=")


class TotpTests(TestCase):
    def test_vecteurs_officiels_rfc_6238(self):
        # RFC 6238, annexe B (SHA-1) : codes à 8 chiffres 94287082 et 07081804 -> 6 derniers chiffres
        self.assertEqual(totp._code(SECRET_RFC, 59 // 30), "287082")
        self.assertEqual(totp._code(SECRET_RFC, 1111111109 // 30), "081804")

    def test_rejeu_et_format_refuses(self):
        pas = totp.pas_courant()
        code = totp._code(SECRET_RFC, pas)
        self.assertEqual(totp.verifier(SECRET_RFC, code), pas)
        self.assertIsNone(totp.verifier(SECRET_RFC, code, dernier_pas=pas))  # même pas : rejeu
        self.assertIsNone(totp.verifier(SECRET_RFC, "12345"))
        self.assertIsNone(totp.verifier(SECRET_RFC, "abcdef"))
        self.assertIsNone(totp.verifier(SECRET_RFC, totp._code(SECRET_RFC, pas + 5)))  # hors fenêtre

    def test_codes_de_secours_usage_unique(self):
        clairs, empreintes = totp.generer_codes_secours(3)
        reste = totp.consommer_code_secours(empreintes, clairs[0].lower())
        self.assertEqual(len(reste), 2)
        self.assertIsNone(totp.consommer_code_secours(reste, clairs[0]))
        self.assertNotIn(clairs[1].replace("-", ""), "".join(empreintes))  # jamais stockés en clair


@override_settings(BDE_2FA_ADMIN=True)
class DoubleAuthentificationTests(BaseCas):
    def _activer(self):
        self.connecter("ADM1", "MotDePasse-Admin1")
        self.client.get(reverse("comptes:2fa_activer"))
        secret = self.client.session["2fa_secret_en_attente"]
        code = totp._code(secret, totp.pas_courant())
        r = self.client.post(reverse("comptes:2fa_activer"), {"code": code})
        return secret, code, r

    def test_admin_sans_2fa_est_dirige_vers_l_activation(self):
        self.connecter("ADM1", "MotDePasse-Admin1")
        for url in (reverse("elections:liste"), reverse("accueil"), "/gestion-django/"):
            self.assertRedirects(self.client.get(url), reverse("comptes:2fa_activer"), fetch_redirect_response=False)

    def test_activation_affiche_les_codes_de_secours_une_fois(self):
        secret, code, r = self._activer()
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.context["codes"]), 8)
        admin = Utilisateur.objects.get(matricule="ADM1")
        self.assertTrue(admin.totp_actif)
        self.assertEqual(self.client.get(reverse("elections:liste")).status_code, 200)
        self.assertTrue(JournalAudit.objects.filter(action="2FA activée").exists())
        self.assertNotIn(r.context["codes"][0].replace("-", ""), str(admin.codes_secours))

    def test_activation_refuse_un_mauvais_code(self):
        self.connecter("ADM1", "MotDePasse-Admin1")
        self.client.get(reverse("comptes:2fa_activer"))
        r = self.client.post(reverse("comptes:2fa_activer"), {"code": "000000"})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Utilisateur.objects.get(matricule="ADM1").totp_actif)

    def test_nouvelle_session_exige_le_code_et_refuse_le_rejeu(self):
        secret, code_active, _ = self._activer()
        self.client.logout(); self.connecter("ADM1", "MotDePasse-Admin1")
        self.assertRedirects(self.client.get(reverse("elections:liste")), reverse("comptes:2fa_verifier"), fetch_redirect_response=False)
        # mauvais code, puis code déjà utilisé à l'activation (rejeu) : refusés
        self.assertEqual(self.client.post(reverse("comptes:2fa_verifier"), {"code": "000000"}).status_code, 200)
        self.client.post(reverse("comptes:2fa_verifier"), {"code": code_active})
        self.assertEqual(self.client.get(reverse("elections:liste")).status_code, 302)
        # code du pas suivant : accepté
        suivant = totp._code(secret, totp.pas_courant() + 1)
        self.client.post(reverse("comptes:2fa_verifier"), {"code": suivant})
        self.assertEqual(self.client.get(reverse("elections:liste")).status_code, 200)

    def test_code_de_secours_utilisable_une_seule_fois(self):
        _, _, r = self._activer()
        secours = r.context["codes"][0]
        for tentative in (1, 2):
            self.client.logout(); self.connecter("ADM1", "MotDePasse-Admin1")
            self.client.post(reverse("comptes:2fa_verifier"), {"code": secours})
            attendu = 200 if tentative == 1 else 302
            self.assertEqual(self.client.get(reverse("elections:liste")).status_code, attendu)
        self.assertTrue(JournalAudit.objects.filter(action="Code de secours 2FA utilisé").exists())

    def test_limitation_des_essais(self):
        self._activer()
        self.client.logout(); self.connecter("ADM1", "MotDePasse-Admin1")
        for _ in range(5):
            self.client.post(reverse("comptes:2fa_verifier"), {"code": "000000"})
        self.assertEqual(self.client.post(reverse("comptes:2fa_verifier"), {"code": "000000"}).status_code, 429)

    def test_autres_roles_non_concernes_et_pages_2fa_reservees_aux_admins(self):
        self.connecter("ETU0", "MotDePasse-Etu000")
        self.assertEqual(self.client.get(reverse("accueil")).status_code, 200)
        self.assertEqual(self.client.get(reverse("comptes:2fa_activer")).status_code, 403)
        self.client.logout(); self.connecter("DIR1", "MotDePasse-Dir001")
        self.assertEqual(self.client.get(reverse("accueil")).status_code, 200)

    def test_reset_2fa_par_commande(self):
        self._activer()
        call_command("reset_2fa", "adm1", stdout=StringIO())
        a = Utilisateur.objects.get(matricule="ADM1")
        self.assertFalse(a.totp_actif); self.assertEqual(a.codes_secours, [])


class IpClientTests(TestCase):
    def _req(self, xff=None, remote="10.0.0.5"):
        meta = {"REMOTE_ADDR": remote}
        if xff is not None:
            meta["HTTP_X_FORWARDED_FOR"] = xff
        return RequestFactory().get("/", **meta)

    def test_sans_proxy_de_confiance_xff_est_ignore(self):
        self.assertEqual(ip_client(self._req(xff="1.2.3.4")), "10.0.0.5")

    @override_settings(TRUSTED_PROXIES=1)
    def test_un_proxy_de_confiance_prend_la_derniere_adresse(self):
        # le client tente d'usurper "6.6.6.6" ; notre proxy ajoute l'adresse réelle en dernier
        self.assertEqual(ip_client(self._req(xff="6.6.6.6, 203.0.113.9")), "203.0.113.9")

    @override_settings(TRUSTED_PROXIES=1)
    def test_valeur_invalide_ou_absente_retombe_sur_l_adresse_distante(self):
        self.assertEqual(ip_client(self._req(xff="n'importe quoi")), "10.0.0.5")
        self.assertEqual(ip_client(self._req()), "10.0.0.5")


class JournauxSansVotesTests(BaseCas):
    def test_filtre_supprime_les_requetes_de_vote(self):
        f = ExclureRequetesDeVote()
        def rec(msg): return logging.LogRecord("django.server", logging.INFO, "", 0, msg, None, None)
        self.assertFalse(f.filter(rec('"POST /vote/1/ HTTP/1.1" 302 0')))
        self.assertFalse(f.filter(rec("Forbidden: /vote/3/")))
        self.assertTrue(f.filter(rec('"GET /elections/ HTTP/1.1" 200 5000')))

    def test_le_filtre_est_branche_sur_la_journalisation_du_serveur(self):
        from django.conf import settings
        self.assertIn("pas_de_votes", settings.LOGGING["handlers"]["console"]["filters"])
        self.assertIn("django.server", settings.LOGGING["loggers"])
