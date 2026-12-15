"""Fichier xwd (capture d'une fenêtre X) → PNG.  python xwd_vers_png.py entree.xwd sortie.png"""
import struct, sys
import numpy as np
from PIL import Image
d = open(sys.argv[1], "rb").read()
e = struct.unpack(">25I", d[:100])
taille_entete, version, fmt, prof, larg, haut, xoff, ordre, unite, ordre_bits, pad, bpp, bpl, classe, rm, gm, bm, bprgb, entrees, ncoul = e[:20]
assert version == 7 and bpp in (24, 32), (version, bpp)
debut = taille_entete + ncoul * 12
img = np.frombuffer(d[debut:debut + bpl * haut], dtype=np.uint8).reshape(haut, bpl)[:, :larg * (bpp // 8)].reshape(haut, larg, bpp // 8)
if ordre == 0:      # LSBFirst : B, V, R(, X)
    rvb = img[:, :, [2, 1, 0]]
else:
    rvb = img[:, :, [1, 2, 3]] if bpp == 32 else img
Image.fromarray(np.ascontiguousarray(rvb)).save(sys.argv[2])
print(sys.argv[2], (larg, haut))
