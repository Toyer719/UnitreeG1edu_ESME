"""Le recalage sur la mire d'un point, sans ROS (vague 7, section 14.4 du plan) : agent Recalage.

La classe Recalage est la machine à états du nœud « recalage » (noeud.py ne fait que lui passer les messages et
publier ce qu'elle demande). Elle reçoit une horloge (temps mural, fausse dans les tests) et des fonctions à appeler :

  publier_vitesse(vx, vy, wz)   un petit pas en cours (sujet SUJET_VITESSE : l'entrée du contrôle des collisions de
                                Nav2, qui le passe à /cmd_vel), appelée à chaque pas() tant qu'il dure ;
  arreter()                     vitesse nulle trois fois (même sujet), à la fin et à l'annulation d'un recalage qui a
                                fait bouger le robot (jamais hors d'un recalage) ;
  demander_reperage(demande)    /reperage/demander {"id": "recalage-<n>", "x", "y", "theta"} ;
  publier_etat(etat)            /recalage/etat à chaque changement (le nœud le publie aussi 2 fois par seconde) ;
  journal(texte)                le détail technique, pour les journaux (jamais à l'écran).

Entrées (appelées par le nœud) : sur_guide_etat, sur_guide_evenement, sur_aller, sur_stop, sur_pont_etat,
sur_pont_arret, sur_maitre, sur_reperage, sur_odometrie, sur_pose_carte, sur_image, sur_vue, sur_demande ; pas()
toutes les 50 ms. Les vues (sur_vue) viennent de vision.py : pour chaque image traitée, None (la mire du point n'est
pas vue) ou {candidats: [((x, y, theta), erreur_px), …], cote_px, distance_m, marqueurs}, la pose du robot dans la
carte tirée de la mire (les deux solutions de solvePnP IPPE, la meilleure d'abord) ; champ facultatif coherences
(une par candidat : {z_m, inclinaison_deg, tangage_deg}, atelier.lieu.mires.coherence_mire).

Déroulé (états ETATS_RECALAGE de atelier.lieu.recalage) :
  1. observation : robot immobile depuis 0,5 s (odométrie), puis la médiane des poses vues pendant 1 s (5 vues au
     moins) ; mire pas vue : echec mire_absente ; pas d'image : echec camera ;
  2. écart repérage / mire : énorme → refuse ecart_enorme ; à corriger (et relais du repérage présent) →
     correction : /reperage/demander depuis la pose tirée de la mire, attente du repérage, puis nouvelle observation ;
  3. placement : petits pas vers la pose visée, un axe à la fois (prochain_pas de outils/mire.py), robot arrêté et
     nouvelle observation entre deux pas ; arrêt lié trop près d'une mire au sol (ou dos à elle) : d'abord la pose
     d'arrivée, en voyant la mire, puis la fin à l'aveugle avec l'odométrie ;
  4. verification : une dernière observation (ou l'odométrie après la fin à l'aveugle) ; fini avec la précision, ou
     un pas de plus (pas_max, duree_max_s).
Sécurité (règle 12.15) : ARRÊT, verrou, mode hors marche, robot muet, pont absent, pilotage, nouveau trajet ou
demande d'annulation : annule tout de suite (vitesse nulle), et le recalage ne reprend jamais seul ; après un ARRÊT,
un verrou ou un mode hors marche, le robot ne repart pas seul non plus (le guide et le pont) ; après toute autre
fin, la visite continue comme sans mire (décision D). Mire pas vue, écart énorme, réglages de la caméra qui ne
collent pas à ce qui est vu (hauteur ou inclinaison résiduelles), robot sans position sur la carte : le recalage ne
fait rien bouger ; jamais à moins de DISTANCE_MIRE_MIN_M d'une mire murale (le pas prévu compte une fois de plus le
glissement, et un pas en cours est coupé si l'odométrie montre que la limite approche) ; jamais plus de
DEPLACEMENT_MAX_M en tout ; jamais à l'aveugle vers une mire murale ; « Recaler maintenant » seulement robot repéré,
à DISTANCE_MANUELLE_MAX_M au plus du point ; deux pas de suite sans effet (le contrôle des collisions retient le
robot, ou il ne répond pas) : echec obstacle.
"""
import math
import time
from datetime import datetime

from atelier.lieu import mires as M
from atelier.lieu import recalage as R

# États du guide où le recalage peut se faire (robot arrivé ou au repos)
ETATS_GUIDE_ARRETE = ("arrive", "attente")
DELAI_GUIDE_PERIME_S = 2.0          # /guide/etat plus vieux : on ne sait pas si un trajet est en cours
DELAI_PONT_PERIME_S = 2.0           # /pont/etat plus vieux : le pont ne répond plus
DELAI_RELAIS_S = 2.0                # /reperage/etat plus vieux : pas de relais du repérage (simulation)
DELAI_IMAGE_S = 1.0                 # la dernière image de la caméra de la tête a moins de 1 s
DELAI_ODOMETRIE_S = 1.0
ATTENTE_DECLENCHEMENT_S = 3.0       # un événement d'arrivée attend que /guide/etat dise « arrivé »
ATTENTE_IMMOBILE_MAX_S = 4.0        # le robot doit s'arrêter dans ce délai (sinon refuse bouge)
OBSERVATION_MAX_S = 3.0             # au-delà de 1 s, on attend encore les 5 vues jusque-là
ATTENTE_TF_APRES_CORRECTION_S = 1.0  # la nouvelle correction map → odom arrive avec la relocalisation suivante
FENETRE_VITESSE_S = 0.3             # vitesse du robot mesurée sur ce temps (odométrie)
ERREUR_VUE_MAX_PX = 3.0             # vue rejetée au-delà (côté de la mire mal mesuré, reflet…)
DISTANCE_VUE_MAX_M = 3.5            # mire vue de plus loin : trop imprécis
DISPERSION_MAX_M = 0.10             # vues trop dispersées pendant l'observation : le robot bougeait
# La fin à l'aveugle (corrections après la revue, 14.14) : sa limite se calcule sur ce qui reste vraiment à faire à la
# dernière vue de la mire (chemin restant + MARGE_AVEUGLE_M), car Nav2 arrive à 0,2 m près et le plus petit pas du vrai
# robot fait 0,2 m : approche_aveugle(mire) + 0,10 m fixe faisait échouer une arrivée sur quatre. Le chemin restant ne
# dépasse jamais approche_aveugle(mire) + MARGE_AVEUGLE_MAX_M (sinon : echec, rien ne bouge à l'aveugle).
MARGE_AVEUGLE_M = 0.10
MARGE_AVEUGLE_MAX_M = 0.45          # tolérance d'arrivée de Nav2 (0,2 m) + un pas minimal du vrai robot (0,2 m)
ECART_LAISSE_A_L_AVEUGLE_M = 0.35    # écart à la pose d'arrivée laissé à la fin à l'aveugle (mire au sol)
# Cohérence de la vue (14.14) : avec des réglages justes, le robot tiré de la mire est au sol et droit. Au-delà :
# rien n'est corrigé ni déplacé (une caméra inclinée de 5° de trop fausse la pose de 10 cm). Bruit mesuré sur des
# images rendues, de 0,8 à 2 m : 1,2° et 2,6 cm au plus.
COHERENCE_Z_MAX_M = 0.05
COHERENCE_INCLINAISON_MAX_DEG = 3.0
# Un pas « sans effet » : moins de PART_PAS_NUL du parcours prévu (le contrôle des collisions de Nav2 l'a retenu, ou
# le robot n'a pas répondu) ; PAS_NULS_MAX de suite : echec obstacle
PART_PAS_NUL = 0.2
PAS_NULS_MAX = 2
# Modèle des pas (vitesses demandées, atteintes, glissement après le dernier ordre) : « robot », d'après les mesures
# du 10/11 en marche (0,15 m/s demandés → 0,114 atteints ; 0,3 rad/s → 0,2 ; 11 à 22 cm de glissement), à
# remesurer en course ; « simulation » : le robot proxy de Gazebo (faux G1 compris) fait exactement ce qu'on demande.
# Les vitesses demandées montent au minimum du pont (/pont/etat, minimums) ; la vitesse atteinte s'ajuste à chaque
# pas d'après l'odométrie (MODELES_PAS : rapports à la vitesse demandée).
MODELES_PAS = {
    "robot": {"vitesse_lin": 0.15, "vitesse_rot": 0.30, "rapport_lin": 0.76, "rapport_rot": 0.67,
              "glisse_lin": 0.15, "glisse_rot": 0.03},
    "simulation": {"vitesse_lin": 0.15, "vitesse_rot": 0.30, "rapport_lin": 1.0, "rapport_rot": 1.0,
                   "glisse_lin": 0.01, "glisse_rot": 0.0},
}
DUREE_PAS_APPRISE_MIN_S = 0.6       # un pas plus long apprend la vitesse atteinte ; un plus court, le glissement
GLISSE_MAX = (0.30, 0.15)           # glissement appris au plus : 0,30 m, 0,15 rad
PART_UTILE = 0.8                    # un pas doit laisser moins de 0,8 fois l'écart (sinon il n'est pas fait)
MESSAGE_ANNULE_DEMANDE = R.MESSAGES_RECALAGE["demande"]
MESSAGE_SANS_POSITION = ("Le robot n'a pas de position sur la carte : pas de recalage (il ne se fait que robot "
                         "repéré). Repérez le robot (Repérer), puis recommencez.")
