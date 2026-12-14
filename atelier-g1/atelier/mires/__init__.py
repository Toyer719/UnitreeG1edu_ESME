"""Les mires ArUco des points à imprimer (vague 7, section 14.3 du plan) : agent ArUco.

Le format des mires, leurs numéros et leur géométrie (motif cellule par cellule : atelier.lieu.mires.cellules_marqueur)
sont dans atelier.lieu.mires ; ce paquet fait le PDF (pdf.py, reportlab) et la liste des mires d'un lieu.

Contrat :
  pdf_mires(lieu, salles=None) -> bytes
      le PDF (A4 portrait, une page par mire, à la taille réelle) des mires du lieu (chemin, id ou Lieu), dans
      l'ordre de salles.yaml, le point principal d'abord ; salles : liste d'ids pour n'en garder que certaines.
      ValueError en français si le lieu n'a pas de mire, ou si un id est inconnu ou sans mire. Le contenu d'une
      page : section 14.3. Utilisé par GET /api/lieux/{id}/mires.pdf, …/mires/{salle}.pdf et
      « g1-mire imprimer --lieu L [--salle ID] [--sortie F.pdf] ».
En plus :
  liste_mires(lieu) -> dict
      la réponse de GET /api/lieux/{id}/mires : {mires: [{salle, nom, etage, principal, mire (complétée par les
      défauts), poses (poses_de_la_mire), visible, raison}], prochain_numero, numeros_libres} ; visible : la caméra
      de la tête voit la mire depuis la pose d'arrivée du point (réglages robot.camera_tete du lieu).
  nom_fichier(id_lieu, salle=None) -> « mires_<lieu>.pdf » ou « mire_<lieu>_<salle>.pdf ».
"""
from atelier.lieu import mires as M

from .pdf import pdf_mires as _pdf_mires
from .pdf import salles_a_mire


def pdf_mires(lieu, salles=None):
    """Le PDF des mires d'un lieu (bytes) : voir le contrat ci-dessus et atelier.mires.pdf."""
    return _pdf_mires(lieu, salles)


def numeros_libres(salles):
    """Les numéros permis qu'aucune mire du lieu n'a encore, dans l'ordre."""
    pris = set(M.numeros_utilises(salles))
    return [n for n in M.NUMEROS_PERMIS if n not in pris]


def liste_mires(lieu):
    """La liste des mires d'un lieu (chemin, id ou Lieu), pour l'interface et « g1-mire mires »."""
    from atelier.lieu import Lieu, charger_lieu
    from atelier.lieu.principal import point_principal
    charge = lieu if isinstance(lieu, Lieu) else charger_lieu(lieu)
    principal = point_principal(charge)
    camera = M.camera_tete(charge)
    mires = []
    for s in charge.salles:
        if s.mire is None:
            continue
        m = M.mire_complete(s.mire)
        poses = M.poses_de_la_mire(s)
        a = poses["arrivee"]
        vue = M.projeter_mire((a["x"], a["y"], a["theta"]), m, camera)
        mires.append({"salle": s.id, "nom": s.nom, "etage": s.etage,
                      "principal": principal is not None and principal.id == s.id,
                      "mire": m, "poses": poses, "visible": bool(vue["visible"]), "raison": vue["raison"],
                      "cote_px": vue["cote_px"], "distance_m": vue["distance_m"]})
    mires.sort(key=lambda x: 0 if x["principal"] else 1)
    return {"mires": mires, "prochain_numero": M.prochain_numero(charge.salles),
            "numeros_libres": numeros_libres(charge.salles)}


def nom_fichier(id_lieu, salle=None):
    """Nom du fichier PDF : mires_<lieu>.pdf, ou mire_<lieu>_<salle>.pdf pour un seul point."""
    return f"mire_{id_lieu}_{salle}.pdf" if salle else f"mires_{id_lieu}.pdf"


__all__ = ["liste_mires", "nom_fichier", "numeros_libres", "pdf_mires", "salles_a_mire"]
