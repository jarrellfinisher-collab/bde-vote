"""Contexte commun aux gabarits.

- branding : nom du BDE et de l'établissement (réglages BDE_NOM / BDE_ETABLISSEMENT).
  NB : ce fichier existait déjà avec une fonction `branding` ; il a été recréé à partir des réglages
  après un écrasement accidentel, la fonction ci-dessous est une reconstitution.
- bandeau_election : élection courante pour le bandeau d'information (utilisateurs connectés).
"""
from django.conf import settings
from django.contrib.staticfiles import finders
from django.templatetags.static import static

from elections.models import Election


LOGOS_DIT = ("img/dit/logo-dit.svg", "img/dit/logo-dit.png", "img/dit/logo-dit.webp")


def logo_dit():
    """Chemin statique du logo officiel du DIT s'il a été déposé dans static/img/dit/ (sinon None)."""
    return next((c for c in LOGOS_DIT if finders.find(c)), None)


def branding(request):
    logo = logo_dit()
    return {"BDE_NOM": settings.BDE_NOM, "BDE_ETABLISSEMENT": settings.BDE_ETABLISSEMENT, "BDE_DEMO": settings.BDE_DEMO,
            "LOGO_DIT": static(logo) if logo else ""}


def bandeau_election(request):
    utilisateur = getattr(request, "user", None)
    if utilisateur is None or not utilisateur.is_authenticated:
        return {}
    return {"bandeau_election": Election.objects.order_by("-debut_vote").first()}
