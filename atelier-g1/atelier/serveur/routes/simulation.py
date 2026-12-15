"""Routes de la simulation et du guide.

  POST /api/simulation/demarrer {lieu, etage, fenetre?, navigation?, mode?}
        mode simu (défaut) :
          g1-monde simuler --lieu L --etage E --sans-fenetre  (Gazebo, robot proxy, piétons)
          puis g1-guide navigation --lieu L --etage E --simu  (Nav2, routeur, guide)
        mode repetition (le niveau 2 du vrai robot, sans robot, section 10.8 du plan) :
          g1-monde simuler ... --jumeau (Gazebo et le faux G1), g1-slam faux-service --jumeau
          --bruit 0.01 (faux slam_operate, 1 cm de bruit), g1-guide navigation ... --simu
          --localisation unitree (relais,
          pont, Nav2, guide) : aucune vitesse ne va directement à Gazebo
        mode robot : g1-jetson demarrer --lieu L --etage E (navigation dans le conteneur du
          Jetson), par Ethernet ou par Wi-Fi configuré au lancement
        vague 7 (section 14.4) : dans les trois modes, le nœud recalage est lancé avec la navigation, sur le PC
        (routes/recalage.py, demarrer_avec_navigation) ; un échec n'est qu'un avertissement
  POST /api/simulation/arreter      arrête tout ce qui a été lancé (mode robot : g1-jetson arreter)
  GET  /api/simulation/etat         processus, simulation en cours, pont ROS 2
  POST /api/guide/aller {cible, accompagner?, retour?}
                                    publie sur /guide/aller : l'id seul (visite sans accompagnement,
                                    retour selon le lieu), ou, avec accompagner ou retour, le JSON
                                    {cible, accompagner, retour, source: atelier} (vague 4, 11.4) ;
                                    cible « principal » : le point principal ; répétition et robot :
                                    409 tant que le robot n'est pas repéré ; robot bloqué ou pas en
                                    mode marche : 200 avec un avertissement et immobilise, le guide
                                    refuse (section 12.15)
  POST /api/guide/stop              publie sur /guide/stop (à défaut : g1-guide stop)
  POST /api/simulation/teleop {vx, vy, wz}   pilote le robot simulé (flèches du scan simulé) :
        publie /cmd_vel par le pont ROS 2, avec un homme mort (vitesse nulle après 0,5 s sans consigne) ;
        en répétition, /cmd_vel passe par le pont vers le faux G1 ; refusée avec le vrai robot
"""
import json
import math
import os
import threading
import time
from typing import Optional

from fastapi import APIRouter, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel

from atelier.lieu import (MODES_NAVIGATION, charger_fiche, ErreurLieu, charger_itineraires, charger_monde, charger_salles,
                          chemin_carte, chemin_monde, chemin_sdf)

from ..communs import ErreurAtelier, dossier_du_lieu, etage_du_lieu, exiger_point_principal, verifier_id
from ..processus import CommandeAbsente, commande, lancer_et_attendre
from .liaison import adresse_ipv4
from .scan import cable_branche, interface_robot, scan_robot_simule_actif
from . import recalage as recalage_mires

routeur = APIRouter(tags=["simulation et guide"])

LIMITES_TELEOP = {"vx": 0.5, "vy": 0.25, "wz": 0.8}     # m/s, m/s, rad/s (contrat 9.7)
HOMME_MORT_S = 0.5      # s sans consigne : le serveur publie lui-même une vitesse nulle
DELAI_JETSON_S = 90.0   # g1-jetson demarrer rend la main quand le conteneur tourne (30 s au plus)
# Rôles des processus, dans l'ordre de lancement (arrêtés dans l'ordre inverse)
ROLES = ("simulation", "faux_slam", "navigation")
# Répétition : écart-type de position ajouté par le faux slam_operate à la relocalisation (m), pour
# que la correction map → odom soit éprouvée comme avec le vrai robot (g1-slam ... --bruit)
BRUIT_REPETITION_M = 0.01
MESSAGE_REPERER = ("Repérez d'abord le robot : posez-le sur le point principal (l'étoile sur la carte), tourné "
                   "dans le sens de la flèche, puis cliquez sur « Repérer le robot ».")


