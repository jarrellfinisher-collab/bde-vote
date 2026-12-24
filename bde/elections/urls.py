from django.urls import path

from . import views

app_name = "elections"

urlpatterns = [
    path("", views.liste, name="liste"),
    path("journal/", views.journal, name="journal"),
    path("nouvelle/", views.creer, name="creer"),
    path("<int:pk>/", views.detail, name="detail"),
    path("<int:pk>/modifier/", views.modifier, name="modifier"),
    path("<int:pk>/statut/<str:action>/", views.changer_statut, name="statut"),
    path("<int:pk>/acces/", views.acces, name="acces"),
    path("<int:pk>/electeurs/", views.electeurs, name="electeurs"),
    path("<int:pk>/electeurs/importer/", views.importer, name="importer"),
    path("<int:pk>/electeurs/<int:inscription_id>/retirer/", views.retirer_electeur, name="retirer_electeur"),
]
