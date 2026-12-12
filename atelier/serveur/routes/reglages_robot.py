"""Les réglages du robot dans un lieu (vague 7, sections 14.5 à 14.7 du plan) : agent Mode course.

  GET /api/lieux/{id}/reglages-robot     {robot, recalage (complétés par les défauts : atelier.lieu.recalage
                                         reglages_robot, reglages_recalage), defauts: {robot, recalage},
                                         modes_navigation}
  PUT /api/lieux/{id}/reglages-robot {robot?, recalage?}
                                         écrit ces sections de lieu.yaml (atelier.lieu.recalage.ecrire_reglages ;
                                         le reste du fichier ne change pas) ; {enregistre, rapport} comme les autres
                                         PUT (4.4) ; 422 en français si une valeur est fausse

Le mode course (robot.course), la position et le champ de la caméra de la tête (robot.camera_tete) et le recalage
(recalage) : la fenêtre « Réglages du robot » (js/coque/reglages_robot.js). Un changement de robot.course compte au
prochain lancement de la navigation. Squelette livré par l'agent Contrats : chaque route répond 501 tant que l'agent
Mode course ne l'a pas écrite.
"""
from typing import Any

from fastapi import APIRouter, Body, Request

from ..communs import pas_encore_fait

routeur = APIRouter(tags=["réglages du robot"])


def _pas_encore_fait(quoi):
    return pas_encore_fait(quoi, "Mode course", "14.6")


@routeur.get("/api/lieux/{id_lieu}/reglages-robot")
def lire_reglages(id_lieu: str, request: Request):
    raise _pas_encore_fait("les réglages du robot")


@routeur.put("/api/lieux/{id_lieu}/reglages-robot")
def ecrire_reglages(id_lieu: str, request: Request, donnees: Any = Body(None)):
    raise _pas_encore_fait("enregistrer les réglages du robot")
