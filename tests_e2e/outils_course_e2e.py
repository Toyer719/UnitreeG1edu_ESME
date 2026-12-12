#!/usr/bin/env python3
"""Outils du critère 47, le mode course (vague 7, section 14.9 du plan) : agent Mode course.

  outils_course_e2e.py pont-course
      contre Gazebo --jumeau (faux G1 avec son seuil de marche), le relais simple du critère 17 (repéré)
      et le pont avec ses défauts :
      1. faux G1 en course (802, sujet d'essai /g1_jumeau/mode) : /pont/etat reste pret (jamais
         pas_en_marche), mode_robot.nom « course », course vrai, message « en mode course » ; /cmd_vel
         vx 0,3 pendant 3 s : 7105 à (0,3 ; 0 ; 0), la vérité avance de 0,9 ± 0,25 m ;
      2. en course et en marche, passé assis (3) : un arrêt, pas_en_marche ; pour 3, 1 et 0 :
         pas_en_marche en moins de 2 s, /cmd_vel 0,3 pendant 2 s ignoré (aucun 7105 non nul), robot
         immobile ; retour en 802 : pret sans mouvement (1,5 s), puis un /cmd_vel neuf le fait marcher ;
      3. tout du long : 7001 à 1 Hz au format « {} », chaque 7105 au format de 10.3, /pont/etat conforme ;
         aucune requête 7101 (le pont ne change jamais le mode du robot).
  outils_course_e2e.py lancement --modes 500,501,801[,802]
      contre le pont lancé par navigation.launch.py (le relais simple tourne encore) : /pont/etat donne ces
      modes_marche ; faux G1 en 802 : pas_en_marche avec « mode course » si 802 n'y est pas, sinon pret
      (« en mode course ») ; puis retour en 501.
  outils_course_e2e.py repetition --api URL --lieu ID --choregraphies DOSSIER
      l'Atelier (lieu dont la course a été refusée par le critère) : GET et PUT …/reglages-robot lisent et
      écrivent robot.course ; répétition (POST /api/simulation/demarrer), repérage, Nav2 ; le pont lancé par
      l'Atelier accepte la course ; faux G1 en 802 : /ws/etat montre « course » ; « Y aller » b204 (sans
      retour) en course : arrive à moins de 0,3 m de b204 (vérité), sans pas_en_marche ; pilotage
      (POST /api/pilotage/demarrer, main prise) : en 802, la danse 604 (zone libre confirmée) et exemple_kpop
      sont refusées (409, MESSAGE_DANSE_EN_COURSE), aucun 7101 au faux G1 ; le joystick fait marcher le
      robot ; en 501 (télécommande simulée), la danse part (7101 550604) ; jamais de 7101 vers 500, 501,
      801 ou 802 ; /pont/etat conforme ; jamais d'erreur 500.

La vérité terrain est /g1_jumeau/odom. Code de sortie : 0 réussi, 1 échoué, 77 en attente (une pièce manque).
"""
import argparse
import json
import math
import os
from pathlib import Path
import sys
import threading
import time

ICI = Path(__file__).resolve().parent
RACINE = ICI.parent
sys.path.insert(0, str(ICI))
sys.path.insert(0, str(RACINE))

from outils_pont_e2e import (Bilan, _nulle, _vitesses, autres_requetes, format_lectures,  # noqa: E402
                             format_requetes)

SEUIL_IMMOBILE_M = 0.02
MODES_DE_MARCHE = (500, 501, 801, 802)       # jamais de 7101 vers eux (aucun logiciel ne change le mode)
EN_ATTENTE = 77
PREFIXE = "critère 47"


def dire(texte):
    print(f"[{PREFIXE}] {texte}", flush=True)


def non_nuls(requetes):
    return [r for r in requetes if not _nulle(r)]


def banc():
    """Le témoin du pont du critère 34 : requêtes, vérité, /pont/etat (validé), et le mode du faux G1."""
    from outils_robot_e2e import Banc
    b = Banc()
    b.noeud.get_logger().info("témoin du critère 47")
    return b


def attendre_mode(t, fsm, delai=5.0):
    """Attend que /pont/etat lise ce mode (7001, une fois par seconde)."""
    fin = time.monotonic() + delai
    while time.monotonic() < fin:
        if (t.dernier_etat().get("mode_robot") or {}).get("fsm") == fsm:
            return True
        time.sleep(0.05)
    return False