class DemandeSimulation(BaseModel):
    lieu: str
    etage: str
    fenetre: bool = False        # True : fenêtre de Gazebo en plus (jamais pendant les tests)
    navigation: bool = True      # False : Gazebo seul, sans Nav2 ni guide
    mode: str = "simu"           # simu, repetition ou robot (section 10.8)


class DemandeAller(BaseModel):
    cible: str
    accompagner: Optional[bool] = None   # vague 4 : suivre le visiteur (ralentir, l'attendre)
    retour: Optional[bool] = None        # vague 4 : retour au point principal après la visite


class DemandeTeleop(BaseModel):
    vx: float = 0.0          # m/s vers l'avant
    vy: float = 0.0          # m/s vers la gauche (pas de côté)
    wz: float = 0.0          # rad/s, sens inverse des aiguilles d'une montre


def _etat(request):
    return request.app.state.atelier


def etat_simulation(etat):
    pont = etat.pont.etat()
    return {"simulation": None if etat.simulation is None else
            {"lieu": etat.simulation["lieu"], "etage": etat.simulation["etage"],
             "en_cours": etat.simulation_en_cours() or etat.mode_navigation() == "robot",
             "mode": etat.mode(), "avertissements": etat.simulation["avertissements"]},
            "processus": etat.gestionnaire.etat(),
            "ros": {"actif": pont["actif"], "erreur": pont["erreur"],
                    "guide_ecoute": etat.pont.abonnes_aller()}}


def synchroniser_le_depart(dossier):
    """Vague 4 (section 11.2) : la simulation part du point principal. Si depart_robot du monde de
    son étage diffère (monde écrit à la main, ou par PUT …/monde), il y est recopié avant le
    lancement. Renvoie un avertissement (texte) si le fichier a changé ou n'a pas pu l'être, sinon None."""
    try:
        from atelier.lieu.principal import point_principal, synchroniser_depart
        principal = point_principal(dossier)
        avant = None
        if principal is not None and chemin_monde(dossier, principal.etage).is_file():
            avant = charger_monde(dossier, principal.etage).depart_robot
        if synchroniser_depart(dossier):
            ancien = "" if avant is None else f" (il était en ({avant.x:g} ; {avant.y:g} ; {avant.theta:g}))"
            return (f"Le départ du robot dans le monde a été remis sur le point principal « {principal.nom} »"
                    f"{ancien} : la simulation part de là.")
    except NotImplementedError:
        return None
    except Exception as e:      # noqa: BLE001 : un lieu imparfait ne doit pas empêcher la simulation
        return f"Le départ du robot n'a pas pu être remis sur le point principal ({e})."
    return None


def verifier_terminal_robot():
    """Mode robot : le câble (carrier, rien n'est envoyé) et le terminal relié au robot. 409 sinon."""
    interface = interface_robot()
    if os.environ.get("G1_SLAM_FAUX") == "1":
        raise ErreurAtelier(409, "Le vrai robot est interdit pendant les essais (G1_SLAM_FAUX=1) : utilisez "
                                 "la répétition sans robot.")
    wifi = os.environ.get("ATELIER_WIFI_PC")
    if wifi:
        interface = wifi
        if not (os.environ.get("ATELIER_WIFI_JETSON") and os.environ.get("ATELIER_WIFI_IP_PC")
                and adresse_ipv4(wifi) == os.environ["ATELIER_WIFI_IP_PC"]):
            raise ErreurAtelier(409, "Liaison Wi-Fi REMI indisponible : relancez l’Atelier avec navigation-wifi.sh.")
    if not wifi and not cable_branche(interface):
        raise ErreurAtelier(409, f"Robot non détecté : branchez le câble Ethernet entre le PC et le robot (port "
                                 f"{interface}), puis réessayez. Pour essayer sans robot : « Répétition sans robot ».")
    uri = os.environ.get("CYCLONEDDS_URI", "")
    domaine = os.environ.get("ROS_DOMAIN_ID", "0") or "0"
    interface_dds = "lo" if wifi and os.environ.get("ATELIER_RELAIS_SSH") else interface
    if f'"{interface_dds}"' not in uri or domaine != "0":
        raise ErreurAtelier(409, "Le serveur de l'Atelier n'a pas été lancé dans un terminal relié au robot : "
                                 "fermez-le (Ctrl+C), puis dans un terminal : source ~/robot-g1/setup/robot.sh, "
                                 "puis g1-atelier.")


