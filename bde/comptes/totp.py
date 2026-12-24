"""Mots de passe à usage unique basés sur le temps (TOTP, RFC 6238) — bibliothèque standard uniquement."""
import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote

PERIODE = 30
ALPHABET_SECOURS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # sans caractères ambigus (0/O, 1/I)


def nouveau_secret():
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def _code(secret, pas, chiffres=6):
    cle = base64.b32decode(secret + "=" * (-len(secret) % 8), casefold=True)
    empreinte = hmac.new(cle, struct.pack(">Q", pas), hashlib.sha1).digest()
    decalage = empreinte[-1] & 0x0F
    valeur = (struct.unpack(">I", empreinte[decalage:decalage + 4])[0] & 0x7FFFFFFF) % (10 ** chiffres)
    return str(valeur).zfill(chiffres)


def pas_courant(t=None):
    return int((time.time() if t is None else t) // PERIODE)


def verifier(secret, code, dernier_pas=0, fenetre=1, t=None):
    """Retourne le pas TOTP accepté, ou None. Un pas déjà utilisé (<= dernier_pas) est refusé : pas de rejeu."""
    code = (code or "").replace(" ", "").replace("-", "")
    if not (code.isdigit() and len(code) == 6):
        return None
    courant = pas_courant(t)
    for decalage in range(-fenetre, fenetre + 1):
        pas = courant + decalage
        if pas > dernier_pas and hmac.compare_digest(_code(secret, pas), code):
            return pas
    return None


def uri_provisionnement(secret, matricule, emetteur="BDE-Vote"):
    return (f"otpauth://totp/{quote(emetteur)}:{quote(matricule)}?secret={secret}"
            f"&issuer={quote(emetteur)}&algorithm=SHA1&digits=6&period={PERIODE}")


def _empreinte(code):
    return hashlib.sha256(code.replace("-", "").upper().encode()).hexdigest()


def generer_codes_secours(n=8):
    """Retourne (codes en clair à montrer UNE fois, empreintes à stocker)."""
    clairs = ["".join(secrets.choice(ALPHABET_SECOURS) for _ in range(8)) for _ in range(n)]
    return [f"{c[:4]}-{c[4:]}" for c in clairs], [_empreinte(c) for c in clairs]


def consommer_code_secours(empreintes, saisie):
    """Retourne la nouvelle liste d'empreintes si le code est valide (usage unique), sinon None."""
    cible = _empreinte(saisie or "")
    for e in empreintes:
        if hmac.compare_digest(e, cible):
            return [x for x in empreintes if x != e]
    return None
