#!/usr/bin/env python
"""Vérifie ou restaure une sauvegarde chiffrée.

  BACKUP_KEY=... python scripts/restaurer.py fichier.dump.enc --verifier         # déchiffre + pg_restore --list
  BACKUP_KEY=... python scripts/restaurer.py fichier.dump.enc --vers NOM_BASE     # restaure dans une base VIDE existante
La restauration n'écrase jamais la base de l'application : on désigne explicitement la base cible.
"""
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "bde_vote.settings")


def main(argv):
    from cryptography.fernet import Fernet, InvalidToken
    cle = os.environ.get("BACKUP_KEY")
    fichiers = [a for a in argv if not a.startswith("--") and a.endswith(".enc")]
    if not cle or not fichiers:
        print(__doc__)
        return 2
    try:
        contenu = Fernet(cle.encode()).decrypt(Path(fichiers[0]).read_bytes())
    except InvalidToken:
        print("Clé incorrecte ou fichier altéré.", file=sys.stderr)
        return 1
    import django
    django.setup()
    from django.conf import settings
    bd = settings.DATABASES["default"]
    env = dict(os.environ, PGPASSWORD=str(bd.get("PASSWORD", "")))
    if "--verifier" in argv:
        r = subprocess.run(["pg_restore", "--list"], input=contenu, capture_output=True, env=env)
        print("Sauvegarde valide." if r.returncode == 0 else r.stderr.decode(errors="replace"))
        return r.returncode
    if "--vers" in argv:
        cible = argv[argv.index("--vers") + 1]
        r = subprocess.run(["pg_restore", "--no-owner", "-h", str(bd["HOST"]), "-p", str(bd["PORT"]), "-U", str(bd["USER"]), "-d", cible],
                           input=contenu, capture_output=True, env=env)
        print("Restauration terminée." if r.returncode == 0 else r.stderr.decode(errors="replace"))
        return r.returncode
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
