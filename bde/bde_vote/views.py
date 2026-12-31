"""Pages transversales (accueil, aide).

Ce module est la « couche de composition » du projet : il peut dépendre de toutes les applications,
tandis que `comptes` (socle) ne dépend d'aucune autre application.
"""
import hashlib
import json
import os

from django.conf import settings
from django.contrib.staticfiles import finders
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.templatetags.static import static

from campagnes.models import Candidature
from comptes.models import Role
from elections.models import Election, InscriptionElectorale


def aide(request):
    return render(request, "comptes/aide.html")


def accueil(request):
    utilisateur = request.user
    if not utilisateur.is_authenticated:  # page d'accueil publique
        election = Election.objects.order_by("-debut_vote").first()
        contexte = {"election": election}
        if election:  # chiffres réels uniquement (aucune statistique inventée)
            contexte["nb_inscrits"] = election.inscriptions.count()
            contexte["nb_listes"] = election.candidatures.filter(statut=Candidature.Statut.VALIDEE).count()
        return render(request, "comptes/landing.html", contexte)
    if utilisateur.role == Role.ADMIN:
        return redirect("elections:liste")
    inscriptions = (InscriptionElectorale.objects.filter(electeur=utilisateur)
                    .select_related("election").order_by("-election__debut_vote"))
    candidatures = []
    if utilisateur.role == Role.DIRECTEUR:
        candidatures = (Candidature.objects.filter(directeur=utilisateur)
                        .select_related("election", "programme").order_by("-election__debut_vote"))
    return render(request, "comptes/accueil.html", {"inscriptions": inscriptions, "candidatures": candidatures})


# ----------------------------------------------------------------------------- PWA
# Fichiers statiques PUBLICS pré-chargés par le service worker (aucune page, aucune donnée personnelle).
PRECACHE_STATIQUE = [
    "css/bootstrap.min.css", "css/bde.css", "js/bootstrap.bundle.min.js", "js/app.js",
    "fonts/dm-sans-latin.woff2", "fonts/dm-sans-latin-ext.woff2",
    "fonts/sora-latin.woff2", "fonts/sora-latin-ext.woff2",
    "img/logo.svg", "img/logo-blanc.svg", "img/icons/icon-192.png",
]


def _fichiers_precache():
    from .context import logo_dit
    logo = logo_dit()
    logos = [logo] if logo else []
    if logo and finders.find("img/dit/logo-dit-clair.png"):
        logos.append("img/dit/logo-dit-clair.png")
    return PRECACHE_STATIQUE + logos


def _version_pwa():
    """Change dès qu'un fichier précaché change : le navigateur détecte alors la mise à jour du service worker."""
    h = hashlib.sha1(settings.BDE_VERSION.encode())
    for chemin in _fichiers_precache():
        fichier = finders.find(chemin)
        if fichier:
            h.update(f"{chemin}:{os.path.getmtime(fichier)}:{os.path.getsize(fichier)}".encode())
    return h.hexdigest()[:12]


def manifeste(request):
    icones = [
        {"src": static("img/icons/icon-192.png"), "sizes": "192x192", "type": "image/png", "purpose": "any"},
        {"src": static("img/icons/icon-512.png"), "sizes": "512x512", "type": "image/png", "purpose": "any"},
        {"src": static("img/icons/icon-maskable-512.png"), "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
    ]
    donnees = {
        "id": "/", "name": "BDE-Vote", "short_name": "BDE-Vote", "lang": "fr", "dir": "ltr",
        "description": "Élection du Bureau des Étudiants : consultez les listes, votez en secret.",
        "start_url": "/", "scope": "/", "display": "standalone", "orientation": "any",
        "background_color": "#F5F6F2", "theme_color": "#102E35", "categories": ["education", "utilities"],
        "icons": icones,
    }
    return HttpResponse(json.dumps(donnees, ensure_ascii=False), content_type="application/manifest+json; charset=utf-8")


def service_worker(request):
    reponse = render(request, "pwa/sw.js", {"version": _version_pwa(), "precache": [static(c) for c in _fichiers_precache()]},
                     content_type="application/javascript; charset=utf-8")
    reponse["Service-Worker-Allowed"] = "/"
    reponse["Cache-Control"] = "no-cache"
    return reponse


def hors_ligne(request):
    """Page générique (aucune donnée personnelle) servie par le service worker quand le réseau est coupé."""
    return render(request, "pwa/hors_ligne.html")


def robots_txt(request):
    """Site de démonstration : aucune indexation (le bandeau affiche des identifiants publics). Sinon : zones privées exclues."""
    if settings.BDE_DEMO:
        corps = "User-agent: *\nDisallow: /\n"
    else:
        zones = ["/gestion-django/", "/elections/", "/vote/", "/resultats/", "/listes/", "/comptes/"]
        corps = "User-agent: *\n" + "".join(f"Disallow: {z}\n" for z in zones)
    return HttpResponse(corps, content_type="text/plain; charset=utf-8")
