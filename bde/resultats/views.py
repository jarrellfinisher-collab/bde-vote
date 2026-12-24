import csv
import hashlib

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Count
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone

from bde_vote.utils import neutraliser_formule_csv
from campagnes.models import Candidature
from comptes.models import Role
from comptes.permissions import admin_requis
from elections.audit import journaliser
from elections.models import Election, InscriptionElectorale
from vote.models import Bulletin


def depouiller(election):
    bulletins = Bulletin.objects.filter(election=election)
    votants = bulletins.count()
    blancs = bulletins.filter(candidature__isnull=True).count()
    voix = dict(bulletins.filter(candidature__isnull=False).values_list("candidature")
                .annotate(n=Count("id")))
    lignes = []
    for c in election.candidatures.filter(statut=Candidature.Statut.VALIDEE):
        n = voix.get(c.pk, 0)
        lignes.append({"candidature": c, "voix": n, "pct": round(100 * n / votants, 1) if votants else 0})
    lignes.sort(key=lambda l: (-l["voix"], l["candidature"].nom))
    meilleur = lignes[0]["voix"] if lignes else 0
    gagnantes = [l["candidature"] for l in lignes if meilleur > 0 and l["voix"] == meilleur]
    inscrits = InscriptionElectorale.objects.filter(election=election).count()
    return {
        "lignes": lignes, "blancs": blancs, "votants": votants, "inscrits": inscrits,
        "pct_blancs": round(100 * blancs / votants, 1) if votants else 0,
        "participation": round(100 * votants / inscrits, 1) if inscrits else 0,
        "gagnantes": gagnantes, "egalite": len(gagnantes) > 1,
    }


def empreinte(election, r):
    """Empreinte SHA-256 des chiffres proclamés : toute altération ultérieure est détectable."""
    morceaux = [f"election:{election.pk}", f"titre:{election.titre}", f"inscrits:{r['inscrits']}",
                f"votants:{r['votants']}", f"blancs:{r['blancs']}"]
    morceaux += [f"liste:{l['candidature'].pk}:{l['voix']}" for l in sorted(r["lignes"], key=lambda l: l["candidature"].pk)]
    return hashlib.sha256("|".join(morceaux).encode("utf-8")).hexdigest()


def _autorise(user, election):
    S = Election.Statut
    if election.statut == S.PUBLIE:
        return (user.role == Role.ADMIN or election.inscriptions.filter(electeur=user).exists()
                or election.candidatures.filter(directeur=user).exists())
    if election.statut == S.CLOS:
        return user.role == Role.ADMIN  # dépouillement réservé à l'administrateur avant publication
    return False  # aucun résultat avant la clôture, pour personne


@login_required
def voir(request, election_id):
    election = get_object_or_404(Election, pk=election_id)
    if not _autorise(request.user, election):
        raise PermissionDenied
    return render(request, "resultats/resultats.html", {"election": election, "r": depouiller(election)})


@admin_requis
def exporter(request, election_id):
    election = get_object_or_404(Election, pk=election_id)
    if election.statut not in (Election.Statut.CLOS, Election.Statut.PUBLIE):
        raise PermissionDenied
    r = depouiller(election)
    journaliser(request, "Export des résultats (CSV)", election)
    reponse = HttpResponse(content_type="text/csv; charset=utf-8")
    reponse["Content-Disposition"] = f'attachment; filename="resultats-election-{election.pk}.csv"'
    reponse.write("\ufeff")
    w = csv.writer(reponse, delimiter=";")
    w.writerow(["Liste", "Voix", "% des votants"])
    for l in r["lignes"]:
        w.writerow([neutraliser_formule_csv(l["candidature"].nom), l["voix"], l["pct"]])
    w.writerow(["Vote blanc", r["blancs"], r["pct_blancs"]])
    w.writerow([])
    w.writerow(["Inscrits", r["inscrits"]])
    w.writerow(["Votants", r["votants"]])
    w.writerow(["Participation (%)", r["participation"]])
    return reponse


@admin_requis
def proces_verbal(request, election_id):
    election = get_object_or_404(Election, pk=election_id)
    if election.statut not in (Election.Statut.CLOS, Election.Statut.PUBLIE):
        raise PermissionDenied
    r = depouiller(election)
    h = empreinte(election, r)
    journaliser(request, "Édition du procès-verbal", election, f"empreinte {h[:12]}…")
    return render(request, "resultats/pv.html", {
        "election": election, "r": r, "empreinte": h,
        "empreinte_groupes": [h[i:i + 8] for i in range(0, 64, 8)], "maintenant": timezone.now()})
