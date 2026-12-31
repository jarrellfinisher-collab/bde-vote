"""Jeu de données de démonstration (développement uniquement)."""
import io
import random
from datetime import timedelta

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from campagnes.models import Candidature, Membre, Programme
from comptes.models import Role, Utilisateur
from elections.models import Election, InscriptionElectorale

MDP = "Demo-Passw0rd!"
TITRE = "Élection du BDE (démonstration)"
FILIERES = ["Informatique", "Gestion", "Droit", "Économie", "Lettres", "Sciences"]
NOMS = ["Diop", "Ndiaye", "Fall", "Sow", "Ba", "Sy", "Gueye", "Faye", "Mbaye", "Cissé", "Diallo", "Sarr"]
PRENOMS = ["Awa", "Moussa", "Fatou", "Ibrahima", "Mariama", "Cheikh", "Aïssatou", "Omar", "Khady", "Samba"]
LISTES = [
    ("Horizon", "Ensemble, ouvrons l'horizon", (20, 48, 90),
     "Une vie étudiante plus ouverte, des partenariats avec les entreprises et un BDE à l'écoute de tous.",
     "Créer un service d'aide à l'insertion professionnelle\nOrganiser un forum des métiers chaque semestre\nCréer une application mobile du BDE"),
    ("Renouveau", "Le changement, c'est maintenant", (26, 127, 90),
     "Moderniser les services étudiants et rendre les budgets du BDE transparents.",
     "Publier chaque trimestre les comptes du BDE\nRénover la salle de détente et la bibliothèque\nLancer un programme de tutorat entre étudiants"),
    ("Ensemble", "Un campus, une famille", (160, 90, 30),
     "Fédérer les filières autour d'événements culturels, sportifs et solidaires.",
     "Tournois sportifs interfilières\nSemaine culturelle annuelle\nFonds de solidarité pour les étudiants en difficulté"),
]


def logo(lettre, couleur):
    from PIL import Image, ImageDraw, ImageFont
    image = Image.new("RGB", (256, 256), couleur)
    dessin = ImageDraw.Draw(image)
    dessin.ellipse((16, 16, 240, 240), outline=(200, 162, 74), width=8)
    try:
        police = ImageFont.load_default(size=130)
    except TypeError:
        police = ImageFont.load_default()
    dessin.text((128, 128), lettre, fill="white", font=police, anchor="mm")
    tampon = io.BytesIO()
    image.save(tampon, "PNG")
    return ContentFile(tampon.getvalue())


