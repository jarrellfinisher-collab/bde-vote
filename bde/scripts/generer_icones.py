#!/usr/bin/env python
"""Génère les icônes PWA (192, 512, maskable, apple-touch-icon).

  python scripts/generer_icones.py                  # icône BDE-Vote (coche blanche sur bleu)
  python scripts/generer_icones.py --icone dit      # logo du DIT seul, sur fond blanc
  python scripts/generer_icones.py --icone mixte    # coche BDE-Vote + logo du DIT en bandeau blanc

Les variantes « dit » et « mixte » utilisent le logo OFFICIEL placé dans static/img/dit/logo-dit.png (fond transparent
recommandé, 512 px de large minimum). Le logo est seulement redimensionné proportionnellement : jamais déformé ni recoloré.
"""
import argparse
from pathlib import Path

from PIL import Image, ImageDraw

SORTIE = Path(__file__).resolve().parent.parent / "static" / "img" / "icons"
BLEU = (23, 78, 166, 255)      # #174EA6
BLANC = (255, 255, 255, 255)
POINTS = [(16, 33), (27, 44), (48, 20)]   # coche du logo, repère 64x64


def dessiner(taille, rayon_rel, marge_rel):
    s = taille * 4  # sur-échantillonnage pour des bords nets
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, s - 1, s - 1], radius=int(s * rayon_rel), fill=BLEU)
    zone = s * (1 - 2 * marge_rel)
    k = zone / 64
    pts = [(s * marge_rel + x * k, s * marge_rel + y * k) for x, y in POINTS]
    d.line(pts, fill=BLANC, width=int(7 * k), joint="curve")
    for x, y in (pts[0], pts[-1]):
        r = 3.5 * k
        d.ellipse([x - r, y - r, x + r, y + r], fill=BLANC)
    return img.resize((taille, taille), Image.LANCZOS)


LOGO = Path(__file__).resolve().parent.parent / "static" / "img" / "dit" / "logo-dit.png"


def _charger_logo():
    if not LOGO.exists():
        raise SystemExit(f"Logo introuvable : {LOGO}\nDéposez d'abord le logo officiel du DIT (PNG) à cet emplacement.")
    return Image.open(LOGO).convert("RGBA")


def _placer(fond, logo, boite):
    """Place le logo dans la boîte (x0, y0, x1, y1) en conservant ses proportions."""
    x0, y0, x1, y1 = boite
    ratio = min((x1 - x0) / logo.width, (y1 - y0) / logo.height)
    l = logo.resize((max(1, int(logo.width * ratio)), max(1, int(logo.height * ratio))), Image.LANCZOS)
    fond.alpha_composite(l, (int(x0 + ((x1 - x0) - l.width) / 2), int(y0 + ((y1 - y0) - l.height) / 2)))


def icone_dit(taille, rayon_rel, marge_rel):
    s = taille * 4
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    ImageDraw.Draw(img).rounded_rectangle([0, 0, s - 1, s - 1], radius=int(s * rayon_rel), fill=BLANC)
    _placer(img, _charger_logo(), (s * marge_rel, s * marge_rel, s * (1 - marge_rel), s * (1 - marge_rel)))
    return img.resize((taille, taille), Image.LANCZOS)


def icone_mixte(taille, rayon_rel, marge_rel):
    s = taille * 4
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, s - 1, s - 1], radius=int(s * rayon_rel), fill=BLEU)
    m = s * marge_rel
    # coche BDE-Vote dans la moitié haute
    zone_h = (s - 2 * m) * 0.52
    k = zone_h / 64
    x0 = (s - 64 * k) / 2
    pts = [(x0 + x * k, m + y * k) for x, y in POINTS]
    d.line(pts, fill=BLANC, width=int(7 * k), joint="curve")
    for x, y in (pts[0], pts[-1]):
        r = 3.5 * k
        d.ellipse([x - r, y - r, x + r, y + r], fill=BLANC)
    # bandeau blanc avec le logo du DIT
    haut = m + zone_h + (s - 2 * m) * 0.08
    bas = s - m
    d.rounded_rectangle([m, haut, s - m, bas], radius=int(s * 0.04), fill=BLANC)
    _placer(img, _charger_logo(), (m + s * 0.03, haut + s * 0.02, s - m - s * 0.03, bas - s * 0.02))
    return img.resize((taille, taille), Image.LANCZOS)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--icone", choices=["bde", "dit", "mixte"], default="bde")
    choix = parser.parse_args().icone
    fabrique = {"bde": dessiner, "dit": icone_dit, "mixte": icone_mixte}[choix]
    marge_any, marge_masque, marge_apple = (0.0, 0.2, 0.14) if choix == "bde" else (0.14, 0.22, 0.14)
    SORTIE.mkdir(parents=True, exist_ok=True)
    fabrique(192, 0.094, marge_any).save(SORTIE / "icon-192.png")
    fabrique(512, 0.094, marge_any).save(SORTIE / "icon-512.png")
    # maskable : fond plein (le système applique son propre masque), contenu dans la zone de sécurité (80 %)
    fabrique(512, 0.0, marge_masque).save(SORTIE / "icon-maskable-512.png")
    # iOS applique ses propres coins arrondis : carré plein, 180x180
    fabrique(180, 0.0, marge_apple).convert("RGB").save(SORTIE / "apple-touch-icon.png")
    print(f"Icônes générées ({choix}) dans {SORTIE}")


if __name__ == "__main__":
    main()
