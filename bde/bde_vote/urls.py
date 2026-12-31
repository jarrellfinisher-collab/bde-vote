from django.conf import settings
from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

from .views import accueil, aide, hors_ligne, manifeste, robots_txt, service_worker

urlpatterns = [
    path("", accueil, name="accueil"),
    path("aide/", aide, name="aide"),
    path("manifest.webmanifest", manifeste, name="pwa_manifest"),
    path("sw.js", service_worker, name="pwa_sw"),
    path("robots.txt", robots_txt, name="robots"),
    path("hors-ligne/", hors_ligne, name="pwa_hors_ligne"),
    path("connexion/", RedirectView.as_view(pattern_name="comptes:connexion"), name="raccourci_connexion"),
    path("inscription/", RedirectView.as_view(pattern_name="comptes:inscription"), name="raccourci_inscription"),
    path("comptes/", include("comptes.urls")),
    path("elections/", include("elections.urls")),
    path("listes/", include("campagnes.urls")),
    path("vote/", include("vote.urls")),
    path("resultats/", include("resultats.urls")),
    path(settings.ADMIN_URL, admin.site.urls),
]