async def _demarrer_robot(etat, demande, dossier):
    verifier_terminal_robot()
    if commande("g1-jetson") is None:
        raise ErreurAtelier(503, "Impossible de lancer la navigation du robot : la commande g1-jetson n'est pas "
                                 "installée (agent Jetson).")
    arguments = ["demarrer", "--lieu", dossier, "--etage", demande.etage]
    if os.environ.get("ATELIER_WIFI_PC"):
        if not etat.pont.actif:
            raise ErreurAtelier(503, etat.pont.erreur or "Le pont ROS 2 de l’Atelier est indisponible.")
        if os.environ.get("ATELIER_RELAIS_SSH"):
            if commande("g1-relais-jetson") is None:
                raise ErreurAtelier(503, "Commande g1-relais-jetson introuvable.")
        else:
            arguments.extend(["--wifi", os.environ["ATELIER_WIFI_JETSON"], "--pair", os.environ["ATELIER_WIFI_IP_PC"]])
            if jetson := os.environ.get("ATELIER_JETSON"):
                arguments.extend(["--pair", jetson, "--pair", "192.168.123.164"])
        if not charger_fiche(dossier).carte_unitree:
            arguments.extend(["--localisation", "amcl", "--nuage", "/utlidar/cloud_livox_mid360"])
    r = await run_in_threadpool(lancer_et_attendre, "g1-jetson", arguments, DELAI_JETSON_S)
    if r["code"] != 0:
        lignes = [x for x in r["sortie"].strip().splitlines() if x.strip()]
        raise ErreurAtelier(502, "Le conteneur du robot n'a pas démarré : "
                                 + (lignes[-1] if lignes else "g1-jetson demarrer a échoué") + ".",
                            sortie=r["sortie"])
    if os.environ.get("ATELIER_RELAIS_SSH"):
        try:
            await run_in_threadpool(etat.gestionnaire.lancer, "relais_jetson", "g1-relais-jetson", [])
        except (OSError, CommandeAbsente):
            await run_in_threadpool(lancer_et_attendre, "g1-jetson", ["arreter"], 60.0)
            raise ErreurAtelier(502, "Le relais SSH de navigation n’a pas pu démarrer.") from None
    return r["sortie"]