MESSAGE_TROP_LOIN = ("Le robot est à {distance} m de « {nom} » : approchez-le ({max} m au plus), puis « Recaler "
                     "maintenant ».")
MESSAGE_REPERAGE_PERDU = ("Le robot n'a plus de position sur la carte : il ne se replace pas, la visite continue sans "
                          "recalage.")
MESSAGE_REGLAGES_INCLINAISON = ("La mire n'est pas vue comme prévu : d'après elle, la caméra de la tête penche de "
                                "{mesure}° vers le bas, pas de {reglage}° comme dans les réglages. On continue sans "
                                "recalage ; corrigez l'inclinaison de la caméra (Réglages du robot).")
MESSAGE_REGLAGES_HAUTEUR = ("La mire n'est pas vue comme prévu : elle paraît {ecart} cm trop {sens}. On continue sans "
                            "recalage ; vérifiez qu'elle est imprimée à 100 % (côté du carré noir), la hauteur de la "
                            "caméra de la tête (Réglages du robot){mur}.")
MESSAGE_AUCUN_POINT = ("Aucun point avec une mire à moins de {distance} m du robot : rien à recaler. Choisissez le "
                       "point, ou approchez le robot.")
MESSAGE_POINT_INCONNU = "Le point « {salle} » n'existe pas à cet étage : rien à recaler."
MESSAGE_GUIDE_EN_ROUTE = "Le robot est en route : le recalage ne se fait qu'une fois arrivé."
MESSAGE_GUIDE_ECHEC = ("Le dernier trajet a échoué : le recalage ne se fait que robot arrivé ou au repos (« Y aller », "
                       "puis « Recaler maintenant »).")
MESSAGE_GUIDE_MUET = "Le guide ne répond pas : recalage refusé (on ne sait pas si un trajet est en cours)."
MESSAGE_SANS_ODOMETRIE = "Pas d'odométrie du robot : recalage refusé (il ne se fait que robot arrêté)."
MESSAGE_DEPLACEMENT_MAX = ("Le recalage déplacerait le robot de plus de {max} m : il s'arrête là, la visite "
                           "continue.")
MESSAGE_AVEUGLE_MAX = ("La fin à l'aveugle dépasserait {max} m : le recalage s'arrête là, la visite continue.")
MESSAGE_AVEUGLE_LOIN = ("Le robot est trop loin de sa place pour finir sans voir la mire ({chemin} m, {max} m au "
                        "plus) : le recalage s'arrête là, la visite continue.")
MESSAGE_AVEUGLE_MUR = ("Le robot ne s'approche jamais d'une mire murale sans la voir : pas de recalage à ce point. "
                       "Augmentez la distance d'arrêt (0,8 m au moins dos à une mire murale), ou choisissez « face à "
                       "la mire » (Placer › Mire ArUco).")
MESSAGE_MIRE_PERDUE = ("La mire n'est plus vue pendant le placement : le recalage s'arrête là, la visite continue. "
                       "Vérifiez qu'elle n'est pas cachée.")
MESSAGE_FINI_AU_MIEUX = ("Recalé au mieux : le robot est à {precision_cm} cm de sa place (un pas de plus irait trop "
                         "loin).")
MESSAGE_REPOS = "Le robot se recale en arrivant à un point qui a une mire."
MESSAGE_REPOS_MANUEL = "Recalage automatique désactivé : « Recaler maintenant » pour le faire à la main."


# ---------------------------------------------------------------- petits outils de géométrie (poses au sol)

def angle(a):
    """Angle ramené dans ]-π, π]."""
    a = math.atan2(math.sin(a), math.cos(a))
    return math.pi if a == -math.pi else a


def composer(a, b):
    """a ∘ b : la pose b, donnée dans le repère de la pose a."""
    c, s = math.cos(a[2]), math.sin(a[2])
    return (a[0] + c * b[0] - s * b[1], a[1] + s * b[0] + c * b[1], angle(a[2] + b[2]))


def inverser(a):
    c, s = math.cos(a[2]), math.sin(a[2])
    return (-c * a[0] - s * a[1], s * a[0] - c * a[1], angle(-a[2]))


def relative(depuis, vers):
    """La pose « vers » dans le repère de la pose « depuis » (x devant, y à gauche)."""
    return composer(inverser(depuis), vers)


