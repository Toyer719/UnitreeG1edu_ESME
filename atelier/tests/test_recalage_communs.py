"""Outils des tests du recalage (vague 7, section 14.4 du plan) : agent Recalage.

Monde : le robot, sa caméra de la tête, le guide, le pont et le relais du repérage, simulés à fausse horloge autour
de la logique du recalage (atelier.recalage.logique.Recalage), sans ROS ni OpenCV : les vues de la mire sont
fabriquées par la géométrie du contrat (projeter_mire pour savoir si elle est vue, la vraie pose du robot plus un
petit bruit, et la seconde solution de solvePnP IPPE avec une erreur plus grande).
"""
import copy
import math
import random

from atelier.lieu import mires as M
from atelier.recalage.logique import Recalage, angle, composer, relative

DT = 0.05
# Points d'essai, copiés de lieux/demo (rdc) : b204 et cdi, l'accueil
ACCUEIL = {"id": "accueil", "nom": "Accueil", "etage": "rdc", "pose": {"x": 2.5, "y": 10.0, "theta": 0.0}}
B204 = {"id": "b204", "nom": "Salle B204", "etage": "rdc", "pose": {"x": 21.0, "y": 13.0, "theta": 1.5708}}
CDI = {"id": "cdi", "nom": "CDI", "etage": "rdc", "pose": {"x": 23.0, "y": 7.0, "theta": -1.5708}}


def avec_mire(salle, **champs):
    """Copie d'une salle avec une mire (mire_par_defaut : au sol, 0,8 m devant) modifiée par champs ; un arrêt lié
    recalcule la pose du point (appliquer_arret_lie)."""
    s = copy.deepcopy(salle)
    mire = M.mire_par_defaut(s, [s])
    mire.update(champs)
    s["mire"] = mire
    return M.appliquer_arret_lie(s)


def pose_dict(p):
    return {"x": p[0], "y": p[1], "theta": p[2]}


