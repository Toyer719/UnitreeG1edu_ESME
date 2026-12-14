"""Recalage sur les mires et réglages du robot dans le lieu (vague 7, sections 14.4 et 14.5 du plan) : module de
contrat.

Réglages du lieu (champs facultatifs de lieu.yaml, schéma lieu ; Lieu.robot et Lieu.recalage) :

    robot:
      course: true                    # défaut true : la navigation accepte aussi le mode course (802)
      camera_tete:                    # défaut : atelier.lieu.mires.CAMERA_TETE_DEFAUT
        position: {x: 0.06, y: 0.0, z: 1.20, roulis: 0.0, tangage: 0.8727, lacet: 0.0}
        champ_horizontal_deg: 55.0
        largeur: 640
        hauteur: 480
    recalage:
      automatique: true               # défaut true : à chaque arrivée à un point qui a une mire
      corriger_reperage: true         # défaut true : relance le repérage depuis la pose tirée de la mire
      tolerance_m: 0.06               # précision visée du placement
      tolerance_deg: 4.0
      ecart_max_m: 0.9                # repérage plus loin de la mire que cela : « repérage douteux », rien ne bouge
      ecart_max_deg: 25.0             # (au plus 0,9 m et 25° : sous les limites du relais du repérage)
      pas_max: 12
      duree_max_s: 90.0

reglages_robot(lieu), reglages_recalage(lieu) : les réglages complets (défauts compris) ; modes_navigation(lieu) :
les modes du robot où la navigation marche (paramètre modes_marche du pont) ; ecrire_reglages(lieu, robot,
recalage) : écrit ces deux sections de lieu.yaml (le reste du fichier ne change pas).

Le nœud « recalage » (atelier/recalage, commande g1-recalage, sur le PC : OpenCV ArUco de .venv-projet) :
sujets SUJETS_RECALAGE ; état JSON /recalage/etat (schéma etat_recalage, ETATS_RECALAGE, PROBLEMES_RECALAGE,
MESSAGES_RECALAGE) ; demande /recalage/demande (schéma demande_recalage). Règles de sécurité : section 14.4.
"""
import copy
import math

from .fichiers import ErreurLieu, charger_fiche, dossier_lieu, enregistrer_fiche
from .mires import CAMERA_TETE_DEFAUT
from .validation import valider_donnees

# ---------------------------------------------------------------- réglages du lieu (lieu.yaml)

ROBOT_DEFAUT = {"course": True, "camera_tete": copy.deepcopy(CAMERA_TETE_DEFAUT)}
RECALAGE_DEFAUT = {
    "automatique": True, "corriger_reperage": True, "tolerance_m": 0.06, "tolerance_deg": 4.0,
    "ecart_max_m": 0.9, "ecart_max_deg": 25.0, "pas_max": 12, "duree_max_s": 90.0,
}
# Plafonds de ecart_max_m et ecart_max_deg (corrections après la revue, section 14.14 du plan) : strictement sous les
# limites du relais du repérage (atelier.lieu.robot.ECART_MAX_M = 1,0 m et ECART_MAX_RAD = 0,5 rad = 28,6° ; le test
# compare), pour que le recalage ne demande jamais une correction que le relais refuserait. Une valeur plus grande
# écrite dans lieu.yaml compte pour le plafond (reglages_recalage).
ECART_MAX_PLAFOND_M = 0.9
ECART_MAX_PLAFOND_DEG = 25.0
# Modes du robot (7001) : copies de atelier.lieu.pilotage (MODES_MARCHE, MODES_COURSE), comparées par le test
MODES_MARCHE_NORMALE = (500, 501, 801)
MODE_COURSE = 802


def _fusion(defaut, donnees):
    resultat = copy.deepcopy(defaut)
    for cle, valeur in (donnees or {}).items():
        if isinstance(valeur, dict) and isinstance(resultat.get(cle), dict):
            resultat[cle] = _fusion(resultat[cle], valeur)
        else:
            resultat[cle] = copy.deepcopy(valeur)
    return resultat


def _section(lieu, nom):
    """Section robot ou recalage d'un Lieu, d'un dict de lieu.yaml, ou d'un dossier de lieu (lu)."""
    if lieu is None:
        return None
    if isinstance(lieu, dict):
        return lieu.get(nom)
    if hasattr(lieu, nom):
        return getattr(lieu, nom)
    return getattr(charger_fiche(lieu), nom)


