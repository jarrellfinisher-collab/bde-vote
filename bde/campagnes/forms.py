from django import forms
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.forms import inlineformset_factory

from bde_vote.utils import BootstrapMixin
from comptes.models import Role, Utilisateur
from comptes.validators import valider_matricule

from .models import Candidature, Membre, Programme


class CandidatureCreationForm(BootstrapMixin, forms.Form):
    """Saisie par l'administrateur : liste + compte du Directeur de campagne."""

    nom = forms.CharField(label="Nom de la liste", max_length=100)
    slogan = forms.CharField(max_length=200, required=False)
    directeur_matricule = forms.CharField(label="Matricule du directeur", max_length=30,
                                          validators=[valider_matricule])
    directeur_nom = forms.CharField(label="Nom du directeur", max_length=100)
    directeur_prenom = forms.CharField(label="Prénom du directeur", max_length=100)
    directeur_email = forms.EmailField(label="E-mail du directeur")
    directeur_mdp = forms.CharField(
        label="Mot de passe temporaire", required=False, strip=False, widget=forms.PasswordInput(render_value=False),
        help_text="Obligatoire pour un nouveau compte (10 caractères minimum). Il devra être changé à la première connexion.")

    def __init__(self, *args, election, **kwargs):
        super().__init__(*args, **kwargs)
        self.election = election
        self.utilisateur = None

    def clean_directeur_matricule(self):
        return self.cleaned_data["directeur_matricule"].strip().upper()

    def clean(self):
        data = super().clean()
        nom, matricule = data.get("nom"), data.get("directeur_matricule")
        if nom and self.election.candidatures.filter(nom__iexact=nom).exists():
            self.add_error("nom", "Une liste porte déjà ce nom pour cette élection.")
        if matricule:
            self.utilisateur = Utilisateur.objects.filter(matricule=matricule).first()
            if self.utilisateur:
                if self.utilisateur.role == Role.ADMIN:
                    self.add_error("directeur_matricule", "Ce compte est administrateur.")
                elif self.election.candidatures.filter(directeur=self.utilisateur).exists():
                    self.add_error("directeur_matricule", "Ce directeur dirige déjà une liste dans cette élection.")
            else:
                mdp = data.get("directeur_mdp")
                if not mdp:
                    self.add_error("directeur_mdp", "Mot de passe temporaire requis pour un nouveau compte.")
                else:
                    try:
                        validate_password(mdp, Utilisateur(matricule=matricule, nom=data.get("directeur_nom", ""),
                                                           prenom=data.get("directeur_prenom", "")))
                    except ValidationError as exc:
                        self.add_error("directeur_mdp", exc)
        return data

    def save(self):
        d = self.cleaned_data
        if self.utilisateur is None:
            self.utilisateur = Utilisateur.objects.create_user(
                d["directeur_matricule"], password=d["directeur_mdp"], role=Role.DIRECTEUR,
                nom=d["directeur_nom"], prenom=d["directeur_prenom"], email=d["directeur_email"],
                doit_changer_mdp=True)
        else:
            self.utilisateur.role = Role.DIRECTEUR
            self.utilisateur.save(update_fields=["role"])
        candidature = Candidature.objects.create(
            election=self.election, nom=d["nom"], slogan=d["slogan"], directeur=self.utilisateur)
        Programme.objects.create(candidature=candidature)
        return candidature


class FicheForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Candidature
        fields = ["nom", "slogan", "logo"]
        widgets = {"logo": forms.FileInput(attrs={"accept": "image/png,image/jpeg,image/webp"})}

    def clean_nom(self):
        nom = self.cleaned_data["nom"]
        autres = Candidature.objects.filter(election=self.instance.election, nom__iexact=nom).exclude(pk=self.instance.pk)
        if autres.exists():
            raise ValidationError("Une liste porte déjà ce nom pour cette élection.")
        return nom


class MembreForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Membre
        fields = ["nom_complet", "poste"]


MembreFormSet = inlineformset_factory(Candidature, Membre, form=MembreForm, extra=3,
                                      can_delete=True, max_num=30, validate_max=True)


class ProgrammeForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Programme
        fields = ["resume", "axes", "document"]
        widgets = {"resume": forms.Textarea(attrs={"rows": 5}), "axes": forms.Textarea(attrs={"rows": 6}),
                   "document": forms.FileInput(attrs={"accept": "application/pdf"})}

    def __init__(self, *args, soumission=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.soumission = soumission

    def clean(self):
        data = super().clean()
        if self.soumission and not (data.get("resume", "").strip() and data.get("axes", "").strip()):
            raise ValidationError("Le résumé et les axes sont obligatoires pour soumettre le programme.")
        return data
