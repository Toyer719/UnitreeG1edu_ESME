"""Figures calculées du rapport technique (matplotlib, OpenCV). Lancer avec ~/robot-g1/.venv-projet/bin/python."""
import math
from pathlib import Path
import cv2
import numpy as np
import yaml
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, FancyArrowPatch, Rectangle, Circle

ICI = Path(__file__).resolve().parent
F = ICI / "figures"
DEPOT = Path.home() / "robot-g1"
DON = Path.home() / "robot-g1-donnees"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10})
BLEU, ORANGE, VERT, ROUGE = "#2F5597", "#C55A11", "#548235", "#C0392B"


def camera_tete():
    """Coupe de côté : la caméra de la tête, son champ, la zone de sol vue."""
    h, incl, champ_h = 1.20, 50.0, 55.0
    champ_v = 2 * math.degrees(math.atan(math.tan(math.radians(champ_h / 2)) * 480 / 640))
    pres = h / math.tan(math.radians(incl + champ_v / 2))
    loin = h / math.tan(math.radians(incl - champ_v / 2))
    axe = h / math.tan(math.radians(incl))
    fig, ax = plt.subplots(figsize=(9, 4.3))
    ax.plot([-0.6, 3.0], [0, 0], color="#555", lw=2)
    # le robot (silhouette simple)
    ax.add_patch(Rectangle((-0.12, 0.0), 0.2, 0.75, color="#B8C4D6"))
    ax.add_patch(Rectangle((-0.16, 0.75), 0.28, 0.42, color="#9FB0C8"))
    ax.add_patch(Circle((0.0, 1.25), 0.1, color="#7D93B2"))
    cx, cz = 0.06, h
    ax.add_patch(Polygon([[cx, cz], [pres, 0], [loin, 0]], closed=True, color="#F6C344", alpha=0.35, lw=0))
    ax.plot([cx, pres], [cz, 0], color=ORANGE, lw=1.2)
    ax.plot([cx, loin], [cz, 0], color=ORANGE, lw=1.2)
    ax.plot([cx, axe], [cz, 0], color=ORANGE, lw=1.2, ls="--")
    ax.plot([cx, cx + 0.9], [cz, cz], color="#888", lw=0.8, ls=":")
    ax.annotate("50° vers le bas", (cx + 0.45, cz - 0.16), color=ORANGE, fontsize=9)
    ax.plot([pres, loin], [0, 0], color=VERT, lw=6, solid_capstyle="butt")
    ax.annotate(f"sol vu par la caméra : de {pres:.2f} m à {loin:.2f} m".replace(".", ","), ((pres + loin) / 2, -0.17),
                ha="center", color=VERT, fontsize=10)
    # une mire au sol à 0,8 m
    ax.add_patch(Rectangle((0.8 - 0.075, 0.0), 0.15, 0.025, color="black"))
    ax.annotate("mire au sol\n(0,8 m devant le point)", (0.8, 0.05), (1.05, 0.48), fontsize=9,
                arrowprops=dict(arrowstyle="->", color="black"))
    ax.annotate("caméra RealSense D435i\nhauteur 1,20 m", (cx, cz), (-0.55, 1.5), fontsize=9,
                arrowprops=dict(arrowstyle="->", color=BLEU), color=BLEU)
    ax.annotate(f"champ vertical ≈ {champ_v:.0f}°\n(55° en largeur, 640 × 480)", (1.9, 0.95), fontsize=9, color=ORANGE)
    ax.annotate("sous 0,4 m : la mire sort de l'image\n→ fin du trajet à l'aveugle (odométrie)", (0.02, -0.42),
                fontsize=9, color=ROUGE)
    ax.set_xlim(-0.7, 3.0); ax.set_ylim(-0.5, 1.75); ax.set_aspect("equal")
    ax.set_xlabel("distance devant le robot (m)"); ax.set_ylabel("hauteur (m)")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    fig.tight_layout(); fig.savefig(F / "camera_tete_geometrie.png", dpi=200); plt.close(fig)


def seuils():
    """Les mesures du 10/11 : vitesse demandée et vitesse atteinte (côté et rotation)."""
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.6))
    cote = [(0.10, 0.000), (0.12, 0.112), (0.15, 0.114), (0.20, 0.150)]
    rot = [(0.10, 0.001), (0.15, 0.056), (0.20, 0.104), (0.30, 0.199), (0.40, 0.280)]
    for ax, donnees, titre, unite, seuil in ((axes[0], cote, "Marche de côté", "m/s", 0.12),
                                             (axes[1], rot, "Rotation sur place", "rad/s", 0.20)):
        x = [d[0] for d in donnees]; y = [d[1] for d in donnees]
        m = max(x) * 1.1
        ax.plot([0, m], [0, m], color="#999", ls="--", lw=1, label="idéal : atteinte = demandée")
        ax.plot(x, y, "o-", color=BLEU, lw=2, label="mesuré sur le G1")
        ax.axvspan(0, seuil - 0.005, color=ROUGE, alpha=0.10)
        ax.annotate("aucun pas", (seuil / 2, m * 0.82), ha="center", color=ROUGE, fontsize=9)
        ax.set_title(titre, fontsize=11); ax.set_xlabel(f"vitesse demandée ({unite})")
        ax.set_ylabel(f"vitesse atteinte ({unite})"); ax.set_xlim(0, m); ax.set_ylim(0, m)
        ax.grid(alpha=0.3); ax.legend(fontsize=8, loc="upper left", bbox_to_anchor=(0.0, 0.78))
    fig.tight_layout(); fig.savefig(F / "seuils_vitesse.png", dpi=200); plt.close(fig)