def reglages_robot(lieu=None):
    """{course, camera_tete} : la section robot de lieu.yaml complétée par ROBOT_DEFAUT."""
    return _fusion(ROBOT_DEFAUT, _section(lieu, "robot"))


def reglages_recalage(lieu=None):
    """La section recalage de lieu.yaml complétée par RECALAGE_DEFAUT ; ecart_max_m et ecart_max_deg ne dépassent
    jamais ECART_MAX_PLAFOND_M et ECART_MAX_PLAFOND_DEG (les limites du relais du repérage)."""
    r = _fusion(RECALAGE_DEFAUT, _section(lieu, "recalage"))
    r["ecart_max_m"] = min(float(r["ecart_max_m"]), ECART_MAX_PLAFOND_M)
    r["ecart_max_deg"] = min(float(r["ecart_max_deg"]), ECART_MAX_PLAFOND_DEG)
    return r


def modes_navigation(lieu=None, course=None):
    """Liste des modes du robot où la navigation marche (paramètre modes_marche du pont) : la marche normale
    (500, 501, 801), plus la course (802) si le lieu l'accepte (robot.course, défaut vrai) ; course donné : il
    l'emporte sur le lieu."""
    if course is None:
        course = bool(reglages_robot(lieu)["course"])
    return list(MODES_MARCHE_NORMALE) + ([MODE_COURSE] if course else [])


def ecrire_reglages(lieu, robot=None, recalage=None):
    """Écrit les sections robot et recalage de lieu.yaml (None : la section ne change pas ; {} : retirée, les
    défauts s'appliquent). Le reste du fichier est relu et réécrit tel quel. ErreurLieu si une valeur est fausse.
    Renvoie le Lieu (lieu.yaml seul) écrit."""
    dossier = dossier_lieu(lieu)
    fiche = charger_fiche(dossier)
    if robot is not None:
        fiche.robot = copy.deepcopy(robot) or None
    if recalage is not None:
        fiche.recalage = copy.deepcopy(recalage) or None
    erreurs = valider_donnees("lieu", fiche.vers_dict())
    if erreurs:
        raise ErreurLieu(erreurs)
    enregistrer_fiche(fiche, dossier)
    return fiche


# ---------------------------------------------------------------- le nœud recalage

NOEUD_RECALAGE = "recalage"
SUJET_ETAT = "/recalage/etat"
SUJET_DEMANDE = "/recalage/demande"
SUJET_IMAGE_TETE = "/camera_tete/image/compressed"
SUJET_ETAT_CAMERA_TETE = "/camera_tete/etat"
# Les petits pas du recalage entrent dans la chaîne des vitesses de Nav2 AVANT le contrôle des collisions
# (velocity_smoother → cmd_vel_smoothed → collision_monitor → cmd_vel) : un obstacle ou un visiteur devant le robot
# arrête un pas comme il arrête un trajet (corrections après la revue, section 14.14 du plan).
SUJET_VITESSE = "/cmd_vel_smoothed"
# sujet → (type, rôle pour le nœud)
SUJETS_RECALAGE = {
    SUJET_IMAGE_TETE: ("sensor_msgs/CompressedImage", "entrée : l'image de la caméra de la tête (JPEG, 640 × 480)"),
    "/guide/etat": ("std_msgs/String", "entrée : arrivé, en attente, en route (un départ annule le recalage)"),
    "/guide/evenement": ("std_msgs/String", "entrée : arrivee et retour_arrive déclenchent le recalage automatique"),
    "/guide/aller": ("std_msgs/String", "entrée : un nouveau « Y aller » annule le recalage tout de suite"),
    "/guide/stop": ("std_msgs/Empty", "entrée : l'ARRÊT annule le recalage"),
    "/pont/etat": ("std_msgs/String", "entrée : pont prêt, verrou, mode du robot, robot muet"),
    "/pont/arret": ("std_msgs/Bool", "entrée (fiable, transient_local) : le verrou annule le recalage"),
    "/mouvement/maitre": ("std_msgs/String", "entrée (fiable, transient_local) : le pilotage qui prend la main annule"),
    "/reperage/etat": ("std_msgs/String", "entrée : repéré ou pas ; réponse à la demande de repérage"),
    "/state_estimator/odom_pelvis": ("nav_msgs/Odometry", "entrée (robot, répétition) : odométrie locale du robot"),
    "/odom": ("nav_msgs/Odometry", "entrée (simulation) : odométrie de Gazebo"),
    SUJET_DEMANDE: ("std_msgs/String", "entrée : « Recaler maintenant » ou annuler (schéma demande_recalage)"),
    "/reperage/demander": ("std_msgs/String", "sortie : relancer le repérage depuis la pose tirée de la mire"),
    SUJET_VITESSE: ("geometry_msgs/Twist", "sortie : les petits pas, donnés à l'entrée du contrôle des collisions de "
                                           "Nav2 (collision_monitor), qui les passe à /cmd_vel (le pont, ou Gazebo)"),
    SUJET_ETAT: ("std_msgs/String", "sortie : l'état du recalage, 2 fois par seconde et à chaque changement"),
}
ETATS_RECALAGE = ("repos", "observation", "correction", "placement", "verification", "fini", "echec", "refuse",
                  "annule")
