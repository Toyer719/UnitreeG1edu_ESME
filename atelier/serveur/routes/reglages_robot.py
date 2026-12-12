"""Les réglages du robot dans un lieu (vague 7, sections 14.5 à 14.8 du plan) : agent Mode course.

  GET /api/lieux/{id}/reglages-robot     {lieu, robot, recalage (complétés par les défauts : atelier.lieu.recalage
                                         reglages_robot, reglages_recalage), fichier: {robot, recalage} (ce qui est
                                         écrit dans lieu.yaml, None : les défauts), defauts: {robot, recalage},
                                         modes_navigation, course, maintenant: {navigation, mode_robot, modes_pont,
                                         course_acceptee, a_relancer}}
  PUT /api/lieux/{id}/reglages-robot {robot?, recalage?}
                                         écrit ces sections de lieu.yaml (atelier.lieu.recalage.ecrire_reglages ;
                                         le reste du fichier ne change pas) ; {enregistre, rapport, reglages} comme les
                                         autres PUT (4.4) ; 422 en français si une valeur est fausse

PUT, section par section : une section absente ne change pas ; un objet change seulement les champs qu'il donne (un
champ à null est retiré : sa valeur par défaut revient) ; null retire toute la section (les défauts reviennent). Ex.
{"robot": {"course": false}} refuse la course sans toucher à la caméra de la tête.

Le mode course (robot.course), la position et le champ de la caméra de la tête (robot.camera_tete) et le recalage
(recalage) : la fenêtre « Réglages du robot » (js/coque/reglages_robot.js). Un changement de robot.course compte au
prochain lancement de la navigation (navigation.launch.py, course:=auto, donne au pont modes_marche) : « maintenant »
dit ce que la navigation qui tourne accepte (le dernier /pont/etat) et s'il faut la relancer. Aucun de ces réglages
ne change le mode du robot : la course se choisit à la télécommande. Erreurs en français, jamais d'erreur 500.
"""
import copy
from typing import Any

from fastapi import APIRouter, Body, Request
from fastapi.concurrency import run_in_threadpool

from atelier.lieu import ErreurLieu
from atelier.lieu import recalage as R

from ..communs import ErreurAtelier, dossier_du_lieu, erreur_validation, fiche_du_lieu, rapport_du_lieu

routeur = APIRouter(tags=["réglages du robot"])

SECTIONS = ("robot", "recalage")


def _maintenant(request):
    """Ce que la navigation qui tourne accepte (dernier /pont/etat frais), sans jamais lever d'exception."""
    try:
        etat = request.app.state.atelier
        navigation = etat.mode_navigation()
        pont = etat.pont.etat_pont() if getattr(etat, "pont", None) is not None else None
    except Exception:       # noqa: BLE001 : pas d'état du serveur (tests) : rien ne tourne
        return {"navigation": None, "mode_robot": None, "modes_pont": None, "course_acceptee": None}
    mode = (pont or {}).get("mode_robot") if pont and not pont.get("perime") else None
    modes_pont = list(mode.get("modes_marche") or []) if isinstance(mode, dict) and mode.get("modes_marche") else None
    resume = None
    if isinstance(mode, dict) and mode.get("fsm") is not None:
        resume = {"fsm": mode.get("fsm"), "nom": mode.get("nom"), "course": mode.get("fsm") == R.MODE_COURSE,
                  "en_marche": mode.get("en_marche")}
    return {"navigation": navigation, "mode_robot": resume, "modes_pont": modes_pont,
            "course_acceptee": None if modes_pont is None else R.MODE_COURSE in modes_pont}


def reponse_reglages(dossier, maintenant=None):
    """Le corps de GET : réglages complétés, ce qui est écrit dans lieu.yaml, défauts et modes de la navigation."""
    fiche = fiche_du_lieu(dossier)
    robot = R.reglages_robot(fiche)
    modes = R.modes_navigation(fiche)
    maintenant = dict(maintenant or {"navigation": None, "mode_robot": None, "modes_pont": None,
                                     "course_acceptee": None})
    # la navigation qui tourne n'a pas les modes du lieu : le changement compte à son prochain lancement
    maintenant["a_relancer"] = bool(maintenant.get("modes_pont") is not None
                                    and sorted(maintenant["modes_pont"]) != sorted(modes))
    return {
        "lieu": dossier.name, "robot": robot, "recalage": R.reglages_recalage(fiche),
        "fichier": {"robot": copy.deepcopy(fiche.robot), "recalage": copy.deepcopy(fiche.recalage)},
        "defauts": {"robot": copy.deepcopy(R.ROBOT_DEFAUT), "recalage": copy.deepcopy(R.RECALAGE_DEFAUT)},
        "modes_navigation": modes, "course": bool(robot["course"]), "maintenant": maintenant,
    }


def fusionner(actuelle, donnee):
    """La section après un PUT : None retire la section ; un objet change les champs donnés (null : retiré)."""
    if donnee is None:
        return {}
    resultat = copy.deepcopy(actuelle or {})
    for cle, valeur in donnee.items():
        if valeur is None:
            resultat.pop(cle, None)
        else:
            resultat[cle] = copy.deepcopy(valeur)
    return resultat


def lire_corps(donnees):
    """{section: valeur} du corps d'un PUT ; 422 en français s'il est mal formé."""
    if not isinstance(donnees, dict):
        raise ErreurAtelier(422, "Réglages du robot : il faut un objet JSON {robot, recalage}.")
    inconnus = sorted(set(donnees) - set(SECTIONS))
    if inconnus:
        raise ErreurAtelier(422, f"Réglages du robot : champ inconnu « {inconnus[0]} » (seulement robot et "
                                 "recalage).")
    if not donnees:
        raise ErreurAtelier(422, "Réglages du robot : rien à enregistrer (ni robot, ni recalage).")
    for section, valeur in donnees.items():
        if valeur is not None and not isinstance(valeur, dict):
            raise ErreurAtelier(422, f"Réglages du robot : « {section} » doit être un objet (ou null pour revenir "
                                     "aux valeurs par défaut).")
    return donnees


def ecrire(dossier, donnees, maintenant=None):
    """PUT : fusionne, valide (schéma lieu) et écrit lieu.yaml ; renvoie {enregistre, rapport, reglages}."""
    donnees = lire_corps(donnees)
    fiche = fiche_du_lieu(dossier)
    nouvelles = {}
    for section in SECTIONS:
        if section in donnees:
            nouvelles[section] = fusionner(getattr(fiche, section), donnees[section])
    try:
        R.ecrire_reglages(dossier, robot=nouvelles.get("robot"), recalage=nouvelles.get("recalage"))
    except ErreurLieu as e:
        raise erreur_validation("lieu.yaml", e.erreurs) from None
    return {"enregistre": ["lieu.yaml"], "rapport": rapport_du_lieu(dossier),
            "reglages": reponse_reglages(dossier, maintenant)}


@routeur.get("/api/lieux/{id_lieu}/reglages-robot")
async def lire_reglages(id_lieu: str, request: Request):
    dossier = dossier_du_lieu(id_lieu)
    return await run_in_threadpool(reponse_reglages, dossier, _maintenant(request))


@routeur.put("/api/lieux/{id_lieu}/reglages-robot")
async def ecrire_reglages(id_lieu: str, request: Request, donnees: Any = Body(None)):
    dossier = dossier_du_lieu(id_lieu)
    return await run_in_threadpool(ecrire, dossier, donnees, _maintenant(request))
