"""Le PDF des mires ArUco d'un lieu (vague 7, section 14.3 du plan) : agent ArUco.

Une page A4 portrait (210 × 297 mm) par mire, dessinée en vecteurs par reportlab : les tailles sont exactes.
Le marqueur est tracé cellule par cellule d'après atelier.lieu.mires.cellules_marqueur (carrés noirs de
cote_mm / 6) ; le carré noir entier mesure cote_mm. Les cellules noires voisines d'une même ligne forment un seul
rectangle, celles d'une même colonne aussi : deux cellules noires voisines sont toujours sous un même rectangle,
donc aucun liseré blanc ni trait gris entre elles, à l'impression, au rendu (pdftoppm) comme dans le lecteur de PDF
du navigateur ; rien ne déborde, le bord du carré reste exact.

Une page, de haut en bas :
  - le nom du point (gros), « Mire ArUco n° 5 », le nom du lieu et la date, le numéro en grand à droite ;
  - au sol : une grande flèche vers le haut de la page (le sens du robot arrêté devant la mire) ; au mur : « Haut » ;
  - le marqueur, avec une marge blanche d'au moins une cellule tout autour (rien d'imprimé dedans) tant que la
    feuille le permet (côté jusqu'à 150 mm environ ; au-delà, la marge est celle que laisse la feuille A4, au
    moins 13 mm) ;
  - la consigne de pose (au sol, la flèche vers … ; au mur, le centre à … cm du sol), la place de la mire sur la
    carte et par rapport au point, où le robot s'arrête ;
  - un trait de 100 mm avec ses deux graduations, « Imprimer à 100 % », le côté à mesurer.
Textes en français (polices standard Helvetica), noms des points tels quels : drawString n'interprète aucune balise ;
un caractère que ces polices n'ont pas devient « ? ».
"""
import datetime
import io
import math

from atelier.lieu import mires as M

MM = 72.0 / 25.4                     # points PDF par millimètre
LARGEUR_PAGE_MM = 210.0
HAUTEUR_PAGE_MM = 297.0
MARGE_TEXTE_MM = 12.0                # marges gauche et droite des textes
MARGE_HAUT_MM = 8.0
MARGE_BAS_MM = 6.0
HAUTEUR_FLECHE_MM = 14.0             # la flèche du sens du robot, au-dessus de la marge blanche
HAUTEUR_TRAIT_MM = 8.0               # le trait de contrôle et ses graduations
TAILLE_PIED = 8.5                    # points : textes du bas de la page
INTERLIGNE = 3.8                     # mm
LONGUEUR_TRAIT_MM = 100.0            # trait de contrôle de l'impression
MARGE_BLANCHE_MIN_MM = 13.0          # marge blanche au plus juste (côté de 180 mm)
GRIS = 0.35
GRIS_CLAIR = 0.55
POLICE = "Helvetica"
POLICE_GRASSE = "Helvetica-Bold"

# Les huit directions de la carte (theta = 0 : vers l'est, la droite du plan ; π/2 : vers le nord, le haut)
DIRECTIONS = (("l'est", "la droite du plan"), ("le nord-est", "en haut à droite du plan"),
              ("le nord", "le haut du plan"), ("le nord-ouest", "en haut à gauche du plan"),
              ("l'ouest", "la gauche du plan"), ("le sud-ouest", "en bas à gauche du plan"),
              ("le sud", "le bas du plan"), ("le sud-est", "en bas à droite du plan"))


# ---------------------------------------------------------------- textes

def nombre(v, decimales=2):
    """Nombre à la française : 21,00 ; -0,5."""
    texte = f"{float(v):.{decimales}f}"
    if texte.startswith("-") and float(texte) == 0.0:
        texte = texte[1:]
    return texte.replace(".", ",")


def degres(theta):
    """Angle en degrés entiers, entre -179 et 180 (comme le panneau du point)."""
    d = int(round(math.degrees(math.atan2(math.sin(theta), math.cos(theta)))))
    return 180 if d == -180 else d


def direction_en_mots(theta):
    """« vers le nord de la carte (90°, le haut du plan) » : le sens d'un angle de la carte, en mots."""
    d = degres(theta)
    nom, plan = DIRECTIONS[int(round(d / 45.0)) % 8]
    return f"vers {nom} de la carte ({d}°, {plan})"


