import uuid

from django.db import models


class Bulletin(models.Model):
    """Bulletin anonyme.

    AUCUN lien vers l'électeur, et volontairement AUCUN horodatage : la
    participation est tracée uniquement par InscriptionElectorale.a_vote.
    candidature = NULL  =>  vote blanc.

    L'identifiant est un UUID aléatoire (et non un entier auto-incrémenté) : l'ordre des
    identifiants ne révèle donc pas l'ordre dans lequel les électeurs ont voté, ce qui
    empêcherait de rapprocher un bulletin d'une entrée de journal horodatée.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    election = models.ForeignKey("elections.Election", on_delete=models.PROTECT, related_name="bulletins")
    candidature = models.ForeignKey("campagnes.Candidature", null=True, blank=True,
                                    on_delete=models.PROTECT, related_name="bulletins")