def carte_seance():
    """La vraie carte du scan du 27/10, avec les points placés et les couloirs."""
    lieu = DEPOT / "lieux" / "seance"
    meta = yaml.safe_load(open(lieu / "cartes" / "rdc.yaml"))
    im = cv2.imread(str(lieu / "cartes" / "rdc.pgm"), cv2.IMREAD_UNCHANGED)
    res = meta["resolution"]; ox, oy = meta["origin"][0], meta["origin"][1]
    h, w = im.shape
    salles = yaml.safe_load(open(lieu / "salles.yaml"))
    itin = yaml.safe_load(open(lieu / "itineraires.yaml"))
    fig, ax = plt.subplots(figsize=(6.4, 8.6))
    ax.imshow(im, cmap="gray", extent=[ox, ox + w * res, oy, oy + h * res], vmin=0, vmax=255)
    noeuds = itin.get("noeuds", {})
    for c in itin.get("couloirs", []):
        a, b = noeuds.get(c[0]), noeuds.get(c[1])
        if a and b:
            ax.plot([a["x"], b["x"]], [a["y"], b["y"]], color="#1AA7A1", lw=2.5)
    for s in salles:
        p = s["pose"]; principal = "principal" in (s.get("etiquettes") or [])
        ax.plot(p["x"], p["y"], marker="*" if principal else "o", ms=17 if principal else 9,
                color="#E69F00" if principal else BLEU, mec="white", zorder=5)
        ax.arrow(p["x"], p["y"], 0.7 * math.cos(p["theta"]), 0.7 * math.sin(p["theta"]), head_width=0.22,
                 color="#E69F00" if principal else BLEU, zorder=4, length_includes_head=True)
        ax.annotate(s["nom"], (p["x"], p["y"]), (p["x"] + 0.3, p["y"] + 0.45), fontsize=9, color="#11335C",
                    bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="#9FB0C8", alpha=0.9), zorder=6)
    ax.set_xlabel("x (m), repère map"); ax.set_ylabel("y (m)")
    ax.set_title("Carte du scan du 27/10 (5 cm par pixel) et points placés", fontsize=10)
    fig.tight_layout(); fig.savefig(F / "carte_seance_points.png", dpi=170); plt.close(fig)


