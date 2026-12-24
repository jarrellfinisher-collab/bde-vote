#!/usr/bin/env python
"""Génère les icônes PWA (192, 512, maskable, apple-touch-icon) depuis le logo : python scripts/generer_icones.py"""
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


def main():
    SORTIE.mkdir(parents=True, exist_ok=True)
    dessiner(192, 0.094, 0.0).save(SORTIE / "icon-192.png")
    dessiner(512, 0.094, 0.0).save(SORTIE / "icon-512.png")
    # maskable : fond plein (le système applique son propre masque), coche dans la zone de sécurité (80 %)
    dessiner(512, 0.0, 0.2).save(SORTIE / "icon-maskable-512.png")
    # iOS applique ses propres coins arrondis : carré plein, 180x180
    dessiner(180, 0.0, 0.14).convert("RGB").save(SORTIE / "apple-touch-icon.png")


if __name__ == "__main__":
    main()
