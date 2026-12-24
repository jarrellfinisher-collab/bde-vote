from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models

from .validators import valider_matricule


class Role(models.TextChoices):
    ADMIN = "admin", "Administrateur"
    DIRECTEUR = "directeur", "Directeur de campagne"
    ETUDIANT = "etudiant", "Étudiant"


class UtilisateurManager(BaseUserManager):
    use_in_migrations = True

    def _creer(self, matricule, password, **extra):
        if not matricule:
            raise ValueError("Le matricule est obligatoire.")
        utilisateur = self.model(matricule=matricule.strip().upper(), **extra)
        utilisateur.set_password(password)  # password=None => mot de passe inutilisable
        utilisateur.save(using=self._db)
        return utilisateur

    def create_user(self, matricule, password=None, **extra):
        extra.setdefault("role", Role.ETUDIANT)
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._creer(matricule, password, **extra)

    def create_superuser(self, matricule, password=None, **extra):
        extra.update(role=Role.ADMIN, is_staff=True, is_superuser=True)
        return self._creer(matricule, password, **extra)


class Utilisateur(AbstractBaseUser, PermissionsMixin):
    matricule = models.CharField(max_length=30, unique=True, validators=[valider_matricule])
    nom = models.CharField(max_length=100)
    prenom = models.CharField("prénom", max_length=100)
    email = models.EmailField("e-mail", blank=True)
    filiere = models.CharField("filière", max_length=100, blank=True)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.ETUDIANT)
    is_active = models.BooleanField("actif", default=True)
    is_staff = models.BooleanField("accès administration Django", default=False)
    doit_changer_mdp = models.BooleanField("doit changer son mot de passe", default=False)
    # Double authentification (TOTP, RFC 6238) : exigée pour le rôle administrateur
    totp_secret = models.CharField("secret TOTP", max_length=64, blank=True)
    totp_actif = models.BooleanField("double authentification active", default=False)
    totp_dernier_pas = models.BigIntegerField("dernier pas TOTP accepté", default=0)  # anti-rejeu
    codes_secours = models.JSONField("empreintes des codes de secours", default=list, blank=True)
    date_creation = models.DateTimeField(auto_now_add=True)

    objects = UtilisateurManager()
    USERNAME_FIELD = "matricule"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS = ["nom", "prenom", "email"]

    class Meta:
        verbose_name = "utilisateur"
        ordering = ["nom", "prenom"]

    def save(self, *args, **kwargs):
        self.matricule = (self.matricule or "").strip().upper()
        if self.is_superuser:
            self.role = Role.ADMIN
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.nom_complet} ({self.matricule})"

    @property
    def nom_complet(self):
        return f"{self.prenom} {self.nom}".strip()

    @property
    def est_admin(self):
        return self.role == Role.ADMIN

    @property
    def est_directeur(self):
        return self.role == Role.DIRECTEUR
