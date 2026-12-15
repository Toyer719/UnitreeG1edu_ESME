"""Routes des lieux : liste, création, fiche (lieu.yaml) et vérification.

  GET  /api/lieux                      liste des lieux de $ATELIER_LIEUX
  POST /api/lieux                      {id, nom, largeur?, profondeur?, etage?, nom_etage?} : crée un lieu
  GET  /api/lieux/{id}                 fiche du lieu, avec ce qui existe pour chaque étage, et son point
                                       principal (vague 4 : {salle, nom, etage, x, y, theta, explicite} ou null)
  PUT  /api/lieux/{id}                 réécrit lieu.yaml (ajout au contrat : étages, accueil) ; vague 4 :
                                       accueil reste la copie du point principal (section 11.2 du plan)
  GET  /api/lieux/{id}/verification    règles entre fichiers (comme g1-lieu valider)
  DELETE /api/lieux/{id}               supprime le lieu sans rien effacer : son dossier est déplacé dans la corbeille
                                       de l'Atelier, $ATELIER_LIEUX/.corbeille/<id>_<AAAA-MM-JJ_HHhMMSS> :
                                       {supprime, nom, corbeille, remettre, detail}. 400 id mal formé, 404 lieu
                                       inconnu, 403 lieu des tests (demo), 409 lieu en service (simulation,
                                       répétition, navigation du robot, scan, séance ouverte, démo, voix, recalage),
                                       503 si le dossier n'a pas pu être déplacé (rien n'a bougé)
"""
import shlex
from typing import Any

from fastapi import APIRouter, Body, Request
from pydantic import BaseModel

import atelier
from atelier.lieu import (ErreurLieu, Lieu, PoseEtage, chemin_carte, chemin_interdit, chemin_monde, chemin_sdf,
                          charger_fiche, charger_itineraires, charger_salles, charger_zones, creer_lieu,
                          enregistrer_fiche, lister_lieux, mettre_a_la_corbeille, point_principal,
                          principal_explicite, session_active, valider_donnees)

from ..communs import (ErreurAtelier, dossier_du_lieu, erreur_validation, fiche_du_lieu, rapport_du_lieu,
                       verifier_id)

routeur = APIRouter(prefix="/api/lieux", tags=["lieux"])

# Lieux qui servent de référence aux tests de l'Atelier (atelier/tests, tests_e2e, ws/src/*/test, docker/tests
# travaillent sur des copies de lieux/demo, et atelier/monde/scene.py s'y réfère) : jamais supprimés depuis l'Atelier
LIEUX_DES_TESTS = ("demo",)
# Rôles des processus du serveur (« Ce qui tourne »), dits en français dans le refus de supprimer
NOMS_DES_ROLES = {"simulation": "la simulation", "faux_slam": "la répétition sans robot",
                  "navigation": "la navigation", "recalage": "le recalage sur les mires", "demo": "la démo",
                  "voix": "la voix", "scan": "un scan"}


class NouveauLieu(BaseModel):
    id: str
    nom: str
    largeur: float = 20.0
    profondeur: float = 15.0
    etage: str = "rdc"
    nom_etage: str = "Rez-de-chaussée"


def _resume(dossier):
    """Ce que la liste des lieux affiche ; un lieu illisible y figure avec son erreur."""
    try:
        fiche = charger_fiche(dossier)
    except ErreurLieu as e:
        return {"id": dossier.name, "nom": dossier.name, "etages": [], "erreur": "; ".join(e.erreurs)}
    return {"id": dossier.name, "nom": fiche.nom,
            "etages": [e.vers_dict() for e in fiche.etages]}