class Command(BaseCommand):
    help = "Crée une élection de démonstration (admin, 3 listes validées, 40 électeurs)."

    def add_arguments(self, parser):
        parser.add_argument("--ouvert", action="store_true", help="Ouvre directement le vote.")
        parser.add_argument("--si-absente", action="store_true", help="Ne fait rien si la démonstration existe déjà (pour les déploiements).")
        parser.add_argument("--reinitialiser", action="store_true",
                            help="Supprime d'abord la démonstration existante (élection de démo, DIR01-03, ETU001-040), puis la recrée.")

    def _supprimer_demo(self):
        """Supprime UNIQUEMENT les données de démonstration (jamais une autre élection ni un autre compte)."""
        from vote.models import Bulletin
        with transaction.atomic():
            election = Election.objects.filter(titre=TITRE).first()
            if election:
                Bulletin.objects.filter(election=election).delete()
                InscriptionElectorale.objects.filter(election=election).delete()
                Candidature.objects.filter(election=election).delete()  # supprime aussi programmes et membres
                election.delete()
            Utilisateur.objects.filter(matricule__regex=r"^(DIR0[1-3]|ETU0[0-9]{2}|NEW0[1-3])$").delete()
        self.stdout.write("Démonstration précédente supprimée.")

    def handle(self, *args, **options):
        if not (settings.DEBUG or settings.BDE_DEMO):
            raise CommandError("Commande réservée au développement (DJANGO_DEBUG=True) ou à un site de démonstration (BDE_DEMO=True).")
        if options["reinitialiser"]:
            self._supprimer_demo()
        if Election.objects.filter(titre=TITRE).exists():
            if options["si_absente"]:
                # Complète les anciennes démonstrations avec les comptes à activer.
                ajoutes = 0
                if settings.BDE_DEMO:
                    election = Election.objects.filter(titre=TITRE).first()
                    with transaction.atomic():
                        for i in range(1, 4):
                            matricule = f"NEW{i:02d}"
                            email = f"new{i:02d}@example.sn"
                            if Utilisateur.objects.filter(matricule=matricule).exists():
                                continue
                            if Utilisateur.objects.filter(email=email).exists():
                                continue
                            utilisateur = Utilisateur.objects.create_user(
                                matricule, None, nom="Diop", prenom=f"Démo {i}",
                                email=email, filiere=FILIERES[i - 1])
                            InscriptionElectorale.objects.create(election=election, electeur=utilisateur)
                            ajoutes += 1
                self.stdout.write("Démonstration déjà présente : comptes à activer ajoutés." if ajoutes
                                  else "Démonstration déjà présente : rien à faire.")
                return
            raise CommandError("La démonstration existe déjà (relancez avec --reinitialiser pour la refaire).")
        rng = random.Random(2026)
        maintenant = timezone.now()
        with transaction.atomic():
            if not Utilisateur.objects.filter(matricule="ADMIN01").exists():
                Utilisateur.objects.create_superuser("ADMIN01", MDP, nom="Administrateur", prenom="Principal",
                                                     email="admin@example.sn")
            election = Election.objects.create(
                titre=TITRE, annee_universitaire="2025-2026",
                debut_campagne=maintenant - timedelta(days=14), fin_campagne=maintenant - timedelta(days=1),
                debut_vote=maintenant - timedelta(minutes=5), fin_vote=maintenant + timedelta(days=7),
                statut=Election.Statut.OUVERT if options["ouvert"] else Election.Statut.PREPARATION)
            for i, (nom, slogan, couleur, resume, axes) in enumerate(LISTES, start=1):
                directeur = Utilisateur.objects.create_user(
                    f"DIR{i:02d}", MDP, role=Role.DIRECTEUR, nom=rng.choice(NOMS), prenom=rng.choice(PRENOMS),
                    email=f"dir{i}@example.sn", filiere=rng.choice(FILIERES))
                c = Candidature.objects.create(election=election, nom=nom, slogan=slogan, directeur=directeur,
                                               statut=Candidature.Statut.VALIDEE)
                c.logo.save("logo.png", logo(nom[0], couleur), save=True)
                Programme.objects.create(candidature=c, resume=resume, axes=axes, statut=Programme.Statut.VALIDE)
                for poste in ("Présidence", "Vice-présidence", "Trésorerie", "Communication"):
                    Membre.objects.create(candidature=c, poste=poste,
                                          nom_complet=f"{rng.choice(PRENOMS)} {rng.choice(NOMS)}")
                InscriptionElectorale.objects.create(election=election, electeur=directeur)
            for i in range(1, 41):
                u = Utilisateur.objects.create_user(
                    f"ETU{i:03d}", MDP, nom=rng.choice(NOMS), prenom=rng.choice(PRENOMS),
                    email=f"etu{i:03d}@example.sn", filiere=rng.choice(FILIERES))
                InscriptionElectorale.objects.create(election=election, electeur=u)
            # Étudiants inscrits sur la liste électorale mais SANS mot de passe : pour montrer « Créer mon compte »
            for i in range(1, 4):
                u = Utilisateur.objects.create_user(
                    f"NEW{i:02d}", None, nom=rng.choice(NOMS), prenom=rng.choice(PRENOMS),
                    email=f"new{i:02d}@example.sn", filiere=rng.choice(FILIERES))
                InscriptionElectorale.objects.create(election=election, electeur=u)
        self.stdout.write(self.style.SUCCESS("Démonstration créée."))
        self.stdout.write(f"  Administrateur : ADMIN01 / {MDP}")
        self.stdout.write(f"  Directeurs     : DIR01, DIR02, DIR03 / {MDP}")
        self.stdout.write(f"  Étudiants      : ETU001 … ETU040 / {MDP}")
        self.stdout.write("  À activer (essai de « Créer mon compte ») : NEW01, NEW02, NEW03 avec l'e-mail new01@example.sn, new02@example.sn, new03@example.sn")
        if not options["ouvert"]:
            self.stdout.write("  Le vote est prêt : connectez-vous en ADMIN01 et cliquez sur « Ouvrir le vote ».")
