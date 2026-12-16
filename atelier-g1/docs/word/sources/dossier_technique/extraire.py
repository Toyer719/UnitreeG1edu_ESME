"""Tire des boîtes noires de la séance 3 (14/12/2026) les séries utiles aux courbes du dossier technique.

Lecture seule des enregistrements rosbag2 (sqlite) : ~/robot-g1/journaux/seances/2026-12-14_13h27 et _14h17.
Sortie : travail/seance3.npz.  Lancer avec ~/robot-g1/.venv-projet/bin/python extraire.py
"""
import json, math, sqlite3, struct, glob
from pathlib import Path
import numpy as np

ICI = Path(__file__).resolve().parent
SEANCES = Path.home() / "robot-g1" / "journaux" / "seances"


def ouvrir(nom):
    b = sorted(glob.glob(str(SEANCES / nom / "bag" / "*.db3")))[-1]
    c = sqlite3.connect(f"file:{b}?mode=ro", uri=True, timeout=5)
    return c, {n: i for i, n in c.execute("select id, name from topics")}


def lire(c, sujets, nom):
    return list(c.execute("select timestamp, data from messages where topic_id=? order by timestamp", (sujets[nom],)))


def chaine(d, o=4):
    n = struct.unpack_from("<I", d, o)[0]
    return d[o + 4:o + 4 + n - 1].decode("utf-8", "replace")


def odom(d):
    o = 4 + 8
    n = struct.unpack_from("<I", d, o)[0]; o += 4 + n; o += (-(o - 4)) % 4
    n = struct.unpack_from("<I", d, o)[0]; o += 4 + n; o += (-(o - 4)) % 8
    x, y, z, qx, qy, qz, qw = struct.unpack_from("<7d", d, o)
    o += 56 + 36 * 8
    vx, vy, vz, wx, wy, wz = struct.unpack_from("<6d", d, o)
    return x, y, math.atan2(2 * (qw * qz + qx * qy), 1 - 2 * (qy * qy + qz * qz)), vx, vy, wz


def serie(c, s, nom, lecteur):
    l = lire(c, s, nom)
    return np.array([ts / 1e9 for ts, _ in l]), np.array([lecteur(d) for _, d in l], dtype=float)


sortie = {}
for cle, nom in (("course", "2026-12-14_13h27"), ("marche", "2026-12-14_14h17")):
    c, s = ouvrir(nom)
    t, v = serie(c, s, "/cmd_vel", lambda d: struct.unpack_from("<6d", d, 4))
    sortie[f"{cle}_cmd_t"], sortie[f"{cle}_cmd"] = t, v[:, [0, 1, 5]]
    t, v = serie(c, s, "/state_estimator/odom_pelvis", odom)
    sortie[f"{cle}_odom_t"], sortie[f"{cle}_odom"] = t, v
    t, v = serie(c, s, "/unitree/slam_relocation/odom", odom)
    sortie[f"{cle}_slam_t"], sortie[f"{cle}_slam"] = t, v
    pont = [(ts / 1e9, json.loads(chaine(d))) for ts, d in lire(c, s, "/pont/etat")]
    sortie[f"{cle}_pont_t"] = np.array([a for a, _ in pont])
    sortie[f"{cle}_pont_fsm"] = np.array([(e.get("mode_robot") or {}).get("fsm") or -1 for _, e in pont], dtype=float)
    sortie[f"{cle}_pont_mouvement"] = np.array([e.get("etat") == "en_mouvement" for _, e in pont])
    sortie[f"{cle}_pont_consigne"] = np.array([[e["consigne"]["vx"], e["consigne"]["vy"], e["consigne"]["wz"]] for _, e in pont])
    rep = [(ts / 1e9, json.loads(chaine(d))) for ts, d in lire(c, s, "/reperage/etat")]
    ok = [(a, e) for a, e in rep if e.get("pose") and e.get("etat") == "repere"]
    sortie[f"{cle}_rep_t"] = np.array([a for a, _ in ok])
    sortie[f"{cle}_rep"] = np.array([[e["pose"]["x"], e["pose"]["y"], e["pose"]["theta"]] for _, e in ok]) if ok else np.zeros((0, 3))
    guide = [(ts / 1e9, json.loads(chaine(d))) for ts, d in lire(c, s, "/guide/etat")]
    chg, prec = [], None
    for a, e in guide:
        k = (e.get("etat"), e.get("cible"))
        if k != prec:
            chg.append((a, str(e.get("etat")), str(e.get("cible")))); prec = k
    sortie[f"{cle}_guide_t"] = np.array([a for a, _, _ in chg])
    sortie[f"{cle}_guide_etat"] = np.array([b for _, b, _ in chg])
    sortie[f"{cle}_guide_cible"] = np.array([b for _, _, b in chg])
    print(cle, {k: v.shape for k, v in sortie.items() if k.startswith(cle) and hasattr(v, "shape")})
np.savez_compressed(ICI / "travail" / "seance3.npz", **sortie)
print("écrit :", ICI / "travail" / "seance3.npz")