def mediane(valeurs):
    v = sorted(valeurs)
    n = len(v)
    if not n:
        raise ValueError("médiane d'une liste vide")
    return v[n // 2] if n % 2 else 0.5 * (v[n // 2 - 1] + v[n // 2])


def mediane_poses(poses):
    """Médiane de poses (x, y, theta) : x et y séparément, l'angle par ses sinus et cosinus."""
    return (mediane([p[0] for p in poses]), mediane([p[1] for p in poses]),
            math.atan2(mediane([math.sin(p[2]) for p in poses]), mediane([math.cos(p[2]) for p in poses])))


def dispersion(poses, centre):
    """Plus grande distance (m) d'une pose au centre."""
    return max(math.hypot(p[0] - centre[0], p[1] - centre[1]) for p in poses) if poses else 0.0


def situation(pose_robot, cible):
    """La cible dans le repère du robot, au format de prochain_pas (outils/mire.py)."""
    r = relative(pose_robot, cible)
    return {"cible_x": r[0], "cible_y": r[1], "cible_angle": r[2]}


def choisir_candidat(candidats, reference=None):
    """La pose retenue parmi les solutions de solvePnP IPPE [(pose, erreur_px), …] (la meilleure d'abord) : la plus
    faible erreur ; si la seconde est proche (moins d'un facteur 2), celle qui est la plus proche du repérage
    (reference : pose TF map → base_link), quand on l'a."""
    if not candidats:
        return None
    tries = sorted(candidats, key=lambda c: c[1])
    meilleure = tries[0]
    if reference is None or len(tries) < 2 or tries[1][1] >= 2.0 * max(meilleure[1], 1e-6):
        return meilleure
    return min(tries[:2], key=lambda c: math.hypot(c[0][0] - reference[0], c[0][1] - reference[1])
               + 0.5 * abs(angle(c[0][2] - reference[2])))


def maintenant_iso():
    return datetime.now().astimezone().isoformat(timespec="seconds")


# ---------------------------------------------------------------- le modèle des pas

class ModelePas:
    """Vitesses demandées, vitesses atteintes et glissement, pour la durée des pas (prochain_pas de outils/mire.py).
    La vitesse atteinte s'ajuste après chaque pas assez long, d'après le déplacement mesuré par l'odométrie."""

    def __init__(self, nom="robot"):
        if nom not in MODELES_PAS:
            raise ValueError(f"modèle de pas inconnu : {nom} ({', '.join(MODELES_PAS)})")
        self.nom = nom
        d = MODELES_PAS[nom]
        self.vitesse_lin, self.vitesse_rot = d["vitesse_lin"], d["vitesse_rot"]
        self.rapport_lin, self.rapport_rot = d["rapport_lin"], d["rapport_rot"]
        self.glisse_lin, self.glisse_rot = d["glisse_lin"], d["glisse_rot"]

    def monter_aux_minimums(self, minimums):
        """Vitesses demandées au moins les minimums du pont (sinon il les monte lui-même, et les pas s'allongent)."""
        m = minimums or {}
        lin, rot = float(m.get("vitesse_min_lin") or 0.0), float(m.get("vitesse_min_rot") or 0.0)
        self.vitesse_lin = max(MODELES_PAS[self.nom]["vitesse_lin"], lin)
        self.vitesse_rot = max(MODELES_PAS[self.nom]["vitesse_rot"], rot)

    @property
    def atteinte_lin(self):
        return self.vitesse_lin * self.rapport_lin

    @property
    def atteinte_rot(self):
        return self.vitesse_rot * self.rapport_rot

    def parcours_prevu(self, pas):
        """Distance (m) ou angle (rad) que le pas fera, glissement compris."""
        if pas["quoi"] == "tourner":
            return self.atteinte_rot * pas["duree"] + self.glisse_rot
        return self.atteinte_lin * pas["duree"] + self.glisse_lin

    def apprendre(self, pas, mesure):
        """Ajuste le modèle après un pas : mesure = distance (m) ou angle (rad) faits, glissement compris. Un pas assez
        long (DUREE_PAS_APPRISE_MIN_S) apprend la vitesse atteinte, un pas court le glissement (le reste de ce qu'il a
        fait). Renvoie ("rapport" ou "glisse", nouvelle valeur), ou None si la mesure manque."""
        if mesure is None or pas["duree"] <= 0:
            return None
        tourner = pas["quoi"] == "tourner"
        vitesse = self.vitesse_rot if tourner else self.vitesse_lin
        if pas["duree"] >= DUREE_PAS_APPRISE_MIN_S:
            glisse = self.glisse_rot if tourner else self.glisse_lin
            rapport = min(1.3, max(0.3, (abs(mesure) - glisse) / pas["duree"] / vitesse))
            if tourner:
                self.rapport_rot = 0.5 * self.rapport_rot + 0.5 * rapport
                return "rapport", self.rapport_rot
            self.rapport_lin = 0.5 * self.rapport_lin + 0.5 * rapport
            return "rapport", self.rapport_lin
        atteinte = self.atteinte_rot if tourner else self.atteinte_lin
        glisse = min(GLISSE_MAX[1 if tourner else 0], max(0.0, abs(mesure) - atteinte * pas["duree"]))
        if tourner:
            self.glisse_rot = 0.5 * self.glisse_rot + 0.5 * glisse
            return "glisse", self.glisse_rot
        self.glisse_lin = 0.5 * self.glisse_lin + 0.5 * glisse
        return "glisse", self.glisse_lin


def prochain_pas(s, tolerance_m, tolerance_rad, modele):
    """Le pas suivant (outils/mire.py, celui de g1-mire aller) : None si arrivé, sinon {quoi, vx, vy, wz, duree,
    ecart} ; un seul axe à la fois, d'abord l'orientation ; durée de 0,3 à 3 s."""
    from outils import mire as outil_mire
    pas = outil_mire.prochain_pas(s, tolerance_m, tolerance_rad, vitesse_lin=modele.vitesse_lin,
                                  vitesse_rot=modele.vitesse_rot, atteinte_lin=modele.atteinte_lin,
                                  atteinte_rot=modele.atteinte_rot, glisse_lin=modele.glisse_lin)
    if pas is None:
        return None
    if pas["quoi"] == "tourner":
        # outils/mire.py ne compte pas le glissement en rotation : la durée le retire (le robot tourne encore un peu)
        pas["duree"] = max(outil_mire.PAS_MIN_S, (abs(pas["ecart"]) - modele.glisse_rot) / modele.atteinte_rot)
    pas["duree"] = min(float(pas["duree"]), R.PAS_MAX_S)
    return pas


def pas_utile(pas, modele):
    """Vrai si le pas rapproche vraiment : ce qu'il reste après lui (glissement compris) est sous 0,8 fois l'écart.
    Le plus petit pas du robot peut aller plus loin que l'écart (vrai robot : 11 à 22 cm de glissement le 10/11) : ce
    pas-là n'est jamais fait, il ferait osciller le robot."""
    reste = abs(abs(pas["ecart"]) - modele.parcours_prevu(pas))
    return reste < PART_UTILE * abs(pas["ecart"])


def choisir_pas(s, tolerance_m, tolerance_rad, modele):
    """Le pas suivant (prochain_pas) s'il est utile ; sinon, cet axe est laissé tel quel et on regarde les autres
    (orientation, puis x et y). None : arrivé, ou plus aucun pas utile (le mieux que le robot puisse faire)."""
    s = dict(s)
    for _ in range(3):
        pas = prochain_pas(s, tolerance_m, tolerance_rad, modele)
        if pas is None or pas_utile(pas, modele):
            return pas
        if pas["quoi"] == "tourner":
            s["cible_angle"] = 0.0
        elif pas["quoi"] == "decaler":
            s["cible_y"] = 0.0
        else:
            s["cible_x"] = 0.0
    return None


def deplacement_du_pas(pas, modele):
    """(dx, dy, dtheta) prévus dans le repère du robot au début du pas."""
    d = modele.parcours_prevu(pas)
    if pas["quoi"] == "tourner":
        return 0.0, 0.0, math.copysign(d, pas["wz"])
    if pas["quoi"] == "decaler":
        return 0.0, math.copysign(d, pas["vy"]), 0.0
    return math.copysign(d, pas["vx"]), 0.0, 0.0


# ---------------------------------------------------------------- la machine à états

class Recalage:
    """Le recalage du robot sur les mires des points d'un étage (voir le texte du module)."""

    def __init__(self, salles, reglages=None, camera=None, horloge=time.monotonic, suivre_pont=True,
                 modele="robot", automatique=None, publier_vitesse=None, arreter=None, demander_reperage=None,
                 publier_etat=None, journal=None, heure=maintenant_iso):
        self.horloge = horloge
        self.reglages = R.reglages_recalage({"recalage": reglages} if reglages is not None else None)
        if automatique is not None:
            self.reglages["automatique"] = bool(automatique)
        self.camera = camera or M.camera_tete()
        self.suivre_pont = bool(suivre_pont)
        self.modele = ModelePas(modele)
        self._sortie_vitesse = publier_vitesse or (lambda vx, vy, wz: None)
        self._sortie_arret = arreter or (lambda: None)
        # /cmd_vel publiés par le recalage (champ cmd_vel de l'état : le témoin des critères 45 et 46)
        self.cmd_vel_publies = 0
        self.cmd_vel_non_nuls = 0
        self._t_cmd_vel = None
        self._demander_reperage = demander_reperage or (lambda d: None)
        self._publier_etat = publier_etat
        self.journal = journal or (lambda texte: None)
        self.heure = heure
        self.salles = {}
        self.changer_salles(salles)
        # entrées
        self._guide = None               # (dernier /guide/etat, instant)
        self._pont = None                # (dernier /pont/etat, instant)
        self._verrou = False             # dernier /pont/arret
        self._maitre = "guide"
        self._reperage = None            # (dernier /reperage/etat, instant)
        self._odometrie = []             # [(instant, (x, y, theta))] des dernières secondes (repère odom)
        self._pose_carte = None          # (pose TF map → base_link, instant)
        self._image = None               # instant de la dernière image de la caméra de la tête
        self._derniere_vue = None        # (vue retenue {pose, cote_px, distance_m, marqueurs, erreur_px}, instant)
        self._en_attente = None          # (salle, déclencheur, instant) : un événement qui attend /guide/etat
        self._numero_demande = 0
        self.dernier = None              # le dernier recalage terminé (champ dernier de l'état)
        self.recalages = 0
        self._repos()

    # ------------------------------------------------------------ sorties

    def _publier_vitesse(self, vx, vy, wz):
        self.cmd_vel_publies += 1
        if any(abs(v) > 1e-9 for v in (vx, vy, wz)):
            self.cmd_vel_non_nuls += 1
        self._t_cmd_vel = self.horloge()
        self._sortie_vitesse(vx, vy, wz)

    def _arreter(self):
        """Vitesse nulle trois fois (le nœud les publie)."""
        self.cmd_vel_publies += 3
        self._t_cmd_vel = self.horloge()
        self._sortie_arret()

    # ------------------------------------------------------------ salles

    def changer_salles(self, salles):
        """Les points de l'étage (dicts de salles.yaml) ; un recalage en cours garde les siens."""
        self.salles = {s["id"]: s for s in (salles or [])}

    def points_a_mire(self):
        return [s for s in self.salles.values() if s.get("mire") is not None]

    # ------------------------------------------------------------ état

    def _repos(self):
        self.etat_courant = "repos"
        self._depuis = self.horloge()
        self.salle = None
        self.mire = None
        self.declencheur = None
        self.probleme = None
        self.message = MESSAGE_REPOS if self.reglages["automatique"] else MESSAGE_REPOS_MANUEL
        self.ecart = None
        self.reperage_corrige = None
        self.precision = None
        self.cible = None
        self.pas_faits = 0
        self.aveugle_m = 0.0
        self._sous = None
        self._a_bouge = False
        self._pas = None
        self._pas_fini = None
        self._collecte = None
        self._debut = self._depuis
        self._aveugle_prevu = False
        self._cible_vue = None
        self._cible_odom = None
        self._odom_aveugle = None
        self._aveugle_max = 0.0
        self._correction_faite = False
        self._deplacement = 0.0
        self._phase = "vue"
        self._derniere_observation = None
        self._etapes_aveugle = []        # poses (odométrie) à atteindre l'une après l'autre sans voir la mire
        self._cible_finale_odom = None   # la pose visée (odométrie) : la précision finale se mesure contre elle
        self._pas_nuls = 0               # pas de suite qui n'ont rien fait (contrôle des collisions, robot muet)

    @property
    def en_cours(self):
        return self.etat_courant in R.ETATS_EN_COURS

    def etat(self):
        """Le message de /recalage/etat (schéma etat_recalage)."""
        maintenant = self.horloge()
        vue = None
        if self._derniere_vue is not None and self.etat_courant != "repos":
            v, t = self._derniere_vue
            vue = {"marqueurs": int(v["marqueurs"]), "cote_px": round(float(v["cote_px"]), 1),
                   "distance_m": round(float(v["distance_m"]), 2), "age_s": round(max(0.0, maintenant - t), 1)}
        cible = None
        if self.cible is not None:
            cible = {"x": round(self.cible[0], 3), "y": round(self.cible[1], 3),
                     "theta": round(angle(self.cible[2]), 4)}
        return {"version": 1, "etat": self.etat_courant, "depuis_s": round(max(0.0, maintenant - self._depuis), 1),
                "automatique": bool(self.reglages["automatique"]), "salle": self.salle["id"] if self.salle else None,
                "nom": self.salle.get("nom") if self.salle else None,
                "numero": int(self.mire["numero"]) if self.mire else None, "declencheur": self.declencheur,
                "message": self.message, "probleme": self.probleme, "ecart": self.ecart,
                "reperage_corrige": self.reperage_corrige, "precision": self.precision, "cible": cible,
                "pas": int(self.pas_faits), "aveugle_m": round(self.aveugle_m, 2), "mire_vue": vue,
                "dernier": self.dernier, "temps": self.heure(),
                # en plus du schéma : les /cmd_vel publiés depuis le lancement du nœud (le témoin des critères)
                "cmd_vel": {"publies": self.cmd_vel_publies, "non_nuls": self.cmd_vel_non_nuls,
                            "age_s": None if self._t_cmd_vel is None else round(max(0.0, maintenant - self._t_cmd_vel),
                                                                                1)}}

    def _changer(self, etat, message=None):
        if etat != self.etat_courant:
            self._depuis = self.horloge()
        self.etat_courant = etat
        if message is not None:
            self.message = message
        self.journal(f"{etat} : {self.message}")
        if self._publier_etat is not None:
            self._publier_etat(self.etat())

    def _nom(self):
        return self.salle.get("nom") or self.salle["id"]

    def _texte(self, modele):
        return modele.format(numero=self.mire["numero"], nom=self._nom())

    # ------------------------------------------------------------ entrées

    def sur_guide_etat(self, d):
        if not isinstance(d, dict):
            return
        self._guide = (d, self.horloge())
        if not self.en_cours:
            return
        etat = d.get("etat")
        if d.get("immobilise"):
            self._annuler(self._probleme_immobilise(d["immobilise"]))
        elif etat not in ETATS_GUIDE_ARRETE:
            self._annuler("guide")

    def sur_guide_evenement(self, d):
        if not isinstance(d, dict):
            return
        code = d.get("code")
        if code in ("arrivee", "retour_arrive"):
            salle = d.get("salle")
            if not self.reglages["automatique"] or salle not in self.salles:
                return
            if self.salles[salle].get("mire") is None:
                return
            if self.en_cours:
                return
            self._en_attente = (salle, "arrivee" if code == "arrivee" else "retour", self.horloge())
            self.journal(f"événement {code} ({salle}) : recalage dès que le guide dit « arrivé »")
            self._essayer_declenchement()
        elif code in ("depart", "retour", "arret", "immobilise", "pilotage"):
            self._en_attente = None

    def sur_aller(self, texte=None):
        """Un nouveau « Y aller » : annulation immédiate (le trajet part normalement)."""
        self._en_attente = None
        if self.en_cours:
            self._annuler("guide")

    def sur_stop(self):
        self._en_attente = None
        if self.en_cours:
            self._annuler("arret")

    def sur_pont_arret(self, actif):
        self._verrou = bool(actif)
        if self._verrou:
            self._en_attente = None
            if self.en_cours:
                self._annuler("verrou")

    def sur_pont_etat(self, d):
        if not isinstance(d, dict):
            return
        self._pont = (d, self.horloge())
        self.modele.monter_aux_minimums(d.get("minimums"))
        if self.en_cours and self.suivre_pont:
            probleme = self._probleme_pont(pendant=True)
            if probleme is not None:
                self.journal(f"pont : état {d.get('etat')} ({d.get('message', '')})")
                self._annuler(probleme)

    def sur_maitre(self, d):
        maitre = d.get("maitre") if isinstance(d, dict) else d
        self._maitre = maitre or "guide"
        if self._maitre != "guide":
            self._en_attente = None
            if self.en_cours:
                self._annuler("pilotage")

    def sur_reperage(self, d):
        if isinstance(d, dict):
            self._reperage = (d, self.horloge())

    def sur_odometrie(self, x, y, theta):
        t = self.horloge()
        self._odometrie.append((t, (float(x), float(y), float(theta))))
        while self._odometrie and self._odometrie[0][0] < t - 5.0:
            self._odometrie.pop(0)

    def sur_pose_carte(self, pose):
        self._pose_carte = None if pose is None else (tuple(float(v) for v in pose), self.horloge())

    def sur_image(self):
        self._image = self.horloge()

    def sur_vue(self, vue):
        """Une image traitée : None (mire pas vue) ou {candidats, cote_px, distance_m, marqueurs}."""
        self.sur_image()
        if vue is None or not self.en_cours:
            return
        reference = self.pose_carte()
        candidats = vue.get("candidats") or []
        choix = choisir_candidat(candidats, reference)
        if choix is None:
            return
        pose, erreur = choix[0], choix[1]
        coherences = vue.get("coherences") or []
        rang = next((i for i, c in enumerate(candidats) if c is choix), None)
        coherence = coherences[rang] if rang is not None and rang < len(coherences) else None
        if erreur > ERREUR_VUE_MAX_PX or float(vue.get("distance_m", 0.0)) > DISTANCE_VUE_MAX_M \
                or float(vue.get("cote_px", 0.0)) < M.COTE_PX_MIN:
            return
        retenue = {"pose": tuple(float(v) for v in pose), "erreur_px": float(erreur),
                   "cote_px": float(vue.get("cote_px", 0.0)), "distance_m": float(vue.get("distance_m", 0.0)),
                   "marqueurs": int(vue.get("marqueurs", 1))}
        self._derniere_vue = (retenue, self.horloge())
        if self._collecte is not None and self._collecte["actif"]:
            self._collecte["vues"].append(retenue["pose"])
            if coherence is not None:
                self._collecte["coherences"].append(coherence)

    def sur_demande(self, d):
        """/recalage/demande : recaler (« Recaler maintenant ») ou annuler."""
        if not isinstance(d, dict):
            return
        action = d.get("action")
        self.journal(f"demande {d.get('id')} : {action} {d.get('salle') or ''}".strip())
        if action == "annuler":
            # « Annuler » n'est pas l'ARRÊT : le robot ne se replace plus, mais la visite continue (décision D2)
            self._en_attente = None
            if self.en_cours:
                self._annuler("demande")
            return
        if action != "recaler":
            return
        if self.en_cours:
            self.journal("« Recaler maintenant » ignoré : un recalage est déjà en cours")
            return
        salle = d.get("salle")
        if salle:
            if salle not in self.salles:
                self._refuser_sans_salle("sans_mire", MESSAGE_POINT_INCONNU.format(salle=salle))
                return
            # un point nommé n'est recalé que robot repéré et près de ce point (la même limite que sans nom) : la
            # demande peut venir d'un autre onglet ou d'un écran en retard (14.14)
            refus = self._refus_manuel(salle)
            if refus is not None:
                self._refuser_sans_salle("loin", refus, salle)
                return
        else:
            salle = self._point_le_plus_proche()
            if salle is None:
                self._refuser_sans_salle("sans_mire", MESSAGE_AUCUN_POINT.format(
                    distance=f"{R.DISTANCE_MANUELLE_MAX_M:g}".replace(".", ",")))
                return
        self._demarrer(salle, "manuel")

    # ------------------------------------------------------------ lectures

    def pose_carte(self):
        if self._pose_carte is None or self.horloge() - self._pose_carte[1] > 1.0:
            return None
        return self._pose_carte[0]

    def pose_odometrie(self):
        if not self._odometrie or self.horloge() - self._odometrie[-1][0] > DELAI_ODOMETRIE_S:
            return None
        return self._odometrie[-1][1]

    def vitesse(self):
        """(vitesse linéaire m/s, rotation rad/s) d'après l'odométrie des FENETRE_VITESSE_S dernières, ou None."""
        t = self.horloge()
        points = [p for p in self._odometrie if p[0] >= t - FENETRE_VITESSE_S - 0.05]
        if not points or t - points[-1][0] > DELAI_ODOMETRIE_S:
            return None
        if len(points) < 2 or points[-1][0] - points[0][0] < 0.1:
            return 0.0, 0.0
        (t0, a), (t1, b) = points[0], points[-1]
        dt = t1 - t0
        return math.hypot(b[0] - a[0], b[1] - a[1]) / dt, abs(angle(b[2] - a[2])) / dt

    def immobile(self):
        v = self.vitesse()
        return v is not None and v[0] < R.VITESSE_IMMOBILE and v[1] < R.VITESSE_IMMOBILE

    def veut_images(self):
        """Vrai quand le nœud doit traiter les images (une observation en cours)."""
        return self.en_cours and self._collecte is not None

    def mire_cherchee(self):
        return self.mire if self.en_cours else None

    def guide_frais(self):
        if self._guide is None or self.horloge() - self._guide[1] > DELAI_GUIDE_PERIME_S:
            return None
        return self._guide[0]

    def pont_frais(self):
        if self._pont is None or self.horloge() - self._pont[1] > DELAI_PONT_PERIME_S:
            return None
        return self._pont[0]

    def relais_present(self):
        return self._reperage is not None and self.horloge() - self._reperage[1] <= DELAI_RELAIS_S

    # ------------------------------------------------------------ problèmes

    @staticmethod
    def _probleme_immobilise(raison):
        return {"verrou": "verrou", "pas_en_marche": "pas_en_marche", "robot_muet": "robot_muet",
                "pont_absent": "pont"}.get(raison, "pont")

    def _probleme_pont(self, pendant=False):
        """Le problème qui empêche (ou arrête) le recalage côté pont, ou None. pendant : pendant une correction du
        repérage, le pont attend le repérage (attente_reperage) : ce n'est pas un problème."""
        if self._verrou:
            return "verrou"
        if not self.suivre_pont:
            return None
        p = self.pont_frais()
        if p is None:
            return "pont"
        etat = p.get("etat")
        if p.get("verrou") or etat == "arret_verrouille":
            return "verrou"
        if etat == "pas_en_marche":
            return "pas_en_marche"
        mode = p.get("mode_robot") or {}
        if mode.get("fsm") is not None and mode.get("modes_marche") and int(mode["fsm"]) not in mode["modes_marche"]:
            return "pas_en_marche"
        if etat == "robot_muet":
            return "robot_muet"
        if etat == "pilotage":
            return "pilotage"
        if etat == "arret":
            return "arret"
        # en_mouvement : le pont envoie encore une consigne (la fin d'un trajet, ou nos pas) ; au départ, l'attente du
        # robot immobile (0,5 s, odométrie) dira s'il bouge vraiment (sinon refuse bouge)
        if etat == "attente_reperage" and pendant and self.etat_courant == "correction":
            return None
        if etat not in ("pret", "en_mouvement"):
            return "pont"
        return None

    def _probleme_avant(self):
        """Les conditions d'avant le recalage (sinon il n'a pas lieu, rien ne bouge)."""
        g = self.guide_frais()
        if g is None:
            return "guide", MESSAGE_GUIDE_MUET
        if g.get("immobilise"):
            return self._probleme_immobilise(g["immobilise"]), None
        if g.get("etat") not in ETATS_GUIDE_ARRETE:
            return "guide", MESSAGE_GUIDE_ECHEC if g.get("etat") == "echec" else MESSAGE_GUIDE_EN_ROUTE
        if self._maitre != "guide":
            return "pilotage", None
        probleme = self._probleme_pont()
        if probleme is not None:
            p = self.pont_frais() or {}
            self.journal(f"pont pas prêt ({probleme}) : état {p.get('etat')}, verrou {p.get('verrou')}, mode "
                         f"{(p.get('mode_robot') or {}).get('fsm')}")
            return probleme, None
        return None, None

    # ------------------------------------------------------------ déclenchement

    def _point_le_plus_proche(self):
        pose = self.pose_carte()
        if pose is None:
            return None
        meilleur, distance = None, R.DISTANCE_MANUELLE_MAX_M
        for s in self.points_a_mire():
            a = M.poses_de_la_mire(s)["arrivee"]
            d = math.hypot(a["x"] - pose[0], a["y"] - pose[1])
            if d <= distance:
                meilleur, distance = s["id"], d
        return meilleur

    def _essayer_declenchement(self):
        if self._en_attente is None:
            return
        salle, declencheur, t = self._en_attente
        if self.horloge() - t > ATTENTE_DECLENCHEMENT_S:
            self.journal(f"recalage de {salle} abandonné : le guide ne dit pas « arrivé »")
            self._en_attente = None
            return
        g = self.guide_frais()
        if g is None or g.get("etat") not in ETATS_GUIDE_ARRETE:
            return
        self._en_attente = None
        self._demarrer(salle, declencheur)

    def _refus_manuel(self, salle_id):
        """La raison (phrase) de refuser « Recaler maintenant » pour ce point : robot sans position sur la carte, ou
        à plus de DISTANCE_MANUELLE_MAX_M de la pose d'arrivée du point ; None si la demande est bonne."""
        s = self.salles[salle_id]
        if s.get("mire") is None:
            return None                         # dit ensuite par _demarrer : sans_mire
        pose = self.pose_carte()
        if pose is None:
            return MESSAGE_SANS_POSITION
        a = M.poses_de_la_mire(s)["arrivee"]
        distance = math.hypot(a["x"] - pose[0], a["y"] - pose[1])
        if distance > R.DISTANCE_MANUELLE_MAX_M:
            return MESSAGE_TROP_LOIN.format(distance=f"{distance:.1f}".replace(".", ","), nom=s.get("nom") or s["id"],
                                            max=f"{R.DISTANCE_MANUELLE_MAX_M:g}".replace(".", ","))
        return None

    def _refuser_sans_salle(self, probleme, message, salle_id=None):
        """Un refus d'avant le départ (rien n'a commencé) ; salle_id : le point demandé, s'il existe."""
        self._repos()
        self.declencheur = "manuel"
        if salle_id is not None:
            self.salle = dict(self.salles[salle_id])
            brute = M.mire_de(self.salle)
            self.mire = M.mire_complete(brute) if brute is not None else None
        self._finir(probleme, message)

    def _demarrer(self, salle_id, declencheur):
        """Un nouveau recalage du point salle_id (déclencheur arrivee, retour ou manuel)."""
        self._repos()
        self.recalages += 1
        self.salle = dict(self.salles[salle_id])
        self.declencheur = declencheur
        self._debut = self.horloge()
        brute = M.mire_de(self.salle)
        if brute is None:
            self._finir("sans_mire")
            return
        self.mire = M.mire_complete(brute)
        self.cible = M.pose_cible(self.salle)
        poses = M.poses_de_la_mire(self.salle)
        arrivee = (poses["arrivee"]["x"], poses["arrivee"]["y"], poses["arrivee"]["theta"])
        # arrêt lié qui finit ailleurs que sa pose d'arrivée : on se place d'abord à l'arrivée, en voyant la mire,
        # puis la fin à l'aveugle (approche_aveugle)
        self._aveugle_prevu = (poses["aveugle_m"] > 1e-3
                               or math.hypot(arrivee[0] - self.cible[0], arrivee[1] - self.cible[1]) > 1e-3
                               or abs(angle(arrivee[2] - self.cible[2])) > 1e-3)
        self._cible_vue = arrivee if self._aveugle_prevu else self.cible
        self._aveugle_max = M.approche_aveugle(self.mire) + MARGE_AVEUGLE_M     # recalculé à la dernière vue
        self._derniere_vue = None
        self.journal(f"recalage {self.recalages} : {self.salle['id']} (mire n° {self.mire['numero']}, "
                     f"{self.mire['montage']}, arrêt {self.mire['arret']}), déclencheur {declencheur}, cible "
                     f"{self.cible}, d'abord {self._cible_vue}" + (", puis à l'aveugle" if self._aveugle_prevu else ""))
        probleme, message = self._probleme_avant()
        if probleme is not None:
            self._finir(probleme, message)
            return
        if self.mire["montage"] == "mur" and M.approche_aveugle(self.mire) > 1e-3:
            # un arrêt qui demanderait d'avancer vers le mur sans voir la mire (anciens fichiers : la règle des
            # mires le refuse maintenant) : décidé tout de suite, sans un pas ni un demi-tour
            self._finir("trop_pres", MESSAGE_AVEUGLE_MUR)
            return
        self._commencer_observation("observation")

    # ------------------------------------------------------------ fin, annulation

    def _finir(self, probleme=None, message=None):
        """Fin du recalage : fini (probleme None) ou l'état de fin du problème. Vitesse nulle si on a bougé."""
        if self._pas is not None or self._a_bouge:
            self._arreter()
        self._pas = None
        self._collecte = None
        if probleme is None:
            etat = "fini"
            self.probleme = None
        else:
            etat = R.fin_du_probleme(probleme)
            self.probleme = probleme
            self.precision = None
            message = message or R.message_probleme(probleme)
        if self.salle is not None:
            # le dernier recalage est noté AVANT de publier l'état de fin : tous les messages de cette fin le portent
            self.dernier = {"salle": self.salle["id"], "nom": self.salle.get("nom"), "etat": etat, "fin": self.heure(),
                            "precision": self.precision, "ecart": self.ecart,
                            "reperage_corrige": self.reperage_corrige, "probleme": self.probleme,
                            "declencheur": self.declencheur, "pas": self.pas_faits, "numero": self.recalages}
        self._changer(etat, message)

    def _annuler(self, probleme, message=None):
        """ARRÊT, verrou, mode, pilotage, nouveau trajet… : tout de suite, et rien ne repart seul."""
        self.journal(f"annulation : {probleme}")
        self._en_attente = None
        self._finir(probleme, message)

    def arreter_tout(self):
        """Le nœud s'arrête (Ctrl+C, SIGTERM) : vitesse nulle si un pas est en cours ou a eu lieu."""
        if self.en_cours and (self._pas is not None or self._a_bouge):
            self._arreter()
        self._pas = None

    # ------------------------------------------------------------ observation

    def _commencer_observation(self, etat, message=None):
        """Robot immobile, puis la médiane des vues pendant DUREE_OBSERVATION_S."""
        t = self.horloge()
        self._collecte = {"actif": False, "debut": t, "immobile_depuis": None, "vues": [], "tf": [], "odom": [],
                          "coherences": [], "t_collecte": None, "etat": etat}
        if message is None:
            message = {"observation": "Le robot regarde la mire n° {numero} ({nom}).",
                       "placement": "Le robot se place devant la mire n° {numero} ({nom}).",
                       "verification": "Le robot vérifie sa place avec la mire n° {numero} ({nom})."}[etat]
        self._changer(etat, self._texte(message))

    def _suivre_observation(self):
        """Avance l'observation ; renvoie le résultat {pose, tf, odom, vues} quand elle est finie, sinon None."""
        c = self._collecte
        t = self.horloge()
        if not c["actif"]:
            if self.pose_odometrie() is None and self.vitesse() is None:
                if t - c["debut"] > ATTENTE_IMMOBILE_MAX_S:
                    self._finir("bouge", MESSAGE_SANS_ODOMETRIE)
                return None
            if self.immobile():
                if c["immobile_depuis"] is None:
                    c["immobile_depuis"] = t
                if t - c["immobile_depuis"] >= R.DELAI_IMMOBILE_S:
                    c["actif"], c["t_collecte"] = True, t
                    c["vues"], c["tf"], c["odom"], c["coherences"] = [], [], [], []
                    if self._image is None or t - self._image > DELAI_IMAGE_S:
                        self._finir("camera")
                    return None
            else:
                c["immobile_depuis"] = None
            if t - c["debut"] > ATTENTE_IMMOBILE_MAX_S:
                self._finir("bouge")
            return None
        # collecte en cours
        if not self.immobile():
            # le robot bouge pendant la mesure (poussé, autre commande) : on recommence l'attente, sans dépasser
            # ATTENTE_IMMOBILE_MAX_S en tout
            c["actif"], c["immobile_depuis"] = False, None
            return None
        pose = self.pose_carte()
        if pose is not None:
            c["tf"].append(pose)
        odom = self.pose_odometrie()
        if odom is not None:
            c["odom"].append(odom)
        duree = t - c["t_collecte"]
        if duree < R.DUREE_OBSERVATION_S or (len(c["vues"]) < R.VUES_MIN and duree < OBSERVATION_MAX_S):
            return None
        if len(c["vues"]) < R.VUES_MIN:
            if self._image is None or t - self._image > DELAI_IMAGE_S:
                self._finir("camera")
            elif c["etat"] == "observation":
                self._finir("mire_absente")
            else:
                self._finir("mire_absente", MESSAGE_MIRE_PERDUE)
            return None
        centre = mediane_poses(c["vues"])
        if dispersion(c["vues"], centre) > DISPERSION_MAX_M:
            # vues trop dispersées : on garde les plus proches de la médiane (reflets, coin mal vu)
            proches = [p for p in c["vues"] if math.hypot(p[0] - centre[0], p[1] - centre[1]) <= DISPERSION_MAX_M]
            if len(proches) < R.VUES_MIN:
                self._finir("mire_absente", "La mire est mal vue (mesures trop dispersées) : le robot ne bouge pas. "
                                            "Vérifiez la lumière et que la feuille est bien à plat.")
                return None
            centre = mediane_poses(proches)
        coherence = None
        if len(c["coherences"]) >= R.VUES_MIN:
            coherence = {cle: mediane([float(k[cle]) for k in c["coherences"]])
                         for cle in ("z_m", "inclinaison_deg", "tangage_deg")}
        resultat = {"pose": centre, "vues": len(c["vues"]),
                    "tf": mediane_poses(c["tf"]) if c["tf"] else None,
                    "odom": mediane_poses(c["odom"]) if c["odom"] else None, "coherence": coherence, "instant": t}
        self._collecte = None
        return resultat

    # ------------------------------------------------------------ boucle

    def pas(self):
        """À appeler toutes les 50 ms : fait avancer le recalage."""
        if self._en_attente is not None:
            self._essayer_declenchement()
        if not self.en_cours:
            return
        t = self.horloge()
        # pont devenu muet (plus de /pont/etat) pendant le recalage
        if self.suivre_pont and self.pont_frais() is None:
            self._annuler("pont")
            return
        g = self.guide_frais()
        if g is None:
            self._annuler("guide", MESSAGE_GUIDE_MUET)
            return
        if t - self._debut > float(self.reglages["duree_max_s"]):
            self._finir("trop_long")
            return
        if self._pas is not None:
            self._suivre_pas(t)
            return
        if self._sous == "pose":
            self._suivre_pose(t)
            return
        if self.etat_courant == "correction":
            self._suivre_correction(t)
            return
        if self._collecte is not None:
            resultat = self._suivre_observation()
            if resultat is not None:
                self._apres_observation(resultat)

    def _apres_observation(self, r):
        if self.etat_courant == "observation":
            self._decider(r)
        elif self.etat_courant in ("placement", "verification"):
            self._placer(r)

    def _decider(self, r):
        """Après l'observation du début : écart, correction du repérage, placement."""
        pose_mire, pose_tf = r["pose"], r["tf"]
        self._observation = r
        refus = self._refus_coherence(r.get("coherence"))
        if refus is not None:
            # réglages de la caméra ou taille de la feuille qui ne collent pas à ce qui est vu : la pose tirée de la
            # mire serait fausse ; ni correction du repérage, ni placement
            self.reperage_corrige = self.reperage_corrige if self._correction_faite else False
            self._finir("reglages", refus)
            return
        if pose_tf is None:
            # sans position sur la carte, l'écart au repérage ne se mesure pas et le garde-fou « écart énorme » ne
            # jouerait pas : le recalage ne déplace jamais un robot qui n'est pas repéré (14.14)
            self.journal("pas de TF map → base_link : pas de recalage sans position sur la carte")
            self.reperage_corrige = self.reperage_corrige if self._correction_faite else False
            self._finir("reperage", MESSAGE_REPERAGE_PERDU)
            return
        ecart = R.ecart_poses(pose_tf, pose_mire)
        if not self._correction_faite:
            self.ecart = ecart
        self.journal(f"observation : {r['vues']} vues, pose tirée de la mire {tuple(round(v, 3) for v in pose_mire)}, "
                     f"repérage {pose_tf and tuple(round(v, 3) for v in pose_tf)}, écart {ecart}, cohérence "
                     f"{r.get('coherence')}")
        if ecart is not None and R.ecart_enorme(ecart, self.reglages):
            self.reperage_corrige = False if not self._correction_faite else self.reperage_corrige
            self._finir("ecart_enorme")
            return
        if not self._correction_faite:
            if ecart is not None and R.faut_corriger(ecart, self.reglages):
                if self.relais_present():
                    self._commencer_correction(pose_mire)
                    return
                self.reperage_corrige = None
            else:
                self.reperage_corrige = None if not self.relais_present() else False
        elif ecart is not None and R.faut_corriger(ecart, self.reglages):
            # le relais a dit « repéré », mais la position sur la carte n'a pas bougé (la cartographie a gardé la
            # sienne) : on ne l'annonce pas corrigée ; le robot se place quand même sur la mire, qu'il voit
            self.reperage_corrige = False
            self.journal(f"la correction du repérage n'a pas tenu : écart encore de {ecart}")
        self._changer("placement", self._texte("Le robot se place devant la mire n° {numero} ({nom})."))
        self._placer(r)

    def _refus_coherence(self, coherence):
        """La phrase du refus si la vue ne colle pas aux réglages (hauteur ou inclinaison résiduelles du robot tiré
        de la mire au-delà de COHERENCE_*), sinon None (vue cohérente, ou cohérence inconnue)."""
        if not coherence:
            return None
        z, inclinaison = float(coherence["z_m"]), float(coherence["inclinaison_deg"])
        tangage = float(coherence.get("tangage_deg", 0.0))
        if inclinaison > COHERENCE_INCLINAISON_MAX_DEG:
            self.journal(f"vue incohérente : inclinaison résiduelle {inclinaison:.1f}° (tangage {tangage:+.1f}°), "
                         f"z {z * 100:+.1f} cm")
            if abs(tangage) >= 0.7 * inclinaison:
                reglage = math.degrees(float(self.camera["position"]["tangage"]))
                return MESSAGE_REGLAGES_INCLINAISON.format(mesure=f"{reglage + tangage:.0f}", reglage=f"{reglage:.0f}")
            return R.message_probleme("reglages")
        if abs(z) > COHERENCE_Z_MAX_M:
            self.journal(f"vue incohérente : hauteur résiduelle {z * 100:+.1f} cm (inclinaison {inclinaison:.1f}°)")
            return MESSAGE_REGLAGES_HAUTEUR.format(
                ecart=f"{abs(z) * 100:.0f}", sens="petite ou trop loin" if z > 0 else "grande ou trop près",
                mur=" et la hauteur de la mire sur le mur" if self.mire["montage"] == "mur" else "")
        return None

    # ------------------------------------------------------------ correction du repérage

    def _commencer_correction(self, pose_mire):
        self._numero_demande += 1
        self._id_demande = f"recalage-{self.recalages}-{self._numero_demande}"
        demande = {"id": self._id_demande, "x": round(pose_mire[0], 4), "y": round(pose_mire[1], 4),
                   "theta": round(angle(pose_mire[2]), 4)}
        self._t_demande = self.horloge()
        self._t_repere = None
        self._changer("correction", self._texte("Le robot corrige sa position sur la carte grâce à la mire "
                                                "n° {numero}."))
        self.journal(f"/reperage/demander {demande}")
        self._demander_reperage(demande)

    def _suivre_correction(self, t):
        rep = self._reperage[0] if self._reperage is not None and self._reperage[1] >= self._t_demande else None
        if self._t_repere is None:
            if rep is not None and rep.get("demande") == self._id_demande:
                if rep.get("garde"):
                    # le relais a gardé le repérage d'avant (correction refusée ou sans suite) : rien n'est perdu,
                    # rien n'est corrigé ; le robot ne se replace pas, la visite continue
                    self.reperage_corrige = False
                    self.journal(f"repérage gardé, pas corrigé : {rep.get('raison_garde') or rep.get('message')}")
                    self._finir("reperage")
                    return
                if rep.get("etat") == "repere":
                    self._t_repere = t
                elif rep.get("etat") == "echec":
                    self.reperage_corrige = False
                    self.journal(f"repérage refusé : {rep.get('message')}")
                    self._finir("reperage")
                    return
            if t - self._t_demande > R.DELAI_REPERAGE_S:
                self.reperage_corrige = False
                self._finir("reperage")
            return
        if t - self._t_repere >= ATTENTE_TF_APRES_CORRECTION_S:
            self.reperage_corrige = True
            self._correction_faite = True
            self._commencer_observation("observation", "Position corrigée : le robot regarde de nouveau la mire n° "
                                                       "{numero} ({nom}).")

    # ------------------------------------------------------------ placement

    def _pose_courante(self, r):
        """Pose du robot servant au pas suivant : celle tirée de la mire (phase vue), ou l'odométrie (aveugle)."""
        if self._phase == "vue":
            return r["pose"]
        odom = r.get("odom") if r else None
        return odom if odom is not None else self.pose_odometrie()

    def _placer(self, r):
        """Après une observation (ou la pose du robot après un pas, à l'aveugle) : fini, un pas de plus, ou la fin à
        l'aveugle."""
        tol_m = float(self.reglages["tolerance_m"])
        tol_rad = math.radians(float(self.reglages["tolerance_deg"]))
        if self._phase == "vue":
            self._derniere_observation = r
            pose = r["pose"]
            cible = self._cible_vue
        else:
            pose = self._pose_courante(r)
            if pose is None:
                self._finir("bouge", MESSAGE_SANS_ODOMETRIE)
                return
            cible = self._cible_odom
        s = situation(pose, cible)
        if (self._phase == "vue" and self._aveugle_prevu and self.mire["montage"] == "sol"
                and math.hypot(s["cible_x"], s["cible_y"]) <= ECART_LAISSE_A_L_AVEUGLE_M):
            # la fin à l'aveugle part de là où le robot est vraiment (la cible se calcule sur cette vue) : inutile
            # de corriger d'abord quelques centimètres à la pose d'arrivée, le vrai robot ne sait pas faire un pas
            # de moins de 0,2 m et oscillerait ; seul le cap compte (la mire reste dans l'image)
            s = dict(s, cible_x=0.0, cible_y=0.0)
        pas = choisir_pas(s, tol_m, tol_rad, self.modele)
        if pas is None:
            if self._phase == "vue" and self._aveugle_prevu:
                self._commencer_aveugle()
                return
            if self._phase == "aveugle" and self._etapes_aveugle:
                # le robot est sur sa place, tourné comme à l'arrivée : l'étape suivante (le demi-tour)
                self._cible_odom = self._etapes_aveugle.pop(0)
                self._placer(r)
                return
            if self.etat_courant != "verification" and self._phase == "vue":
                # dans la tolérance : une dernière observation pour le vérifier
                self._commencer_observation("verification")
                return
            if self._phase == "aveugle":
                self._changer("verification", self._texte("Le robot vérifie sa place à l'odométrie (mire n° {numero} "
                                                          "sous ses pieds ou derrière lui)."))
                cible = self._cible_finale_odom
            ecart = R.ecart_poses(pose, cible)
            self.precision = ecart
            cm = max(0, int(math.floor(ecart["m"] * 100 + 0.5)))   # comme Math.round de l'interface
            dedans = ecart["m"] <= tol_m + 1e-9 and ecart["deg"] <= float(self.reglages["tolerance_deg"]) + 1e-9
            self.journal(f"fini : {ecart} ({'odométrie' if self._phase == 'aveugle' else 'mire'}) en {self.pas_faits} "
                         "pas" + ("" if dedans else " (au mieux : aucun pas de plus ne rapprocherait)"))
            self._finir(None, (R.MESSAGE_FINI if dedans else MESSAGE_FINI_AU_MIEUX).format(precision_cm=cm))
            return
        if self.etat_courant == "verification":
            self._changer("placement", self._texte("Le robot se place devant la mire n° {numero} ({nom})."))
        if self.pas_faits >= int(self.reglages["pas_max"]):
            self._finir("trop_de_pas")
            return
        refus = self._refus_du_pas(pose, pas)
        if refus is not None:
            self._finir(*refus)
            return
        self._lancer_pas(pas, pose)

    def _limite_mur(self):
        """Distance à une mire murale sous laquelle un pas prévu ne finit jamais : DISTANCE_MIRE_MIN_M, plus la
        tolérance ou le glissement du modèle s'il est plus grand (le pas prévu compte déjà le glissement une fois :
        le vrai robot a glissé de 11 à 22 cm le 10/11, jusqu'au double du modèle)."""
        return M.DISTANCE_MIRE_MIN_M + max(float(self.reglages["tolerance_m"]), self.modele.glisse_lin)

    def _refus_du_pas(self, pose, pas):
        """(problème, message) si le pas est interdit, sinon None."""
        dx, dy, dth = deplacement_du_pas(pas, self.modele)
        apres = composer(pose, (dx, dy, dth))
        longueur = math.hypot(dx, dy)
        if self.mire["montage"] == "mur" and longueur > 0:
            if self._phase == "aveugle":
                return "trop_pres", MESSAGE_AVEUGLE_MUR
            mx, my, _ = M._pose(self.mire["pose"])
            avant_d = math.hypot(pose[0] - mx, pose[1] - my)
            apres_d = math.hypot(apres[0] - mx, apres[1] - my)
            limite = self._limite_mur()
            if apres_d < limite - 1e-6 and apres_d < avant_d:
                self.journal(f"pas refusé : il finirait à {apres_d:.2f} m de la mire murale (au moins {limite:.2f})")
                return "trop_pres", None
        if self._deplacement + longueur > R.DEPLACEMENT_MAX_M:
            return "trop_de_pas", MESSAGE_DEPLACEMENT_MAX.format(max=f"{R.DEPLACEMENT_MAX_M:g}".replace(".", ","))
        if self._phase == "aveugle" and longueur > 0:
            # où le pas finirait, compté depuis le début de la fin à l'aveugle (un pas qui revient vers la cible
            # après l'avoir dépassée rapproche du départ : il reste permis)
            if self._distance_aveugle(apres) > self._aveugle_max + 1e-6:
                return "trop_de_pas", MESSAGE_AVEUGLE_MAX.format(max=f"{self._aveugle_max:.2f}".replace(".", ","))
        return None

    def _lancer_pas(self, pas, pose):
        t = self.horloge()
        pas = dict(pas, debut=t, fin=t + pas["duree"], odom_debut=self.pose_odometrie(), pose_debut=pose)
        self._pas = pas
        self._a_bouge = True
        self.pas_faits += 1
        self._deplacement += math.hypot(*deplacement_du_pas(pas, self.modele)[:2])
        self.journal(f"pas {self.pas_faits} ({self._phase}) : {pas['quoi']} {pas['ecart']:+.3f} en "
                     f"{pas['duree']:.2f} s "
                     f"(vx {pas['vx']:+.2f}, vy {pas['vy']:+.2f}, wz {pas['wz']:+.2f})")
        if self._publier_etat is not None:
            self._publier_etat(self.etat())
        self._publier_vitesse(pas["vx"], pas["vy"], pas["wz"])

    def _mur_trop_proche(self, pas):
        """Vrai si, pendant un pas vers une mire murale, l'odométrie montre que la limite approche : le pas est coupé
        tout de suite (le pas prévu peut être dépassé : le robot glisse plus ou moins selon le sol et le mode).
        Marge : deux fois le glissement du modèle avant DISTANCE_MIRE_MIN_M."""
        if self.mire["montage"] != "mur" or self._phase != "vue" or pas["quoi"] == "tourner":
            return False
        odom = self.pose_odometrie()
        if odom is None or pas.get("odom_debut") is None:
            return False
        pose = composer(pas["pose_debut"], relative(pas["odom_debut"], odom))
        mx, my, _ = M._pose(self.mire["pose"])
        avant = math.hypot(pas["pose_debut"][0] - mx, pas["pose_debut"][1] - my)
        distance = math.hypot(pose[0] - mx, pose[1] - my)
        return distance < avant - 1e-3 and distance - 2.0 * self.modele.glisse_lin < M.DISTANCE_MIRE_MIN_M

    def _suivre_pas(self, t):
        pas = self._pas
        if t < pas["fin"]:
            if not self._mur_trop_proche(pas):
                self._publier_vitesse(pas["vx"], pas["vy"], pas["wz"])
                return
            pas["duree"] = max(t - pas["debut"], 1e-3)          # coupé : sa vraie durée, pour la mesure
            pas["coupe"] = True
            self.journal(f"pas coupé après {pas['duree']:.2f} s : la mire murale approche")
        self._arreter()
        self._pas = None
        self._sous = "pose"
        self._pas_fini = pas
        self._t_pose = t

    def _suivre_pose(self, t):
        """Après un pas : le robot se pose (ATTENTE_ARRET_S), puis on mesure de nouveau. À l'aveugle, l'odométrie est
        la seule mesure : on attend que le robot soit vraiment immobile. Le pas est mesuré une seule fois, robot
        posé (le modèle n'apprend jamais d'une mesure prise en plein glissement)."""
        if t - self._t_pose < R.ATTENTE_ARRET_S:
            return
        pas = self._pas_fini
        if self._phase == "aveugle":
            if self.pose_odometrie() is None:
                self._sous = None
                self._finir("bouge", MESSAGE_SANS_ODOMETRIE)
                return
            if not self.immobile():
                if t - pas["fin"] > ATTENTE_IMMOBILE_MAX_S + R.ATTENTE_ARRET_S:
                    self._sous = None
                    self._finir("bouge")
                return                                   # le pas() suivant regarde de nouveau
        self._sous = None
        odom = self.pose_odometrie()
        if not self._mesurer_pas(pas, odom):
            return
        if self._phase == "aveugle":
            self.aveugle_m = self._distance_aveugle(odom)
            self._collecte = None
            self._placer({"odom": odom})
        else:
            self._commencer_observation("placement")

    def _mesurer_pas(self, pas, odom):
        """Mesure le pas fini par l'odométrie et ajuste le modèle (une fois). Un pas sans effet (moins de
        PART_PAS_NUL du parcours prévu) n'apprend rien ; PAS_NULS_MAX de suite : le contrôle des collisions de Nav2
        retient le robot (quelqu'un ou quelque chose est trop près), ou le robot ne répond pas : echec obstacle.
        Renvoie False si le recalage vient de finir ainsi."""
        if odom is None or pas.get("odom_debut") is None:
            return True
        r = relative(pas["odom_debut"], odom)
        mesure = r[2] if pas["quoi"] == "tourner" else (r[0] if pas["quoi"] in ("avancer", "reculer") else r[1])
        prevu = self.modele.parcours_prevu(pas)
        if not pas.get("coupe") and abs(mesure) < PART_PAS_NUL * prevu:
            self._pas_nuls += 1
            self.journal(f"pas sans effet : {mesure:+.3f} mesuré pour {prevu:.3f} prévu ({self._pas_nuls} de suite)")
            if self._pas_nuls >= PAS_NULS_MAX:
                self._finir("obstacle")
                return False
            return True
        self._pas_nuls = 0
        appris = self.modele.apprendre(pas, mesure)
        if appris is not None:
            self.journal(f"pas mesuré : {mesure:+.3f} (prévu {prevu:.3f}) ; {appris[0]} {pas['quoi']} "
                         f"{appris[1]:.3f}")
        return True

    # ------------------------------------------------------------ la fin à l'aveugle

    def _commencer_aveugle(self):
        """Depuis la dernière observation (robot à la pose d'arrivée, mire vue) : la cible dans le repère de
        l'odométrie ; les pas restants se font sans voir la mire. Un arrêt « dos à la mire » se fait en deux temps :
        d'abord la place, sans changer de cap (le robot avance vers la mire, il ne recule jamais sans voir), puis le
        demi-tour. Devant une mire murale, seulement le demi-tour (jamais un pas vers le mur sans la voir). La
        limite du chemin fait sans voir se calcule ici, sur ce qui reste vraiment à faire."""
        r = self._derniere_observation
        if r.get("odom") is None:
            self._finir("bouge", MESSAGE_SANS_ODOMETRIE)
            return
        rel = relative(r["pose"], self.cible)
        finale = composer(r["odom"], rel)
        self._cible_finale_odom = finale
        self._odom_aveugle = r["odom"]
        self._etapes_aveugle = []
        deux_temps = abs(rel[2]) > math.pi / 2
        if self.mire["montage"] == "mur":
            # jamais un pas vers un mur sans voir la mire : le robot tourne sur place, la précision dira le reste
            cap, chemin = rel[2], 0.0
            self._cible_odom = (r["odom"][0], r["odom"][1], finale[2])
        else:
            cap = 0.0 if deux_temps else rel[2]
            c, si = math.cos(cap), math.sin(cap)
            # un axe à la fois : le chemin est la somme des deux écarts, vus du robot tourné pour les faire
            chemin = abs(c * rel[0] + si * rel[1]) + abs(-si * rel[0] + c * rel[1])
            if deux_temps:
                self._cible_odom = composer(r["odom"], (rel[0], rel[1], 0.0))
                self._etapes_aveugle = [finale]
            else:
                self._cible_odom = finale
        plafond = M.approche_aveugle(self.mire) + MARGE_AVEUGLE_MAX_M
        self.journal(f"fin à l'aveugle : cible à {math.hypot(rel[0], rel[1]):.2f} m, {math.degrees(rel[2]):+.0f}° "
                     f"(odométrie {tuple(round(v, 3) for v in finale)}), chemin {chemin:.2f} m (au plus "
                     f"{plafond:.2f})" + (", en deux temps (la place, puis le demi-tour)" if deux_temps else ""))
        if chemin > plafond + 1e-6:
            self._finir("trop_de_pas", MESSAGE_AVEUGLE_LOIN.format(chemin=f"{chemin:.2f}".replace(".", ","),
                                                                   max=f"{plafond:.2f}".replace(".", ",")))
            return
        self._aveugle_max = chemin + MARGE_AVEUGLE_M
        self._phase = "aveugle"
        if self.mire["montage"] == "mur":
            message = "Le robot fait demi-tour devant la mire n° {numero} (sans la voir, à l'odométrie)."
        else:
            message = "Le robot finit sur la mire n° {numero} sans la voir (derniers centimètres, à l'odométrie)."
        self._changer("placement", self._texte(message))
        self._placer({"odom": r["odom"]})

    def _distance_aveugle(self, odom):
        if odom is None or self._odom_aveugle is None:
            return self.aveugle_m
        return math.hypot(odom[0] - self._odom_aveugle[0], odom[1] - self._odom_aveugle[1])


__all__ = ["ATTENTE_DECLENCHEMENT_S", "ATTENTE_IMMOBILE_MAX_S", "DELAI_IMAGE_S", "ETATS_GUIDE_ARRETE", "MODELES_PAS",
           "ModelePas", "OBSERVATION_MAX_S", "Recalage", "angle", "choisir_candidat", "composer", "deplacement_du_pas",
           "inverser", "mediane_poses", "prochain_pas", "relative", "situation"]
