"""Ce que la caméra de la tête voit de la mire d'un point (vague 7, section 14.4 du plan) : agent Recalage.

OpenCV ArUco (Python du projet, .venv-projet) : la détection DICT_4X4_50 de outils/mire.py (celle de g1-mire,
coins affinés au sous-pixel), puis cv2.solvePnPGeneric(coins_mire_local(cote), coins, K, dist, SOLVEPNP_IPPE) : les
deux poses possibles d'un carré, chacune avec son erreur de reprojection, et pour chacune la pose du robot dans la
carte (atelier.lieu.mires.pose_robot_depuis_mire). La logique (logique.py) choisit la bonne et fait la médiane.

  decoder_jpeg(octets) → image en niveaux de gris (numpy), ou None
  voir_mire(image, mire, camera, K=None, dist=None) → None (mire pas vue) ou
      {candidats: [((x, y, theta), erreur_px), …] (la meilleure d'abord), coherences: pour chaque candidat,
       {z_m, inclinaison_deg, tangage_deg} (atelier.lieu.mires.coherence_mire : ce qui trahit de mauvais réglages
       de la caméra ou une feuille à la mauvaise taille), cote_px, distance_m, marqueurs: 1,
       numeros: les numéros vus dans l'image}
  rendre_vue(pose_robot, mires, camera, fond=190) → l'image (niveaux de gris) que la caméra de la tête verrait des
      mires depuis pose_robot (projection de la feuille imprimée, sans OpenCV ArUco) : essais sans robot.
"""
import numpy as np

from atelier.lieu import mires as M


def _cv2():
    import cv2
    if not hasattr(cv2, "aruco"):
        raise RuntimeError("OpenCV n'a pas le module ArUco : lancez le recalage avec le Python du projet "
                           "(.venv-projet)")
    return cv2


def decoder_jpeg(octets):
    """Image en niveaux de gris d'un JPEG (sensor_msgs/CompressedImage), ou None si illisible."""
    cv2 = _cv2()
    if not octets:
        return None
    return cv2.imdecode(np.frombuffer(bytes(octets), np.uint8), cv2.IMREAD_GRAYSCALE)


def detecter(image):
    """{numéro: coins (4 × 2)} des marqueurs DICT_4X4_50 vus (outils/mire.py, comme g1-mire)."""
    from outils import mire as outil_mire
    return outil_mire.detecter(image, _cv2())


def voir_mire(image, mire, camera=None, K=None, dist=None):
    """La mire (champ mire d'une salle) dans l'image de la caméra de la tête : None si son numéro n'est pas vu,
    sinon les deux poses du robot possibles (solvePnP IPPE), la meilleure d'abord."""
    cv2 = _cv2()
    if image is None:
        return None
    m = M.mire_complete(mire)
    camera = camera or M.camera_tete()
    vus = detecter(image)
    numero = int(m["numero"])
    if numero not in vus:
        return None
    coins = np.asarray(vus[numero], dtype=np.float64).reshape(4, 2)
    if K is None:
        h, w = image.shape[:2]
        c = dict(camera, largeur=w, hauteur=h) if (w, h) != (camera["largeur"], camera["hauteur"]) else camera
        K = M.intrinseques(c)
    dist = np.zeros(5) if dist is None else np.asarray(dist, dtype=np.float64)
    cote_m = float(m["cote_mm"]) / 1000.0
    n, rvecs, tvecs, erreurs = cv2.solvePnPGeneric(M.coins_mire_local(cote_m), coins, K, dist,
                                                   flags=cv2.SOLVEPNP_IPPE)
    if not n:
        return None
    erreurs = np.asarray(erreurs, dtype=np.float64).reshape(-1)
    candidats = []
    coherences = []
    distance = None
    for i in np.argsort(erreurs[:n]):
        R, _ = cv2.Rodrigues(rvecs[i])
        t = np.asarray(tvecs[i], dtype=np.float64).reshape(3)
        if t[2] <= 0:
            continue                      # mire derrière la caméra : solution impossible
        pose = M.pose_robot_depuis_mire(R, t, m, camera)
        candidats.append(((float(pose[0]), float(pose[1]), float(pose[2])), float(erreurs[i])))
        coherences.append(M.coherence_mire(R, t, m, camera))
        if distance is None:
            distance = float(np.linalg.norm(t))
    if not candidats:
        return None
    cote_px = float(np.mean(np.linalg.norm(coins - np.roll(coins, 1, axis=0), axis=1)))
    return {"candidats": candidats, "coherences": coherences, "cote_px": cote_px, "distance_m": distance,
            "marqueurs": 1, "numeros": sorted(vus)}


def rendre_vue(pose_robot, mires, camera=None, fond=190, pixels_par_cellule=40):
    """Image (niveaux de gris, uint8) de ce que la caméra de la tête voit des mires (champs mire) depuis pose_robot :
    chaque feuille (marqueur et sa marge blanche d'une cellule) projetée par son homographie ; une mire dont un
    coin est derrière la caméra, ou trop près d'elle, n'est pas dessinée (la caméra ne la verrait pas entière)."""
    cv2 = _cv2()
    camera = camera or M.camera_tete()
    largeur, hauteur = int(camera["largeur"]), int(camera["hauteur"])
    K = M.intrinseques(camera)
    image = np.full((hauteur, largeur), int(fond), np.uint8)
    for mire in mires:
        m = M.mire_complete(mire)
        R_cm, t_cm = M.mire_dans_camera(pose_robot, m, camera)
        cote, cellule = float(m["cote_mm"]) / 1000.0, float(m["cote_mm"]) / 6000.0
        demi = cote / 2.0 + cellule
        bords = np.array([[-demi, -demi, 0.0], [demi, -demi, 0.0], [demi, demi, 0.0], [-demi, demi, 0.0]])
        points = bords @ R_cm.T + t_cm
        if np.any(points[:, 2] <= 0.08) or float(R_cm[:, 2] @ t_cm) <= 0.0:
            continue                      # derrière la caméra, ou le dos de la feuille
        texture = M.image_marqueur(int(m["numero"]), pixels_par_cellule, 1)
        n = texture.shape[0]
        S = np.array([[8 * cellule / n, 0, -demi], [0, 8 * cellule / n, -demi], [0, 0, 1]])
        H = K @ np.column_stack([R_cm[:, 0], R_cm[:, 1], t_cm]) @ S
        masque = cv2.warpPerspective(np.full_like(texture, 255), H, (largeur, hauteur), flags=cv2.INTER_NEAREST)
        vue = cv2.warpPerspective(texture, H, (largeur, hauteur), flags=cv2.INTER_AREA)
        image = np.where(masque > 0, vue, image).astype(np.uint8)
    return image


__all__ = ["decoder_jpeg", "detecter", "rendre_vue", "voir_mire"]
