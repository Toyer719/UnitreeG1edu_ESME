"""Figures du dossier technique (matplotlib). Lancer avec ~/robot-g1/.venv-projet/bin/python figures_dossier.py

Les données viennent du robot : boîtes noires de la séance 3 (extraire.py → travail/seance3.npz), échantillon du
LiDAR (~/robot-g1-donnees/seance3/nuage_mid360_14_12.npy), carte du lieu « seance » avant et après nettoyage.
"""
import json, math, sys
from pathlib import Path
import numpy as np
import yaml
from PIL import Image
from scipy import ndimage
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Polygon, Wedge

ICI = Path(__file__).resolve().parent
F = ICI / "figures"
DEPOT = Path.home() / "robot-g1"
DON = Path.home() / "robot-g1-donnees"
sys.path.insert(0, str(DEPOT / "ws" / "src" / "g1_nav"))
from g1_nav import nuages  # noqa: E402

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
BLEU, ORANGE, VERT, ROUGE, GRIS = "#2F5597", "#C55A11", "#548235", "#C0392B", "#7F7F7F"
S = np.load(ICI / "travail" / "seance3.npz", allow_pickle=True)


def fr(v, n=2):
    return f"{v:.{n}f}".replace(".", ",")


def carte(nom):
    meta = yaml.safe_load(open(DEPOT / "lieux/seance/cartes/rdc.yaml"))
    im = np.array(Image.open(nom))
    res = meta["resolution"]; ox, oy = meta["origin"][:2]; h, w = im.shape
    occ = im < 255 * (1 - meta["occupied_thresh"])
    return occ, (ox, ox + w * res, oy, oy + h * res), res


def cout_inflation(d, rayon, k, inscrit=0.35):
    c = 252.0 * np.exp(-k * (d - inscrit))
    c = np.where(d <= inscrit, 253.0, c)
    c = np.where(d <= 0, 254.0, c)
    return np.where(d > rayon, 0.0, c)


# ------------------------------------------------------------------ 1. débits des sujets
def debits():
    bag = json.load(open(ICI / "travail" / "debits_bag.json"))
    lignes = [("LiDAR brut\n/utlidar/cloud_livox_mid360", 10 * 20352 * 22, ROUGE),
              ("Nuage donné à Nav2\n/points (après filtres)", 10 * 1900 * 12, VERT),
              ("Nuage du repérage d'Unitree\n/unitree/slam_relocation/points", 10 * 300 * 48, ORANGE)]
    for nom, etiquette in (("/state_estimator/odom_pelvis", "Odométrie des jambes\n/state_estimator/odom_pelvis"),
                           ("/unitree/slam_relocation/odom", "Position sur la carte\n/unitree/slam_relocation/odom"),
                           ("/api/sport/request", "Ordres de marche 7105\n/api/sport/request"),
                           ("/cmd_vel", "Vitesse demandée\n/cmd_vel")):
        lignes.append((etiquette, bag[nom]["hz"] * bag[nom]["octets"], BLEU))
    lignes.sort(key=lambda x: x[1])
    fig, ax = plt.subplots(figsize=(9, 4.2))
    y = np.arange(len(lignes))
    ax.barh(y, [l[1] / 1000 for l in lignes], color=[l[2] for l in lignes], height=0.62)
    ax.set_xscale("log"); ax.set_yticks(y); ax.set_yticklabels([l[0] for l in lignes], fontsize=8.5)
    for i, l in enumerate(lignes):
        v = l[1] / 1000
        ax.text(v * 1.15, i, (fr(v / 1000, 1) + " Mo/s") if v >= 1000 else (fr(v, 0) + " ko/s" if v >= 10 else fr(v, 1) + " ko/s"),
                va="center", fontsize=9)
    ax.set_xlim(0.5, 30000); ax.set_xlabel("débit (ko par seconde, échelle logarithmique)")
    fig.tight_layout(); fig.savefig(F / "debits.png", dpi=200); plt.close(fig)