# ---------------------------------------------------------------- 1. pont avec ses défauts

def pont_course(args):
    b = Bilan()
    t = banc()
    try:
        if not t.attendre_pret(30):
            print("vérité terrain, /pont/etat ou pont absents")
            return 1
        fin = time.monotonic() + 10.0
        while (t.dernier_etat().get("etat") != "pret" or (t.dernier_etat().get("mode_robot") or {}).get("fsm")
               != 501) and time.monotonic() < fin:
            time.sleep(0.1)
        etat = t.dernier_etat()
        b.verifier(etat.get("etat") == "pret" and etat["mode_robot"]["modes_marche"] == [500, 501, 801, 802],
                   "pont prêt avec ses défauts : modes_marche [500, 501, 801, 802] (marche et course)",
                   f"pont : {etat.get('etat')} {etat.get('mode_robot')}")
        t_debut = time.monotonic()

        dire("1. faux G1 en course (802) : le pont reste prêt, et le robot marche")
        t_course = time.monotonic()
        t.mode(802)
        attendre_mode(t, 802, 3.0)
        time.sleep(1.5)
        etat = t.dernier_etat()
        vus = {e.get("etat") for e in t.etats_entre(t_course)}
        b.verifier(etat.get("etat") == "pret" and "pas_en_marche" not in vus and etat["mode_robot"]["nom"] == "course"
                   and etat["mode_robot"].get("course") is True and etat["mode_robot"]["en_marche"] is True
                   and "en mode course" in etat["message"],
                   f"course (802) : pret, mode_robot.nom « course », « {etat.get('message')} »",
                   f"course : états vus {sorted(vus)}, {etat.get('mode_robot')}, {etat.get('message')}")
        x0, y0, _ = t.pose()
        debut, dernier = t.cmd_vel_pendant((0.3, 0.0, 0.0), 3.0)
        time.sleep(1.5)
        x1, y1, _ = t.pose()
        distance = math.hypot(x1 - x0, y1 - y0)
        mouvement = non_nuls(t.requetes_entre(debut, dernier + 0.6))
        vitesses = {tuple(round(v, 6) for v in _vitesses(r)) for r in mouvement}
        b.verifier(mouvement and vitesses == {(0.3, 0.0, 0.0)},
                   f"en course : {len(mouvement)} ordres 7105 non nuls, tous à (0,3 ; 0 ; 0)",
                   f"en course : ordres envoyés {sorted(vitesses)}")
        b.verifier(abs(distance - 0.9) <= 0.25, f"en course, la vérité avance de {distance:.3f} m (0,9 ± 0,25)",
                   f"en course, la vérité avance de {distance:.3f} m au lieu de 0,9 ± 0,25")
        marche = [e for e in t.etats_entre(debut + 0.3, dernier) if e.get("etat") == "en_mouvement"]
        b.verifier(marche and all("en mode course" in e["message"] for e in marche),
                   f"/pont/etat en_mouvement, « {marche[-1]['message'] if marche else ''} »",
                   f"/pont/etat pendant la marche en course : {marche[-1:] if marche else 'aucun en_mouvement'}")

        dire("2. assis, amorti, pas démarré : toujours refusés ; de retour en course, rien ne repart seul")
        # assis en pleine marche en course : un arrêt, puis plus aucun ordre de marche
        fond = _CmdVelEnFond(t, (-0.3, 0.0, 0.0))
        try:
            time.sleep(1.0)
            t_assis = time.monotonic()
            t.mode(3)
            t_etat = t.attendre_etat("pas_en_marche", 2.5)
            time.sleep(1.5)
        finally:
            fond.arreter()
        apres = non_nuls(t.requetes_entre((t_etat or t_assis) + 0.15))
        arret = [r for r in t.requetes_entre(t_assis) if _nulle(r)]
        b.verifier(t_etat is not None and t_etat - t_assis < 2.0 and arret and not apres,
                   f"assis en pleine marche (course) : pas_en_marche en {(t_etat or t_assis) - t_assis:.2f} s, un "
                   "arrêt, plus aucun ordre de marche", f"assis en marche : état {t.dernier_etat().get('etat')}, "
                   f"{len(arret)} arrêts, {len(apres)} 7105 non nuls après")
        for fsm, mot in ((3, "assis"), (1, "pas démarré"), (0, "pas démarré")):
            t.mode(802)
            t_retour = time.monotonic()
            t_pret = t.attendre_etat("pret", 3.0)
            time.sleep(1.5)
            d = t.deplacement(t_retour)
            b.verifier(t_pret is not None and not non_nuls(t.requetes_entre(t_retour)) and d < SEUIL_IMMOBILE_M,
                       f"de retour en course : pret en {(t_pret or t_retour) - t_retour:.2f} s, sans mouvement "
                       f"({d * 100:.1f} cm)", f"retour en course : {t.dernier_etat().get('etat')}, {d:.3f} m, "
                       f"{len(non_nuls(t.requetes_entre(t_retour)))} 7105 non nuls")
            t_mode = time.monotonic()
            t.mode(fsm)
            t_etat = t.attendre_etat("pas_en_marche", 2.5)
            etat = t.dernier_etat()
            debut, dernier = t.cmd_vel_pendant((0.3, 0.0, 0.0), 2.0)
            time.sleep(0.5)
            d = t.deplacement(debut, dernier + 0.5)
            b.verifier(t_etat is not None and t_etat - t_mode < 2.0 and etat["mode_robot"]["fsm"] == fsm
                       and mot in etat["message"] and not non_nuls(t.requetes_entre(debut)) and d < SEUIL_IMMOBILE_M,
                       f"mode {fsm} : pas_en_marche en {(t_etat or t_mode) - t_mode:.2f} s (« {mot} »), /cmd_vel "
                       f"ignoré, immobile ({d * 100:.1f} cm)",
                       f"mode {fsm} : {etat.get('etat')} {etat.get('message')}, "
                       f"{len(non_nuls(t.requetes_entre(debut)))} 7105 non nuls, {d:.3f} m")
        t.mode(802)
        t_retour = time.monotonic()
        t_pret = t.attendre_etat("pret", 3.0)
        time.sleep(1.5)
        d = t.deplacement(t_retour)
        b.verifier(t_pret is not None and d < SEUIL_IMMOBILE_M and not non_nuls(t.requetes_entre(t_retour)),
                   f"de retour en course : pret sans mouvement ({d * 100:.1f} cm)",
                   f"retour en course : {t.dernier_etat().get('etat')}, {d:.3f} m")
        debut = time.monotonic()
        t.cmd_vel_pendant((-0.3, 0.0, 0.0), 1.5)
        time.sleep(0.8)
        d = t.deplacement(debut)
        b.verifier(d > 0.2, f"/cmd_vel neuf, en course : le robot marche ({d:.2f} m)",
                   f"/cmd_vel neuf en course : {d:.3f} m")
        t_fin = time.monotonic()

        dire("3. lectures du mode, format des 7105, /pont/etat, aucun changement de mode")
        format_lectures(t.lectures_entre(t_debut, t_fin), b, t_fin - t_debut)
        format_requetes(t.requetes_entre(t_debut, t_fin), b)
        toutes = t.requetes_entre(t_debut, t_fin, api=None)
        b.verifier(not autres_requetes(toutes), "sur /api/sport/request : seulement 7105 et 7001 (aucun 7101)",
                   f"autres requêtes : {autres_requetes(toutes)[:3]}")
        b.conformite(t)
        return b.code()
    finally:
        try:
            t.mode(501)
        except Exception:       # noqa: BLE001 : fin du test
            pass
        t.fermer()


