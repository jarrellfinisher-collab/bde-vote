import mimetypes

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from django.contrib.auth.decorators import login_required

from comptes.models import Role
from elections.audit import journaliser
from comptes.permissions import admin_requis
from elections.models import Election, InscriptionElectorale

from . import services
from .forms import CandidatureCreationForm, FicheForm, MembreFormSet, ProgrammeForm
from .models import Candidature, Programme
from .notifications import notifier_directeur

CS, PS = Candidature.Statut, Programme.Statut


def _est_inscrit(user, election):
    return InscriptionElectorale.objects.filter(election=election, electeur=user).exists()


def _peut_voir(user, candidature):
    if user.role == Role.ADMIN or candidature.directeur_id == user.id:
        return True
    return candidature.est_validee and _est_inscrit(user, candidature.election)


def _candidature_lisible(request, pk):
    candidature = get_object_or_404(Candidature.objects.select_related("election", "directeur"), pk=pk)
    if not _peut_voir(request.user, candidature):
        raise PermissionDenied
    return candidature


@login_required
def liste(request, election_id):
    election = get_object_or_404(Election, pk=election_id)
    u = request.user
    est_directeur_ici = election.candidatures.filter(directeur=u).exists()
    if not (u.role == Role.ADMIN or est_directeur_ici or _est_inscrit(u, election)):
        raise PermissionDenied
    candidatures = election.candidatures.select_related("directeur", "programme")
    if u.role != Role.ADMIN:
        candidatures = candidatures.filter(statut=CS.VALIDEE)
    return render(request, "campagnes/liste.html", {"election": election, "candidatures": candidatures})


@admin_requis
def creer(request, election_id):
    election = get_object_or_404(Election, pk=election_id)
    if not election.programmes_modifiables:
        messages.error(request, "L'enregistrement de listes est fermé pour cette élection.")
        return redirect("elections:detail", pk=election.pk)
    form = CandidatureCreationForm(request.POST or None, election=election)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            candidature = form.save()
        journaliser(request, "Liste enregistrée", election, candidature.nom)
        notifier_directeur(candidature, "Votre liste a été enregistrée",
                           "Votre liste est enregistrée et votre compte de directeur de campagne est créé. "
                           "Connectez-vous avec votre matricule (le mot de passe temporaire vous est remis par "
                           "l'administration), complétez la fiche de la liste puis soumettez votre programme.")
        messages.success(request, "Liste enregistrée et compte du directeur créé.")
        return redirect("campagnes:detail", pk=candidature.pk)
    return render(request, "formulaire.html", {
        "titre": f"Enregistrer une liste — {election.titre}", "form": form,
        "retour": "elections:detail", "retour_arg": election.pk})


@login_required
def detail(request, pk):
    c = _candidature_lisible(request, pk)
    programme = Programme.objects.filter(candidature=c).first()
    u = request.user
    voit_tout = u.role == Role.ADMIN or c.directeur_id == u.id
    programme_visible = programme is not None and (voit_tout or (programme.est_valide and c.est_validee))
    return render(request, "campagnes/detail.html", {
        "c": c, "programme": programme, "programme_visible": programme_visible,
        "est_admin": u.role == Role.ADMIN, "est_proprietaire": c.directeur_id == u.id,
        "modifiable": c.election.programmes_modifiables,
    })


@admin_requis
@require_POST
def gerer(request, pk):
    c = get_object_or_404(Candidature.objects.select_related("election", "directeur"), pk=pk)
    decision = services.decider(pk, request.POST.get("action"), request.POST.get("texte", "").strip()[:500])
    if decision.ok:
        messages.success(request, decision.message)
        journaliser(request, decision.journal, c.election, c.nom)
        notifier_directeur(c, *decision.notification)
    else:
        messages.error(request, decision.message)
    return redirect("campagnes:detail", pk=pk)


def _candidature_du_directeur(request, pk):
    if request.user.role != Role.DIRECTEUR:
        raise PermissionDenied
    return get_object_or_404(Candidature.objects.select_related("election"), pk=pk, directeur=request.user)


@login_required
def fiche(request, pk):
    c = _candidature_du_directeur(request, pk)
    if not c.election.programmes_modifiables:
        messages.error(request, "La fiche n'est plus modifiable : le vote est ouvert.")
        return redirect("campagnes:detail", pk=pk)
    form = FicheForm(request.POST or None, request.FILES or None, instance=c)
    formset = MembreFormSet(request.POST or None, instance=c)
    if request.method == "POST" and form.is_valid() and formset.is_valid():
        with transaction.atomic():
            c = form.save(commit=False)
            if c.statut != CS.EN_ATTENTE:
                c.statut, c.motif_refus = CS.EN_ATTENTE, ""  # toute modification impose une nouvelle validation
            c.save()
            formset.save()
        messages.success(request, "Fiche enregistrée. Elle est soumise à la validation de l'administrateur.")
        return redirect("campagnes:detail", pk=pk)
    return render(request, "formulaire.html", {
        "titre": "Fiche de la liste", "form": form, "formset": formset, "formset_titre": "Membres de la liste",
        "multipart": True, "retour": "campagnes:detail", "retour_arg": pk,
        "intro": "Toute modification d'une fiche déjà validée la soumet à nouveau à validation."})


@login_required
def programme(request, pk):
    c = _candidature_du_directeur(request, pk)
    if not c.election.programmes_modifiables:
        messages.error(request, "Le programme n'est plus modifiable : le vote est ouvert.")
        return redirect("campagnes:detail", pk=pk)
    prog, _ = Programme.objects.get_or_create(candidature=c)
    soumission = request.method == "POST" and request.POST.get("action") == "soumettre"
    form = ProgrammeForm(request.POST or None, request.FILES or None, instance=prog, soumission=soumission)
    if request.method == "POST" and form.is_valid():
        prog = form.save(commit=False)
        if soumission:
            prog.statut, prog.commentaire_admin = PS.SOUMIS, ""
            messages.success(request, "Programme soumis à validation.")
        else:
            prog.statut = PS.BROUILLON  # un programme modifié n'est plus visible tant qu'il n'est pas revalidé
            messages.success(request, "Brouillon enregistré. Pensez à le soumettre à validation.")
        prog.save()
        return redirect("campagnes:detail", pk=pk)
    return render(request, "formulaire.html", {
        "titre": "Programme de la liste", "form": form, "multipart": True,
        "retour": "campagnes:detail", "retour_arg": pk,
        "boutons": [{"valeur": "brouillon", "libelle": "Enregistrer le brouillon", "style": "outline-primary"},
                    {"valeur": "soumettre", "libelle": "Enregistrer et soumettre", "style": "primary"}],
        "intro": "Une modification repasse le programme en brouillon : il faut le soumettre à nouveau."})


@login_required
def logo(request, pk):
    c = _candidature_lisible(request, pk)
    if not c.logo:
        raise Http404
    type_mime = mimetypes.guess_type(c.logo.name)[0] or "application/octet-stream"
    return FileResponse(c.logo.open("rb"), content_type=type_mime)


@login_required
def document(request, pk):
    c = _candidature_lisible(request, pk)
    prog = Programme.objects.filter(candidature=c).first()
    voit_tout = request.user.role == Role.ADMIN or c.directeur_id == request.user.id
    if not prog or not prog.document or not (voit_tout or (prog.est_valide and c.est_validee)):
        raise Http404
    return FileResponse(prog.document.open("rb"), as_attachment=True,
                        filename=f"programme-{c.pk}.pdf", content_type="application/pdf")