# ------------------------------------------------------------------ 2. gonflement des obstacles
def inflation():
    d = np.linspace(0, 1.3, 600)
    fig, ax = plt.subplots(figsize=(8.5, 3.9))
    ax.plot(d, cout_inflation(d, 0.9, 4.0), color=BLEU, lw=2, label="carte locale (rayon 0,9 m, facteur 4)")
    ax.plot(d, cout_inflation(d, 1.0, 3.0), color=ORANGE, lw=2, ls="--", label="carte globale (rayon 1,0 m, facteur 3)")
    ax.axvspan(0, 0.35, color=ROUGE, alpha=0.10)
    ax.text(0.175, 120, "le robot toucherait\nl'obstacle\n(rayon du robot 0,35 m)", ha="center", color=ROUGE, fontsize=9)
    ax.axhline(253, color=GRIS, lw=0.8, ls=":"); ax.text(1.29, 240, "253 : interdit", ha="right", color=GRIS, fontsize=9)
    c41 = float(cout_inflation(np.array([0.41]), 1.0, 3.0)[0])
    ax.annotate(f"à 0,41 m d'une tache de la carte :\ncoût {c41:.0f}, tout près de l'interdit", (0.41, c41), (0.62, 205),
                fontsize=9, arrowprops=dict(arrowstyle="->", color="black"))
    ax.set_xlabel("distance entre le centre du robot et l'obstacle le plus proche (m)"); ax.set_ylabel("coût de la case (0 à 254)")
    ax.set_xlim(0, 1.3); ax.set_ylim(0, 262); ax.legend(loc="upper right", fontsize=9, frameon=False, bbox_to_anchor=(1.0, 0.72))
    fig.tight_layout(); fig.savefig(F / "inflation.png", dpi=200); plt.close(fig)


# ------------------------------------------------------------------ 3. zones de la surveillance des obstacles
def zones():
    fig, ax = plt.subplots(figsize=(7.6, 5.6))
    a = np.radians(np.linspace(-90, 90, 60))
    ax.add_patch(Polygon(np.column_stack([np.cos(a), np.sin(a)]), closed=True, color="#F6C344", alpha=0.30, lw=0))
    ax.add_patch(Circle((0, 0), 0.7, color="#F6C344", alpha=0.45, lw=0))
    ax.add_patch(Circle((0, 0), 0.4, color=ROUGE, alpha=0.35, lw=0))
    ax.add_patch(Circle((0, 0), 0.35, fill=False, ec="black", lw=1.2, ls="--"))
    ax.add_patch(Circle((0, 0), 0.25, color="white", ec=GRIS, lw=1.0))
    ax.add_patch(Circle((0, 0), 0.20, color="#B8C4D6", lw=0))
    ax.annotate("", (0.62, 0), (0.0, 0), arrowprops=dict(arrowstyle="-|>", color=BLEU, lw=2))
    ax.text(0.30, 0.03, "avant", color=BLEU, fontsize=9, ha="center")
    ax.annotate("ralentir de moitié\n(demi-disque de 1 m devant)", (0.80, 0.45), (1.12, 0.78), fontsize=9, arrowprops=dict(arrowstyle="->"))
    ax.annotate("ralentir de moitié\n(cercle de 0,7 m)", (-0.52, -0.40), (-1.55, -0.85), fontsize=9, arrowprops=dict(arrowstyle="->"))
    ax.annotate("ARRÊT (cercle de 0,4 m) :\nplus de 3 points du LiDAR", (0.26, -0.27), (0.55, -0.92), fontsize=9, color=ROUGE,
                arrowprops=dict(arrowstyle="->", color=ROUGE))
    ax.annotate("rayon du robot pour les trajets (0,35 m)", (-0.25, 0.25), (-1.60, 0.88), fontsize=9, arrowprops=dict(arrowstyle="->"))
    ax.annotate("points retirés : la tête du robot\n(moins de 0,25 m du capteur)", (-0.10, -0.03), (-1.62, 0.18), fontsize=9, color=GRIS,
                arrowprops=dict(arrowstyle="->", color=GRIS))
    ax.set_xlim(-1.7, 1.75); ax.set_ylim(-1.15, 1.15); ax.set_aspect("equal")
    ax.set_xlabel("devant le robot (m)"); ax.set_ylabel("à gauche du robot (m)")
    fig.tight_layout(); fig.savefig(F / "zones_collision.png", dpi=200); plt.close(fig)


