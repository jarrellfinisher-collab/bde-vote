from django.dispatch import Signal

# Émis par `comptes` ; l'application `elections` le reçoit et l'inscrit au journal d'audit.
# arguments : request, action (str), detail (str)
evenement_securite = Signal()