@routeur.post("/api/simulation/demarrer")
async def demarrer(demande: DemandeSimulation, request: Request):
    etat = _etat(request)
    dossier = dossier_du_lieu(demande.lieu)
    etage_du_lieu(dossier, demande.etage)
    exiger_point_principal(dossier)          # vague 4 (section 11.2) : livré par l'intégrateur
    mode = demande.mode
    if mode not in MODES_NAVIGATION:
        raise ErreurAtelier(400, f"Mode « {mode} » inconnu : simu (simulation), repetition (répétition sans "
                                 "robot) ou robot.")
    if mode != "simu" and not demande.navigation:
        raise ErreurAtelier(400, "La répétition et le mode robot font toujours tourner la navigation "
                                 "(navigation: false n'est possible qu'en simulation).")
    if etat.simulation_en_cours() or etat.mode_navigation() == "robot":
        s = etat.simulation
        raise ErreurAtelier(409, f"Une simulation tourne déjà (lieu « {s['lieu']} », étage « {s['etage']} ») : "
                                 "arrêtez-la d'abord avec « Arrêter la simulation ».")
    if mode == "robot":
        if not chemin_carte(dossier, demande.etage).is_file():
            raise ErreurAtelier(409, "Cet étage n'a pas de carte 2D : le guide ne peut pas naviguer. Faites d'abord "
                                     "un scan avec le robot (Réel › Scanner).")
        etat.pont.oublier()
        sortie = await _demarrer_robot(etat, demande, dossier)
        etat.simulation = {"lieu": demande.lieu, "etage": demande.etage, "dossier": str(dossier), "monde": None,
                           "debut": time.time(), "avertissements": [], "mode": "robot", "en_cours": True,
                           "sortie": sortie}
        avertissement = await run_in_threadpool(_recalage, "demarrer", etat, demande.lieu, demande.etage, "robot",
                                                dossier)
        if avertissement:
            etat.simulation["avertissements"].append(avertissement)
        return etat_simulation(etat)
    if commande("g1-monde") is None:
        raise ErreurAtelier(503, "Impossible de lancer la simulation : la commande g1-monde n'est pas "
                                 "encore installée (agent Monde).")
    if mode == "repetition":
        for nom in ("g1-slam", "g1-guide"):
            if commande(nom) is None:
                raise ErreurAtelier(503, f"Impossible de lancer la répétition : la commande {nom} n'est pas "
                                         "installée.")
    if not chemin_sdf(dossier, demande.etage).is_file():
        raise ErreurAtelier(409, "Le monde Gazebo de cet étage n'existe pas encore : dans Simulation › Dessiner, "
                                 "cliquez sur « Enregistrer » (ou ⚙ Avancé › Refaire la carte), puis relancez "
                                 "la simulation.")
    avertissements = []
    depart = synchroniser_le_depart(dossier)
    if depart:
        avertissements.append(depart)
    navigation = demande.navigation
    if navigation and not chemin_carte(dossier, demande.etage).is_file():
        raise ErreurAtelier(409, "Cet étage n'a pas de carte 2D : le guide ne peut pas naviguer. Dans "
                                 "Simulation › Dessiner, cliquez sur « Enregistrer » (ou ⚙ Avancé › Refaire la "
                                 "carte), ou faites un scan (Réel › Scanner).")
    if navigation and mode == "simu" and commande("g1-guide") is None:
        navigation = False
        avertissements.append("La commande g1-guide n'est pas encore installée : la simulation tourne "
                              "sans guide (le bouton « Y aller » ne fera rien).")
    monde = None
    if chemin_monde(dossier, demande.etage).is_file():
        try:
            monde = charger_monde(dossier, demande.etage)
        except ErreurLieu:
            avertissements.append("Le monde de cet étage est invalide : les piétons ne s'afficheront pas.")

    etat.pont.oublier()
    arguments = ["simuler", "--lieu", dossier, "--etage", demande.etage]
    if not demande.fenetre:
        arguments.append("--sans-fenetre")
    navigation_args = ["navigation", "--lieu", dossier, "--etage", demande.etage, "--simu"]
    if mode == "repetition":
        arguments.append("--jumeau")
        navigation_args += ["--localisation", "unitree"]
    infos = {"lieu": demande.lieu, "etage": demande.etage, "mode": mode}
    try:
        await run_in_threadpool(etat.gestionnaire.lancer, "simulation", "g1-monde", arguments, infos)
        if mode == "repetition":
            await run_in_threadpool(etat.gestionnaire.lancer, "faux_slam", "g1-slam",
                                    ["faux-service", "--jumeau", "--lieu", dossier, "--etage", demande.etage,
                                     "--bruit", f"{BRUIT_REPETITION_M:g}"],
                                    infos)
        if navigation:
            await run_in_threadpool(etat.gestionnaire.lancer, "navigation", "g1-guide", navigation_args, infos)
    except CommandeAbsente as e:
        for role in reversed(ROLES):
            await run_in_threadpool(etat.gestionnaire.arreter, role)
        raise ErreurAtelier(503, f"Impossible de lancer la simulation : {e}.") from None
    etat.simulation = {"lieu": demande.lieu, "etage": demande.etage, "dossier": str(dossier),
                       "monde": monde, "debut": time.time(), "avertissements": avertissements, "mode": mode}
    if navigation:
        avertissement = await run_in_threadpool(_recalage, "demarrer", etat, demande.lieu, demande.etage, mode, dossier)
        if avertissement:
            avertissements.append(avertissement)
    return etat_simulation(etat)


def _recalage(quoi, etat, *args):
    """Vague 7 (section 14.4) : lance ou arrête le nœud recalage avec la navigation (accroches de routes/recalage.py,
    agent Recalage) ; rend un avertissement ou None ; jamais d'exception (la navigation tourne même sans lui)."""
    try:
        if quoi == "demarrer":
            return recalage_mires.demarrer_avec_navigation(etat, *args)
        return recalage_mires.arreter_avec_navigation(etat)
    except Exception as e:      # noqa: BLE001 : le recalage n'empêche jamais la navigation
        return f"Le recalage sur les mires n'a pas pu être {'lancé' if quoi == 'demarrer' else 'arrêté'} : {e}."


