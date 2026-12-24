from django.urls import path

from . import views

app_name = "resultats"

urlpatterns = [
    path("<int:election_id>/", views.voir, name="voir"),
    path("<int:election_id>/proces-verbal/", views.proces_verbal, name="pv"),
    path("<int:election_id>/export.csv", views.exporter, name="export"),
]