# ------------------------------------------------------------------ 4. premiers trajets sur la carte
def trajet():
    occ, etendue, res = carte(DEPOT / "lieux/seance/cartes/rdc.pgm")
    dist = ndimage.distance_transform_edt(~occ) * res
    cout = cout_inflation(dist, 1.0, 3.0)
    t, p = S["marche_rep_t"], S["marche_rep"]
    saut = np.nonzero((p[:, 1] > 0.6) & (t > t[0] + 200))[0]          # le repérage a sauté à 14 h 27 : on s'arrête avant
    if len(saut):
        t, p = t[:saut[0] - 5], p[:saut[0] - 5]
    gt, ge, gc = S["marche_guide_t"], S["marche_guide_etat"], S["marche_guide_cible"]
    fig, ax = plt.subplots(figsize=(8.4, 7.4))
    ax.imshow(np.ma.masked_where(cout <= 0, cout), extent=etendue, origin="upper", cmap="YlOrRd", vmin=0, vmax=300, alpha=0.55)
    ax.imshow(np.ma.masked_where(~occ, occ), extent=etendue, origin="upper", cmap="gray_r", vmin=0, vmax=1.2)
    phases = []
    for i in range(len(gt)):
        if ge[i] in ("en_route", "retour"):
            fin = gt[i + 1] if i + 1 < len(gt) else t[-1]
            phases.append((gt[i], fin, ge[i], gc[i]))
    couleurs = {"essai_3m": BLEU, "1": VERT, "2": ORANGE, "accueil": "#7B3FA0"}
    noms = {"essai_3m": "vers « Essai à 2,5 m »", "1": "vers « 1 »", "2": "vers « 2 » (arrêté en route)", "accueil": "retour à l'accueil"}
    vus = set()
    for a, b, etat, cible in phases:
        s = (t >= a) & (t <= b)
        if s.sum() < 5: continue
        d = np.hypot(np.diff(p[s, 0]), np.diff(p[s, 1])).sum()
        if d < 0.3: continue
        ax.plot(p[s, 0], p[s, 1], color=couleurs.get(cible, GRIS), lw=2.6, label=None if cible in vus else noms.get(cible, cible))
        vus.add(cible)
    pts = {"Accueil": (0, 0), "Essai à 2,5 m": (2.5, 0), "1": (5.35, -0.05), "2": (4.85, -6.45), "3": (-3.15, -7.3)}
    for nom, (x, y) in pts.items():
        ax.plot(x, y, marker="*" if nom == "Accueil" else "o", color="black", ms=13 if nom == "Accueil" else 7, mfc="#FFD54A" if nom == "Accueil" else "white", zorder=5)
        ax.annotate(nom, (x, y), (x + 0.18, y + 0.28), fontsize=9, weight="bold")
    ax.annotate("arrêt : le robot se croit\ndans un obstacle de la carte", (3.05, -4.38), (4.15, -3.3), fontsize=9, color=ROUGE,
                arrowprops=dict(arrowstyle="->", color=ROUGE), bbox=dict(boxstyle="round", fc="white", ec=ROUGE, alpha=0.95))
    ax.annotate("retour : arrêté à 41 cm\nde l'accueil", (0.41, -0.11), (-3.9, 1.15), fontsize=9,
                arrowprops=dict(arrowstyle="->"), bbox=dict(boxstyle="round", fc="white", ec="black", alpha=0.95))
    ax.plot(3.05, -4.38, "x", color=ROUGE, ms=10, mew=2.5, zorder=6)
    ax.set_xlim(-4.2, 7.0); ax.set_ylim(-8.6, 2.4); ax.set_aspect("equal")
    ax.set_xlabel("x sur la carte (m)"); ax.set_ylabel("y sur la carte (m)")
    ax.legend(loc="lower left", fontsize=9, framealpha=0.95)
    fig.tight_layout(); fig.savefig(F / "trajet_reel.png", dpi=200); plt.close(fig)


