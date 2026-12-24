"""Service métier du vote : seul point d'entrée pour enregistrer un bulletin.

Garanties : électeur inscrit, un seul vote (verrou de ligne PostgreSQL), plage horaire contrôlée DANS la
transaction, choix validé côté serveur, aucun lien entre l'électeur et le bulletin.
"""
from django.db import transaction

from campagnes.models import Candidature
from elections.models import Election, InscriptionElectorale

from .models import Bulletin


class VoteRefuse(Exception):
    """Le vote ne peut pas être enregistré. `code` : non_inscrit | deja_vote | ferme | choix_invalide."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


def resoudre_choix(election, choix):
    """Retourne la Candidature choisie, ou None pour le vote blanc. Lève VoteRefuse('choix_invalide')."""
    if choix == "blanc":
        return None
    if not str(choix).isdigit():
        raise VoteRefuse("choix_invalide")
    candidature = Candidature.objects.filter(pk=int(choix), election=election,
                                             statut=Candidature.Statut.VALIDEE).first()
    if candidature is None:
        raise VoteRefuse("choix_invalide")
    return candidature


def enregistrer_vote(election_id, electeur, choix):
    with transaction.atomic():
        # Verrou de ligne : empêche le double vote (double clic, requêtes parallèles).
        inscription = (InscriptionElectorale.objects.select_for_update()
                       .filter(election_id=election_id, electeur=electeur).first())
        if inscription is None:
            raise VoteRefuse("non_inscrit")
        if inscription.a_vote:
            raise VoteRefuse("deja_vote")
        election = Election.objects.get(pk=election_id)
        if not election.vote_en_cours:
            raise VoteRefuse("ferme")
        candidature = resoudre_choix(election, choix)
        Bulletin.objects.create(election=election, candidature=candidature)
        inscription.a_vote = True
        inscription.save(update_fields=["a_vote"])
