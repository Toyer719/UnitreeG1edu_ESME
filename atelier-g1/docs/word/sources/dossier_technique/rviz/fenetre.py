"""Identifiant X de la plus grande fenêtre dont le titre contient le motif.  python fenetre.py MOTIF"""
import re, subprocess, sys
arbre = subprocess.run(["xwininfo", "-root", "-tree", "-display", ":0"], capture_output=True, text=True).stdout
meilleur = (0, "")
for ligne in arbre.splitlines():
    m = re.match(r'\s*(0x[0-9a-f]+) "([^"]*)".*?\s(\d+)x(\d+)\+', ligne)
    if m and re.search(sys.argv[1], m.group(2), re.I) and "Selection Owner" not in m.group(2) and "User Time" not in m.group(2):
        aire = int(m.group(3)) * int(m.group(4))
        if aire > meilleur[0]:
            meilleur = (aire, m.group(1))
print(meilleur[1])