def aruco_dictionnaire():
    """Douze marqueurs du dictionnaire DICT_4X4_50 et la mire « origine » à 6 marqueurs."""
    d = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    c, m = 150, 28
    planche = np.full((2 * (c + m + 22) + m, 6 * (c + m) + m), 255, np.uint8)
    for i, n in enumerate([0, 1, 2, 3, 4, 5, 13, 14, 15, 16, 17, 18]):
        im = cv2.aruco.generateImageMarker(d, n, c)
        x, y = m + (i % 6) * (c + m), m + (i // 6) * (c + m + 22)
        planche[y:y + c, x:x + c] = im
        cv2.putText(planche, f"n{chr(176)} {n}" if False else f"no {n}", (x + 45, y + c + 18), cv2.FONT_HERSHEY_SIMPLEX,
                    0.5, 0, 1, cv2.LINE_AA)
    cv2.imwrite(str(F / "aruco_dictionnaire.png"), planche)


def aruco_detection():
    """Détection et pose sur les images de la caméra de tête de Gazebo (mire au sol, mire au mur)."""
    d = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    det = cv2.aruco.ArucoDetector(d, cv2.aruco.DetectorParameters())
    f = 320 / math.tan(math.radians(55 / 2))
    K = np.array([[f, 0, 320], [0, f, 240], [0, 0, 1]], float)
    cote = 0.15
    obj = np.array([[-cote / 2, -cote / 2, 0], [cote / 2, -cote / 2, 0], [cote / 2, cote / 2, 0],
                    [-cote / 2, cote / 2, 0]], float)
    sorties = []
    for nom, titre in (("accueil.jpg", "mire au sol"), ("mur.jpg", "mire au mur")):
        im = cv2.imread(str(DON / "vague7" / "travail" / "camera_tete" / "proto" / nom))
        coins, ids, _ = det.detectMarkers(im)
        if ids is not None:
            cv2.aruco.drawDetectedMarkers(im, coins, ids)
            for c, n in zip(coins, ids.flatten()):
                ok, rv, tv = cv2.solvePnP(obj, c.reshape(4, 2), K, None, flags=cv2.SOLVEPNP_IPPE)
                cv2.drawFrameAxes(im, K, None, rv, tv, 0.12, 3)
                dist = float(np.linalg.norm(tv))
                cv2.putText(im, f"mire no {n} : {dist:.2f} m de la camera", (14, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7,
                            (20, 20, 200), 2, cv2.LINE_AA)
        cv2.putText(im, titre, (14, 462), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (40, 40, 40), 2, cv2.LINE_AA)
        sorties.append(im)
    cv2.imwrite(str(F / "aruco_detection.png"), np.hstack([sorties[0], np.full((480, 16, 3), 255, np.uint8), sorties[1]]))


def poses_mire():
    """Vue de dessus : arrêt libre, arrêt lié à 1 m, arrêt lié à 0 m (sur la mire), mire au mur."""
    fig, axes = plt.subplots(1, 4, figsize=(11, 3.5))

    def robot(ax, x, y, th, couleur=BLEU, alpha=1.0, texte=None):
        ax.add_patch(Circle((x, y), 0.22, fc=couleur, ec="white", alpha=alpha, zorder=4))
        ax.arrow(x, y, 0.38 * math.cos(th), 0.38 * math.sin(th), head_width=0.12, color=couleur, alpha=alpha,
                 zorder=5, length_includes_head=True)
        if texte:
            ax.annotate(texte, (x, y), (x - 1.05, y - 0.05), fontsize=8, color=couleur, va="center")

    def mire(ax, x, y, mur=False):
        if mur:
            ax.add_patch(Rectangle((x - 0.14, y - 0.03), 0.28, 0.06, color="black", zorder=6))
        else:
            ax.add_patch(Rectangle((x - 0.11, y - 0.11), 0.22, 0.22, fc="black", ec=VERT, lw=2, zorder=3))
            ax.arrow(x, y + 0.13, 0, 0.25, head_width=0.09, color=VERT, zorder=3, length_includes_head=True)

    titres = ["Arrêt libre\n(la mire sert de repère)", "Arrêt lié à 1 m\n(face à la mire)",
              "Arrêt lié à 0 m\n(le robot finit sur la mire)", "Mire au mur\n(arrêt à 0,6 m au moins)"]
    for ax, t in zip(axes, titres):
        ax.set_title(t, fontsize=9.5); ax.set_xlim(-1.5, 1.5); ax.set_ylim(-1.6, 1.9); ax.set_aspect("equal")
        ax.set_xticks([]); ax.set_yticks([])
        for s in ax.spines.values():
            s.set_color("#B4BFCC")
    a = axes[0]; mire(a, 0.5, 0.6); robot(a, 0.5, -0.2, math.pi / 2, texte="point\n(sa propre\npose)")
    a.plot([0.5, 0.5], [-0.2, 0.6], color=VERT, ls=":", lw=1.2)
    a = axes[1]; mire(a, 0.5, 0.8); robot(a, 0.5, -0.2, math.pi / 2, texte="point =\nmire − 1 m")
    a.annotate("", (0.9, 0.8), (0.9, -0.2), arrowprops=dict(arrowstyle="<->", color="#555")); a.text(0.97, 0.25, "1 m", fontsize=8)
    a = axes[2]; mire(a, 0.5, 0.6); robot(a, 0.5, -0.2, math.pi / 2, alpha=0.35, texte="arrivée de\nNav2 (0,8 m)")
    robot(a, 0.5, 0.6, math.pi / 2, couleur=ORANGE); a.text(0.82, 0.55, "fin à\nl'aveugle", fontsize=8, color=ORANGE)
    a = axes[3]; a.add_patch(Rectangle((-1.5, 1.3), 3, 0.6, color="#B8B8B8")); a.text(-1.4, 1.5, "mur", fontsize=8)
    mire(a, 0.5, 1.28, mur=True); robot(a, 0.5, 0.45, math.pi / 2, texte="jamais à\nmoins de\n0,45 m")
    a.annotate("", (0.9, 1.28), (0.9, 0.45), arrowprops=dict(arrowstyle="<->", color="#555")); a.text(0.97, 0.8, "≥ 0,6 m", fontsize=8)
    fig.tight_layout(); fig.savefig(F / "poses_mire.png", dpi=200); plt.close(fig)


if __name__ == "__main__":
    F.mkdir(exist_ok=True)
    for f in (camera_tete, seuils, carte_seance, aruco_dictionnaire, aruco_detection, poses_mire):
        f(); print("fait :", f.__name__)
