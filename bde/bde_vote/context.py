"""Contexte commun aux gabarits.

- branding : nom du BDE et de l'établissement (réglages BDE_NOM / BDE_ETABLISSEMENT).
  NB : ce fichier existait déjà avec une fonction `branding` ; il a été recréé à partir des réglages
  après un écrasement accidentel, la fonction ci-dessous est une reconstitution.
- bandeau_election : élection courante pour le bandeau d'information (utilisateurs connectés).
"""
from django.conf import settings

from elections.models import Election


def branding(request):
    return {"BDE_NOM": settings.BDE_NOM, "BDE_ETABLISSEMENT": settings.BDE_ETABLISSEMENT, "BDE_DEMO": settings.BDE_DEMO}


def bandeau_election(request):
    utilisateur = getattr(request, "user", None)
    if utilisateur is None or not utilisateur.is_authenticated:
        return {}
    return {"bandeau_election": Election.objects.order_by("-debut_vote").first()}
