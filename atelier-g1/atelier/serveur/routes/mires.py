"""Les mires ArUco des points (vague 7, sections 14.2 et 14.3 du plan) : agent ArUco.

  GET /api/lieux/{id}/mires              {mires: [{salle, nom, etage, principal, mire (complétée par les défauts), poses
                                         (atelier.lieu.mires.poses_de_la_mire), visible, raison, cote_px, distance_m}],
                                         prochain_numero, numeros_libres} ; un lieu sans mire : liste vide
  GET /api/lieux/{id}/mires.pdf          le PDF de toutes les mires du lieu (application/pdf, une page A4 par mire,
                                         dans l'ordre de salles.yaml, le point principal d'abord) ; 404 sans mire
  GET /api/lieux/{id}/mires/{salle}.pdf  le PDF d'une mire ; 404 point inconnu ou sans mire

Le PDF est fait par atelier.mires.pdf_mires (le même que « g1-mire imprimer --lieu L ») ; il se lit depuis les
fichiers enregistrés (salles.yaml). Content-Disposition « inline » : le navigateur l'ouvre dans un onglet, prêt à
imprimer. Erreurs en français ({detail, erreurs?}), jamais d'erreur 500 : salles.yaml invalide → 422.
"""
from fastapi import APIRouter, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response

from atelier.lieu import ErreurLieu

from ..communs import ErreurAtelier, dossier_du_lieu, verifier_id

routeur = APIRouter(tags=["mires"])


def _lieu(id_lieu):
    """Le lieu chargé (tous ses fichiers) ; 404 s'il n'existe pas, 422 si un fichier est invalide."""
    from atelier.lieu import charger_lieu
    dossier = dossier_du_lieu(id_lieu)
    try:
        return charger_lieu(dossier)
    except ErreurLieu as e:
        raise ErreurAtelier(422, f"Le lieu « {id_lieu} » a un fichier invalide : corrigez les points ci-dessous, "
                                 "puis recommencez.", e.erreurs) from None


def _pdf(id_lieu, salle):
    from atelier.mires import nom_fichier, pdf_mires
    lieu = _lieu(id_lieu)
    try:
        contenu = pdf_mires(lieu, None if salle is None else [salle])
    except ValueError as e:
        raise ErreurAtelier(404, str(e)) from None
    return Response(contenu, media_type="application/pdf", headers={
        "Content-Disposition": f'inline; filename="{nom_fichier(id_lieu, salle)}"', "Cache-Control": "no-store"})


@routeur.get("/api/lieux/{id_lieu}/mires")
async def liste_mires(id_lieu: str, request: Request):
    from atelier.mires import liste_mires as liste
    lieu = await run_in_threadpool(_lieu, id_lieu)
    return await run_in_threadpool(liste, lieu)


@routeur.get("/api/lieux/{id_lieu}/mires.pdf")
async def pdf_lieu(id_lieu: str, request: Request):
    return await run_in_threadpool(_pdf, id_lieu, None)


@routeur.get("/api/lieux/{id_lieu}/mires/{salle}.pdf")
async def pdf_salle(id_lieu: str, salle: str, request: Request):
    verifier_id(salle, "identifiant de point")
    return await run_in_threadpool(_pdf, id_lieu, salle)
