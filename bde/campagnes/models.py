import os
import uuid

from django.conf import settings
from django.core.validators import FileExtensionValidator
from django.db import models

from bde_vote.utils import valider_pdf, valider_taille
from elections.models import Election


def chemin_logo(instance, nom):
    return f"logos/{uuid.uuid4().hex}{os.path.splitext(nom)[1].lower()}"


def chemin_programme(instance, nom):
    return f"programmes/{uuid.uuid4().hex}.pdf"


class Candidature(models.Model):
    class Statut(models.TextChoices):
        EN_ATTENTE = "en_attente", "En attente de validation"
        VALIDEE = "validee", "Validée"
        REFUSEE = "refusee", "Refusée"

    election = models.ForeignKey(Election, on_delete=models.PROTECT, related_name="candidatures")
    nom = models.CharField("nom de la liste", max_length=100)
    slogan = models.CharField(max_length=200, blank=True)
    logo = models.ImageField(
        upload_to=chemin_logo, blank=True,
        validators=[FileExtensionValidator(["png", "jpg", "jpeg", "webp"]), valider_taille(2)])
    directeur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                  related_name="candidatures_dirigees")
    statut = models.CharField(max_length=20, choices=Statut.choices, default=Statut.EN_ATTENTE)
    motif_refus = models.CharField(max_length=500, blank=True)

    class Meta:
        ordering = ["nom"]
        constraints = [
            models.UniqueConstraint(fields=["election", "nom"], name="liste_nom_unique_par_election"),
            models.UniqueConstraint(fields=["election", "directeur"], name="un_directeur_par_election"),
        ]

    def __str__(self):
        return self.nom

    @property
    def badge(self):
        return {"en_attente": "warning", "validee": "success", "refusee": "danger"}[self.statut]

    @property
    def est_validee(self):
        return self.statut == self.Statut.VALIDEE


class Membre(models.Model):
    candidature = models.ForeignKey(Candidature, on_delete=models.CASCADE, related_name="membres")
    nom_complet = models.CharField("nom complet", max_length=150)
    poste = models.CharField(max_length=100, blank=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.nom_complet


class Programme(models.Model):
    class Statut(models.TextChoices):
        BROUILLON = "brouillon", "Brouillon"
        SOUMIS = "soumis", "Soumis à validation"
        VALIDE = "valide", "Validé"
        A_CORRIGER = "a_corriger", "À corriger"

    candidature = models.OneToOneField(Candidature, on_delete=models.CASCADE, related_name="programme")
    resume = models.TextField("résumé", max_length=3000, blank=True)
    axes = models.TextField("axes du programme (un par ligne)", max_length=3000, blank=True)
    document = models.FileField(
        "document PDF", upload_to=chemin_programme, blank=True,
        validators=[FileExtensionValidator(["pdf"]), valider_pdf])
    statut = models.CharField(max_length=20, choices=Statut.choices, default=Statut.BROUILLON)
    commentaire_admin = models.CharField(max_length=500, blank=True)

    @property
    def badge(self):
        return {"brouillon": "secondary", "soumis": "info", "valide": "success", "a_corriger": "danger"}[self.statut]

    @property
    def axes_liste(self):
        return [ligne.strip() for ligne in self.axes.splitlines() if ligne.strip()]

    @property
    def est_valide(self):
        return self.statut == self.Statut.VALIDE