# ------------------------------------------------------------------ 5 à 7. le nuage du LiDAR
def echantillon():
    p = np.load(DON / "seance3" / "nuage_mid360_14_12.npy").astype(float)
    p = p[np.isfinite(p).all(axis=1)]
    return p[np.linalg.norm(p, axis=1) > 0.01]


def nuage_cote():
    brut = echantillon()[::3]
    droit = nuages.appliquer(nuages.matrice(0, 0, 0, math.pi, 0.047, 0), brut)
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 3.6), sharey=True)
    for ax, pts, titre in ((axes[0], brut, "Tel que le capteur l'envoie (monté à l'envers)"),
                           (axes[1], droit, "Remis à l'endroit (roulis 180°, tangage 2,7°)")):
        s = np.abs(pts[:, 1]) < 1.5
        ax.scatter(pts[s, 0], pts[s, 2], s=1.2, color=BLEU, alpha=0.5, lw=0)
        ax.axhline(0, color=GRIS, lw=0.8, ls=":"); ax.plot(0, 0, "o", color=ORANGE, ms=7)
        ax.set_title(titre, fontsize=10); ax.set_xlabel("devant le capteur (m)"); ax.set_xlim(-3.5, 6.8); ax.set_ylim(-1.6, 1.6)
    axes[0].set_ylabel("hauteur par rapport au capteur (m)")
    axes[0].annotate("le sol apparaît\nAU-DESSUS", (2.2, 1.25), (-3.3, 0.75), fontsize=9, color=ROUGE, arrowprops=dict(arrowstyle="->", color=ROUGE))
    axes[1].annotate("le sol, plat, à 1,23 m\nsous le capteur", (1.6, -1.2), (-3.3, -0.85), fontsize=9, color=VERT, arrowprops=dict(arrowstyle="->", color=VERT))
    axes[1].annotate("capteur", (0, 0), (-2.9, 0.7), fontsize=9, color=ORANGE, arrowprops=dict(arrowstyle="->", color=ORANGE))
    axes[0].annotate("capteur", (0, 0), (-2.9, -0.7), fontsize=9, color=ORANGE, arrowprops=dict(arrowstyle="->", color=ORANGE))
    fig.tight_layout(); fig.savefig(F / "nuage_cote.png", dpi=200); plt.close(fig)


def nuage_dessus():
    """Le vrai nuage, vu de dessus, posé sur la carte du lieu (pose du robot au moment de la mesure)."""
    occ, etendue, res = carte(DEPOT / "lieux/seance/cartes/rdc.pgm")
    droit = nuages.appliquer(nuages.matrice(0, 0, 0, math.pi, 0.047, 0), echantillon())
    pose = (0.21, -0.11, math.radians(-7.1))
    b = nuages.appliquer(nuages.matrice_sol(pose) @ nuages.matrice(-0.004, 0.0, 1.245), droit)
    haut = (b[:, 2] > 0.2) & (b[:, 2] < 1.5)
    fig, ax = plt.subplots(figsize=(8.2, 6.2))
    ax.imshow(np.ma.masked_where(~occ, occ), extent=etendue, origin="upper", cmap="gray_r", vmin=0, vmax=2.2)
    ax.scatter(b[~haut, 0][::4], b[~haut, 1][::4], s=1.0, color="#9DB7DD", lw=0, label="points au sol")
    ax.scatter(b[haut, 0], b[haut, 1], s=2.2, color=ROUGE, lw=0, label="points entre 0,2 et 1,5 m de haut (obstacles)")
    ax.add_patch(Circle(pose[:2], 0.4, fill=False, ec=ROUGE, lw=1.5)); ax.add_patch(Circle(pose[:2], 1.0, fill=False, ec=ORANGE, lw=1.2, ls="--"))
    ax.plot(*pose[:2], "o", color="black", ms=6)
    ax.annotate("robot", pose[:2], (pose[0] - 1.6, pose[1] + 0.9), fontsize=9, arrowprops=dict(arrowstyle="->"))
    ax.set_xlim(-4.5, 7.2); ax.set_ylim(-5.2, 4.3); ax.set_aspect("equal")
    ax.set_xlabel("x sur la carte (m)"); ax.set_ylabel("y sur la carte (m)")
    ax.legend(loc="lower left", fontsize=9, markerscale=5, framealpha=0.95)
    fig.tight_layout(); fig.savefig(F / "nuage_dessus.png", dpi=200); plt.close(fig)


