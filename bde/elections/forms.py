import os

from django import forms

from bde_vote.utils import BootstrapMixin, valider_taille

from .models import Election

FORMAT_DATE = "%Y-%m-%dT%H:%M"


class ElectionForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Election
        fields = ["titre", "annee_universitaire", "debut_campagne", "fin_campagne", "debut_vote", "fin_vote"]
        widgets = {nom: forms.DateTimeInput(attrs={"type": "datetime-local"}, format=FORMAT_DATE)
                   for nom in ("debut_campagne", "fin_campagne", "debut_vote", "fin_vote")}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for nom in ("debut_campagne", "fin_campagne", "debut_vote", "fin_vote"):
            self.fields[nom].input_formats = [FORMAT_DATE]
        self.fields["annee_universitaire"].widget.attrs["placeholder"] = "2025-2026"


class ImportElecteursForm(BootstrapMixin, forms.Form):
    fichier = forms.FileField(label="Fichier CSV ou Excel (.xlsx)", validators=[valider_taille(2)])

    def clean_fichier(self):
        fichier = self.cleaned_data["fichier"]
        if os.path.splitext(fichier.name)[1].lower() not in (".csv", ".xlsx"):
            raise forms.ValidationError("Formats acceptés : .csv ou .xlsx.")
        return fichier
