"""Le recalage du robot sur les mires des points, depuis l'Atelier (vague 7, section 14.4 du plan) : agent Recalage.

  GET  /api/recalage/etat              {lance, tourne, etat: dernier /recalage/etat (avec age_recu_s) ou null,
                                       processus, automatique, points: les points de la navigation qui ont une mire}
  POST /api/recalage/recaler {salle?}  « Recaler maintenant » : /recalage/demande {action: recaler} (schéma
                                       demande_recalage, source atelier) ; 200 {envoye, ecoutent, id, salle} ; 409
                                       sans nœud recalage, robot en route ou recalage déjà en cours ; 404 point
                                       inconnu ; 422 point sans mire ; 503 sans liaison ROS 2
  POST /api/recalage/annuler           /recalage/demande {action: annuler} ; 200 {envoye, ecoutent, id} ; le robot
                                       ne se replace plus, la visite continue (un retour prévu part quand même) :
                                       ce n'est pas un ARRÊT
  POST /api/recalage/demarrer {lieu, etage?}   g1-recalage (rôle recalage), à la main ; d'habitude lancé avec la
                                       navigation (demarrer_avec_navigation) ; sans navigation lancée par l'Atelier,
                                       les réglages du vrai robot (pont suivi, modèle des pas du robot)
  POST /api/recalage/arreter           arrête le nœud recalage lancé par l'Atelier

Accroches appelées par routes/simulation.py (jamais d'exception, jamais bloquantes) :
  demarrer_avec_navigation(etat, lieu, etage, mode, dossier)  après le lancement de la navigation (simu, repetition,
        robot) : lance g1-recalage --lieu <dossier> --etage <etage> (rôle « recalage » de etat.gestionnaire, sur le
        PC) si l'étage a au moins une mire ; en simulation avec suivre_pont:=false (pas de pont) ; modèle des pas
        « simulation » en simulation et en répétition, « robot » sinon ; rend un avertissement en français, ou None ;
  arreter_avec_navigation(etat)  avant l'arrêt de la navigation : arrête le rôle « recalage ».

Le nœud « tourne » quand son /recalage/etat a moins de DELAI_ETAT_S (il publie 2 fois par seconde ; il peut avoir été
lancé par l'Atelier ou à la main avec g1-recalage). Erreurs en français, jamais d'erreur 500 ; aucun nom de sujet ROS
dans les phrases (seulement dans « sortie », le détail technique).
"""
import asyncio
import itertools
import json
import time

from fastapi import APIRouter, Request
from starlette.concurrency import run_in_threadpool

from atelier.lieu import recalage as R
from atelier.lieu.validation import valider_donnees

from ..communs import ErreurAtelier, dossier_du_lieu, etage_du_lieu, verifier_id
from ..processus import CommandeAbsente, commande

routeur = APIRouter(tags=["recalage"])
ROLE = "recalage"
COMMANDE = "g1-recalage"
DELAI_ETAT_S = 3.0              # /recalage/etat plus vieux : le nœud recalage ne tourne pas (il publie 2 fois/s)
ATTENTE_DEMARRAGE_S = 1.5       # g1-recalage qui s'arrête dans ce délai (démarrage à la main) : erreur tout de suite
# États du guide où le robot roule ou peut repartir tout de suite (comme ETATS_ACTIFS de g1_nav/guide.py)
ETATS_GUIDE_EN_ROUTE = ("en_route", "retour", "bloque", "detour", "attente_passage", "attente_visiteur", "perdu")
MESSAGE_PAS_DE_NOEUD = ("Le recalage ne tourne pas : il démarre quand vous lancez la simulation ou la navigation d'un "
                        "étage qui a au moins une mire. Lancez-la (ou relancez-la) d'abord.")
MESSAGE_SANS_MIRE_LIEU = ("Cet étage n'a pas encore de mire : ajoutez-en une à un point (Placer › Mire ArUco), "
                          "enregistrez, puis relancez la navigation.")
MESSAGE_EN_ROUTE = "Le robot est en route : le recalage se fait une fois arrivé (ou après l'ARRÊT du trajet)."
MESSAGE_EN_COURS = "Un recalage est déjà en cours : attendez qu'il finisse, ou « Annuler »."
MESSAGE_ANNULE = "Recalage annulé : le robot ne se replace plus. Pour arrêter le robot, cliquez sur ARRÊT."
_numeros = itertools.count(1)