def _journal_avant_arret(etat):
    """Journal du conteneur du Jetson gardé dans la séance ouverte, avant « g1-jetson arreter » ; jamais d'exception."""
    try:
        etat.seance.avant_arret_jetson(local=False)
    except Exception:       # noqa: BLE001 : la boîte noire n'empêche jamais d'arrêter le robot
        pass


@routeur.post("/api/simulation/arreter")
async def arreter(request: Request):
    etat = _etat(request)
    if etat.mode() == "robot" and etat.simulation.get("en_cours"):
        # vague 6 (section 13.3) : la boîte noire garde d'abord le journal du conteneur (fini les journaux perdus)
        await run_in_threadpool(_journal_avant_arret, etat)
        await run_in_threadpool(_recalage, "arreter", etat)
        r = await run_in_threadpool(lancer_et_attendre, "g1-jetson", ["arreter"], 60.0) \
            if commande("g1-jetson") is not None else {"code": None, "sortie": "g1-jetson absent"}
        if r["code"] != 0:
            raise ErreurAtelier(502, "Le conteneur du robot ne s'est pas arrêté proprement : vérifiez avec "
                                     "g1-jetson etat, puis g1-jetson arreter.", sortie=r["sortie"])
        etat.simulation["en_cours"] = False
        await run_in_threadpool(etat.gestionnaire.arreter, "relais_jetson")
        return etat_simulation(etat)
    # vague 7 : le recalage d'abord ; puis la navigation, le faux slam_operate et Gazebo (le faux service du scan
    # continue)
    await run_in_threadpool(_recalage, "arreter", etat)
    for role in reversed(ROLES):
        await run_in_threadpool(etat.gestionnaire.arreter, role)
    return etat_simulation(etat)


@routeur.get("/api/simulation/etat")
def lire_etat(request: Request):
    return etat_simulation(_etat(request))


def robot_repere(etat):
    """Vrai si le dernier /reperage/etat (frais) dit le robot repéré."""
    reperage = etat.pont.reperage()
    return bool(reperage and reperage.get("repere") and not reperage.get("perime"))


AVERTISSEMENTS_IMMOBILE = {
    "verrou": ("Le robot est bloqué : le guide refusera d'y aller. Cliquez d'abord sur « Débloquer », puis de "
               "nouveau sur « Y aller »."),
    "pas_en_marche": ("Le robot n'est pas en mode marche : le guide refusera d'y aller. Remettez-le en marche "
                      "(télécommande, ou « Démarrer » dans Piloter), puis de nouveau « Y aller »."),
    # relecture du 01/11/2026 : le pont vers la marche, déjà vu, ne donne plus de nouvelles
    "pont_absent": ("Plus de nouvelles du pont vers la marche : le guide refusera d'y aller. Vérifiez que la "
                    "navigation tourne encore (« Ce qui tourne »), puis de nouveau « Y aller »."),
}


def robot_immobilise(etat, guide_lance=True):
    """Section 12.15 : « verrou », « pas_en_marche » ou « pont_absent » si le guide refusera « Y aller »
    (répétition et robot : verrou posé par l'Atelier ou vu par le pont, mode du robot qui n'est pas la marche,
    pont vers la marche qui ne donne plus de nouvelles alors qu'un guide tourne), sinon None. En simulation, il
    n'y a pas de pont : un verrou resté posé ne compte pas."""
    if etat.mode_navigation() not in ("repetition", "robot"):
        return None
    pont = etat.pont.etat_pont()
    frais = pont if pont and not pont.get("perime") else None
    if (getattr(etat, "arret", None) or {}).get("verrou") or (frais and frais.get("verrou")):
        return "verrou"
    if pont and pont.get("perime") and guide_lance:
        return "pont_absent"
    if frais and frais.get("etat") == "pas_en_marche":
        return "pas_en_marche"
    return None


