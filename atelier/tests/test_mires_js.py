"""Les fonctions pures de js/mires/mires.js (vague 7, section 14.2 du plan) comparées à atelier.lieu.mires : agent ArUco.

Le JavaScript n'a pas d'autre moteur que le navigateur sur ce PC (pas de Node) : Firefox sans fenêtre, sur la page vide
essais/carte3d.html?vide=1 (l'importmap) servie par un serveur statique (test_carte3d_communs.page_vide).
On compare : le motif des 50 marqueurs, les numéros (prochain, libres), la mire par défaut, les poses liées (arrêt,
arrivée, aveugle, cible), appliquerArretLie, posesDeLaMire, sur des mires au sol et au mur, libres et liées, toutes
orientations ; puis changerMontage (le robot garde sa place), refusMire (les phrases), les textes et les adresses.
"""
import itertools
import math

import pytest

from atelier.lieu import mires as M

from .test_carte3d_communs import appeler, page_vide  # noqa: F401  (fixture)

MJS = "/js/mires/mires.js"


def _mires_d_essai():
    """Mires au sol et au mur, libres et liées, à plusieurs distances, sens et orientations."""
    liste = []
    for montage, arret, d, sens, theta in itertools.product(
            ("sol", "mur"), ("libre", "lie"), (0.0, 0.3, 0.6, 0.8, 1.5), ("face", "dos"),
            (0.0, 1.5708, -1.5708, 3.1416, 0.7, -2.4)):
        if montage == "mur" and arret == "lie" and d < 0.6:
            continue
        liste.append({"numero": 3, "cote_mm": 150, "montage": montage, "pose": {"x": 12.5, "y": -3.25, "theta": theta},
                      "hauteur_m": 0.4, "arret": arret, "distance_m": d, "sens": sens})
    return liste


def _pose(p):
    return {"x": p[0], "y": p[1], "theta": p[2]}


def _proche(a, b, tol=2e-4):
    assert a["x"] == pytest.approx(b["x"], abs=tol) and a["y"] == pytest.approx(b["y"], abs=tol)
    assert abs(math.atan2(math.sin(a["theta"] - b["theta"]), math.cos(a["theta"] - b["theta"]))) < tol


def test_motif_des_50_marqueurs(page_vide):
    r = appeler(page_vide, MJS, "return {bits: M.BITS_DICT_4X4_50, cellules: A[0].map((n) => M.cellulesMarqueur(n)),"
                                " hors: [M.cellulesMarqueur(50), M.cellulesMarqueur(-1), M.cellulesMarqueur(2.5)]};",
                list(range(50)))
    assert tuple(r["bits"]) == M.BITS_DICT_4X4_50
    for n in range(50):
        assert r["cellules"][n] == M.cellules_marqueur(n), n
    assert r["hors"] == [None, None, None]


def test_constantes_comme_le_contrat(page_vide):
    r = appeler(page_vide, MJS, "return {permis: M.NUMEROS_PERMIS, reserves: M.NUMEROS_RESERVES, defaut: M.MIRE_DEFAUT,"
                                " min: M.COTE_MIN_MM, max: M.COTE_MAX_MM, hmin: M.HAUTEUR_MUR_MIN_M,"
                                " hmax: M.HAUTEUR_MUR_MAX_M, dmax: M.DISTANCE_ARRET_MAX_M};")
    assert tuple(r["permis"]) == M.NUMEROS_PERMIS and tuple(r["reserves"]) == M.NUMEROS_RESERVES
    assert r["defaut"] == M.MIRE_DEFAUT
    assert (r["min"], r["max"], r["hmin"], r["hmax"], r["dmax"]) == (
        M.COTE_MIN_MM, M.COTE_MAX_MM, M.HAUTEUR_MUR_MIN_M, M.HAUTEUR_MUR_MAX_M, M.DISTANCE_ARRET_MAX_M)


