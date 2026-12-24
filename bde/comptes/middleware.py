from django.conf import settings
from django.shortcuts import redirect
from django.urls import reverse

from .models import Role


def _ressources_pwa():
    return {reverse("pwa_sw"), reverse("pwa_manifest"), reverse("pwa_hors_ligne")}


def _est_statique(path):
    return path.startswith("/" + settings.STATIC_URL.lstrip("/"))


class DoubleAuthentificationAdminMiddleware:
    """Exige la double authentification (TOTP) du rôle administrateur, sur TOUTES les pages (admin Django inclus).

    Un administrateur sans 2FA configurée est dirigé vers l'activation ; sinon vers la saisie du code.
    Désactivable uniquement par le réglage BDE_2FA_ADMIN (développement).
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        u = request.user
        if (settings.BDE_2FA_ADMIN and u.is_authenticated and u.role == Role.ADMIN
                and request.session.get("2fa_ok") != u.pk):
            autorises = {reverse("comptes:2fa_verifier"), reverse("comptes:2fa_activer"), reverse("comptes:deconnexion")} | _ressources_pwa()
            if request.path not in autorises and not _est_statique(request.path):
                return redirect("comptes:2fa_verifier" if u.totp_actif else "comptes:2fa_activer")
        return self.get_response(request)


class ChangementMdpObligatoireMiddleware:
    """Force le changement du mot de passe temporaire à la première connexion."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        utilisateur = request.user
        if utilisateur.is_authenticated and utilisateur.doit_changer_mdp:
            autorises = {reverse("comptes:changer_mdp"), reverse("comptes:deconnexion"),
                         reverse("comptes:2fa_verifier"), reverse("comptes:2fa_activer")} | _ressources_pwa()
            if request.path not in autorises and not _est_statique(request.path):
                return redirect("comptes:changer_mdp")
        return self.get_response(request)
