from django.contrib import admin

from .models import Election, JournalAudit


@admin.register(Election)
class ElectionAdmin(admin.ModelAdmin):
    list_display = ("titre", "annee_universitaire", "debut_vote", "fin_vote", "statut")
    list_filter = ("statut",)
    # Le statut ne se change que par les vues dédiées (traçabilité, règles métier).
    readonly_fields = ("statut",)

    def get_readonly_fields(self, request, obj=None):
        # Calendrier verrouillé dès l'ouverture du vote : l'interface d'administration Django
        # ne doit pas permettre de contourner les règles du scrutin.
        if obj is not None and obj.statut != Election.Statut.PREPARATION:
            return [f.name for f in self.model._meta.fields]
        return self.readonly_fields

    def has_delete_permission(self, request, obj=None):
        return obj is None or obj.statut == Election.Statut.PREPARATION
    # Ni la liste électorale ni les bulletins ne sont exposés ici (secret du vote).


@admin.register(JournalAudit)
class JournalAuditAdmin(admin.ModelAdmin):
    """Lecture seule : le journal ne peut être ni modifié ni effacé."""
    list_display = ("date", "matricule_acteur", "action", "election", "detail", "ip")
    list_filter = ("action",)
    search_fields = ("matricule_acteur", "action", "detail")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