def test_numeros_et_mire_par_defaut(page_vide):
    cas = [[], [{"id": "a", "mire": {"numero": 0}}], [{"id": "a", "mire": {"numero": n}} for n in range(13)],
           [{"id": str(n), "mire": {"numero": n}} for n in M.NUMEROS_PERMIS]]
    r = appeler(page_vide, MJS, "return A[0].map((s) => [M.prochainNumero(s), M.numerosLibres(s)]);", cas)
    for salles, (prochain, libres) in zip(cas, r):
        assert prochain == M.prochain_numero(salles)
        assert libres == [n for n in M.NUMEROS_PERMIS if n not in M.numeros_utilises(salles)]
    salles = [{"id": "b204", "nom": "B204", "pose": {"x": 21.0, "y": 13.0, "theta": 1.5708}},
              {"id": "cdi", "nom": "CDI", "pose": {"x": 23.0, "y": 7.0, "theta": -1.5708}, "mire": {"numero": 0}},
              {"id": "x", "nom": "X", "pose": {"x": -1.234, "y": 0.5, "theta": 2.6}}]
    r = appeler(page_vide, MJS, "return A[0].map((s) => M.mireParDefaut(s, A[0]));", salles)
    for s, js in zip(salles, r):
        py = M.mire_par_defaut(s, salles)
        assert js["numero"] == py["numero"] and js["montage"] == "sol" and js["arret"] == "libre"
        assert js["cote_mm"] == py["cote_mm"]
        _proche(js["pose"], py["pose"], 1e-9)
    plein = [{"id": str(n), "pose": {"x": 0, "y": 0, "theta": 0}, "mire": {"numero": n}} for n in M.NUMEROS_PERMIS]
    assert appeler(page_vide, MJS, "return M.mireParDefaut({id: 'nouveau', pose: {x: 0, y: 0, theta: 0}}, A[0]);",
                   plein) is None


def test_poses_liees_comme_python(page_vide):
    mires = _mires_d_essai()
    r = appeler(page_vide, MJS, "return A[0].map((m) => [M.poseArretLiee(m), M.poseArriveeLiee(m), M.approcheAveugle(m),"
                                " M.mireComplete(m)]);", mires)
    for m, (arret, arrivee, aveugle, complete) in zip(mires, r):
        _proche(arret, _pose(M.pose_arret_liee(m)))
        _proche(arrivee, _pose(M.pose_arrivee_liee(m)))
        assert aveugle == pytest.approx(M.approche_aveugle(m), abs=2e-4)
        assert complete == M.mire_complete(m)


def test_salles_liees_comme_python(page_vide):
    salles = [{"id": f"s{i}", "nom": "S", "etage": "rdc", "pose": {"x": 1.0, "y": 2.0, "theta": 0.3}, "mire": m}
              for i, m in enumerate(_mires_d_essai())]
    salles.append({"id": "sans", "nom": "Sans", "etage": "rdc", "pose": {"x": 1.0, "y": 2.0, "theta": 0.3}})
    r = appeler(page_vide, MJS, "return A[0].map((s) => [M.appliquerArretLie(s), M.posesDeLaMire(s), M.poseCible(s)]);",
                salles)
    for s, (appliquee, poses, cible) in zip(salles, r):
        _proche(appliquee["pose"], M.appliquer_arret_lie(s)["pose"])
        _proche(cible, _pose(M.pose_cible(s)))
        py = M.poses_de_la_mire(s)
        if py is None:
            assert poses is None
            continue
        for cle in ("arrivee", "arret", "cible"):
            _proche(poses[cle], py[cle])
        assert poses["aveugle_m"] == pytest.approx(py["aveugle_m"], abs=2e-4)


def test_exemples_du_plan(page_vide):
    """14.2 : la mire du CDI au sol liée à 0 m, et une mire murale liée à 0,6 m."""
    cdi = {"numero": 1, "montage": "sol", "pose": {"x": 23.0, "y": 6.2, "theta": -math.pi / 2}, "arret": "lie",
           "distance_m": 0.0}
    mur = {"numero": 2, "montage": "mur", "pose": {"x": 5.0, "y": 2.0, "theta": math.pi}, "arret": "lie",
           "distance_m": 0.6}
    r = appeler(page_vide, MJS, "return A[0].map((m) => [M.poseArriveeLiee(m), M.poseArretLiee(m), M.approcheAveugle(m)]);",
                [cdi, mur])
    _proche(r[0][0], {"x": 23.0, "y": 7.0, "theta": -math.pi / 2})
    _proche(r[0][1], {"x": 23.0, "y": 6.2, "theta": -math.pi / 2})
    assert r[0][2] == pytest.approx(0.8)
    _proche(r[1][0], {"x": 4.4, "y": 2.0, "theta": 0.0})
    _proche(r[1][1], {"x": 4.4, "y": 2.0, "theta": 0.0})