def place_par_rapport_au_point(salle, mire):
    """« à 0,80 m devant le point « Salle B204 » » : où est la mire (son pied, au mur) vue du point."""
    nom = M._champ(salle, "nom")
    px, py, ptheta = M._pose(M._champ(salle, "pose"))
    mx, my, _ = M._pose(mire["pose"])
    d = math.hypot(mx - px, my - py)
    if d < 0.05:
        return f"sur le point « {nom} »"
    a = math.degrees(M._angle(math.atan2(my - py, mx - px) - ptheta))
    if abs(a) <= 45.0:
        ou = "devant le point"
    elif abs(a) >= 135.0:
        ou = "derrière le point"
    elif a > 0:
        ou = "à gauche du point"
    else:
        ou = "à droite du point"
    return f"à {nombre(d)} m {ou} « {nom} »"


def texte_arret(salle, mire):
    """Où le robot s'arrête, en une phrase."""
    m = M.mire_complete(mire)
    if m["arret"] != "lie":
        return (f"Le robot s'arrête au point « {M._champ(salle, 'nom')} » : la mire lui sert de repère pour se "
                "recaler en arrivant.")
    d = float(m["distance_m"])
    if m["montage"] == "sol" and d < 0.005:
        cap = "tourné comme la flèche" if m["sens"] == "face" else "tourné à l'opposé de la flèche"
        return f"Le robot s'arrête sur la mire, {cap}."
    return f"Le robot s'arrête à {nombre(d)} m de la mire, {'face à elle' if m['sens'] == 'face' else 'dos à elle'}."


def consigne(mire):
    """La consigne de pose : au sol (la flèche vers …) ou au mur (le centre à … cm du sol)."""
    m = M.mire_complete(mire)
    if m["montage"] == "sol":
        return (f"À poser au sol, à plat, la flèche {direction_en_mots(M._pose(m['pose'])[2])} ; fixez les quatre "
                "côtés avec du ruban adhésif : le robot peut marcher dessus.")
    cm = int(round(float(m["hauteur_m"]) * 100))
    return (f"À coller au mur, bien droite, « Haut » en haut, le centre du carré à {cm} cm du sol ; elle regarde "
            f"{direction_en_mots(M._pose(m['pose'])[2])}.")


def place(salle, mire):
    """La place de la mire sur la carte et par rapport à son point."""
    m = M.mire_complete(mire)
    x, y, _ = M._pose(m["pose"])
    quoi = "Centre" if m["montage"] == "sol" else "Au pied du mur, sous le centre"
    return (f"{quoi} : x = {nombre(x)} m, y = {nombre(y)} m sur la carte, "
            f"{place_par_rapport_au_point(salle, m)}.")


def lisible(texte):
    """Le texte tel quel, sauf les caractères que les polices standard du PDF n'ont pas (→ « ? »)."""
    return "".join(c if _encodable(c) else "?" for c in str(texte))


def _encodable(c):
    try:
        c.encode("cp1252")
        return True
    except UnicodeEncodeError:
        return False


def couper(texte, police, taille, largeur_pt):
    """Le texte coupé en lignes de largeur_pt au plus (mots entiers)."""
    from reportlab.pdfbase.pdfmetrics import stringWidth
    lignes, courante = [], ""
    for mot in texte.split():
        essai = (courante + " " + mot).strip()
        if courante and stringWidth(essai, police, taille) > largeur_pt:
            lignes.append(courante)
            courante = mot
        else:
            courante = essai
    if courante:
        lignes.append(courante)
    return lignes


# ---------------------------------------------------------------- mise en page

def disposition(cote_mm, hauteur_entete_mm, hauteur_pied_mm):
    """Place du marqueur sur la page (mm, depuis le haut à gauche) : {x, y (coin haut gauche du carré noir),
    marge (blanche, autour), zone_haut, zone_bas}. La marge vaut une cellule quand la page le permet."""
    cellule = cote_mm / M.CELLULES
    haut = MARGE_HAUT_MM + hauteur_entete_mm
    bas = HAUTEUR_PAGE_MM - MARGE_BAS_MM - hauteur_pied_mm
    disponible = bas - haut
    marge = min(cellule, (disponible - cote_mm) / 2.0, (LARGEUR_PAGE_MM - cote_mm) / 2.0)
    marge = max(marge, 0.0)
    y = haut + (disponible - cote_mm) / 2.0
    return {"x": (LARGEUR_PAGE_MM - cote_mm) / 2.0, "y": y, "marge": marge, "cellule": cellule,
            "zone_haut": y - marge, "zone_bas": y + cote_mm + marge}


