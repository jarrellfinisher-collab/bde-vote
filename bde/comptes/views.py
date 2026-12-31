import hashlib

import segno
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme

from . import totp
from .evenements import evenement_securite
from .models import Role
from django.conf import settings
from django.contrib.auth.views import LoginView, PasswordChangeView, PasswordResetDoneView, PasswordResetView
from django.core.cache import cache
from django.urls import reverse_lazy

from bde_vote.utils import ip_client

from .forms import ActivationForm, ChangerMdpForm, CodeForm, ConnexionForm, InscriptionForm


class ConnexionView(LoginView):
    """Connexion avec verrouillage temporaire après 5 échecs (IP + matricule)."""

    template_name = "comptes/connexion.html"
    form_class = ConnexionForm
    redirect_authenticated_user = True
    MAX_ECHECS = 5
    DUREE_VERROUILLAGE = 15 * 60

    def _cle(self):
        matricule = self.request.POST.get("username", "").strip().upper()[:60]
        empreinte = hashlib.sha256(matricule.encode()).hexdigest()[:32]
        return f"echecs-connexion:{ip_client(self.request) or '?'}:{empreinte}"

    def post(self, request, *args, **kwargs):
        if cache.get(self._cle(), 0) >= self.MAX_ECHECS:
            messages.error(request, "Trop de tentatives échouées. Réessayez dans quelques minutes.")
            return self.render_to_response(self.get_context_data(form=self.form_class(request)), status=429)
        return super().post(request, *args, **kwargs)

    def form_invalid(self, form):
        cle = self._cle()
        cache.add(cle, 0, self.DUREE_VERROUILLAGE)
        try:
            cache.incr(cle)
        except ValueError:
            cache.set(cle, 1, self.DUREE_VERROUILLAGE)
        return super().form_invalid(form)

    def form_valid(self, form):
        cache.delete(self._cle())
        return super().form_valid(form)


class ChangerMdpView(PasswordChangeView):
    template_name = "comptes/changer_mdp.html"
    form_class = ChangerMdpForm
    success_url = reverse_lazy("accueil")

    def form_valid(self, form):
        form.user.doit_changer_mdp = False  # sauvegardé par form.save()
        messages.success(self.request, "Mot de passe modifié.")
        return super().form_valid(form)


class LimiteDemandesMixin:
    """Limite les envois d'e-mails d'activation : 5 demandes / 10 min / adresse IP."""

    MAX_DEMANDES = 5
    DUREE = 10 * 60

    def post(self, request, *args, **kwargs):
        cle = f"demandes-activation:{ip_client(request) or '?'}"
        cache.add(cle, 0, self.DUREE)
        try:
            n = cache.incr(cle)
        except ValueError:
            n = 1
            cache.set(cle, 1, self.DUREE)
        if n > self.MAX_DEMANDES:
            messages.error(request, "Trop de demandes. Réessayez dans quelques minutes.")
            return self.render_to_response(self.get_context_data(form=self.get_form_class()()), status=429)
        return super().post(request, *args, **kwargs)


class AfficherLienDemoMixin:
    """Mode démonstration : transmet le lien d'activation à la page « e-mail envoyé » (via la session)."""

    def form_valid(self, form):
        reponse = super().form_valid(form)
        if settings.BDE_DEMO and getattr(form, "liens_demo", None):
            self.request.session["liens_demo"] = form.liens_demo
        return reponse


class ActivationEnvoyeeView(PasswordResetDoneView):
    template_name = "comptes/activation_envoyee.html"

    def get_context_data(self, **kwargs):
        contexte = super().get_context_data(**kwargs)
        contexte["liens_demo"] = self.request.session.pop("liens_demo", []) if settings.BDE_DEMO else []
        return contexte


class InscriptionView(AfficherLienDemoMixin, LimiteDemandesMixin, PasswordResetView):
    form_class = InscriptionForm
    template_name = "comptes/inscription.html"
    email_template_name = "comptes/activation_email.txt"
    subject_template_name = "comptes/activation_sujet.txt"
    success_url = reverse_lazy("comptes:activation_envoyee")