def test_changer_montage_garde_la_place_du_robot(page_vide):
    sol = {"numero": 0, "montage": "sol", "pose": {"x": 21.0, "y": 13.8, "theta": 1.5708}, "arret": "lie",
           "distance_m": 0.8}
    proche = dict(sol, distance_m=0.3)
    r = appeler(page_vide, MJS, "return [M.changerMontage(A[0][0], 'mur'), M.changerMontage(A[0][1], 'mur'),"
                                " M.changerMontage(A[0][0], 'sol'), M.changerMontage(A[0][0], 'plafond')];",
                [sol, proche])
    mur, mur_proche, meme, inconnu = r
    assert mur["mire"]["montage"] == "mur" and mur["message"] is None
    assert mur["mire"]["pose"]["theta"] == pytest.approx(-1.5708, abs=1e-3)
    _proche(_pose(M.pose_arret_liee(mur["mire"])), _pose(M.pose_arret_liee(sol)))
    assert mur_proche["mire"]["distance_m"] == 0.6 and "0,6 m au moins" in mur_proche["message"]
    assert meme["mire"] == sol and meme["message"] is None and inconnu["mire"] == sol
    retour = appeler(page_vide, MJS, "return M.changerMontage(A[0], 'sol').mire;", mur["mire"])
    assert retour["pose"]["theta"] == pytest.approx(1.5708, abs=1e-3)


def test_refus_avec_les_phrases(page_vide):
    salles = [{"id": "a", "nom": "Accueil", "mire": {"numero": 0}}, {"id": "b", "nom": "B204", "mire": {"numero": 1}}]
    base = {"numero": 2, "montage": "sol", "pose": {"x": 0, "y": 0, "theta": 0}}
    cas = [dict(base), dict(base, numero=14), dict(base, numero=1), dict(base, numero=50), dict(base, numero=2.5),
           dict(base, cote_mm=40), dict(base, cote_mm=181), dict(base, hauteur_m=0.05), dict(base, distance_m=3.5),
           dict(base, montage="mur", arret="lie", distance_m=0.4), dict(base, montage="mur", arret="lie",
                                                                        distance_m=0.6),
           dict(base, montage="mur", arret="libre", distance_m=0.0), dict(base, numero=0)]
    r = appeler(page_vide, MJS, "return A[0].map((m) => M.refusMire(A[1], {id: 'c', nom: 'CDI'}, m));", cas, salles)
    assert r[0] is None
    assert "réservés" in r[1] and "numéro 2" in r[1]
    assert "déjà celle de « B204 »" in r[2] and "le plus petit libre : 2" in r[2]
    assert "de 0 à 49" in r[3] and "de 0 à 49" in r[4]
    assert "50 à 180 mm" in r[5] and "50 à 180 mm" in r[6]
    assert "10 à 150 cm" in r[7] and "0 à 3 m" in r[8]
    assert r[9] == ("Une mire murale demande un arrêt à 0,6 m au moins (le robot ne doit pas foncer dans le mur).")
    assert r[10] is None and r[11] is None
    assert "déjà celle de « Accueil »" in r[12]
    # la même salle garde son propre numéro
    assert appeler(page_vide, MJS, "return M.refusMire(A[1], {id: 'b', nom: 'B204'}, A[0]);", dict(base, numero=1),
                   salles) is None