def _detail(dossier):
    """Fiche complète : lieu.yaml, et pour chaque étage les fichiers déjà présents."""
    fiche = fiche_du_lieu(dossier)
    etages = []
    for e in fiche.etages:
        etages.append(dict(e.vers_dict(),
                           a_monde=chemin_monde(dossier, e.id).is_file(),
                           a_sdf=chemin_sdf(dossier, e.id).is_file(),
                           a_carte=chemin_carte(dossier, e.id).is_file(),
                           a_interdit=chemin_interdit(dossier, e.id).is_file()))
    compte = {}
    for nom, lire, mesurer in (("salles", charger_salles, len),
                               ("noeuds", charger_itineraires, lambda i: len(i.noeuds)),
                               ("zones", charger_zones, lambda z: len(z.interdites) + len(z.lentes))):
        try:
            compte[nom] = mesurer(lire(dossier))
        except ErreurLieu:
            compte[nom] = None          # fichier invalide : la vérification le dira
    return dict(fiche.vers_dict(), id=dossier.name, dossier=str(dossier), etages=etages, compte=compte,
                principal=_principal(dossier))


def _principal(dossier):
    """Le point principal du lieu (vague 4, section 11.2), ou None (aucun, ou salles.yaml invalide)."""
    try:
        s = point_principal(dossier)
        if s is None:
            return None
        return {"salle": s.id, "nom": s.nom, "etage": s.etage, "x": s.pose.x, "y": s.pose.y,
                "theta": s.pose.theta, "explicite": principal_explicite(dossier)}
    except ErreurLieu:
        return None


@routeur.get("")
def liste_lieux():
    return [_resume(d) for d in lister_lieux()]


@routeur.post("", status_code=201)
def nouveau_lieu(demande: NouveauLieu):
    verifier_id(demande.id, "identifiant de lieu")
    verifier_id(demande.etage, "identifiant d'étage")
    if not demande.nom.strip():
        raise ErreurAtelier(400, "Donnez un nom au lieu (ex. « Lycée Victor Hugo »).")
    dossier = atelier.chemin_lieu(demande.id)
    if dossier.exists() and any(dossier.iterdir()):
        raise ErreurAtelier(409, f"Le lieu « {demande.id} » existe déjà : choisissez un autre identifiant.")
    try:
        creer_lieu(demande.id, demande.nom.strip(), etage=demande.etage, nom_etage=demande.nom_etage,
                   largeur=demande.largeur, profondeur=demande.profondeur)
    except ErreurLieu as e:
        raise ErreurAtelier(400, "Le lieu n'a pas été créé : " + "; ".join(e.erreurs), e.erreurs) from None
    return _detail(dossier)


@routeur.get("/{id_lieu}")
def lire_lieu(id_lieu: str):
    return _detail(dossier_du_lieu(id_lieu))


@routeur.put("/{id_lieu}")
def ecrire_lieu(id_lieu: str, donnees: Any = Body(...)):
    dossier = dossier_du_lieu(id_lieu)
    erreurs = valider_donnees("lieu", donnees, "lieu.yaml")
    if erreurs:
        raise erreur_validation("lieu.yaml", erreurs)
    fiche = Lieu.depuis_dict(donnees, dossier)
    # vague 4 (section 11.2) : accueil est la copie de la pose du point principal (onglet Salles)
    principal = _principal(dossier)
    if principal is not None and fiche.etage(principal["etage"]) is not None:
        fiche.accueil = PoseEtage(principal["etage"], principal["x"], principal["y"], principal["theta"])
    try:
        enregistrer_fiche(fiche, dossier)
    except ErreurLieu as e:
        raise erreur_validation("lieu.yaml", e.erreurs) from None
    return {"enregistre": ["lieu.yaml"], "lieu": _detail(dossier), "rapport": rapport_du_lieu(dossier)}


@routeur.get("/{id_lieu}/verification")
def verifier_lieu(id_lieu: str):
    return rapport_du_lieu(dossier_du_lieu(id_lieu))


# ---------------------------------------------------------------- suppression (corbeille)

