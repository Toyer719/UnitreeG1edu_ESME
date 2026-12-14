#!/usr/bin/env python3
"""Planches de contrôle : 6 pages par image (3 colonnes, 2 rangées), pour relire la mise en page des fiches.
    ~/robot-g1/.venv-projet/bin/python planches.py Seance3_A_faire Seance3_A_remplir"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ICI = Path(__file__).resolve().parent
for nom in sys.argv[1:]:
    pages = sorted(ICI.glob(f"{nom}-*.png"))
    pages = [p for p in pages if "planche" not in p.name]
    for debut in range(0, len(pages), 6):
        lot = [Image.open(p).convert("RGB") for p in pages[debut:debut + 6]]
        l, h = lot[0].size
        planche = Image.new("RGB", (3 * l + 40, 2 * h + 30), (120, 120, 120))
        for i, page in enumerate(lot):
            x, y = 10 + (i % 3) * (l + 10), 10 + (i // 3) * (h + 10)
            planche.paste(page, (x, y))
            ImageDraw.Draw(planche).text((x + 6, y + 4), str(debut + i + 1), fill=(200, 0, 0))
        sortie = ICI / f"planche_{nom}_{debut // 6 + 1:02d}.png"
        planche.save(sortie)
        print(sortie.name, planche.size)
