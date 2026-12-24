from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render

from campagnes.models import Candidature
from elections.models import Election, InscriptionElectorale

from . import services
from .services import VoteRefuse


@login_required
def voter(request, election_id):
    election = get_object_or_404(Election, pk=election_id)
    inscription = InscriptionElectorale.objects.filter(election=election, electeur=request.user).first()
    if inscription is None:
        raise PermissionDenied  # seuls les inscrits sur la liste électorale peuvent voter
    if inscription.a_vote:
        return render(request, "vote/deja_vote.html", {"election": election})
    if not election.vote_en_cours:
        return render(request, "vote/ferme.html", {"election": election})

    if request.method == "POST":
        choix = request.POST.get("choix", "")
        try:
            candidature = services.resoudre_choix(election, choix)
        except VoteRefuse:
            messages.error(request, "Choix invalide. Sélectionnez une liste ou le vote blanc.")
        else:
            if request.POST.get("action") != "confirmer":
                # Étape 1 : récapitulatif. Rien n'est enregistré tant que l'électeur n'a pas confirmé.
                return render(request, "vote/confirmer.html",
                              {"election": election, "choix": choix, "candidature": candidature})
            try:
                services.enregistrer_vote(election.pk, request.user, choix)
            except VoteRefuse as refus:
                if refus.code == "deja_vote":
                    return render(request, "vote/deja_vote.html", {"election": election})
                if refus.code == "ferme":
                    return render(request, "vote/ferme.html", {"election": election})
                raise PermissionDenied
            messages.success(request, "Votre vote a bien été enregistré. Merci d'avoir participé !")
            return redirect("vote:voter", election_id=election.pk)

    candidatures = list(election.candidatures.filter(statut=Candidature.Statut.VALIDEE)
                        .select_related("programme").order_by("?"))  # ordre aléatoire : pas de biais de position
    return render(request, "vote/voter.html", {"election": election, "candidatures": candidatures})