def rectangles_noirs(numero, cote_mm):
    """Les rectangles noirs du marqueur (mm, depuis le coin haut gauche du carré, y vers le bas) : (x, y, largeur,
    hauteur). Une suite de cellules noires d'une ligne = un rectangle ; une suite de deux cellules noires ou plus
    d'une colonne = un rectangle aussi. Ainsi deux cellules noires voisines sont toujours sous un même rectangle :
    aucun bord commun n'est fait de deux rectangles posés bout à bout, ce qui laissait de fins traits gris dans le
    noir à l'écran (lecteur de PDF du navigateur, revue de la vague 7). Rien ne déborde des cellules noires : le
    côté imprimé reste exact."""
    cellules = M.cellules_marqueur(numero)
    c = cote_mm / M.CELLULES
    rectangles = []
    for ligne in range(M.CELLULES):
        for debut, fin in _suites_noires([cellules[ligne][k] for k in range(M.CELLULES)]):
            rectangles.append((debut * c, ligne * c, (fin - debut) * c, c))
    for colonne in range(M.CELLULES):
        for debut, fin in _suites_noires([cellules[k][colonne] for k in range(M.CELLULES)]):
            if fin - debut >= 2:
                rectangles.append((colonne * c, debut * c, c, (fin - debut) * c))
    return rectangles


def _suites_noires(cases):
    """Les suites de cases noires (vraies) d'une rangée : [(début, fin)], fin exclue."""
    suites = []
    k = 0
    while k < len(cases):
        if not cases[k]:
            k += 1
            continue
        debut = k
        while k < len(cases) and cases[k]:
            k += 1
        suites.append((debut, k))
    return suites


class Page:
    """Dessin d'une page en millimètres depuis le haut à gauche (reportlab compte en points depuis le bas)."""

    def __init__(self, toile):
        self.t = toile

    @staticmethod
    def _y(y_mm):
        return (HAUTEUR_PAGE_MM - y_mm) * MM

    def texte(self, x_mm, y_mm, texte, police=POLICE, taille=10, gris=0.0, aligne="gauche"):
        self.t.setFillGray(gris)
        self.t.setFont(police, taille)
        f = {"gauche": self.t.drawString, "droite": self.t.drawRightString, "centre": self.t.drawCentredString}
        f[aligne](x_mm * MM, self._y(y_mm), lisible(texte))

    def rectangle(self, x_mm, y_mm, l_mm, h_mm, gris=0.0):
        self.t.setFillGray(gris)
        self.t.rect(x_mm * MM, self._y(y_mm + h_mm), l_mm * MM, h_mm * MM, stroke=0, fill=1)

    def trait(self, x0, y0, x1, y1, epaisseur_mm=0.4, gris=0.0):
        self.t.setStrokeGray(gris)
        self.t.setLineWidth(epaisseur_mm * MM)
        self.t.setLineCap(0)
        self.t.line(x0 * MM, self._y(y0), x1 * MM, self._y(y1))

    def polygone(self, points_mm, gris=0.0):
        self.t.setFillGray(gris)
        chemin = self.t.beginPath()
        chemin.moveTo(points_mm[0][0] * MM, self._y(points_mm[0][1]))
        for x, y in points_mm[1:]:
            chemin.lineTo(x * MM, self._y(y))
        chemin.close()
        self.t.drawPath(chemin, stroke=0, fill=1)

    def fleche_haut(self, cx, haut, hauteur, largeur_tete, largeur_tige, gris=0.0):
        """Flèche pleine vers le haut de la page, pointe en (cx, haut)."""
        tete = min(hauteur * 0.5, largeur_tete * 0.75)
        bas = haut + hauteur
        self.polygone([(cx, haut), (cx + largeur_tete / 2, haut + tete), (cx + largeur_tige / 2, haut + tete),
                       (cx + largeur_tige / 2, bas), (cx - largeur_tige / 2, bas), (cx - largeur_tige / 2, haut + tete),
                       (cx - largeur_tete / 2, haut + tete)], gris)


def taille_qui_tient(texte, police, taille, largeur_mm, taille_min=11.0):
    """La plus grande taille de police (≤ taille) où le texte tient sur largeur_mm."""
    from reportlab.pdfbase.pdfmetrics import stringWidth
    while taille > taille_min and stringWidth(lisible(texte), police, taille) > largeur_mm * MM:
        taille -= 0.5
    return taille


