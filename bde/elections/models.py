from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone


class Election(models.Model):
    class Statut(models.TextChoices):
        PREPARATION = "preparation", "En préparation"
        OUVERT = "ouvert", "Vote ouvert"
        CLOS = "clos", "Vote clôturé"
        PUBLIE = "publie", "Résultats publiés"

    titre = models.CharField(max_length=150)
    annee_universitaire = models.CharField(
        "année universitaire", max_length=9,
        validators=[RegexValidator(r"^\d{4}-\d{4}$", "Format attendu : 2025-2026.")])
    debut_campagne = models.DateTimeField("début de la campagne")
    fin_campagne = models.DateTimeField("fin de la campagne")
    debut_vote = models.DateTimeField("début du vote")
    fin_vote = models.DateTimeField("fin du vote")
    statut = models.CharField(max_length=20, choices=Statut.choices, default=Statut.PREPARATION)
    date_creation = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-debut_vote"]

    def __str__(self):
        return f"{self.titre} ({self.annee_universitaire})"

    def clean(self):
        dates = (self.debut_campagne, self.fin_campagne, self.debut_vote, self.fin_vote)
        if None in dates:
            return
        if self.debut_campagne >= self.fin_campagne:
            raise ValidationError("La campagne doit se terminer après son début.")
        if self.fin_campagne > self.debut_vote:
            raise ValidationError("Le vote ne peut pas commencer avant la fin de la campagne.")
        if self.debut_vote >= self.fin_vote:
            raise ValidationError("Le vote doit se terminer après son début.")
        if self.annee_universitaire and len(self.annee_universitaire) == 9:
            try:
                a, b = (int(x) for x in self.annee_universitaire.split("-"))
            except ValueError:
                return
            if b != a + 1:
                raise ValidationError("L'année universitaire doit couvrir deux années consécutives.")

    @property
    def badge(self):
        return {"preparation": "secondary", "ouvert": "success", "clos": "warning", "publie": "primary"}[self.statut]

    @property
    def etape_libelle(self):
        return f"Étape {self.etape + 1} sur {len(self.ETAPES)} · {self.ETAPES[self.etape][0]}"

    ETAPES = [("Préparation", "bi-clipboard-check"), ("Campagne", "bi-megaphone"),
              ("Vote", "bi-box-arrow-in-down"), ("Résultats", "bi-trophy")]

    @property
    def etape(self):
        """Index (0-3) de l'étape en cours du scrutin."""
        if self.statut in (self.Statut.CLOS, self.Statut.PUBLIE):
            return 3
        if self.statut == self.Statut.OUVERT:
            return 2
        return 1 if timezone.now() >= self.debut_campagne else 0

    @property
    def etapes(self):
        courante, publie = self.etape, self.statut == self.Statut.PUBLIE
        resultat = []
        for i, (libelle, icone) in enumerate(self.ETAPES):
            etat = "fait" if (i < courante or (publie and i == 3)) else "actif" if i == courante else "avenir"
            resultat.append({"libelle": libelle, "icone": icone, "etat": etat})
        return resultat

    @property
    def echeance(self):
        """Prochain compte à rebours utile (ouverture ou fin du vote), sinon None."""
        maintenant = timezone.now()
        if self.statut in (self.Statut.PREPARATION, self.Statut.OUVERT) and maintenant < self.debut_vote:
            return {"libelle": "Ouverture du vote dans", "cible": self.debut_vote}
        if self.statut == self.Statut.OUVERT and maintenant <= self.fin_vote:
            return {"libelle": "Fin du vote dans", "cible": self.fin_vote}
        return None

    @property
    def vote_en_cours(self):
        maintenant = timezone.now()
        return self.statut == self.Statut.OUVERT and self.debut_vote <= maintenant <= self.fin_vote

    @property
    def programmes_modifiables(self):
        """Fiches et programmes verrouillés dès l'ouverture du vote."""
        return self.statut == self.Statut.PREPARATION and timezone.now() < self.debut_vote

    @property
    def inscriptions_modifiables(self):
        return self.statut == self.Statut.PREPARATION


class InscriptionElectorale(models.Model):
    election = models.ForeignKey(Election, on_delete=models.CASCADE, related_name="inscriptions")
    electeur = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="inscriptions")
    a_vote = models.BooleanField("a voté", default=False)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["election", "electeur"], name="inscription_unique")]
        ordering = ["electeur__nom", "electeur__prenom"]

    def __str__(self):
        return f"{self.electeur} → {self.election}"


class JournalAudit(models.Model):
    """Journal d'audit en ajout seul : qui a fait quoi, quand.

    Les votes n'y sont JAMAIS consignés (secret du vote : aucun horodatage de participation).
    """

    date = models.DateTimeField(auto_now_add=True, db_index=True)
    acteur = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                               related_name="+")
    matricule_acteur = models.CharField(max_length=30, blank=True)
    action = models.CharField(max_length=80)
    election = models.ForeignKey(Election, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    detail = models.CharField(max_length=300, blank=True)
    ip = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ["-date", "-id"]
        verbose_name = "entrée du journal"
        verbose_name_plural = "journal d'audit"

    def __str__(self):
        return f"{self.date:%d/%m/%Y %H:%M} · {self.matricule_acteur or 'système'} · {self.action}"