class _CmdVelEnFond:
    """/cmd_vel à 20 Hz dans un fil, jusqu'à arreter()."""

    def __init__(self, temoin, consigne):
        self.actif = True
        self.fil = threading.Thread(target=self._boucle, args=(temoin, consigne), daemon=True)
        self.fil.start()

    def _boucle(self, temoin, consigne):
        while self.actif:
            temoin.cmd_vel(*consigne)
            time.sleep(0.05)

    def arreter(self):
        self.actif = False
        self.fil.join(timeout=1.0)


# ---------------------------------------------------------------- 2. le pont lancé par navigation.launch.py

def lancement(args):
    attendus = [int(m) for m in args.modes.split(",")]
    b = Bilan()
    t = banc()
    try:
        fin = time.monotonic() + 30.0
        while (t.dernier_etat().get("mode_robot") or {}).get("modes_marche") is None and time.monotonic() < fin:
            time.sleep(0.1)
        attendre_mode(t, 501, 5.0)
        etat = t.dernier_etat()
        b.verifier((etat.get("mode_robot") or {}).get("modes_marche") == attendus,
                   f"/pont/etat : modes_marche {attendus}", f"/pont/etat : {etat.get('mode_robot')}")
        t_course = time.monotonic()
        t.mode(802)
        if 802 in attendus:
            attendre_mode(t, 802, 3.0)
            time.sleep(1.5)
            etat = t.dernier_etat()
            vus = {e.get("etat") for e in t.etats_entre(t_course)}
            b.verifier("pas_en_marche" not in vus and etat["mode_robot"]["en_marche"] is True
                       and etat["mode_robot"].get("course") is True,
                       f"course acceptée par ce pont : {etat.get('etat')}, « {etat.get('message')} »",
                       f"course : états vus {sorted(vus)}, {etat.get('mode_robot')}")
        else:
            t_etat = t.attendre_etat("pas_en_marche", 2.5)
            etat = t.dernier_etat()
            b.verifier(t_etat is not None and "mode course" in etat["message"] and "marche normale" in etat["message"],
                       f"course refusée par ce pont : pas_en_marche en {(t_etat or t_course) - t_course:.2f} s, "
                       f"« {etat.get('message')} »", f"course : {etat.get('etat')} {etat.get('message')}")
        t.mode(501)
        attendre_mode(t, 501, 3.0)
        b.conformite(t)
        return b.code()
    finally:
        try:
            t.mode(501)
        except Exception:       # noqa: BLE001
            pass
        t.fermer()


