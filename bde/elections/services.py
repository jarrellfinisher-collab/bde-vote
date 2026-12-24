"""Services métier de l'application « elections » (opérations sensibles, sans dépendance à HTTP).

Dépendances : `elections` ne connaît `campagnes` que par `apps.get_model` (règle d'ouverture du vote),
ce qui évite l'import circulaire elections <-> campagnes.
"""
from dataclasses import dataclass

from django.apps import apps
from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from .models import Election


@dataclass
class Resultat:
    ok: bool
    message: str
    election: Election
    ancien: str = ""


def _candidature():
    return apps.get_model("campagnes", "Candidature")


def changer_statut(election_id, action):
    """Ouvre, clôture ou publie une élection (transaction + verrou de ligne). Lève Election.DoesNotExist."""
    S = Election.Statut
    with transaction.atomic():
        election = Election.objects.select_for_update().get(pk=election_id)
        ancien = election.statut

        def refus(message):
            return Resultat(False, message, election, ancien)

        def succes(nouveau, message):
            election.statut = nouveau
            election.save(update_fields=["statut"])
            return Resultat(True, message, election, ancien)

        if action == "ouvrir":
            if election.statut != S.PREPARATION:
                return refus("Le vote ne peut être ouvert que depuis l'état « en préparation ».")
            if not election.candidatures.filter(statut=_candidature().Statut.VALIDEE).exists():
                return refus("Validez au moins une liste candidate avant d'ouvrir le vote.")
            if not election.inscriptions.exists():
                return refus("La liste électorale est vide.")
            return succes(S.OUVERT, "Vote ouvert : il sera possible de voter pendant la plage horaire définie.")
        if action == "clore":
            if election.statut != S.OUVERT:
                return refus("Seul un vote ouvert peut être clôturé.")
            return succes(S.CLOS, "Vote clôturé. Le dépouillement est disponible.")
        if action == "publier":
            if election.statut != S.CLOS:
                return refus("Les résultats ne peuvent être publiés qu'après la clôture.")
            return succes(S.PUBLIE, "Résultats publiés.")
        return refus("Action inconnue.")


def tableau_de_bord(election):
    """Chiffres du tableau de bord administrateur (participation, filières, check-list d'ouverture)."""
    Candidature = _candidature()
    inscrits = election.inscriptions.count()
    votants = election.inscriptions.filter(a_vote=True).count()
    candidatures = election.candidatures.select_related("directeur", "programme").order_by("nom")
    nb_validees = candidatures.filter(statut=Candidature.Statut.VALIDEE).count()
    nb_prog_valides = candidatures.filter(statut=Candidature.Statut.VALIDEE, programme__statut="valide").count()
    stats = (election.inscriptions.values("electeur__filiere")
             .annotate(total=Count("id"), votes=Count("id", filter=Q(a_vote=True))).order_by("electeur__filiere"))
    par_filiere = [{"filiere": x["electeur__filiere"] or "Non renseignée", "total": x["total"], "votes": x["votes"],
                    "taux": round(100 * x["votes"] / x["total"]) if x["total"] else 0} for x in stats]
    checklist = [
        ("Au moins une liste candidate validée", nb_validees > 0),
        ("Liste électorale non vide", inscrits > 0),
        ("Programmes des listes validées approuvés", nb_validees > 0 and nb_prog_valides == nb_validees),
        ("Plage de vote non expirée", election.fin_vote > timezone.now()),
    ]
    return {
        "election": election, "inscrits": inscrits, "votants": votants,
        "taux": round(100 * votants / inscrits, 1) if inscrits else 0,
        "candidatures": candidatures, "nb_validees": nb_validees, "nb_total": candidatures.count(),
        "par_filiere": par_filiere, "checklist": checklist, "pret": all(ok for _, ok in checklist[:2]),
    }