def dessiner_page(toile, lieu_nom, salle, mire, date):
    """Une page A4 : la mire d'un point (salle : Salle ou dict ; mire : son champ mire)."""
    p = Page(toile)
    m = M.mire_complete(mire)
    numero = int(m["numero"])
    cote = float(m["cote_mm"])
    sol = m["montage"] == "sol"
    theta = M._pose(m["pose"])[2]
    nom = str(M._champ(salle, "nom"))
    largeur_texte = LARGEUR_PAGE_MM - 2 * MARGE_TEXTE_MM
    gauche, droite = MARGE_TEXTE_MM, LARGEUR_PAGE_MM - MARGE_TEXTE_MM
    cx = LARGEUR_PAGE_MM / 2.0

    # ---- en-tête : le nom (gros), « Mire ArUco n° 5 · lieu · date », le numéro en grand à droite
    haut = MARGE_HAUT_MM
    p.texte(gauche, haut + 8.5, nom, POLICE_GRASSE, taille_qui_tient(nom, POLICE_GRASSE, 26.0, largeur_texte - 40.0))
    p.texte(droite, haut + 9.5, f"n° {numero}", POLICE_GRASSE, 30.0, aligne="droite")
    sous_titre = f"Mire ArUco n° {numero} · {lieu_nom} · imprimée le {date}"
    taille_sous_titre = taille_qui_tient(sous_titre, POLICE, 10.5, largeur_texte - 40.0, 7.0)
    p.texte(gauche, haut + 15.0, sous_titre, POLICE, taille_sous_titre, GRIS)
    p.trait(gauche, haut + 18.0, droite, haut + 18.0, 0.25, GRIS_CLAIR)

    # ---- la bande au-dessus de la marge blanche : la flèche du sens du robot (au sol), ou « Haut » (au mur)
    bande = haut + 20.0
    if sol:
        hauteur_bande = HAUTEUR_FLECHE_MM
        p.fleche_haut(cx, bande, hauteur_bande, 18.0, 6.0)
        p.texte(cx - 13.0, bande + 6.0, "Sens du robot", POLICE_GRASSE, 12.0, aligne="droite")
        for i, ligne in enumerate(("la flèche regarde dans le même sens", "que le robot arrêté devant la mire")):
            p.texte(cx - 13.0, bande + 9.6 + 3.1 * i, ligne, POLICE, 7.5, GRIS, aligne="droite")
        mots = direction_en_mots(theta)
        p.texte(cx + 13.0, bande + 6.0, mots.split(" (")[0], POLICE_GRASSE, 10.0)
        p.texte(cx + 13.0, bande + 9.6, "(" + mots.split(" (", 1)[1], POLICE, 7.5, GRIS)
    else:
        hauteur_bande = 11.0
        p.fleche_haut(cx - 8.0, bande, hauteur_bande, 9.0, 3.0)
        p.texte(cx - 2.0, bande + 7.5, "Haut", POLICE_GRASSE, 14.0)
        p.texte(cx + 16.0, bande + 7.5, f"à coller au mur, le centre à {int(round(float(m['hauteur_m']) * 100))} cm "
                "du sol", POLICE, 9.5, GRIS)
    hauteur_entete = bande + hauteur_bande + 1.0 - haut

    # ---- pied : textes coupés à la largeur, le trait de 100 mm, les consignes d'impression
    lignes = []                                  # (texte, police)
    for texte, police in ((consigne(m), POLICE_GRASSE), (place(salle, m), POLICE), (texte_arret(salle, m), POLICE)):
        lignes += [(x, police) for x in couper(lisible(texte), police, TAILLE_PIED, largeur_texte * MM)]
    impression = (f"Imprimer à 100 % (taille réelle), jamais « ajuster à la page ». Mesurez le carré noir : il doit "
                  f"faire {nombre(cote, 0) if cote == int(cote) else nombre(cote, 1)} mm ; sinon, notez la mesure "
                  "dans le panneau du point (côté de la mire).")
    lignes_impression = couper(impression, POLICE, TAILLE_PIED, largeur_texte * MM)
    hauteur_pied = (2.0 + len(lignes) * INTERLIGNE + 1.5 + HAUTEUR_TRAIT_MM + len(lignes_impression) * INTERLIGNE)

    # ---- le marqueur, au centre de la place qui reste
    d = disposition(cote, hauteur_entete, hauteur_pied)
    for x, y, largeur, hauteur in rectangles_noirs(numero, cote):
        p.rectangle(d["x"] + x, d["y"] + y, largeur, hauteur)

    # ---- le pied, sous la marge blanche
    y = max(d["zone_bas"], HAUTEUR_PAGE_MM - MARGE_BAS_MM - hauteur_pied) + 2.0 + INTERLIGNE - 1.0
    for texte, police in lignes:
        p.texte(gauche, y, texte, police, TAILLE_PIED)
        y += INTERLIGNE
    y += 1.5 - INTERLIGNE + 1.0
    # le trait de 100 mm : du milieu de la première graduation au milieu de la seconde
    epaisseur = 0.5
    p.trait(gauche, y + 3.0, gauche + LONGUEUR_TRAIT_MM, y + 3.0, epaisseur)
    for x in (gauche, gauche + LONGUEUR_TRAIT_MM):
        p.trait(x, y, x, y + 6.0, epaisseur)
    p.texte(gauche + LONGUEUR_TRAIT_MM + 4.0, y + 4.2, "ce trait doit mesurer 10 cm (100 mm)", POLICE_GRASSE,
            TAILLE_PIED)
    y += HAUTEUR_TRAIT_MM + INTERLIGNE - 1.0
    for texte in lignes_impression:
        p.texte(gauche, y, texte, POLICE, TAILLE_PIED)
        y += INTERLIGNE
    pied = (f"Atelier G1 · marqueur ArUco {M.DICTIONNAIRE} n° {numero} · carré noir de "
            f"{nombre(cote, 1).replace(',0', '')} mm · point « {M._champ(salle, 'id')} »")
    p.texte(gauche, HAUTEUR_PAGE_MM - 3.2, pied, POLICE, 6.0, GRIS_CLAIR)