# ---------------------------------------------------------------- 3. l'Atelier en répétition

def _api(args, methode, chemin, corps=None, delai=60):
    from critere_18_outils import appel
    code, r = appel(args.api, methode, chemin, corps, delai=delai)
    args.codes.append((methode, chemin, code))
    return code, r


def reglages_par_l_api(args):
    from critere_18_outils import verifier
    import yaml
    url = f"/api/lieux/{args.lieu}/reglages-robot"
    code, r = _api(args, "GET", url)
    verifier(code == 200 and r["course"] is False and r["modes_navigation"] == [500, 501, 801],
             f"GET reglages-robot (lieu qui refuse la course) : {code} {r}")
    code, r = _api(args, "PUT", url, {"robot": {"course": True}})
    verifier(code == 200 and r["reglages"]["course"] is True
             and r["reglages"]["modes_navigation"] == [500, 501, 801, 802], f"PUT robot.course vrai : {code} {r}")
    code, r = _api(args, "PUT", url, {"robot": {"course": "oui"}})
    verifier(code == 422 and r.get("detail") and "Traceback" not in json.dumps(r), f"PUT course « oui » : {code} {r}")
    code, r = _api(args, "PUT", url, {"robot": None})
    verifier(code == 200 and r["reglages"]["fichier"]["robot"] is None and r["reglages"]["course"] is True,
             f"PUT robot null (les défauts) : {code} {r}")
    fiche = yaml.safe_load((Path(os.environ["ATELIER_LIEUX"]) / args.lieu / "lieu.yaml").read_text(encoding="utf-8"))
    verifier("robot" not in fiche, f"lieu.yaml garde une section robot : {fiche.get('robot')}")
    dire("GET et PUT …/reglages-robot : robot.course lu (faux), écrit (vrai), refus en 422, retour aux défauts")


def ws_etat(api):
    """Un message de /ws/etat (le pont vu par l'Atelier)."""
    from websockets.sync.client import connect
    with connect(api.replace("http", "ws", 1) + "/ws/etat", open_timeout=10) as ws:
        return json.loads(ws.recv(timeout=5))


