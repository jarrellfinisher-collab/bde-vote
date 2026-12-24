#!/usr/bin/env python
"""Sauvegarde CHIFFRÉE de la base PostgreSQL (pg_dump + chiffrement authentifié Fernet/AES).

  python scripts/sauvegarde.py --generer-cle            # génère une clé (à ranger dans un coffre, PAS dans le dépôt)
  BACKUP_KEY=... python scripts/sauvegarde.py [dossier] # écrit bde_vote-AAAAMMJJ-HHMMSS.dump.enc (droits 0600)

Limite : le fichier est chiffré en mémoire (adapté à des bases de quelques centaines de Mo). Au-delà : gpg.
Rappel secret du vote : la sauvegarde contient les bulletins ET la liste électorale (sans lien entre eux) ; elle doit
être chiffrée, stockée hors du serveur et d'accès restreint.
"""
import datetime
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "bde_vote.settings")


def main(argv):
    from cryptography.fernet import Fernet
    if "--generer-cle" in argv:
        print(Fernet.generate_key().decode())
        return 0
    cle = os.environ.get("BACKUP_KEY")
    if not cle:
        print("BACKUP_KEY manquante (voir --generer-cle).", file=sys.stderr)
        return 2
    import django
    django.setup()
    from django.conf import settings
    bd = settings.DATABASES["default"]
    if "postgresql" not in bd["ENGINE"]:
        print("Ce script concerne PostgreSQL.", file=sys.stderr)
        return 2
    dossier = Path(next((a for a in argv if not a.startswith("--")), "sauvegardes"))
    dossier.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, PGPASSWORD=str(bd.get("PASSWORD", "")))
    commande = ["pg_dump", "-Fc", "-h", str(bd["HOST"]), "-p", str(bd["PORT"]), "-U", str(bd["USER"]), str(bd["NAME"])]
    resultat = subprocess.run(commande, env=env, capture_output=True)
    if resultat.returncode != 0:
        print("pg_dump a échoué :", resultat.stderr.decode(errors="replace"), file=sys.stderr)
        return 1
    chemin = dossier / f"{bd['NAME']}-{datetime.datetime.now():%Y%m%d-%H%M%S}.dump.enc"
    fd = os.open(chemin, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(Fernet(cle.encode()).encrypt(resultat.stdout))
    print(f"Sauvegarde chiffrée écrite : {chemin} ({chemin.stat().st_size} octets)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