def _etat(request):
    return request.app.state.atelier


async def _corps(request):
    texte = await request.body()
    if not texte:
        return {}
    try:
        d = json.loads(texte)
    except ValueError:
        raise ErreurAtelier(400, "Le corps de la demande n'est pas du JSON valable.") from None
    if d is None:
        return {}
    if not isinstance(d, dict):
        raise ErreurAtelier(400, "Le corps de la demande doit être un objet JSON.")
    return d


# ---------------------------------------------------------------- ce qui tourne

def _points_a_mire(dossier, etage):
    """[{salle, nom, numero, montage, arret}] des points de l'étage qui ont une mire ; [] si le lieu est illisible."""
    try:
        from atelier.lieu import charger_salles
        from atelier.lieu.mires import mire_complete
        points = []
        for s in charger_salles(dossier):
            if s.etage == etage and s.mire:
                m = mire_complete(s.mire)
                points.append({"salle": s.id, "nom": s.nom, "numero": int(m["numero"]), "montage": m["montage"],
                               "arret": m["arret"]})
        return points
    except Exception:       # noqa: BLE001 : un lieu illisible est signalé ailleurs (Vérifier le lieu)
        return []


def _lieu_courant(etat):
    """{lieu, etage, dossier, mode} de la navigation qui tourne (ou du nœud recalage lancé à la main), ou None."""
    mode = etat.mode_navigation()
    if mode is not None and etat.simulation:
        s = etat.simulation
        return {"lieu": s["lieu"], "etage": s["etage"], "dossier": s["dossier"], "mode": mode}
    p = etat.gestionnaire.processus.get(ROLE)
    if p is not None and p.en_cours and p.infos.get("dossier"):
        return {k: p.infos.get(k) for k in ("lieu", "etage", "dossier", "mode")}
    return None


def _dernier_etat(etat):
    """Dernier /recalage/etat reçu par le serveur (avec age_recu_s), ou None."""
    if not etat.pont.actif:
        return None
    try:
        return etat.pont.dernier(R.SUJET_ETAT)
    except Exception:       # noqa: BLE001 : pont en cours d'arrêt
        return None


def _tourne(dernier):
    return dernier is not None and dernier.get("age_recu_s", 1e9) <= DELAI_ETAT_S


def _guide_en_route(etat):
    try:
        g = etat.pont.dernier("/guide/etat") if etat.pont.actif else None
    except Exception:       # noqa: BLE001
        g = None
    return g is not None and g.get("age_recu_s", 1e9) <= 2.0 and g.get("etat") in ETATS_GUIDE_EN_ROUTE


def _arguments(dossier, etage, mode):
    """Arguments de g1-recalage : le lieu, l'étage ; sans pont en simulation ; modèle des pas selon le mode. Sans
    mode connu (None : la navigation n'a pas été lancée par l'Atelier, peut-être au terminal sur le vrai robot),
    les réglages du vrai robot, les plus prudents : pont suivi (verrou, mode de marche) et modèle des pas du robot."""
    return ["--lieu", str(dossier), "--etage", str(etage), "--", "--ros-args",
            "-p", f"suivre_pont:={'false' if mode == 'simu' else 'true'}",
            "-p", f"modele:={'simulation' if mode in ('simu', 'repetition') else 'robot'}"]


# ---------------------------------------------------------------- accroches de la navigation

def demarrer_avec_navigation(etat, lieu, etage, mode, dossier):
    """Lance le nœud recalage avec la navigation (accroche de routes/simulation.py), si l'étage a une mire. Rend un
    avertissement (texte) ou None ; ne lève jamais d'exception : la navigation tourne même sans recalage."""
    try:
        points = _points_a_mire(dossier, etage)
        if not points:
            return None                     # rien à recaler : pas de nœud (les lieux sans mire ne changent pas)
        if commande(COMMANDE) is None:
            return ("Le recalage sur les mires n'est pas installé (commande g1-recalage absente) : la navigation "
                    "tourne sans lui.")
        etat.gestionnaire.lancer(ROLE, COMMANDE, _arguments(dossier, etage, mode),
                                 {"lieu": lieu, "etage": etage, "dossier": str(dossier), "mode": mode})
        return None
    except CommandeAbsente:
        return ("Le recalage sur les mires n'est pas installé (commande g1-recalage absente) : la navigation "
                "tourne sans lui.")
    except Exception as e:      # noqa: BLE001 : jamais d'exception vers la simulation
        return f"Le recalage sur les mires n'a pas pu être lancé : {e}. La navigation tourne sans lui."