def sol_distance():
    droit = nuages.appliquer(nuages.matrice(0, 0, 0, math.pi, 0.047, 0), echantillon())
    h = droit[:, 2] + 1.229; r = np.hypot(droit[:, 0], droit[:, 1])
    s = (h < 0.6) & (r < 6.2)
    fig, ax = plt.subplots(figsize=(9, 3.8))
    ax.scatter(r[s], h[s] * 100, s=1.2, color=BLEU, alpha=0.35, lw=0)
    x = np.linspace(0, 6.2, 50)
    ax.plot(x, (0.15 + 0.052 * x) * 100, color=ROUGE, lw=2, label="seuil du relais : 15 cm + 5,2 cm par mètre (tête penchée de 3°)")
    ax.axhline(15, color=ORANGE, lw=1.5, ls="--", label="seuil de Nav2 : au-dessus de 15 cm, c'est un obstacle")
    ax.axvspan(0, 0.96, color=GRIS, alpha=0.12); ax.text(0.48, 50, "sol invisible :\ntrop près, sous\nle capteur", ha="center", fontsize=8.5, color=GRIS)
    ax.set_xlim(0, 6.2); ax.set_ylim(-25, 60); ax.set_xlabel("distance au robot (m)"); ax.set_ylabel("hauteur mesurée (cm)")
    ax.legend(loc="upper right", fontsize=8.5, frameon=False)
    fig.tight_layout(); fig.savefig(F / "sol_distance.png", dpi=200); plt.close(fig)


# ------------------------------------------------------------------ 8. mode course et marche normale
def vitesse_reelle(t, o, pas=1.0):
    """Vitesse réelle : déplacement de l'odométrie des jambes sur une fenêtre glissante."""
    tt = np.arange(t[0], t[-1], 0.2)
    x = np.interp(tt, t, o[:, 0]); y = np.interp(tt, t, o[:, 1])
    n = int(pas / 0.2)
    v = np.hypot(x[n:] - x[:-n], y[n:] - y[:-n]) / pas
    return tt[n:] - pas / 2, v