def test_dos_a_une_mire_murale_0_8_m_au_moins(page_vide):
    """Corrections après revue : la règle du contrat (distance_arret_min, regles_mires) est la même dans le navigateur :
    dos à une mire murale, l'arrêt lié se fait à 0,8 m au moins ; passer « dos » remonte la distance et le dit."""
    mur = {"numero": 2, "montage": "mur", "pose": {"x": 3.5, "y": 10.0, "theta": 3.1416}, "hauteur_m": 0.4,
           "arret": "lie", "distance_m": 0.6, "sens": "face"}
    cas = [mur, dict(mur, sens="dos"), dict(mur, sens="dos", distance_m=0.8), dict(mur, montage="sol", sens="dos",
                                                                                   distance_m=0.0),
           dict(mur, arret="libre", sens="dos")]
    r = appeler(page_vide, MJS, "return {mini: A[0].map((m) => M.distanceArretMin(m)),"
                                " refus: A[0].map((m) => M.refusMire([], {id: 'c', nom: 'CDI'}, m)),"
                                " dos: M.changerSens(A[0][0], 'dos'), face: M.changerSens(A[0][2], 'face'),"
                                " inconnu: M.changerSens(A[0][0], 'travers'),"
                                " mur: M.changerMontage(A[0][3], 'mur')};", cas)
    assert r["mini"] == [M.distance_arret_min(m) for m in cas] == [0.6, 0.8, 0.8, 0.0, 0.8]
    assert r["refus"][0] is None and r["refus"][2] is None and r["refus"][3] is None and r["refus"][4] is None
    assert "0,8 m au moins" in r["refus"][1] and "face à la mire" in r["refus"][1]
    for m, refus in zip(cas, r["refus"]):
        python = M.regles_mires([{"id": "c", "nom": "CDI", "etage": "rdc", "pose": {"x": 0, "y": 0, "theta": 0},
                                  "mire": m}])
        assert (refus is None) == (python == []), (m, refus, python)
    assert r["dos"]["mire"]["sens"] == "dos" and r["dos"]["mire"]["distance_m"] == 0.8
    assert "passe à 0,8 m" in r["dos"]["message"]
    assert r["face"]["mire"]["sens"] == "face" and r["face"]["mire"]["distance_m"] == 0.8 and r["face"]["message"] is None
    assert r["inconnu"]["mire"] == mur and r["inconnu"]["message"] is None
    assert r["mur"]["mire"]["distance_m"] == 0.8 and "passe à 0,8 m" in r["mur"]["message"]


def test_textes_et_adresses(page_vide):
    r = appeler(page_vide, MJS, """
      const s = {id: 'b204', nom: 'B204', pose: {x: 21, y: 13, theta: 1.5708}};
      return [
        M.texteArret({numero: 0, montage: 'sol', pose: {x: 0, y: 0, theta: 0}}),
        M.texteArret({numero: 0, montage: 'sol', pose: {x: 0, y: 0, theta: 0}, arret: 'lie', distance_m: 0}),
        M.texteArret({numero: 0, montage: 'sol', pose: {x: 0, y: 0, theta: 0}, arret: 'lie', distance_m: 0,
          sens: 'dos'}),
        M.texteArret({numero: 0, montage: 'mur', pose: {x: 0, y: 0, theta: 0}, arret: 'lie', distance_m: 0.6}),
        M.texteMontage(Object.assign({}, s, {mire: {numero: 0, montage: 'sol', pose: {x: 21, y: 13.8, theta: 1.57}}})),
        M.texteMontage(Object.assign({}, s, {mire: {numero: 0, montage: 'mur', hauteur_m: 0.35,
          pose: {x: 20, y: 13, theta: 0}}})),
        M.urlPdfMires('demo'), M.urlPdfMires('demo', 'b204'), M.urlPdfMires('un lieu', 'é'),
        M.nombre(-0.001), M.nombre(0.8), M.degres(-Math.PI), M.degres(1.5708),
      ];""")
    assert r[0] == "Le robot s'arrête au point ; la mire lui sert de repère pour se recaler."
    assert r[1] == "Le robot s'arrête sur la mire, tourné comme la flèche."
    assert r[2] == "Le robot s'arrête sur la mire, tourné à l'opposé de la flèche."
    assert r[3] == "Le robot s'arrête à 0,60 m de la mire, face à elle."
    assert r[4] == "Au sol, 0,80 m devant le point"
    assert r[5] == "Au mur, à 35 cm du sol, 1,00 m à gauche du point"
    assert r[6:9] == ["/api/lieux/demo/mires.pdf", "/api/lieux/demo/mires/b204.pdf", "/api/lieux/un%20lieu/mires/%C3%A9.pdf"]
    assert r[9:] == ["0,00", "0,80", 180, 90]


