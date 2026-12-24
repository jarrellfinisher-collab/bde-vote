from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Q
import segno
from django.urls import reverse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from comptes.permissions import admin_requis

from . import importation, services
from .audit import journaliser
from .forms import ElectionForm, ImportElecteursForm
from .models import Election, InscriptionElectorale, JournalAudit


@admin_requis
def liste(request):
    elections = Election.objects.annotate(
        nb_inscrits=Count("inscriptions", distinct=True), nb_listes=Count("candidatures", distinct=True))
    totaux = {"elections": len(elections), "en_cours": sum(1 for e in elections if e.statut == Election.Statut.OUVERT),
              "inscrits": InscriptionElectorale.objects.count(),
              "votes": InscriptionElectorale.objects.filter(a_vote=True).count()}
    return render(request, "elections/liste.html", {"elections": elections, "totaux": totaux})


@admin_requis
def creer(request):
    form = ElectionForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        election = form.save()
        journaliser(request, "Création d'élection", election, election.titre)
        messages.success(request, "Élection créée.")
        return redirect("elections:detail", pk=election.pk)
    return render(request, "formulaire.html", {"titre": "Nouvelle élection", "form": form,
                                               "retour": "elections:liste"})


@admin_requis
def modifier(request, pk):
    election = get_object_or_404(Election, pk=pk)
    if not election.inscriptions_modifiables:
        messages.error(request, "Une élection dont le vote est ouvert ne peut plus être modifiée.")
        return redirect("elections:detail", pk=pk)
    form = ElectionForm(request.POST or None, instance=election)
    if request.method == "POST" and form.is_valid():
        form.save()
        journaliser(request, "Modification du calendrier", election)
        messages.success(request, "Calendrier mis à jour.")
        return redirect("elections:detail", pk=pk)
    return render(request, "formulaire.html", {"titre": f"Modifier : {election.titre}", "form": form,
                                               "retour": "elections:detail", "retour_arg": pk})


@admin_requis
def detail(request, pk):
    election = get_object_or_404(Election, pk=pk)
    return render(request, "elections/detail.html", services.tableau_de_bord(election))


@admin_requis
def journal(request):
    entrees = JournalAudit.objects.select_related("election")
    q = request.GET.get("q", "").strip()[:60]
    if q:
        entrees = entrees.filter(Q(action__icontains=q) | Q(matricule_acteur__icontains=q) | Q(detail__icontains=q))
    page = Paginator(entrees, 50).get_page(request.GET.get("page"))
    return render(request, "elections/journal.html", {"page": page, "q": q})


@admin_requis
@require_POST
def changer_statut(request, pk, action):
    get_object_or_404(Election, pk=pk)  # 404 si l'élection n'existe pas
    resultat = services.changer_statut(pk, action)
    if resultat.ok:
        messages.success(request, resultat.message)
        journaliser(request, f"Changement de statut ({action})", resultat.election,
                    f"{resultat.ancien} → {resultat.election.statut}")
    else:
        messages.error(request, resultat.message)
    return redirect("elections:detail", pk=pk)


@admin_requis
def electeurs(request, pk):
    election = get_object_or_404(Election, pk=pk)
    q = request.GET.get("q", "").strip()[:60]
    inscriptions = election.inscriptions.select_related("electeur")
    if q:
        inscriptions = inscriptions.filter(Q(electeur__matricule__icontains=q) | Q(electeur__nom__icontains=q)
                                           | Q(electeur__prenom__icontains=q))
    page = Paginator(inscriptions, 50).get_page(request.GET.get("page"))
    return render(request, "elections/electeurs.html", {"election": election, "page": page, "q": q})


@admin_requis
@require_POST
def retirer_electeur(request, pk, inscription_id):
    election = get_object_or_404(Election, pk=pk)
    if not election.inscriptions_modifiables:
        messages.error(request, "La liste électorale est verrouillée.")
    else:
        InscriptionElectorale.objects.filter(pk=inscription_id, election=election).delete()
        journaliser(request, "Électeur retiré de la liste", election)
        messages.success(request, "Électeur retiré de la liste.")
    return redirect("elections:electeurs", pk=pk)


@admin_requis
def importer(request, pk):
    election = get_object_or_404(Election, pk=pk)
    if not election.inscriptions_modifiables:
        messages.error(request, "La liste électorale est verrouillée une fois le vote ouvert.")
        return redirect("elections:detail", pk=pk)
    form = ImportElecteursForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        try:
            lignes = importation.lire_lignes(form.cleaned_data["fichier"])
        except importation.FichierInvalide as exc:
            form.add_error("fichier", str(exc))
        else:
            rapport = importation.importer(election, lignes)
            journaliser(request, "Import de la liste électorale", election,
                        f"{rapport.inscrits} inscrits, {len(rapport.erreurs)} lignes rejetées")
            return render(request, "elections/import_rapport.html", {"election": election, "rapport": rapport})
    return render(request, "elections/import.html", {"election": election, "form": form})


@admin_requis
def acces(request, pk):
    """Lien d'accès et QR code imprimable (affiche à placarder sur le campus)."""
    election = get_object_or_404(Election, pk=pk)
    lien = request.build_absolute_uri(reverse("accueil"))  # l'hôte est validé par ALLOWED_HOSTS
    qr = segno.make(lien, error="m").svg_data_uri(scale=8, border=2, dark="#1e1b4b")
    return render(request, "elections/acces.html", {"election": election, "lien": lien, "qr": qr})
