from django.apps import AppConfig


class ElectionsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "elections"

    def ready(self):
        from . import signals  # noqa: F401  (journal des connexions sensibles)
