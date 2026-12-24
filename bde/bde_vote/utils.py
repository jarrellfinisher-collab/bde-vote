import ipaddress

from django import forms
from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils.deconstruct import deconstructible


class BootstrapMixin:
    """Ajoute les classes Bootstrap 5 à tous les widgets d'un formulaire."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for champ in self.fields.values():
            w = champ.widget
            if isinstance(w, forms.CheckboxInput):
                classe = "form-check-input"
            elif isinstance(w, (forms.Select, forms.SelectMultiple)):
                classe = "form-select"
            else:
                classe = "form-control"
            w.attrs["class"] = (w.attrs.get("class", "") + " " + classe).strip()


@deconstructible
class valider_taille:
    """Validateur de taille maximale (sérialisable dans les migrations)."""

    def __init__(self, max_mo):
        self.max_mo = max_mo

    def __call__(self, fichier):
        if fichier.size > self.max_mo * 1024 * 1024:
            raise ValidationError(f"Fichier trop volumineux (maximum {self.max_mo} Mo).")

    def __eq__(self, autre):
        return isinstance(autre, valider_taille) and autre.max_mo == self.max_mo


def valider_pdf(fichier):
    """Vérifie la signature réelle du fichier (pas seulement l'extension) et sa taille."""
    valider_taille(5)(fichier)
    position = fichier.tell() if hasattr(fichier, "tell") else 0
    entete = fichier.read(5)
    fichier.seek(position)
    if entete != b"%PDF-":
        raise ValidationError("Le document n'est pas un PDF valide.")


def neutraliser_formule_csv(valeur):
    """Empêche l'injection de formules lors de l'ouverture d'un export dans Excel."""
    texte = "" if valeur is None else str(valeur)
    return "'" + texte if texte[:1] in ("=", "+", "-", "@", "\t", "\r") else texte


def ip_client(request):
    """Adresse IP du client.

    X-Forwarded-For n'est lu que si DJANGO_TRUSTED_PROXIES > 0 : on prend alors l'adresse située
    N rangs avant la fin (celle ajoutée par NOTRE proxy), jamais la première, que le client peut falsifier.
    """
    distante = request.META.get("REMOTE_ADDR", "") or ""
    n = getattr(settings, "TRUSTED_PROXIES", 0)
    if n > 0:
        liste = [x.strip() for x in request.META.get("HTTP_X_FORWARDED_FOR", "").split(",") if x.strip()]
        if len(liste) >= n:
            try:
                return str(ipaddress.ip_address(liste[-n]))
            except ValueError:
                pass
    return distante