def arreter_avec_navigation(etat):
    """Arrête le nœud recalage avant la navigation (accroche de routes/simulation.py) ; jamais d'exception."""
    try:
        if etat.gestionnaire.processus.get(ROLE) is not None:
            etat.gestionnaire.arreter(ROLE)
    except Exception as e:      # noqa: BLE001
        return f"Le recalage sur les mires ne s'est pas arrêté proprement : {e}."
    return None


# ---------------------------------------------------------------- routes

@routeur.get("/api/recalage/etat")
def etat_recalage(request: Request):
    """L'état du recalage : le nœud tourne-t-il, son dernier état, les points de la navigation qui ont une mire."""
    etat = _etat(request)
    dernier = _dernier_etat(etat)
    courant = _lieu_courant(etat)
    points = _points_a_mire(courant["dossier"], courant["etage"]) if courant else []
    automatique = None
    if dernier is not None:
        automatique = bool(dernier.get("automatique"))
    elif courant:
        try:
            automatique = bool(R.reglages_recalage(courant["dossier"])["automatique"])
        except Exception:       # noqa: BLE001 : lieu.yaml illisible
            automatique = None
    return {"lance": etat.gestionnaire.en_cours(ROLE), "tourne": _tourne(dernier), "etat": dernier,
            "processus": etat.gestionnaire.etat().get(ROLE), "automatique": automatique, "points": points,
            "lieu": courant["lieu"] if courant else None, "etage": courant["etage"] if courant else None}


def _exiger_pont(etat):
    if not etat.pont.actif:
        raise ErreurAtelier(503, "L'Atelier n'a pas de liaison ROS 2 : relancez-le avec g1-atelier.",
                            sortie=etat.pont.erreur or "pont ROS 2 du serveur arrêté")


def _publier(etat, demande):
    erreurs = valider_donnees("demande_recalage", demande)
    if erreurs:                                  # ne devrait jamais arriver : la demande est faite ici
        raise ErreurAtelier(400, "Demande de recalage refusée.", erreurs)
    try:
        return etat.pont.publier_json(R.SUJET_DEMANDE, demande)
    except RuntimeError as e:
        raise ErreurAtelier(503, "L'Atelier n'a pas de liaison ROS 2 : relancez-le avec g1-atelier.",
                            sortie=str(e)) from None


@routeur.post("/api/recalage/recaler")
async def recaler(request: Request):
    """« Recaler maintenant » : le point donné, sinon celui dont la pose d'arrivée est la plus proche du robot."""
    etat = _etat(request)
    d = await _corps(request)
    salle = d.get("salle")
    if salle is not None:
        verifier_id(salle, "identifiant de point")
    _exiger_pont(etat)
    courant = _lieu_courant(etat)
    dernier = _dernier_etat(etat)
    if not _tourne(dernier):
        sans_mire = courant is not None and not _points_a_mire(courant["dossier"], courant["etage"])
        raise ErreurAtelier(409, MESSAGE_SANS_MIRE_LIEU if sans_mire else MESSAGE_PAS_DE_NOEUD,
                            sortie="aucun /recalage/etat récent (nœud recalage, g1-recalage)")
    if salle is not None and courant is not None:
        from atelier.lieu import charger_salles
        try:
            salles = {s.id: s for s in charger_salles(courant["dossier"])}
        except Exception as e:      # noqa: BLE001
            raise ErreurAtelier(422, "salles.yaml est illisible : vérifiez le lieu (Vérifier le lieu).",
                                sortie=str(e)) from None
        if salle not in salles or salles[salle].etage != courant["etage"]:
            raise ErreurAtelier(404, f"Le point « {salle} » n'existe pas à cet étage.")
        if not salles[salle].mire:
            raise ErreurAtelier(422, f"Le point « {salles[salle].nom} » n'a pas de mire : ajoutez-en une (Placer › "
                                     "Mire ArUco), ou choisissez un autre point.")
    if _guide_en_route(etat):
        raise ErreurAtelier(409, MESSAGE_EN_ROUTE)
    if R.recalage_en_cours(dernier, dernier.get("age_recu_s")):
        raise ErreurAtelier(409, MESSAGE_EN_COURS)
    ident = f"atelier-{time.strftime('%H%M%S')}-{next(_numeros)}"
    demande = {"version": 1, "id": ident, "action": "recaler", "source": "atelier"}
    if salle is not None:
        demande["salle"] = salle
    ecoutent = _publier(etat, demande)
    return {"envoye": True, "ecoutent": ecoutent, "id": ident, "salle": salle,
            "detail": "Recalage demandé : le robot regarde la mire du point." if ecoutent else
            "Demande envoyée, mais le recalage ne l'a pas encore reçue."}