ETATS_EN_COURS = ("observation", "correction", "placement", "verification")
ETATS_FIN = ("fini", "echec", "refuse", "annule")
DECLENCHEURS = ("arrivee", "retour", "manuel")
PROBLEMES_RECALAGE = ("sans_mire", "camera", "mire_absente", "ecart_enorme", "reperage", "arret", "verrou",
                      "pas_en_marche", "robot_muet", "pont", "pilotage", "guide", "bouge", "trop_pres", "trop_de_pas",
                      "trop_long",
                      # corrections après la revue (section 14.14 du plan)
                      "demande", "reglages", "obstacle", "loin")
# Le problème d'une fin : echec (on a essayé), refuse (rien n'a bougé : on n'a pas voulu), annule (un ARRÊT, un
# blocage, un autre mouvement ou une demande). Seuls l'ARRÊT, le verrou et un mode hors marche empêchent le robot de
# repartir seul (règle 12.15, effet du guide et du pont) ; après toute autre fin, la visite continue comme sans
# mire (décision D : la mire est un plus, jamais une condition).
FIN_DU_PROBLEME = {"sans_mire": "refuse", "camera": "echec", "mire_absente": "echec", "ecart_enorme": "refuse",
                   "reperage": "echec", "arret": "annule", "verrou": "annule", "pas_en_marche": "annule",
                   "robot_muet": "annule", "pont": "annule", "pilotage": "annule", "guide": "annule", "bouge": "refuse",
                   "trop_pres": "echec", "trop_de_pas": "echec", "trop_long": "echec",
                   "demande": "annule", "reglages": "echec", "obstacle": "echec", "loin": "refuse"}