class ActivationView(AfficherLienDemoMixin, LimiteDemandesMixin, PasswordResetView):
    form_class = ActivationForm
    template_name = "comptes/activation_form.html"
    email_template_name = "comptes/activation_email.txt"
    subject_template_name = "comptes/activation_sujet.txt"
    success_url = reverse_lazy("comptes:activation_envoyee")


# ---------------------------------------------------------------- Double authentification (administrateur)
MAX_ECHECS_2FA = 5
DUREE_2FA = 10 * 60


def _admin_requis(request):
    if request.user.role != Role.ADMIN:
        raise PermissionDenied


@login_required
def activer_2fa(request):
    """Active la 2FA : secret affiché une fois (QR + clé), validé par un premier code, puis codes de secours."""
    _admin_requis(request)
    u = request.user
    if u.totp_actif:
        return redirect("accueil")
    secret = request.session.get("2fa_secret_en_attente")
    if not secret:
        secret = request.session["2fa_secret_en_attente"] = totp.nouveau_secret()
    form = CodeForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        pas = totp.verifier(secret, form.cleaned_data["code"])
        if pas is None:
            form.add_error("code", "Code incorrect. Vérifiez l'heure de votre téléphone et réessayez.")
        else:
            clairs, empreintes = totp.generer_codes_secours()
            u.totp_secret, u.totp_actif, u.totp_dernier_pas, u.codes_secours = secret, True, pas, empreintes
            u.save(update_fields=["totp_secret", "totp_actif", "totp_dernier_pas", "codes_secours"])
            request.session.pop("2fa_secret_en_attente", None)
            request.session["2fa_ok"] = u.pk
            evenement_securite.send(sender=None, request=request, action="2FA activée", detail=u.matricule)
            return render(request, "comptes/2fa_codes.html", {"codes": clairs})  # affichés une seule fois
    qr = segno.make(totp.uri_provisionnement(secret, u.matricule), error="m").svg_data_uri(scale=6, border=2, dark="#142D4E")
    cle = " ".join(secret[i:i + 4] for i in range(0, len(secret), 4))
    return render(request, "comptes/2fa_activer.html", {"form": form, "qr": qr, "cle": cle})


@login_required
def verifier_2fa(request):
    _admin_requis(request)
    u = request.user
    if not u.totp_actif:
        return redirect("comptes:2fa_activer")
    if request.session.get("2fa_ok") == u.pk:
        return redirect("accueil")
    cle = f"echecs-2fa:{u.pk}"
    if cache.get(cle, 0) >= MAX_ECHECS_2FA:
        messages.error(request, "Trop de codes incorrects. Réessayez dans quelques minutes.")
        return render(request, "comptes/2fa_verifier.html", {"form": CodeForm(secours=True)}, status=429)
    form = CodeForm(request.POST or None, secours=True)
    if request.method == "POST" and form.is_valid():
        saisie = form.cleaned_data["code"]
        pas = totp.verifier(u.totp_secret, saisie, dernier_pas=u.totp_dernier_pas)
        reste = None if pas is not None else totp.consommer_code_secours(u.codes_secours, saisie)
        if pas is not None or reste is not None:
            if pas is not None:
                u.totp_dernier_pas = pas
                u.save(update_fields=["totp_dernier_pas"])
            else:
                u.codes_secours = reste
                u.save(update_fields=["codes_secours"])
                evenement_securite.send(sender=None, request=request, action="Code de secours 2FA utilisé", detail=f"{len(reste)} restant(s)")
                messages.warning(request, f"Code de secours utilisé : il vous en reste {len(reste)}.")
            cache.delete(cle)
            request.session["2fa_ok"] = u.pk
            suite = request.GET.get("next", "")
            if suite and url_has_allowed_host_and_scheme(suite, allowed_hosts={request.get_host()}):
                return redirect(suite)
            return redirect("accueil")
        cache.add(cle, 0, DUREE_2FA)
        try:
            cache.incr(cle)
        except ValueError:
            cache.set(cle, 1, DUREE_2FA)
        evenement_securite.send(sender=None, request=request, action="Échec 2FA", detail=u.matricule)
        form.add_error("code", "Code incorrect.")
    return render(request, "comptes/2fa_verifier.html", {"form": form})
