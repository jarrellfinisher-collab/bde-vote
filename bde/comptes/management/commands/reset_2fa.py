from django.core.management.base import BaseCommand, CommandError

from comptes.models import Utilisateur


class Command(BaseCommand):
    help = "Réinitialise la double authentification d'un compte (téléphone perdu, plus de codes de secours)."

    def add_arguments(self, parser):
        parser.add_argument("matricule")

    def handle(self, *args, matricule, **options):
        try:
            u = Utilisateur.objects.get(matricule=matricule.strip().upper())
        except Utilisateur.DoesNotExist:
            raise CommandError("Matricule inconnu.")
        u.totp_secret, u.totp_actif, u.totp_dernier_pas, u.codes_secours = "", False, 0, []
        u.save(update_fields=["totp_secret", "totp_actif", "totp_dernier_pas", "codes_secours"])
        self.stdout.write(self.style.SUCCESS(f"2FA réinitialisée pour {u.matricule} : il devra la reconfigurer à sa prochaine connexion."))