# Les problèmes après lesquels rien ne repart seul (le guide et le pont le garantissent, pas le recalage)
PROBLEMES_QUI_BLOQUENT = ("arret", "verrou", "pas_en_marche")
# Les phrases (français simple, sans sujet ROS). Une fin qui ne vient ni de l'ARRÊT, ni du verrou, ni du mode du robot
# dit que la visite continue sans recalage (décision D3 : une information, jamais une alarme).
MESSAGES_RECALAGE = {
    "sans_mire": "Ce point n'a pas de mire : rien à recaler.",
    "camera": "Pas d'image de la caméra de la tête : on continue sans recalage, le robot ne se replace pas. Vérifiez "
              "la caméra (Vérifier le robot).",
    "mire_absente": "La mire n'est pas vue : on continue sans recalage, le robot ne se replace pas. Vérifiez qu'elle "
                    "est bien posée, éclairée et pas cachée.",
    "ecart_enorme": "Repérage douteux : la mire dit que le robot est loin d'où le repérage le place. On continue sans "
                    "recalage, le robot ne se replace pas ; si le doute dure, repérez-le de nouveau (Repérer).",
    "reperage": "La position sur la carte n'a pas pu être corrigée : le robot garde son repérage d'avant et continue "
                "sans recalage.",
    "arret": "ARRÊT : recalage annulé, le robot est arrêté. Il ne repartira pas seul.",
    "verrou": "Robot bloqué : recalage annulé. Il ne repartira pas seul.",
    "pas_en_marche": "Le robot a quitté le mode marche : recalage annulé. Il ne repartira pas seul.",
    "robot_muet": "Le robot ne répond plus : recalage annulé.",
    "pont": "Le pont vers la marche n'est pas prêt : recalage annulé.",
    "pilotage": "Le pilotage a pris la main : recalage annulé.",
    "guide": "Un nouveau trajet commence : recalage annulé.",
    "bouge": "Le robot bouge encore : pas de recalage cette fois (il ne se fait que robot arrêté).",
    "trop_pres": "Le pas suivant amènerait le robot trop près de la mire : le recalage s'arrête là, la visite "
                 "continue.",
    "trop_de_pas": "Trop de pas sans arriver : le recalage s'arrête là, la visite continue.",
    "trop_long": "Le recalage dure trop longtemps : il s'arrête là, la visite continue.",
    "demande": "Recalage annulé à la demande : le robot ne se replace plus. La visite continue (un retour à l'accueil "
               "prévu part quand même) ; pour arrêter le robot, cliquez sur ARRÊT.",
    "reglages": "La mire n'est pas vue comme prévu : la caméra de la tête ou la feuille ne correspondent pas aux "
                "réglages. On continue sans recalage ; mesurez l'inclinaison de la caméra (Réglages du robot) et "
                "vérifiez que la mire est imprimée à 100 %.",
    "obstacle": "Le robot n'arrive pas à faire ses petits pas (quelque chose est trop près de lui, ou il ne répond "
                "pas) : le recalage s'arrête là, la visite continue.",
    "loin": "Le robot est trop loin de ce point : approchez-le (1,5 m au plus), puis « Recaler maintenant ».",
}
MESSAGE_FINI = "Recalé : le robot est à {precision_cm} cm de sa place."

# Sécurité et pas (section 14.4)
SEUIL_CORRECTION_M = 0.05           # écart repérage / mire sous lequel le repérage n'est pas relancé
SEUIL_CORRECTION_DEG = 2.0
DELAI_ETAT_PERIME_S = 2.0           # /recalage/etat plus vieux : le recalage est tenu pour arrêté (guide, Atelier)
DELAI_IMMOBILE_S = 0.5              # le robot doit être arrêté depuis ce temps avant de mesurer
VITESSE_IMMOBILE = 0.03             # m/s (et rad/s) : au-dessous, le robot est arrêté
DUREE_OBSERVATION_S = 1.0           # médiane des poses vues pendant ce temps, robot arrêté
VUES_MIN = 5                        # au moins tant de vues de la mire dans la médiane
DELAI_REPERAGE_S = 20.0             # réponse du relais à la demande de repérage
DEPLACEMENT_MAX_M = 1.5             # le recalage ne déplace jamais le robot de plus (somme des pas)
PAS_MAX_S = 3.0                     # durée d'un pas au plus (on revoit la mire entre deux)
ATTENTE_ARRET_S = 1.5               # le robot se pose après chaque pas avant la mesure suivante
# « Recaler maintenant » sans point : le point dont la pose d'arrivée est la plus proche du robot, à 1,5 m au plus
DISTANCE_MANUELLE_MAX_M = 1.5
EXEMPLE_DEMANDE = {"version": 1, "id": "atelier-3", "action": "recaler", "salle": "b204", "source": "atelier"}
EXEMPLE_ETAT_RECALAGE = {
    "version": 1, "etat": "placement", "depuis_s": 4.2, "automatique": True, "salle": "b204", "nom": "Salle B204",
    "numero": 3, "declencheur": "arrivee", "message": "Le robot se place devant la mire n° 3 (Salle B204).",
    "probleme": None, "ecart": {"m": 0.32, "deg": 5.1}, "reperage_corrige": True, "precision": None,
    "cible": {"x": 21.0, "y": 13.0, "theta": 1.5708}, "pas": 2, "aveugle_m": 0.0,
    "mire_vue": {"marqueurs": 1, "cote_px": 61.0, "distance_m": 0.82, "age_s": 0.1},
    "dernier": {"salle": "accueil", "nom": "Accueil", "etat": "fini", "fin": "2026-12-12T14:01:10+01:00",
                "precision": {"m": 0.03, "deg": 1.2}, "ecart": {"m": 0.08, "deg": 1.0}, "reperage_corrige": True,
                "probleme": None},
    "temps": "2026-12-12T14:03:05+01:00",
}
EXEMPLE_ETAT_FINI = dict(EXEMPLE_ETAT_RECALAGE, etat="fini", depuis_s=0.0,
                         message="Recalé : le robot est à 4 cm de sa place.", precision={"m": 0.04, "deg": 1.8}, pas=3,
                         mire_vue=None)
