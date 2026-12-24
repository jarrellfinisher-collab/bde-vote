from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .forms import UtilisateurChangeAdminForm, UtilisateurCreationAdminForm
from .models import Utilisateur


@admin.register(Utilisateur)
class UtilisateurAdmin(UserAdmin):
    form = UtilisateurChangeAdminForm
    add_form = UtilisateurCreationAdminForm
    ordering = ("matricule",)
    list_display = ("matricule", "nom", "prenom", "email", "filiere", "role", "is_active")
    list_filter = ("role", "is_active", "filiere")
    search_fields = ("matricule", "nom", "prenom", "email")
    fieldsets = (
        (None, {"fields": ("matricule", "password")}),
        ("Identité", {"fields": ("nom", "prenom", "email", "filiere")}),
        ("Accès", {"fields": ("role", "is_active", "doit_changer_mdp", "is_staff", "is_superuser",
                              "groups", "user_permissions")}),
    )
    add_fieldsets = (
        (None, {"classes": ("wide",),
                "fields": ("matricule", "nom", "prenom", "email", "role", "password1", "password2")}),
    )
