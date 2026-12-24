from django.contrib import admin

from .models import Candidature, Programme


class VerrouAvantScrutinMixin:
    """Fiches et programmes non modifiables (ni supprimables) une fois le vote ouvert."""

    def _election(self, obj):
        raise NotImplementedError

    def has_change_permission(self, request, obj=None):
        if obj is not None and not self._election(obj).programmes_modifiables:
            return False
        return super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        if obj is not None and not self._election(obj).programmes_modifiables:
            return False
        return super().has_delete_permission(request, obj)


@admin.register(Candidature)
class CandidatureAdmin(VerrouAvantScrutinMixin, admin.ModelAdmin):
    list_display = ("nom", "election", "directeur", "statut")
    list_filter = ("election", "statut")

    def _election(self, obj):
        return obj.election


@admin.register(Programme)
class ProgrammeAdmin(VerrouAvantScrutinMixin, admin.ModelAdmin):
    list_display = ("candidature", "statut")

    def _election(self, obj):
        return obj.candidature.election