EXEMPLE_ETAT_REFUSE = dict(EXEMPLE_ETAT_RECALAGE, etat="refuse", depuis_s=0.0, probleme="ecart_enorme",
                           message=MESSAGES_RECALAGE["ecart_enorme"], ecart={"m": 1.52, "deg": 3.0},
                           reperage_corrige=False, pas=0, cible=None)


def message_probleme(probleme):
    """Phrase en français d'un problème (MESSAGES_RECALAGE)."""
    return MESSAGES_RECALAGE[probleme]


def fin_du_probleme(probleme):
    """État de fin d'un problème : echec, refuse ou annule (FIN_DU_PROBLEME)."""
    return FIN_DU_PROBLEME[probleme]


def recalage_en_cours(etat, age_s=0.0):
    """Vrai si un /recalage/etat (dict) reçu il y a age_s secondes dit qu'un recalage est en cours : le guide
    attend alors pour partir seul (retour automatique), l'Atelier grise « Recaler maintenant »."""
    return (isinstance(etat, dict) and etat.get("etat") in ETATS_EN_COURS and age_s is not None
            and age_s <= DELAI_ETAT_PERIME_S)


def ecart_poses(a, b):
    """{m, deg} entre deux poses (x, y, theta)."""
    d = math.hypot(a[0] - b[0], a[1] - b[1])
    ang = abs(math.degrees(math.atan2(math.sin(a[2] - b[2]), math.cos(a[2] - b[2]))))
    return {"m": round(d, 3), "deg": round(ang, 1)}


def ecart_enorme(ecart, reglages=None):
    """Vrai si l'écart repérage / mire dépasse ecart_max_m ou ecart_max_deg (refus, rien ne bouge)."""
    r = reglages or RECALAGE_DEFAUT
    return ecart["m"] > float(r["ecart_max_m"]) or ecart["deg"] > float(r["ecart_max_deg"])


def faut_corriger(ecart, reglages=None):
    """Vrai si le repérage doit être relancé (écart au-dessus de SEUIL_CORRECTION_*, réglage corriger_reperage)."""
    r = reglages or RECALAGE_DEFAUT
    return bool(r["corriger_reperage"]) and (ecart["m"] > SEUIL_CORRECTION_M or ecart["deg"] > SEUIL_CORRECTION_DEG)


__all__ = ["ATTENTE_ARRET_S", "DECLENCHEURS", "ECART_MAX_PLAFOND_DEG", "ECART_MAX_PLAFOND_M", "PROBLEMES_QUI_BLOQUENT",
           "SUJET_VITESSE", "DELAI_ETAT_PERIME_S", "DELAI_IMMOBILE_S", "DELAI_REPERAGE_S",
           "DEPLACEMENT_MAX_M", "DISTANCE_MANUELLE_MAX_M", "DUREE_OBSERVATION_S", "ETATS_EN_COURS", "ETATS_FIN",
           "ETATS_RECALAGE", "EXEMPLE_DEMANDE", "EXEMPLE_ETAT_FINI", "EXEMPLE_ETAT_RECALAGE", "EXEMPLE_ETAT_REFUSE",
           "FIN_DU_PROBLEME", "MESSAGES_RECALAGE", "MESSAGE_FINI", "MODES_MARCHE_NORMALE", "MODE_COURSE",
           "NOEUD_RECALAGE", "PAS_MAX_S", "PROBLEMES_RECALAGE", "RECALAGE_DEFAUT", "ROBOT_DEFAUT",
           "SEUIL_CORRECTION_DEG", "SEUIL_CORRECTION_M", "SUJETS_RECALAGE", "SUJET_DEMANDE", "SUJET_ETAT",
           "SUJET_ETAT_CAMERA_TETE", "SUJET_IMAGE_TETE", "VITESSE_IMMOBILE", "VUES_MIN", "ecart_enorme", "ecart_poses",
           "ecrire_reglages", "fin_du_probleme", "faut_corriger", "message_probleme", "modes_navigation",
           "recalage_en_cours", "reglages_recalage", "reglages_robot"]
