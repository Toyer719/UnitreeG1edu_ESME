"""Le recalage du robot sur les mires des points, depuis l'Atelier (vague 7, section 14.4 du plan) : agent Recalage.

  GET  /api/recalage/etat              {lance, etat: dernier /recalage/etat (avec age_recu_s) ou null, processus,
                                       automatique}
  POST /api/recalage/recaler {salle?}  « Recaler maintenant » : /recalage/demande {action: recaler} (schéma
                                       demande_recalage) ; 200 {envoye, id, salle} ; 409 sans nœud recalage, robot
                                       en route ou recalage déjà en cours ; 404 point inconnu ; 422 point sans mire
  POST /api/recalage/annuler           /recalage/demande {action: annuler} ; 200 {envoye, id}
  POST /api/recalage/demarrer {lieu, etage}   g1-recalage (rôle recalage), à la main ; d'habitude lancé avec la
                                       navigation (demarrer_avec_navigation)
  POST /api/recalage/arreter           arrête le nœud recalage

Accroches livrées par l'agent Contrats, appelées par routes/simulation.py (jamais d'exception, jamais bloquantes) :
  demarrer_avec_navigation(etat, lieu, etage, mode, dossier)  après le lancement de la navigation (simu, repetition,
        robot) : lance g1-recalage --lieu … --etage … (rôle « recalage » de etat.gestionnaire, sur le PC ; en
        simulation avec suivre_pont:=false) ; rend un avertissement en français, ou None ;
  arreter_avec_navigation(etat)  avant l'arrêt de la navigation : arrête le rôle « recalage ».

Squelette : les routes répondent 501 tant que l'agent Recalage ne les a pas écrites ; les accroches ne font rien.
"""
from fastapi import APIRouter, Request

from ..communs import pas_encore_fait

routeur = APIRouter(tags=["recalage"])
ROLE = "recalage"


def _pas_encore_fait(quoi):
    return pas_encore_fait(quoi, "Recalage", "14.4")


def demarrer_avec_navigation(etat, lieu, etage, mode, dossier):
    """Lance le nœud recalage avec la navigation (accroche de routes/simulation.py). Squelette : ne lance rien.
    Rend un avertissement (texte) ou None ; ne lève jamais d'exception : la navigation tourne même sans recalage."""
    return None


def arreter_avec_navigation(etat):
    """Arrête le nœud recalage avant la navigation (accroche de routes/simulation.py). Squelette : ne fait rien."""
    return None


@routeur.get("/api/recalage/etat")
def etat_recalage(request: Request):
    raise _pas_encore_fait("l'état du recalage")


@routeur.post("/api/recalage/recaler")
async def recaler(request: Request):
    raise _pas_encore_fait("« Recaler maintenant »")


@routeur.post("/api/recalage/annuler")
async def annuler(request: Request):
    raise _pas_encore_fait("annuler le recalage")


@routeur.post("/api/recalage/demarrer")
async def demarrer(request: Request):
    raise _pas_encore_fait("démarrer le nœud recalage")


@routeur.post("/api/recalage/arreter")
async def arreter(request: Request):
    raise _pas_encore_fait("arrêter le nœud recalage")