class Monde:
    """Fausse horloge, robot, caméra, guide, pont et relais du repérage autour de Recalage."""

    def __init__(self, salles, depart, decalage=(0.0, 0.0, 0.0), rapport_lin=1.0, rapport_rot=1.0, glisse_s=0.0,
                 glisse_rot_s=None,
                 relais=True, pont=True, camera=True, modele="simulation", reglages=None, automatique=None,
                 bruit_m=0.003, graine=1):
        self.t = 1000.0
        self.verite = tuple(float(v) for v in depart)
        self.origine_odom = (1.0, -2.0, 0.3)            # le repère odom dans la carte (départ de l'odométrie)
        self.decalage = tuple(decalage)
        self.rapport_lin, self.rapport_rot, self.glisse_s = rapport_lin, rapport_rot, glisse_s
        # le robot tourne encore un peu après l'arrêt (0,4 s mesurées le 10/11, la moitié de la vitesse en moyenne)
        self.glisse_rot_s = glisse_s / 4.0 if glisse_rot_s is None else glisse_rot_s
        self.relais, self.avec_pont, self.camera = relais, pont, camera
        self.hasard = random.Random(graine)
        self.bruit_m = bruit_m
        self.consigne = (0.0, 0.0, 0.0)
        self.t_consigne = None
        self.glisse_jusqua = None
        self.commandes = []                              # (t, vx, vy, wz) publiées par le recalage
        self.arrets = []                                 # instants des vitesses nulles (trois fois chacune)
        self.demandes = []                               # /reperage/demander
        self.etats = []                                  # /recalage/etat publiés à chaque changement
        self.reperage = {"version": 1, "etat": "repere", "repere": True, "demande": "atelier-1"}
        self._reperage_en_cours = None                   # (demande, fin)
        self.guide = {"version": 1, "etat": "arrive", "cible": None, "reste_m": 0.0, "itineraire": []}
        self.pont = {"version": 1, "etat": "pret", "verrou": False, "message": "",
                     "minimums": {"vitesse_min_lin": 0.2, "vitesse_min_rot": 0.3},
                     "mode_robot": {"fsm": 501, "nom": "marche", "en_marche": True,
                                    "modes_marche": [500, 501, 801, 802]}}
        self.pont_muet = False
        self.mires_cachees = False
        self.sans_odometrie = False
        self.rec = Recalage(salles, reglages=reglages, horloge=lambda: self.t, suivre_pont=pont, modele=modele,
                            automatique=automatique, publier_vitesse=self._vitesse, arreter=self._arreter,
                            demander_reperage=self._demander, publier_etat=self.etats.append)
        self.salles = {s["id"]: s for s in salles}
        self._prochaine_image = self.t
        self._publier(True)

    # ------------------------------------------------ ce que publie le recalage

    def _vitesse(self, vx, vy, wz):
        self.commandes.append((self.t, vx, vy, wz))
        self.consigne, self.t_consigne = (vx, vy, wz), self.t
        self.glisse_jusqua = None

    def _arreter(self):
        self.arrets.append(self.t)
        glisse = self.glisse_rot_s if abs(self.consigne[2]) > 1e-9 else self.glisse_s
        if any(abs(v) > 1e-9 for v in self.consigne) and glisse > 0:
            self.glisse_jusqua = self.t + glisse
        else:
            self.consigne = (0.0, 0.0, 0.0)
        self.t_consigne = None

    def _demander(self, d):
        self.demandes.append((self.t, dict(d)))
        if not self.relais:
            return
        self._reperage_en_cours = (d, self.t + 2.0)
        self.reperage = {"version": 1, "etat": "en_cours", "repere": False, "demande": d["id"]}

    # ------------------------------------------------ le monde avance

    def pose_odom(self):
        return relative(self.origine_odom, self.verite)

    def pose_tf(self):
        x, y, th = self.verite
        return (x + self.decalage[0], y + self.decalage[1], angle(th + self.decalage[2]))

    def vitesse_reelle(self):
        vx, vy, wz = self.consigne
        if self.glisse_jusqua is not None:
            if self.t >= self.glisse_jusqua:
                self.consigne, self.glisse_jusqua = (0.0, 0.0, 0.0), None
                return 0.0, 0.0, 0.0
        elif self.t_consigne is None or self.t - self.t_consigne > 0.3:
            return 0.0, 0.0, 0.0                         # le pont arrête le robot après 0,3 s sans consigne
        if self.avec_pont and self.pont["etat"] not in ("pret", "en_mouvement"):
            return 0.0, 0.0, 0.0
        return vx * self.rapport_lin, vy * self.rapport_lin, wz * self.rapport_rot

    def vue(self):
        """Ce que la vision rendrait : None, ou la pose vraie plus un bruit et la seconde solution d'IPPE ; avec
        camera == "rendue" : la vraie vision (image rendue par projection, JPEG, OpenCV ArUco, solvePnP)."""
        if not self.camera or self.mires_cachees:
            return None
        mire = self.rec.mire_cherchee()
        if mire is None:
            return None
        if self.camera == "rendue":
            import cv2
            from atelier.recalage import vision as V
            image = V.rendre_vue(self.verite, [s["mire"] for s in self.salles.values() if s.get("mire")],
                                 self.rec.camera)
            ok, jpeg = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 80])
            self.images_rendues = getattr(self, "images_rendues", 0) + 1
            return V.voir_mire(V.decoder_jpeg(jpeg.tobytes()), mire, self.rec.camera)
        p = M.projeter_mire(self.verite, mire, self.rec.camera)
        if not p["visible"]:
            return None
        g = self.hasard.gauss
        bonne = (self.verite[0] + g(0, self.bruit_m), self.verite[1] + g(0, self.bruit_m),
                 angle(self.verite[2] + g(0, math.radians(0.2))))
        fausse = (self.verite[0] + 0.4, self.verite[1] - 0.1, angle(self.verite[2] + 0.3))
        return {"candidats": [(bonne, 0.15), (fausse, 1.6)], "cote_px": p["cote_px"], "distance_m": p["distance_m"],
                "marqueurs": 1}

    def _publier(self, tout=False):
        r = self.rec
        if not self.sans_odometrie:
            r.sur_odometrie(*self.pose_odom())
        r.sur_pose_carte(self.pose_tf())
        r.sur_guide_etat(dict(self.guide))
        if self.avec_pont and not self.pont_muet:
            p = dict(self.pont)
            if self._reperage_en_cours is not None and p["etat"] == "pret":
                p["etat"] = "attente_reperage"
            elif p["etat"] == "pret" and self.vitesse_reelle() != (0.0, 0.0, 0.0):
                p["etat"] = "en_mouvement"
            r.sur_pont_etat(p)
        if self.relais:
            r.sur_reperage(dict(self.reperage))

    def avancer(self, duree):
        fin = self.t + duree
        while self.t < fin - 1e-9:
            vx, vy, wz = self.vitesse_reelle()
            c, s = math.cos(self.verite[2]), math.sin(self.verite[2])
            x, y, th = self.verite
            self.verite = (x + (c * vx - s * vy) * DT, y + (s * vx + c * vy) * DT, angle(th + wz * DT))
            self.t += DT
            if self._reperage_en_cours is not None and self.t >= self._reperage_en_cours[1]:
                d, _ = self._reperage_en_cours
                self._reperage_en_cours = None
                if math.hypot(d["x"] - self.verite[0], d["y"] - self.verite[1]) <= 1.0:
                    self.decalage = (0.0, 0.0, 0.0)          # 1804 réussi : relocalisé à la pose annoncée
                    self.reperage = {"version": 1, "etat": "repere", "repere": True, "demande": d["id"]}
                else:
                    self.reperage = {"version": 1, "etat": "echec", "repere": False, "demande": d["id"],
                                     "message": "trop loin"}
            self._publier()
            if self.t >= self._prochaine_image:
                self._prochaine_image = self.t + 0.1
                if self.camera:
                    if self.rec.veut_images():
                        self.rec.sur_vue(self.vue())
                    else:
                        self.rec.sur_image()
            self.rec.pas()

    def jusqua(self, condition, delai):
        """Avance jusqu'à ce que condition() soit vraie (ou delai) ; renvoie la valeur."""
        fin = self.t + delai
        while self.t < fin:
            v = condition()
            if v:
                return v
            self.avancer(DT)
        return condition()

    def fin(self, delai=120.0):
        """Avance jusqu'à la fin du recalage en cours ; renvoie l'état final."""
        self.jusqua(lambda: not self.rec.en_cours, delai)
        return self.rec.etat()

    # ------------------------------------------------ mesures

    def ecart_a(self, pose):
        x, y, th = pose
        return math.hypot(self.verite[0] - x, self.verite[1] - y), abs(math.degrees(angle(self.verite[2] - th)))

    def vitesses_non_nulles(self, depuis=0.0):
        return [c for c in self.commandes if c[0] >= depuis and any(abs(v) > 1e-9 for v in c[1:])]