def test_recalage_possible_et_dernier_recalage(page_vide):
    salle = {"id": "b204", "nom": "B204", "pose": {"x": 21.0, "y": 13.0, "theta": 1.5708},
             "mire": {"numero": 0, "montage": "sol", "pose": {"x": 21.0, "y": 13.8, "theta": 1.5708}}}
    from atelier.lieu.recalage import EXEMPLE_ETAT_FINI, EXEMPLE_ETAT_RECALAGE
    r = appeler(page_vide, MJS, """
      const s = A[0];
      return [
        M.recalagePossible(null, s), M.recalagePossible({mode: 'repetition', robot: null}, s),
        M.recalagePossible({mode: 'repetition', robot: {x: 25, y: 13, theta: 0}}, s),
        M.recalagePossible({simulation: {en_cours: true}, robot: {x: 21.3, y: 13.1, theta: 0}}, s),
        M.recalagePossible({mode: 'robot', robot: {x: 21, y: 13, theta: 0}, recalage: Object.assign({}, A[1],
          {age_recu_s: 0.2})}, s),
        M.dernierRecalageDe(A[1], 'b204'), M.dernierRecalageDe(A[1], 'accueil'), M.dernierRecalageDe(A[2], 'b204'),
        M.dernierRecalageDe(null, 'b204'),
      ];""", salle, EXEMPLE_ETAT_RECALAGE, EXEMPLE_ETAT_FINI)
    assert r[0]["ok"] is False and "navigation" in r[0]["raison"]
    assert r[1]["ok"] is False and "position du robot" in r[1]["raison"]
    assert r[2]["ok"] is False and "4,0 m du point" in r[2]["raison"]
    assert r[3] == {"ok": True, "raison": None}
    assert r[4]["ok"] is False and "déjà en cours" in r[4]["raison"]
    assert r[5] is None                                     # en cours sur b204 : pas encore de « dernier » pour b204
    assert r[6]["etat"] == "fini" and r[6]["precision"]["m"] == pytest.approx(0.03)
    assert r[7]["etat"] == "fini" and r[8] is None


# ---------------------------------------------------------------- corrections après la revue de la vague 7

def test_le_montage_change_dit_ou_poser_la_feuille(page_vide):
    """Passer « au mur » ou « au sol » : une phrase dit où poser la feuille et le sens de sa flèche."""
    r = appeler(page_vide, MJS, "return [M.MESSAGE_PASSE_AU_MUR, M.MESSAGE_PASSE_AU_SOL];")
    assert "contre un mur" in r[0] and "flèche" in r[0] and "face" in r[0]
    assert "à plat" in r[1] and "flèche" in r[1]
    for texte in r:
        assert " · " not in texte and "ArUco" not in texte, texte


def test_l_arbre_dit_l_alerte_d_une_mire_avec_les_mots_de_l_ecran(page_vide):
    """L'info-bulle de l'arbre ne cite ni le fichier ni l'identifiant : le nom affiché du point (ligne de la mire),
    « Mire n° 12 » (ligne du point) ; un message d'une autre forme reste tel quel."""
    brut = ("salles.yaml, salle « infirmerie », mire n° 12 : la caméra de la tête ne voit pas la mire depuis la pose "
            "d'arrivée : trop près")
    r = appeler(page_vide, "/js/coque/arbre.js", """
      return [M.alerteDeMire(A[0], 'Infirmerie'), M.alerteDeMire(A[0], ''), M.alerteDeMire('nœud « 1 » : relié à rien',
        'Infirmerie'), M.alerteDeMire('salles.yaml, salle « b204 » : pose hors de la carte', 'B204')];""", brut)
    assert r[0] == "Infirmerie : la caméra de la tête ne voit pas la mire depuis la pose d'arrivée : trop près"
    assert r[1] == "Mire n° 12 : la caméra de la tête ne voit pas la mire depuis la pose d'arrivée : trop près"
    assert "salles.yaml" not in r[0] + r[1] and "«" not in r[0] + r[1]
    assert r[2] == "nœud « 1 » : relié à rien"
    assert r[3] == "salles.yaml, salle « b204 » : pose hors de la carte"


