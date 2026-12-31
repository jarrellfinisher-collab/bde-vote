from django import forms
from django.conf import settings
from django.urls import reverse
from django.contrib.auth.forms import (AuthenticationForm, SetPasswordForm, BaseUserCreationForm,
                                       PasswordChangeForm, PasswordResetForm,
                                       UserChangeForm)

from bde_vote.utils import BootstrapMixin

from .models import Role, Utilisateur


class ConnexionForm(BootstrapMixin, AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Matricule"
        self.fields["username"].widget.attrs.update({"autocomplete": "username", "autofocus": True})
        self.fields["password"].widget.attrs["autocomplete"] = "current-password"

    def clean_username(self):
        return self.cleaned_data["username"].strip().upper()


class NouveauMdpForm(BootstrapMixin, SetPasswordForm):
    """Choix du mot de passe depuis le lien d'activation (même style que les autres formulaires)."""


class ChangerMdpForm(BootstrapMixin, PasswordChangeForm):
    pass


class LienDemoMixin:
    """Mode démonstration : mémorise le lien d'activation pour l'afficher à l'écran (aucun e-mail réel n'est livré
    sur un site de démonstration). Jamais actif hors BDE_DEMO."""

    def send_mail(self, subject_template_name, email_template_name, context, from_email, to_email, html_email_template_name=None):
        if settings.BDE_DEMO:
            lien = (f"{context['protocol']}://{context['domain']}"
                    + reverse("comptes:activation_confirmer", kwargs={"uidb64": context["uid"], "token": context["token"]}))
            self.liens_demo = getattr(self, "liens_demo", []) + [lien]
        super().send_mail(subject_template_name, email_template_name, context, from_email, to_email, html_email_template_name)


class ActivationForm(LienDemoMixin, BootstrapMixin, PasswordResetForm):
    """Activation / réinitialisation par e-mail.

    Contrairement au formulaire standard, accepte aussi les comptes importés
    dont le mot de passe n'est pas encore défini (mot de passe inutilisable).
    """

    def get_users(self, email):
        return Utilisateur._default_manager.filter(email__iexact=email, is_active=True)


class InscriptionForm(LienDemoMixin, BootstrapMixin, PasswordResetForm):
    """Création de compte étudiant.

    L'étudiant doit déjà figurer dans les fichiers importés par l'administration : le matricule ET l'e-mail
    doivent correspondre. Dans tous les cas la réponse est identique (aucune fuite d'information sur
    l'existence d'un compte) ; seul le bon couple reçoit le lien d'activation.
    """

    matricule = forms.CharField(label="Matricule", max_length=30)
    field_order = ["matricule", "email"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["email"].label = "Adresse e-mail communiquée à l'administration"
        self.fields["matricule"].widget.attrs.update({"autocomplete": "username", "autofocus": True})

    def clean_matricule(self):
        return self.cleaned_data["matricule"].strip().upper()

    def get_users(self, email):
        return (Utilisateur._default_manager
                .filter(matricule=self.cleaned_data.get("matricule", ""), email__iexact=email, is_active=True)
                .exclude(role=Role.ADMIN))


class UtilisateurCreationAdminForm(BaseUserCreationForm):
    class Meta(BaseUserCreationForm.Meta):
        model = Utilisateur
        fields = ("matricule", "nom", "prenom", "email", "role")


class UtilisateurChangeAdminForm(UserChangeForm):
    class Meta(UserChangeForm.Meta):
        model = Utilisateur
        fields = "__all__"


class CodeForm(BootstrapMixin, forms.Form):
    code = forms.CharField(label="Code à 6 chiffres", max_length=20, strip=True)

    def __init__(self, *args, secours=False, **kwargs):
        super().__init__(*args, **kwargs)
        if secours:
            self.fields["code"].label = "Code à 6 chiffres ou code de secours"
        self.fields["code"].widget.attrs.update({"autocomplete": "one-time-code", "inputmode": "numeric" if not secours else "text", "autofocus": True})
