from django.urls import path

from . import views

app_name = "vote"

urlpatterns = [path("<int:election_id>/", views.voter, name="voter")]
