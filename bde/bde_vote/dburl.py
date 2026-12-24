"""Lecture d'une URL de base de données (DATABASE_URL), format fourni par Render, Neon, etc.

  postgresql://utilisateur:motdepasse@hote:5432/base?sslmode=require
"""
from urllib.parse import parse_qsl, unquote, urlparse

OPTIONS_AUTORISEES = {"sslmode", "sslrootcert", "connect_timeout", "channel_binding", "application_name", "options"}


def parse_database_url(url):
    p = urlparse(url)
    if p.scheme not in ("postgres", "postgresql"):
        raise ValueError("DATABASE_URL doit commencer par postgresql:// (ou postgres://).")
    if not p.hostname or not p.path.strip("/"):
        raise ValueError("DATABASE_URL incomplète : hôte ou nom de base manquant.")
    conf = {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": unquote(p.path.lstrip("/")),
        "USER": unquote(p.username or ""),
        "PASSWORD": unquote(p.password or ""),
        "HOST": p.hostname,
        "PORT": str(p.port or 5432),
    }
    options = {k: v for k, v in parse_qsl(p.query) if k in OPTIONS_AUTORISEES}
    if options:
        conf["OPTIONS"] = options
    if "-pooler" in p.hostname:  # PgBouncer (mode transaction) : pas de curseurs côté serveur
        conf["DISABLE_SERVER_SIDE_CURSORS"] = True
    return conf