def repetition(args):
    from critere_18_outils import Echec, Ecoute, attendre_relais, demarrer, reperer, verifier
    from critere_36_outils import nav2_actif
    import outils_pilotage_e2e as P
    from atelier.lieu import charger_salles, pilotage as D
    args.codes = []
    ecoute = Ecoute()
    obs = P.Observateur()
    from rclpy.qos import QoSProfile, ReliabilityPolicy
    from std_msgs.msg import Int32
    pub_mode = obs.noeud.create_publisher(Int32, "/g1_jumeau/mode", QoSProfile(
        depth=10, reliability=ReliabilityPolicy.RELIABLE))

    def mode(fsm):
        for _ in range(3):
            pub_mode.publish(Int32(data=int(fsm)))
            time.sleep(0.05)

    def lu(fsm, delai=5.0):
        obs.attendre(lambda: (obs.dernier_etat().get("mode_robot") or {}).get("fsm") == fsm, delai,
                     f"le pont ne lit pas le mode {fsm}")

    try:
        reglages_par_l_api(args)
        debut = time.monotonic()
        demarrer(args.api, args.lieu)
        attendre_relais(args.api, ecoute, args.lieu)
        verifier(obs.attendre_pret(30), "pas de vérité terrain ou de /pont/etat")
        code, r, _ = reperer(args.api, {"lieu": args.lieu, "etage": "rdc"})
        verifier(code == 200 and r.get("repere"), f"POST /api/robot/reperer : {code} {r}")
        obs.attendre(lambda: nav2_actif(obs), 120, "Nav2 n'est pas prêt 120 s après le repérage")
        dire(f"répétition prête, robot repéré, Nav2 prêt en {time.monotonic() - debut:.0f} s")
        etat = obs.dernier_etat()
        verifier((etat.get("mode_robot") or {}).get("modes_marche") == [500, 501, 801, 802],
                 f"le pont lancé par l'Atelier n'accepte pas la course : {etat.get('mode_robot')}")
        mode(802)
        lu(802)
        obs.attendre(lambda: obs.dernier_etat().get("etat") == "pret", 5, "le pont n'est pas prêt en course")
        d = ws_etat(args.api)
        pont = d.get("pont") or {}
        verifier((pont.get("mode_robot") or {}).get("nom") == "course" and "en mode course" in pont.get("message", ""),
                 f"/ws/etat ne montre pas « course » : {pont.get('mode_robot')} {pont.get('message')}")
        dire(f"faux G1 en course : pont prêt (modes [500, 501, 801, 802]) ; /ws/etat : mode_robot.nom "
             f"« {pont['mode_robot']['nom']} », « {pont['message']} »")

        # « Y aller » b204, en course, sans retour
        salle = next(s for s in charger_salles(Path(os.environ["ATELIER_LIEUX"]) / args.lieu) if s.id == "b204")
        t_aller = time.monotonic()
        code, r = _api(args, "POST", "/api/guide/aller", {"cible": "b204", "retour": False}, delai=10)
        verifier(code == 200, f"POST /api/guide/aller b204 : {code} {r}")
        obs.attendre(lambda: obs.guide().get("etat") == "arrive" and obs.guide().get("cible") == "b204", 180,
                     f"pas d'arrivée à b204 en 180 s (guide : {obs.guide().get('etat')})")
        time.sleep(1.0)
        x, y, _ = obs.pose()
        ecart = math.hypot(x - salle.pose.x, y - salle.pose.y)
        with obs.verrou:
            vus = {e.get("etat") for tt, e in obs.etats if tt >= t_aller}
        marche = non_nuls(obs.requetes_entre(t_aller))
        verifier(ecart < 0.3, f"en course, arrivé à {ecart:.2f} m de b204 (0,3 m au plus)")
        verifier("pas_en_marche" not in vus and marche, f"en course : états du pont {sorted(vus)}, {len(marche)} 7105")
        verifier((obs.dernier_etat().get("mode_robot") or {}).get("fsm") == 802, "le robot n'est plus en course")
        dire(f"« Y aller » b204 en course : arrivé en {time.monotonic() - t_aller:.0f} s à {ecart:.2f} m de la salle "
             f"(vérité), {len(marche)} ordres 7105, jamais pas_en_marche")

        # le pilotage en course
        code, r = _api(args, "POST", "/api/pilotage/demarrer", {}, delai=60)
        verifier(code == 200, f"POST /api/pilotage/demarrer : {code} {r}")
        obs.attendre(lambda: _api(args, "GET", "/api/pilotage/etat")[1].get("fsm") == 802, 20,
                     "le nœud pilotage ne lit pas le mode 802")
        P.prendre(args, obs)
        code, r = _api(args, "GET", "/api/pilotage/danses?lire=1")
        verifier(code == 200 and 604 in {x["id"] for x in r["danses"]}, f"lire les danses : {code} {r}")
        t0 = time.monotonic()
        code, r = _api(args, "POST", "/api/pilotage/danse", {"id": 604, "zone_libre": True})
        verifier(code == 409 and r.get("detail") == D.MESSAGE_DANSE_EN_COURSE, f"danse 604 en course : {code} {r}")
        code, r2 = _api(args, "POST", "/api/pilotage/choregraphies/exemple_kpop/jouer", {"zone_libre": True})
        verifier(code == 409 and r2.get("detail") == D.MESSAGE_DANSE_EN_COURSE, f"exemple_kpop en course : {code} {r2}")
        time.sleep(1.0)
        envoyees = [p for _, api_id, p in obs.requetes_sport(t0) if api_id == 7101]
        verifier(not envoyees and obs.robot().get("danse") is None, f"7101 envoyé en course : {envoyees}")
        dire(f"en course : danse 604 et exemple_kpop refusées (409, « {r['detail'][:60]}… »), aucun 7101")
        j = P.Joystick(args.api)
        try:
            time.sleep(0.3)
            t_j = time.monotonic()
            j.tenir(0.3, 0.0, 0.0, 1.5)
            time.sleep(1.0)
            d = obs.deplacement(t_j)
            verifier(not j.refus(t_j) and d > 0.2, f"joystick en course : {d:.2f} m, refus {j.refus(t_j)[:1]}")
        finally:
            j.fermer()
        dire(f"joystick en course : le robot marche ({d:.2f} m)")
        mode(501)                                  # la télécommande : marche normale
        obs.attendre(lambda: _api(args, "GET", "/api/pilotage/etat")[1].get("fsm") == 501, 10,
                     "le nœud pilotage ne lit pas le mode 501")
        time.sleep(1.2)
        t1 = time.monotonic()
        code, r = _api(args, "POST", "/api/pilotage/danse", {"id": 604, "zone_libre": True})
        verifier(code == 200, f"danse 604 en marche normale : {code} {r}")
        verifier([p for _, api_id, p in obs.requetes_sport(t1) if api_id == 7101] == [{"data": 550604}],
                 "7101 {data: 550604} pas reçu en marche normale")
        obs.attendre(lambda: obs.robot().get("fsm") == 550604, 3, "le faux G1 ne danse pas")
        dire("en marche normale (501) : la danse 604 part (7101 550604)")
        code, r = _api(args, "POST", "/api/pilotage/arret", {})
        verifier(code == 200, f"ARRÊT : {code} {r}")
        obs.attendre(lambda: obs.robot().get("fsm") == 501, 30, "le faux G1 ne revient pas en 501 après la danse")

        def finie():
            e = _api(args, "GET", "/api/pilotage/etat")[1]
            return e.get("danse") is None and e.get("fsm") == 501
        obs.attendre(finie, 15, "le pilotage ne voit pas la fin de la danse")    # lecture du mode : 1 Hz
        P.rendre(args, obs)
        code, r = _api(args, "POST", "/api/pilotage/arreter", {}, delai=30)
        verifier(code == 200, f"POST /api/pilotage/arreter : {code} {r}")

        # tout du long
        changements = [p for _, api_id, p in obs.requetes_sport(debut) if api_id == 7101
                       and isinstance(p, dict) and p.get("data") in MODES_DE_MARCHE]
        verifier(not changements, f"7101 vers un mode de marche : {changements}")
        verifier(not obs.non_conformes, f"/pont/etat non conforme : {obs.non_conformes[:2]}")
        verifier(not obs.pilotage_non_conformes, f"/pilotage/etat non conforme : {obs.pilotage_non_conformes[:2]}")
        erreurs = [c for c in args.codes if c[2] >= 500]
        verifier(not erreurs, f"erreurs 500 : {erreurs}")
        dire(f"jamais de 7101 vers un mode de marche ; /pont/etat ({len(obs.etats)}) et /pilotage/etat conformes ; "
             f"{len(args.codes)} appels à l'API, aucune erreur 500")
        return 0
    except Echec as e:
        print(f"[{PREFIXE}] ÉCHEC : {e}", flush=True)
        return 1
    finally:
        obs.fermer()
        ecoute.fermer()


def main(argv=None):
    p = argparse.ArgumentParser(prog="outils_course_e2e.py", description=__doc__.split("\n")[0])
    sous = p.add_subparsers(dest="action", required=True)
    s = sous.add_parser("pont-course")
    s.set_defaults(f=pont_course)
    s = sous.add_parser("lancement")
    s.add_argument("--modes", required=True)
    s.set_defaults(f=lancement)
    s = sous.add_parser("repetition")
    s.add_argument("--api", required=True)
    s.add_argument("--lieu", required=True)
    s.add_argument("--choregraphies", default=str(RACINE / "choregraphies"))
    s.set_defaults(f=repetition)
    args = p.parse_args(argv)
    os.environ.setdefault("PYTHONUNBUFFERED", "1")
    return args.f(args)


if __name__ == "__main__":
    sys.exit(main())