def course_marche():
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.0), sharey=True, gridspec_kw={"width_ratios": [1, 1]})
    for ax, cle, titre in ((axes[0], "course", "Mode course (802) : ordres acceptés, aucun pas"),
                           (axes[1], "marche", "Marche normale (501) : premier trajet autonome")):
        ct, c = S[f"{cle}_cmd_t"], S[f"{cle}_cmd"]
        actifs = np.nonzero(c[:, 0] > 0.05)[0]
        debut = ct[actifs[0]] - 2.0
        if cle == "course":
            fin = debut + 16
        else:
            fin = debut + 24
        ot, o = S[f"{cle}_odom_t"], S[f"{cle}_odom"]
        s = (ct >= debut) & (ct <= fin)
        ax.plot(ct[s] - debut, c[s, 0], color=ORANGE, lw=1.8, label="vitesse demandée par la navigation")
        so = (ot >= debut - 1) & (ot <= fin + 1)
        tv, v = vitesse_reelle(ot[so], o[so])
        ax.plot(tv - debut, v, color=BLEU, lw=2.2, label="vitesse réelle du robot (odométrie des jambes)")
        ax.set_title(titre, fontsize=10); ax.set_xlabel("temps (s)"); ax.set_xlim(0, fin - debut); ax.set_ylim(-0.01, 0.26)
        ax.grid(axis="y", color="#DDD", lw=0.6)
    axes[0].set_ylabel("vitesse (m/s)")
    axes[0].annotate("le robot piétine :\n1 cm en 10 s", (7, 0.004), (5.2, 0.09), fontsize=9, color=ROUGE, arrowprops=dict(arrowstyle="->", color=ROUGE))
    axes[1].annotate("0,15 à 0,17 m/s réels\npour 0,20 demandés", (9, 0.155), (7.0, 0.06), fontsize=9, color=BLEU, arrowprops=dict(arrowstyle="->", color=BLEU))
    poignees, noms = axes[0].get_legend_handles_labels()
    fig.legend(poignees, noms, loc="lower center", ncol=2, fontsize=9, frameon=False)
    fig.tight_layout(rect=(0, 0.07, 1, 1)); fig.savefig(F / "course_marche.png", dpi=200); plt.close(fig)


# ------------------------------------------------------------------ 9. carte avant et après nettoyage
def carte_nettoyee():
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.3), sharey=True)
    for ax, fichier, titre in ((axes[0], DON / "seance3" / "rdc_avant_nettoyage.pgm", "Carte du scan du 27/10"),
                               (axes[1], DON / "seance3" / "rdc_nettoyee.pgm", "Après nettoyage (43 cases retirées)")):
        occ, etendue, res = carte(fichier)
        dist = ndimage.distance_transform_edt(~occ) * res
        interdit = (dist <= 0.35) & ~occ
        ax.imshow(np.ma.masked_where(~interdit, interdit), extent=etendue, origin="upper", cmap="Reds", vmin=0, vmax=2.2, alpha=0.8)
        ax.imshow(np.ma.masked_where(~occ, occ), extent=etendue, origin="upper", cmap="gray_r", vmin=0, vmax=1.2)
        for nom, (x, y) in {"Accueil": (0, 0), "Essai à 2,5 m": (2.5, 0)}.items():
            ax.plot(x, y, marker="*" if nom == "Accueil" else "o", color="black", ms=13 if nom == "Accueil" else 7, mfc="#FFD54A" if nom == "Accueil" else "white", zorder=5)
            ax.annotate(nom, (x, y), (x - 0.25, y + 0.62), fontsize=9, weight="bold")
        ax.plot([0, 2.5], [0, 0], color=BLEU, lw=1.2, ls="--")
        ax.set_xlim(-1.1, 3.9); ax.set_ylim(-1.7, 1.9); ax.set_aspect("equal"); ax.set_title(titre, fontsize=10); ax.set_xlabel("x (m)")
    axes[0].set_ylabel("y (m)")
    cadre = dict(boxstyle="round", fc="white", ec=ROUGE, alpha=0.95)
    axes[0].annotate("taches de 4 à 9 cases", (2.73, 0.33), (1.15, 0.78), fontsize=9, color=ROUGE, bbox=cadre, arrowprops=dict(arrowstyle="->", color=ROUGE))
    axes[0].annotate("", (-0.18, -0.36), (1.3, 0.66), arrowprops=dict(arrowstyle="->", color=ROUGE))
    fig.tight_layout(); fig.savefig(F / "carte_avant_apres.png", dpi=200); plt.close(fig)


if __name__ == "__main__":
    for f in (debits, inflation, zones, trajet, nuage_cote, nuage_dessus, sol_distance, course_marche, carte_nettoyee):
        f(); print("fait :", f.__name__)
