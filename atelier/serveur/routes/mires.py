"""Les mires ArUco des points (vague 7, sections 14.2 et 14.3 du plan) : agent ArUco.

  GET /api/lieux/{id}/mires              {mires: [{salle, nom, etage, mire (complétée par les défauts), poses
                                         (atelier.lieu.mires.poses_de_la_mire), visible, raison}], prochain_numero,
                                         numeros_libres}
  GET /api/lieux/{id}/mires.pdf          le PDF de toutes les mires du lieu (application/pdf, une page A4 par mire,
                                         dans l'ordre de salles.yaml, le point principal d'abord) ; 404 sans mire
  GET /api/lieux/{id}/mires/{salle}.pdf  le PDF d'une mire ; 404 point inconnu ou sans mire

Le PDF est fait par atelier.mires.pdf_mires (le même que « g1-mire imprimer --lieu L »). Squelette livré par l'agent
Contrats : chaque route répond 501 tant que l'agent ArUco ne l'a pas écrite.
"""
from fastapi import APIRouter, Request

from ..communs import pas_encore_fait

routeur = APIRouter(tags=["mires"])


def _pas_encore_fait(quoi):
    return pas_encore_fait(quoi, "ArUco", "14.3")


@routeur.get("/api/lieux/{id_lieu}/mires")
def liste_mires(id_lieu: str, request: Request):
    raise _pas_encore_fait("la liste des mires du lieu")


@routeur.get("/api/lieux/{id_lieu}/mires.pdf")
def pdf_lieu(id_lieu: str, request: Request):
    raise _pas_encore_fait("le PDF des mires du lieu")


@routeur.get("/api/lieux/{id_lieu}/mires/{salle}.pdf")
def pdf_salle(id_lieu: str, salle: str, request: Request):
    raise _pas_encore_fait("le PDF de la mire d'un point")