def test_le_nom_du_point_s_ecrit_du_cote_ou_la_mire_n_est_pas(page_vide):
    """Plan 2D : le nom d'un point s'écrit à sa droite ; la mire est dessinée par-dessus les noms, donc une mire à
    droite du point (à l'est, à 45° près) en cacherait le début : le nom passe au-dessus du point, ou à sa gauche si
    la mire monte vers le nord (elle toucherait le nom du dessus) (recette de la vague 7)."""
    point = {"x": 2.5, "y": 10.0, "theta": 0.0}
    cas = [(None, "right"),                                   # pas de mire
           ({"x": 3.3, "y": 10.0}, "top"),                    # l'accueil du demo : mire à 0,8 m à l'est
           ({"x": 3.3, "y": 10.0 + 1e-12}, "top"),            # la même, à une poussière près (cos et sin arrondis)
           ({"x": 3.3, "y": 10.03}, "top"),                   # à l'est, à peine vers le nord
           ({"x": 3.3, "y": 9.3}, "top"),                     # à l'est, de biais vers le sud
           ({"x": 3.3, "y": 10.7}, "left"), ({"x": 3.3, "y": 10.1}, "left"),        # à l'est, de biais vers le nord
           ({"x": 3.3, "y": 11.0}, "right"), ({"x": 3.3, "y": 9.0}, "right"),       # plutôt au nord, plutôt au sud
           ({"x": 2.5, "y": 10.8}, "right"), ({"x": 2.5, "y": 9.2}, "right"),       # au nord, au sud
           ({"x": 1.7, "y": 10.0}, "right"),                  # à l'ouest
           ({"x": 2.5, "y": 10.0}, "right")]                  # sur le point (arrêt lié à 0 m, avant l'écriture)
    salles = [{"id": "a", "pose": point, **({"mire": {"numero": 0, "pose": dict(m, theta=0.0)}} if m else {})}
              for m, _ in cas]
    r = appeler(page_vide, MJS, "return A[0].map((s) => M.coteEtiquette(s)).concat([M.coteEtiquette(null), "
                                "M.coteEtiquette({id: 'x'})]);", salles)
    assert r == [cote for _, cote in cas] + ["right", "right"]
    # le décalage écarte le nom du rond du point, du côté choisi
    r = appeler(page_vide, MJS, "return ['right', 'top', 'left', undefined].map((c) => M.decalageEtiquette(c));")
    assert r == [[14, 0], [0, -14], [-14, 0], [14, 0]]


def test_le_fantome_de_l_arret_se_dessine_par_dessus_la_mire(page_vide):
    """Arrêt lié à 0 m sur une mire au sol : le fantôme de la pose d'arrêt est au milieu de la feuille. Il est dessiné
    après la feuille et sa flèche (sinon on ne le voit pas), avant l'anneau du choix et la poignée, et translucide."""
    # mires3d.js importe « three » par l'importmap de la page : un import() lancé par le pilote ne la suit pas, on
    # charge donc le module par une balise <script type="module"> de la page
    page_vide.js("""
      const s = document.createElement('script');
      s.type = 'module';
      s.textContent = "import * as M from '/js/carte3d/mires3d.js'; window.mires3dEssai = M;";
      document.head.appendChild(s);""")
    page_vide.attendre("return !!window.mires3dEssai", message="mires3d.js chargé")
    r = page_vide.js("""
      const M = window.mires3dEssai;
      const ordres = (o) => { const l = []; o.traverse((x) => { if (x.isMesh) l.push(x.renderOrder); }); return l; };
      const g = M.creerMire3D(arguments[0], { mire: 0x00aa00, choisi: 0xffffff });
      const f = M.creerFantomeArret({ x: 1, y: 2, theta: 0.5 }, 0x00aa00);
      const opacites = [];
      f.traverse((x) => { if (x.isMesh) opacites.push(x.material.opacity); });
      return { fantome: ordres(f), feuille: ordres(g.getObjectByName('feuille')), fleche: ordres(g.getObjectByName('fleche')),
        anneau: ordres(g.getObjectByName('anneau')), poignee: ordres(g.getObjectByName('poignee')), opacites: opacites,
        constante: M.ORDRE_FANTOME, pose: [f.position.x, f.position.y, f.rotation.z] };""",
                     {"numero": 3, "montage": "sol", "pose": {"x": 1.0, "y": 2.0, "theta": 0.5}, "arret": "lie",
                      "distance_m": 0.0})
    assert r["fantome"] and set(r["fantome"]) == {r["constante"]}
    assert min(r["fantome"]) > max(r["feuille"] + r["fleche"]), r
    assert max(r["fantome"]) < min(r["anneau"] + r["poignee"]), r
    assert all(0.3 < o < 0.8 for o in r["opacites"]), r["opacites"]          # translucide : le marqueur reste lisible
    assert r["pose"] == pytest.approx([1.0, 2.0, 0.5])
