from django.conf import settings
from django.core.mail import send_mail


def notifier_directeur(candidature, sujet, corps):
    directeur = candidature.directeur
    if not directeur.email:
        return
    send_mail(
        f"[{settings.BDE_NOM}] {sujet}",
        f"Bonjour {directeur.prenom},\n\n{corps}\n\n"
        f"Liste : {candidature.nom} — {candidature.election.titre}\n\nL'équipe {settings.BDE_NOM}",
        None, [directeur.email], fail_silently=True)
