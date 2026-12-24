from bde_vote.utils import ip_client

from .models import JournalAudit


def journaliser(request, action, election=None, detail="", matricule=None):
    """Consigne une action sensible (jamais un vote)."""
    utilisateur = getattr(request, "user", None)
    acteur = utilisateur if utilisateur is not None and utilisateur.is_authenticated else None
    ip = (ip_client(request) or None) if request is not None else None
    JournalAudit.objects.create(
        acteur=acteur,
        matricule_acteur=(acteur.matricule if acteur else (matricule or ""))[:30],
        action=action[:80], election=election, detail=str(detail)[:300], ip=ip)