def arrivee(salle, ecart=(0.0, 0.0, 0.0)):
    """La pose où la navigation a laissé le robot pour la salle (sa pose d'arrivée), décalée dans son repère."""
    a = M.poses_de_la_mire(salle)["arrivee"]
    return composer((a["x"], a["y"], a["theta"]), ecart)


def poser_mires(dossier, changements):
    """Écrit des mires dans salles.yaml d'une copie de lieu (changements : {id: mire ou None}), comme
    PUT …/salles?synchroniser=true (atelier.lieu.principal.ecrire_salles), avec appliquer_arret_lie : le nœud de
    même id suit la pose d'un arrêt lié. Renvoie le rapport de valider_lieu."""
    from atelier import lieu as L
    from atelier.lieu import principal
    salles = [s.vers_dict() for s in L.charger_salles(dossier)]
    for s in salles:
        if s["id"] in changements:
            if changements[s["id"]] is None:
                s.pop("mire", None)
            else:
                s["mire"] = changements[s["id"]]
    salles = [M.appliquer_arret_lie(s) for s in salles]
    principal.ecrire_salles(dossier, [L.Salle.depuis_dict(s) for s in salles], True)
    return L.valider_lieu(dossier)


def mires_du_critere(salles):
    """Les mires des critères 45 et 46 : b204 au sol, libre, 0,8 m devant ; cdi au sol, liée à 0 m (sur la mire) ;
    l'accueil au sol, libre (numéros 0, 1, 2 : le plus petit libre, dans cet ordre)."""
    par_id = {s["id"]: s for s in salles}
    mires = {}
    for ident, champs in (("b204", {}), ("cdi", {"arret": "lie", "distance_m": 0.0}), ("accueil", {})):
        deja = [dict(par_id[i], mire=m) for i, m in mires.items()]
        m = M.mire_par_defaut(par_id[ident], deja)
        m.update(champs)
        mires[ident] = m
    return mires
