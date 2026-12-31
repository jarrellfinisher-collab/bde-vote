from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from . import views
from .forms import NouveauMdpForm

app_name = "comptes"

urlpatterns = [
    path("connexion/", views.ConnexionView.as_view(), name="connexion"),
    path("deconnexion/", auth_views.LogoutView.as_view(), name="deconnexion"),  # POST uniquement
    path("2fa/activer/", views.activer_2fa, name="2fa_activer"),
    path("2fa/verifier/", views.verifier_2fa, name="2fa_verifier"),
    path("mot-de-passe/", views.ChangerMdpView.as_view(), name="changer_mdp"),
    path("inscription/", views.InscriptionView.as_view(), name="inscription"),
    path("activation/", views.ActivationView.as_view(), name="activation"),
    path("activation/envoyee/", views.ActivationEnvoyeeView.as_view(), name="activation_envoyee"),
    path("activation/<uidb64>/<token>/", auth_views.PasswordResetConfirmView.as_view(
        template_name="comptes/activation_confirmer.html",
        form_class=NouveauMdpForm,
        success_url=reverse_lazy("comptes:activation_terminee"),
    ), name="activation_confirmer"),
    path("activation/terminee/", auth_views.PasswordResetCompleteView.as_view(
        template_name="comptes/activation_terminee.html"), name="activation_terminee"),
]
