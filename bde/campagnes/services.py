"""Services métier de « campagnes » : décisions de l'administrateur sur candidatures et programmes."""
from dataclasses import dataclass

from django.db import transaction

from .models import Candidature, Programme

CS, PS = Candidature.Statut, Programme.Statut


@dataclass
class Decision:
    ok: bool
    message: str
    journal: str = ""
    notification: tuple = ()  # (sujet, corps) à envoyer au directeur


def decider(candidature_id, action, texte=""):
    """Valide / refuse une candidature ou un programme. Refusé dès que le vote est (ou va être) ouvert."""
    with transaction.atomic():
        c = Candidature.objects.select_for_update().select_related("election").get(pk=candidature_id)
        if not c.election.programmes_modifiables:
            return Decision(False, "Les validations sont closes : le vote est (ou va être) ouvert.")
        programme, _ = Programme.objects.get_or_create(candidature=c)
        if action == "valider":
            c.statut, c.motif_refus = CS.VALIDEE, ""
            c.save(update_fields=["statut", "motif_refus"])
            return Decision(True, "Candidature validée.", "Candidature validée",
                            ("Candidature validée", "Félicitations : votre candidature a été validée."))
        if action == "refuser":
            if not texte:
                return Decision(False, "Indiquez le motif du refus.")
            c.statut, c.motif_refus = CS.REFUSEE, texte
            c.save(update_fields=["statut", "motif_refus"])
            return Decision(True, "Candidature refusée.", "Candidature refusée",
                            ("Candidature refusée", f"Votre candidature a été refusée. Motif : {texte}"))
        if action == "prog_valider":
            if programme.statut != PS.SOUMIS:
                return Decision(False, "Seul un programme soumis peut être validé.")
            programme.statut, programme.commentaire_admin = PS.VALIDE, ""
            programme.save(update_fields=["statut", "commentaire_admin"])
            return Decision(True, "Programme validé : il est désormais visible des électeurs.", "Programme validé",
                            ("Programme validé", "Votre programme est validé : il est visible des électeurs."))
        if action == "prog_corriger":
            if programme.statut not in (PS.SOUMIS, PS.VALIDE):
                return Decision(False, "Ce programme n'est pas soumis.")
            if not texte:
                return Decision(False, "Indiquez les corrections attendues.")
            programme.statut, programme.commentaire_admin = PS.A_CORRIGER, texte
            programme.save(update_fields=["statut", "commentaire_admin"])
            return Decision(True, "Correction demandée au directeur de campagne.", "Correction de programme demandée",
                            ("Correction demandée sur votre programme", f"Corrections attendues : {texte}"))
        return Decision(False, "Action inconnue.")
