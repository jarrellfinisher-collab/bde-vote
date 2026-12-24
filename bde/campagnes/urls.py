from django.urls import path

from . import views

app_name = "campagnes"

urlpatterns = [
    path("election/<int:election_id>/", views.liste, name="liste"),
    path("election/<int:election_id>/nouvelle/", views.creer, name="creer"),
    path("<int:pk>/", views.detail, name="detail"),
    path("<int:pk>/gerer/", views.gerer, name="gerer"),
    path("<int:pk>/fiche/", views.fiche, name="fiche"),
    path("<int:pk>/programme/", views.programme, name="programme"),
    path("<int:pk>/logo/", views.logo, name="logo"),
    path("<int:pk>/programme/document/", views.document, name="document"),
]