@routeur.post("/api/guide/aller")
def aller(demande: DemandeAller, request: Request):
    etat = _etat(request)
    cible = verifier_id(demande.cible.strip(), "identifiant de salle ou de nœud")
    if etat.mode_navigation() in ("repetition", "robot") and not robot_repere(etat):
        raise ErreurAtelier(409, MESSAGE_REPERER)
    if etat.simulation is not None:
        # cible connue du lieu simulé ? (sinon le guide la refuserait sans rien dire)
        dossier = dossier_du_lieu(etat.simulation["lieu"])
        try:
            connus = {s.id for s in charger_salles(dossier)} | set(charger_itineraires(dossier).noeuds)
            connus.add("principal")     # le point principal (vague 4, section 11.4)
        except ErreurLieu:
            connus = None
        if connus is not None and cible not in connus:
            raise ErreurAtelier(404, f"« {cible} » n'est ni une salle ni un nœud du lieu "
                                     f"« {etat.simulation['lieu']} ». Placez-la avec Placer › Salle.")
    if not etat.pont.actif:
        raise ErreurAtelier(503, "Pas de liaison avec ROS 2 : "
                            + (etat.pont.erreur or "le pont ROS 2 du serveur n'est pas démarré") + ".")
    # vague 4 (section 11.4) : avec accompagner ou retour, la demande part en JSON (schéma demande_guide)
    message = cible
    if demande.accompagner is not None or demande.retour is not None:
        corps = {"cible": cible, "accompagner": bool(demande.accompagner), "source": "atelier"}
        if demande.retour is not None:
            corps["retour"] = demande.retour
        message = json.dumps(corps)
    ecoute = etat.pont.aller(message)
    reponse = {"envoye": cible, "ecoute": ecoute}
    if message != cible:
        reponse["demande"] = json.loads(message)
    if ecoute == 0:
        reponse["avertissement"] = ("Le guide ne tourne pas : lancez d'abord la simulation (Simuler › Lancer) "
                                    "ou la navigation (Naviguer › Lancer).")
    maitre = etat.pont.dernier("/mouvement/maitre")
    if maitre and maitre.get("maitre") == "pilotage":
        reponse["avertissement"] = ("Le robot est piloté à la main (Réel › Piloter) : le guide refusera "
                                    "d'y aller. Rendez d'abord la main.")
    else:
        # section 12.15 : robot bloqué, pas en mode marche ou pont absent, le guide refuse (la demande n'est
        # pas gardée)
        raison = robot_immobilise(etat, guide_lance=bool(ecoute))
        if raison is not None:
            reponse["avertissement"] = AVERTISSEMENTS_IMMOBILE[raison]
            reponse["immobilise"] = raison
    return reponse


@routeur.post("/api/guide/stop")
async def stop(request: Request):
    etat = _etat(request)
    if etat.pont.actif:
        return {"envoye": "stop", "ecoute": etat.pont.stop()}
    # sans pont ROS 2, on passe par la commande du guide
    try:
        resultat = await run_in_threadpool(lancer_et_attendre, "g1-guide", ["stop"], 15.0)
    except CommandeAbsente:
        raise ErreurAtelier(503, "Impossible d'envoyer l'arrêt : pas de liaison ROS 2 et pas de commande "
                                 "g1-guide. Arrêtez la simulation.") from None
    if resultat["code"] != 0:
        raise ErreurAtelier(500, "g1-guide stop a échoué : arrêtez la simulation.", sortie=resultat["sortie"])
    return {"envoye": "stop", "par": "g1-guide stop"}


# ---------------------------------------------------------------- téléopération du robot simulé

