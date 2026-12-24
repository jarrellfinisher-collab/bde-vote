import logging


class ExclureRequetesDeVote(logging.Filter):
    """Supprime des journaux toute ligne mentionnant une requête de vote (chemin /vote/).

    But : ne laisser aucune trace « qui a voté à quelle heure » dans les journaux applicatifs, qui pourrait
    être rapprochée de l'ordre des bulletins. Les journaux du serveur web / proxy doivent être configurés de
    la même façon (voir deploy/nginx.conf.example).
    """

    def filter(self, record):
        try:
            return "/vote/" not in record.getMessage()
        except Exception:
            return True
