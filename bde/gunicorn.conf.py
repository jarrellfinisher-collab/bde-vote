"""Configuration Gunicorn : gunicorn -c gunicorn.conf.py bde_vote.wsgi"""
import os

# Render impose le port via la variable PORT et exige l'écoute sur 0.0.0.0
bind = os.environ.get("GUNICORN_BIND") or (f"0.0.0.0:{os.environ['PORT']}" if os.environ.get("PORT") else "127.0.0.1:8000")
workers = int(os.environ.get("GUNICORN_WORKERS", "3"))
# Pas de journal d'accès applicatif : il contiendrait les requêtes de vote (secret du scrutin).
accesslog = None
errorlog = "-"
loglevel = "warning"