class Teleop:
    """Publie les consignes de vitesse sur /cmd_vel (geometry_msgs/Twist) par le nœud du pont ROS 2.

    Homme mort : le VelocityControl de Gazebo garde la dernière consigne reçue. Sans nouvelle consigne
    non nulle pendant homme_mort secondes, un fil publie donc lui-même une vitesse nulle. L'interface
    renvoie la consigne toutes les 0,2 s tant qu'une flèche est appuyée, puis {0, 0, 0}."""

    def __init__(self, pont, homme_mort=HOMME_MORT_S):
        self.pont = pont
        self.homme_mort = homme_mort
        self.arrets_auto = 0         # vitesses nulles publiées par l'homme mort
        self._verrou = threading.Lock()
        self._pub = None
        self._noeud = None
        self._Twist = None
        self._derniere = None        # instant de la dernière consigne non nulle ; None : robot à l'arrêt
        self._fil = None

    def _publier(self, vx, vy, wz):
        # le publieur vit sur le nœud du pont (même paquet) : pas de second participant DDS ;
        # il est refait si le pont a redémarré
        noeud = self.pont._noeud
        if noeud is None or not self.pont.actif:
            raise RuntimeError(self.pont.erreur or "le pont ROS 2 n'est pas démarré")
        if self._pub is None or self._noeud is not noeud:
            from geometry_msgs.msg import Twist
            self._Twist = Twist
            self._pub = noeud.create_publisher(Twist, "/cmd_vel", 10)
            self._noeud = noeud
        m = self._Twist()
        m.linear.x, m.linear.y, m.angular.z = float(vx), float(vy), float(wz)
        self._pub.publish(m)
        return self._pub.get_subscription_count()

    def envoyer(self, vx, vy, wz):
        """Publie une consigne. Renvoie le nombre d'abonnés à /cmd_vel (0 : personne n'écoute)."""
        with self._verrou:
            ecoute = self._publier(vx, vy, wz)
            if vx or vy or wz:
                self._derniere = time.monotonic()
                if self._fil is None:
                    self._fil = threading.Thread(target=self._veiller, name="homme mort /cmd_vel", daemon=True)
                    self._fil.start()
            else:
                self._derniere = None
        return ecoute

    def _veiller(self):
        while True:
            time.sleep(0.05)
            with self._verrou:
                if self._derniere is not None and time.monotonic() - self._derniere < self.homme_mort:
                    continue
                if self._derniere is not None:
                    self._derniere = None
                    try:
                        self._publier(0.0, 0.0, 0.0)
                        self.arrets_auto += 1
                    except Exception:      # noqa: BLE001 : pont arrêté entre-temps (le serveur s'arrête)
                        pass
                self._fil = None
                return


def _teleop(request):
    t = getattr(request.app.state, "teleop", None)
    if t is None:
        t = request.app.state.teleop = Teleop(_etat(request).pont)
    return t


@routeur.post("/api/simulation/teleop")
def teleop(demande: DemandeTeleop, request: Request):
    etat = _etat(request)
    valeurs = {"vx": demande.vx, "vy": demande.vy, "wz": demande.wz}
    for nom, v in valeurs.items():
        if not math.isfinite(v):
            raise ErreurAtelier(400, f"« {nom} » doit être un nombre fini (m/s ou rad/s), pas {v}.")
    if etat.mode_navigation() == "robot":
        raise ErreurAtelier(409, "Le vrai robot se pilote à sa télécommande, pas depuis l'Atelier.")
    if not (etat.simulation_en_cours() or scan_robot_simule_actif(request.app)):
        raise ErreurAtelier(409, "Il n'y a pas de robot simulé à piloter : lancez la simulation (Simulation › "
                                 "Simuler), ou un scan simulé ou en répétition sans robot. Le vrai "
                                 "robot se pilote à sa télécommande.")
    if not etat.pont.actif:
        raise ErreurAtelier(503, "Pas de liaison avec ROS 2 : "
                            + (etat.pont.erreur or "le pont ROS 2 du serveur n'est pas démarré") + ".")
    # ramenées aux limites du contrat ; « + 0.0 » évite d'écrire -0.0
    consigne = {nom: round(max(-LIMITES_TELEOP[nom], min(LIMITES_TELEOP[nom], v)), 3) + 0.0
                for nom, v in valeurs.items()}
    try:
        ecoute = _teleop(request).envoyer(**consigne)
    except RuntimeError as e:
        raise ErreurAtelier(503, f"Pas de liaison avec ROS 2 : {e}.") from None
    reponse = {"envoye": consigne, "ecoute": ecoute}
    if ecoute == 0:
        reponse["avertissement"] = ("Le robot simulé ne reçoit pas encore les consignes : il n'est peut-être "
                                    "pas encore apparu dans Gazebo.")
    return reponse
