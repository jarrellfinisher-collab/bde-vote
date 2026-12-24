from django.contrib.auth.signals import user_logged_in, user_login_failed
from django.dispatch import receiver

from comptes.evenements import evenement_securite
from comptes.models import Role
from comptes.validators import valider_matricule

from .audit import journaliser


@receiver(user_logged_in)
def connexion_reussie(sender, request, user, **kwargs):
    # Seules les connexions des comptes à privilèges sont consignées.
    if user.role in (Role.ADMIN, Role.DIRECTEUR):
        journaliser(request, "Connexion", detail=user.get_role_display())


@receiver(user_login_failed)
def connexion_echouee(sender, credentials, request=None, **kwargs):
    saisie = str(credentials.get("username", "")).strip().upper()[:30]
    try:
        valider_matricule(saisie)
    except Exception:
        saisie = "(format invalide)"  # évite de consigner un mot de passe saisi par erreur
    journaliser(request, "Échec de connexion", detail=f"matricule saisi : {saisie}", matricule=saisie)


@receiver(evenement_securite)
def evenement_de_securite(sender, request, action, detail="", **kwargs):
    journaliser(request, action, detail=detail)
