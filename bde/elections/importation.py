"""Import de la liste électorale (CSV / Excel .xlsx)."""
import csv
import io
import os
import unicodedata
from dataclasses import dataclass, field

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction

from comptes.models import Role, Utilisateur
from comptes.validators import valider_matricule

from .models import InscriptionElectorale

MAX_LIGNES = 20000
ALIAS = {"matricule": "matricule", "nom": "nom", "prenom": "prenom", "email": "email",
         "e-mail": "email", "mail": "email", "filiere": "filiere"}


class FichierInvalide(Exception):
    pass


@dataclass
class Rapport:
    comptes_crees: int = 0
    comptes_existants: int = 0
    inscrits: int = 0
    deja_inscrits: int = 0
    erreurs: list = field(default_factory=list)


def _normaliser(texte):
    texte = unicodedata.normalize("NFKD", str(texte or "")).encode("ascii", "ignore").decode()
    return texte.strip().lower()


def _cellule(valeur):
    if valeur is None:
        return ""
    if isinstance(valeur, float) and valeur.is_integer():
        valeur = int(valeur)
    return str(valeur).strip()


def lire_lignes(fichier):
    extension = os.path.splitext(fichier.name)[1].lower()
    if extension == ".csv":
        brut = fichier.read()
        try:
            texte = brut.decode("utf-8-sig")
        except UnicodeDecodeError:
            texte = brut.decode("latin-1")
        try:
            dialecte = csv.Sniffer().sniff(texte[:4096], delimiters=";,\t")
        except csv.Error:
            dialecte = csv.excel
        lignes = [list(l) for l in csv.reader(io.StringIO(texte), dialecte)]
    elif extension == ".xlsx":
        from openpyxl import load_workbook
        try:
            classeur = load_workbook(fichier, read_only=True, data_only=True)
            lignes = [list(l) for l in classeur.active.iter_rows(values_only=True)]
        except Exception as exc:  # fichier corrompu
            raise FichierInvalide("Fichier Excel illisible.") from exc
    else:
        raise FichierInvalide("Format non pris en charge.")
    lignes = [l for l in lignes if any(_cellule(c) for c in l)]
    if len(lignes) < 2:
        raise FichierInvalide("Le fichier ne contient aucune donnée.")
    if len(lignes) > MAX_LIGNES + 1:
        raise FichierInvalide(f"Trop de lignes (maximum {MAX_LIGNES}).")
    entetes = [ALIAS.get(_normaliser(c)) for c in lignes[0]]
    if "matricule" not in entetes or "nom" not in entetes:
        raise FichierInvalide("Colonnes obligatoires : matricule, nom (puis prenom, email, filiere).")
    resultat = []
    for numero, ligne in enumerate(lignes[1:], start=2):
        donnees = {}
        for entete, valeur in zip(entetes, ligne):
            if entete:
                donnees[entete] = _cellule(valeur)
        resultat.append((numero, donnees))
    return resultat


def importer(election, lignes):
    rapport = Rapport()
    vus = set()
    with transaction.atomic():
        for numero, d in lignes:
            matricule = d.get("matricule", "").upper()
            nom, prenom = d.get("nom", ""), d.get("prenom", "")
            email, filiere = d.get("email", ""), d.get("filiere", "")
            try:
                valider_matricule(matricule)
                if matricule in vus:
                    raise ValidationError("Matricule en double dans le fichier.")
                if not nom or len(nom) > 100 or len(prenom) > 100 or len(filiere) > 100:
                    raise ValidationError("Nom manquant ou champs trop longs.")
                if email:
                    validate_email(email)
            except ValidationError as exc:
                rapport.erreurs.append(f"Ligne {numero} : {' '.join(exc.messages)}")
                continue
            vus.add(matricule)
            utilisateur = Utilisateur.objects.filter(matricule=matricule).first()
            if utilisateur is None:
                if not email:
                    rapport.erreurs.append(f"Ligne {numero} : e-mail obligatoire pour créer le compte.")
                    continue
                utilisateur = Utilisateur.objects.create_user(
                    matricule, password=None, nom=nom, prenom=prenom, email=email, filiere=filiere)
                rapport.comptes_crees += 1
            else:
                if utilisateur.role == Role.ADMIN:
                    rapport.erreurs.append(f"Ligne {numero} : un administrateur ne peut pas être électeur.")
                    continue
                rapport.comptes_existants += 1
                if utilisateur.role == Role.ETUDIANT:
                    utilisateur.nom, utilisateur.prenom = nom, prenom or utilisateur.prenom
                    utilisateur.email = email or utilisateur.email
                    utilisateur.filiere = filiere or utilisateur.filiere
                    utilisateur.save()
            _, cree = InscriptionElectorale.objects.get_or_create(election=election, electeur=utilisateur)
            if cree:
                rapport.inscrits += 1
            else:
                rapport.deja_inscrits += 1
    return rapport