@routeur.post("/api/recalage/annuler")
async def annuler(request: Request):
    """Annule le recalage en cours : le robot ne se replace plus, la visite continue (un retour à l'accueil prévu
    part quand même, décision D2 de la vague 7) ; pour arrêter le robot : ARRÊT."""
    etat = _etat(request)
    await _corps(request)
    _exiger_pont(etat)
    ident = f"atelier-{time.strftime('%H%M%S')}-{next(_numeros)}"
    ecoutent = _publier(etat, {"version": 1, "id": ident, "action": "annuler", "source": "atelier"})
    return {"envoye": ecoutent > 0, "ecoutent": ecoutent, "id": ident,
            "detail": MESSAGE_ANNULE if ecoutent else "Aucun recalage ne tourne."}


@routeur.post("/api/recalage/demarrer")
async def demarrer(request: Request):
    """Lance g1-recalage à la main (rôle recalage) ; d'habitude, il démarre avec la navigation."""
    etat = _etat(request)
    d = await _corps(request)
    lieu = d.get("lieu")
    if lieu is None:
        raise ErreurAtelier(422, "Choisissez le lieu (champ lieu).")
    dossier = dossier_du_lieu(lieu)
    etage = d.get("etage")
    if etage is None:
        from atelier.lieu.principal import point_principal
        principal = point_principal(dossier)
        if principal is None:
            raise ErreurAtelier(422, "Ce lieu n'a pas de point principal : précisez l'étage (champ etage).")
        etage = principal.etage
    verifier_id(etage, "identifiant d'étage")
    etage_du_lieu(dossier, etage)
    _exiger_pont(etat)
    mode = etat.mode_navigation()        # None : navigation lancée hors de l'Atelier → réglages du vrai robot
    arguments = _arguments(dossier, etage, mode)
    try:
        await run_in_threadpool(etat.gestionnaire.lancer, ROLE, COMMANDE, arguments,
                                {"lieu": lieu, "etage": etage, "dossier": str(dossier), "mode": mode})
    except CommandeAbsente as e:
        raise ErreurAtelier(503, str(e)) from None
    fin = time.monotonic() + ATTENTE_DEMARRAGE_S
    while time.monotonic() < fin:
        if not etat.gestionnaire.en_cours(ROLE):
            lignes = etat.gestionnaire.etat().get(ROLE, {}).get("dernieres_lignes", [])
            raise ErreurAtelier(502, "Le recalage s'est arrêté au démarrage : voir le détail.",
                                sortie="\n".join(lignes))
        await asyncio.sleep(0.25)
    reponse = {"lance": True, "detail": "Recalage démarré : le robot se recalera en arrivant aux points qui ont une "
                                        "mire.", "arguments": arguments}
    if not _points_a_mire(dossier, etage):
        reponse["avertissement"] = MESSAGE_SANS_MIRE_LIEU
    return reponse


@routeur.post("/api/recalage/arreter")
async def arreter(request: Request):
    """Arrête le nœud recalage lancé par l'Atelier (un pas en cours est arrêté : vitesse nulle)."""
    etat = _etat(request)
    if not etat.gestionnaire.en_cours(ROLE):
        return {"arrete": False, "detail": "Le recalage n'a pas été lancé par l'Atelier : rien à arrêter."}
    await run_in_threadpool(etat.gestionnaire.arreter, ROLE)
    return {"arrete": True, "detail": "Recalage arrêté."}