# ---------------------------------------------------------------- le PDF d'un lieu

def _lieu_charge(lieu):
    from atelier.lieu import Lieu, charger_lieu
    return lieu if isinstance(lieu, Lieu) else charger_lieu(lieu)


def salles_a_mire(lieu, salles=None):
    """Les salles d'un Lieu qui ont une mire, dans l'ordre de salles.yaml, le point principal d'abord ;
    salles : ids à garder (dans cet ordre-là). ValueError en français sinon."""
    from atelier.lieu.principal import point_principal
    principal = point_principal(lieu)
    avec = [s for s in lieu.salles if s.mire is not None]
    avec.sort(key=lambda s: 0 if principal is not None and s.id == principal.id else 1)
    if salles is not None:
        if isinstance(salles, str):
            salles = [salles]
        choisies = []
        for ident in salles:
            s = lieu.salle(ident)
            if s is None:
                raise ValueError(f"Le point « {ident} » n'existe pas dans le lieu « {lieu.nom} ».")
            if s.mire is None:
                raise ValueError(f"Le point « {s.nom} » n'a pas de mire : ajoutez-la dans Placer › Mire ArUco.")
            if s not in choisies:
                choisies.append(s)
        return choisies
    if not avec:
        raise ValueError(f"Le lieu « {lieu.nom} » n'a pas encore de mire : choisissez un point, puis Placer › "
                         "Mire ArUco.")
    return avec


def pdf_mires(lieu, salles=None, date=None):
    """Le PDF (bytes) des mires d'un lieu (chemin, id ou Lieu) : une page A4 portrait par mire, à la taille réelle,
    dans l'ordre de salles.yaml, le point principal d'abord ; salles : ids à garder. ValueError en français si le
    lieu n'a pas de mire, ou pour un id inconnu ou sans mire. date : datetime.date (aujourd'hui par défaut).
    Pour un même lieu et une même date, le PDF est identique octet pour octet (reportlab invariant)."""
    from reportlab.pdfgen import canvas
    charge = _lieu_charge(lieu)
    choisies = salles_a_mire(charge, salles)
    date = date or datetime.date.today()
    tampon = io.BytesIO()
    toile = canvas.Canvas(tampon, pagesize=(LARGEUR_PAGE_MM * MM, HAUTEUR_PAGE_MM * MM), invariant=1,
                          pageCompression=1)
    toile.setTitle(lisible(f"Mires ArUco · {charge.nom}"))
    toile.setAuthor("Atelier G1")
    toile.setSubject(lisible("Mires ArUco des points, à imprimer à 100 % (taille réelle)"))
    toile.setCreator("Atelier G1 (atelier.mires)")
    for s in choisies:
        dessiner_page(toile, charge.nom, s, s.mire, date.strftime("%d/%m/%Y"))
        toile.showPage()
    toile.save()
    return tampon.getvalue()