def lieu_en_service(etat, id_lieu, dossier):
    """Pourquoi le lieu ne peut pas être supprimé maintenant : la phrase à montrer (ce qui s'en sert, et comment
    l'arrêter), ou None si rien ne s'en sert.

    Ce que les autres routes regardent déjà, rien de plus : la simulation ou la navigation lancée par l'Atelier
    (etat.simulation, simulation_en_cours et mode_navigation : simulation, répétition, robot), un scan actif du
    lieu (session_active, qui lit les sessions du dossier : un scan lancé dans un terminal compte aussi), la séance
    ouverte de la boîte noire, puis tout processus du serveur encore en cours lancé pour ce lieu (« Ce qui
    tourne » : démo, voix, recalage…). Une navigation ou une démo lancée à la main dans un terminal n'est pas
    connue du serveur."""
    s = etat.simulation
    if s is not None and (s.get("lieu") == id_lieu or s.get("dossier") == str(dossier)) \
            and (etat.simulation_en_cours() or etat.mode_navigation() is not None):
        mode = etat.mode()
        quoi = {"robot": "La navigation du robot", "repetition": "La répétition sans robot"}.get(mode,
                                                                                               "La simulation")
        bouton = "Simuler › Arrêter" if mode == "simu" else "Naviguer › Arrêter"
        return f"{quoi} tourne sur le lieu « {id_lieu} » : arrêtez-la d'abord ({bouton}), puis supprimez le lieu."
    try:
        scan = session_active(dossier)
    except ErreurLieu:
        scan = None
    if scan is not None:
        return (f"Un scan est en cours dans le lieu « {id_lieu} » (« {scan['nom']} », état {scan['etat']}) : "
                "cliquez sur « Fin » dans l'écran du scan, ou attendez la fin de son traitement, puis supprimez "
                "le lieu.")
    seance = etat.seance_direct()
    if seance is not None and seance.get("lieu") == id_lieu:
        return (f"Une séance est ouverte sur le lieu « {id_lieu} » (séance {seance.get('id')}) : terminez-la "
                "d'abord (« Terminer la séance »), puis supprimez le lieu.")
    roles = [role for role, p in etat.gestionnaire.etat().items()
             if p.get("en_cours") and p.get("lieu") == id_lieu]
    if roles:
        noms = ", ".join(NOMS_DES_ROLES.get(role, role) for role in roles)
        return (f"Le lieu « {id_lieu} » est en cours d'utilisation ({noms}) : arrêtez d'abord ce qui tourne (voir "
                "« Ce qui tourne », menu ⚙), puis supprimez le lieu.")
    return None


@routeur.delete("/{id_lieu}")
def supprimer_lieu(id_lieu: str, request: Request):
    dossier = dossier_du_lieu(id_lieu)              # 400 : id mal formé (jamais un chemin) ; 404 : lieu inconnu
    if id_lieu in LIEUX_DES_TESTS:
        raise ErreurAtelier(403, f"Le lieu « {id_lieu} » sert aux tests de l'Atelier : il ne peut pas être "
                                 "supprimé.")
    raison = lieu_en_service(request.app.state.atelier, id_lieu, dossier)
    if raison is not None:
        raise ErreurAtelier(409, raison)
    try:
        nom = charger_fiche(dossier).nom
    except ErreurLieu:
        nom = id_lieu                               # lieu.yaml invalide : le lieu se supprime quand même
    try:
        range_dans = mettre_a_la_corbeille(dossier)
    except ErreurLieu as e:                         # disque plein ou protégé, lien symbolique : rien n'a bougé
        raise ErreurAtelier(503, f"Le lieu « {id_lieu} » n'a pas été supprimé : " + "; ".join(e.erreurs)
                            + ".") from None
    return {"supprime": id_lieu, "nom": nom, "corbeille": str(range_dans),
            # la commande qui le remet à sa place (à taper dans un terminal)
            "remettre": f"mv {shlex.quote(str(range_dans))} {shlex.quote(str(dossier))}",
            "detail": f"Lieu « {nom} » supprimé : son dossier est rangé dans {range_dans} (rien n'est effacé)."}
