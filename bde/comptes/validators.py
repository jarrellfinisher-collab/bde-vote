from django.core.validators import RegexValidator

valider_matricule = RegexValidator(
    r"^[A-Za-z0-9._-]{3,30}$",
    "Matricule invalide (3 à 30 caractères : lettres, chiffres, . _ -).",
)
