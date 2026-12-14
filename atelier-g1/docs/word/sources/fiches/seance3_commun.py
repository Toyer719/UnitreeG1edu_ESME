#!/usr/bin/env python3
"""
Ce que les deux fiches Word de la séance robot n° 3 ont en commun : la mise en page (reprise telle quelle de
generer_fiches.py, le générateur de la séance n° 2), les schémas (Graphviz) et l'avancement du projet au 13/12/2026.
"""
import subprocess
from pathlib import Path

import generer_fiches as g2
from generer_fiches import (C, LARGEUR, POLICE, WD_ALIGN_PARAGRAPH, WD_CELL_VERTICAL_ALIGNMENT, nombre,
                            ombrer_cellule, police_run)

ICI = Path(__file__).resolve().parent
SCHEMAS = ICI / "schemas_seance3"
IMAGES = ICI / "images_seance3"          # écrites par images_seance3.py

# =====================================================================================================
# Les schémas (Graphviz)
# =====================================================================================================

SCHEMA_LIAISONS = r"""
digraph liaisons {
  graph [rankdir=TB, fontname="DejaVu Sans", fontsize=14, bgcolor="white", pad=0.2, nodesep=0.55,
         ranksep=0.5, compound=true, newrank=true];
  node [fontname="DejaVu Sans", fontsize=14, shape=box, style="rounded,filled", fillcolor="#EAF2FC",
        color="#1C5CAB", penwidth=1.4, margin="0.18,0.10"];
  edge [fontname="DejaVu Sans", fontsize=12.5, color="#4D4D4D", fontcolor="#1F1F1F", penwidth=1.4];

  { rank=same;
    tele [label=<<b>Télécommande officielle</b><br/>tenue par la personne 1<br/><font color="#B42318"><b>arrêt d'urgence</b></font><br/>et choix du mode (marche, course)>,
          fillcolor="#FDECEC", color="#B42318"];
    tel [label=<<b>Téléphone</b><br/>appli Unitree Explore<br/>(le matin seulement)>,
         fillcolor="#F3F4F6", color="#8A8A8A"];
  }

  subgraph cluster_robot {
    label=<<b>Le robot G1 EDU</b>>; labeljust="l"; style="rounded"; color="#184F95"; penwidth=1.8;
    fontcolor="#184F95"; fontsize=15; margin=16;
    { rank=same;
      pc1 [label=<<b>PC1 d'Unitree</b><br/>marche et équilibre<br/>(on n'y touche jamais)>,
           fillcolor="#F3F4F6", color="#8A8A8A"];
      cam [label=<<b>Caméra de la tête</b><br/>(RealSense, déjà branchée)<br/>elle regarde les mires au sol>, fillcolor="#FFFFFF"];
    }
    jetson [label=<<b>Jetson (PC2)</b><br/>notre conteneur Docker :<br/>navigation (Nav2), guide, pont,<br/>caméra de la tête<br/>(à partir de l'étape E)>];
  }

  pc [label=<<b>PC portable</b> (personne 2)<br align="left"/>T1 : l'Atelier (la page web) et, à partir de<br align="left"/>       l'étape E, <b>le recalage sur les mires</b><br align="left"/>T2 : le pont (étapes M et C)<br align="left"/>T3 : l'état du pont<br align="left"/>T4 : les réponses du robot<br align="left"/>T5 : mesures et commandes<br align="left"/>T6 : urgence (tuer le pont)<br align="left"/>>,
      fillcolor="#FFFFFF"];

  tele -> pc1 [label=" radio : toujours\n prioritaire", color="#B42318", fontcolor="#B42318", penwidth=2];
  tel -> pc1 [label=" Wi-Fi", style=dashed, color="#8A8A8A", fontcolor="#6B6B6B"];
  pc1 -> jetson [dir=back, label=" ordres de marche\n (commande 7105)"];
  cam -> jetson [label=" images\n (10 par seconde)"];
  jetson -> pc [dir=both, ltail=cluster_robot, label=" câble Ethernet (réseau 192.168.123.x) :\n il reste branché pendant les trajets", penwidth=2.6,
                color="#1C5CAB", fontcolor="#1C5CAB"];
}
"""


def schema_sol():
    """Le sol, vu de dessus : la croix, la flèche, les trois mires, les deux points et les deux taches de la carte.
    Les distances le long de la flèche sont à l'échelle ; la largeur est étirée pour laisser la place aux mots."""
    k = 1.0           # pouces par mètre, le long de la flèche
    e = 1.3           # étirement de la largeur (l'axe y)

    def pos(x, y):
        return f'pos="{x * k:.3f},{y * k * e:.3f}!"'

    lignes = [
        "digraph sol {",
        '  graph [layout=neato, bgcolor="white", pad=0.2, outputorder=edgesfirst, fontname="DejaVu Sans"];',
        '  node [fontname="DejaVu Sans", fontsize=13, shape=plaintext, margin=0];',
        '  edge [fontname="DejaVu Sans", fontsize=12];',
        # la place libre : 6 m devant la croix, 1 m de chaque côté
        f'  zone [{pos(3.0, 0)}, shape=box, style="dashed,rounded", color="#8A8A8A", width={6.0 * k:.3f}, '
        f'height={2.0 * k * e:.3f}, fixedsize=true, label=""];',
        f'  zone_txt [{pos(3.0, 1.13)}, label="place libre : 6 m devant la croix, 1 m de chaque côté de la ligne", '
        'fontcolor="#4D4D4D", fontsize=12.5];',
        # la croix, la flèche (l'axe x) et l'axe y
        f'  fin [{pos(6.55, 0)}, shape=point, width=0.01, style=invis];',
        f'  o [{pos(0, 0)}, label="✚", fontsize=34, fontcolor="#B42318"];',
        '  o -> fin [penwidth=2.6, color="#1C5CAB", arrowsize=1.2];',
        f'  fleche_txt [{pos(7.0, -0.36)}, label="la flèche :\\nle sens du robot\\n(l\'axe x)", '
        'fontcolor="#1C5CAB", fontsize=12];',
        f'  yfin [{pos(0, 0.8)}, shape=point, width=0.01, style=invis];',
        '  o -> yfin [style=dashed, color="#8A8A8A", arrowsize=0.8];',
        f'  y_txt [{pos(-0.72, 0.72)}, label="y : à gauche", fontcolor="#6B6B6B", fontsize=11.5];',
        f'  o_txt [{pos(-0.95, 0.0)}, label="la croix :\\nl\'accueil\\n(x = 0, y = 0)", fontcolor="#B42318", '
        'fontsize=12];',
    ]
    # les trois mires : un carré noir, son numéro, sa place et le sens de sa flèche
    for numero, x, y, sens, texte in ((0, 0.80, 0.0, "→", "x = 0,80 m"), (1, 3.30, 0.0, "→", "x = 3,30 m"),
                                      (2, 4.55, -0.05, "←", "x = 4,55 m\\n5 cm à droite")):
        lignes.append(f'  m{numero} [{pos(x, y)}, shape=box, style=filled, fillcolor="#111111", color="#FFFFFF", '
                      'penwidth=2.2, width=0.26, height=0.26, fixedsize=true, label=""];')
        lignes.append(f'  m{numero}_txt [{pos(x + (0.25 if numero == 0 else 0), -0.4 if numero < 2 else -0.47)}, '
                      f'label="mire n° {numero}  {sens}\\n{texte}", fontcolor="#111111", fontsize=12];')
    lignes += [
        # les points où le robot s'arrête
        f'  essai [{pos(2.30, 0.008)}, label="★", fontsize=24, fontcolor="#2A78D6"];',
        f'  essai_txt [{pos(1.95, 0.5)}, label="« Essai à 2,5 m » : le robot s\'arrête ici,\\nà 2,30 m de la croix, '
        '1 m avant la mire n° 1", fontcolor="#1C5CAB", fontsize=12];',
        f'  un_txt [{pos(5.0, 0.5)}, label="« 1 » : le robot se pose\\nsur la mire n° 2", '
        'fontcolor="#1C5CAB", fontsize=12];',
        # les deux taches de la carte du 27/10
        f'  t1 [{pos(-0.12, -0.38)}, shape=circle, style=filled, fillcolor="#8A5A00", color="#8A5A00", width=0.13, '
        'fixedsize=true, label=""];',
        f'  t2 [{pos(2.73, 0.27)}, shape=circle, style=filled, fillcolor="#8A5A00", color="#8A5A00", width=0.13, '
        'fixedsize=true, label=""];',
        f'  t_txt [{pos(3.0, -1.13)}, label="● les deux taches de la carte du 27/10 : y a-t-il quelque chose là, en '
        'vrai ? (ligne B3)", fontcolor="#8A5A00", fontsize=11.5];',
        "}",
    ]
    return "\n".join(lignes)


def fabriquer_schemas():
    SCHEMAS.mkdir(parents=True, exist_ok=True)
    sorties = {}
    for nom, source, moteur in (("liaisons", SCHEMA_LIAISONS, "dot"), ("sol", schema_sol(), "neato")):
        dot = SCHEMAS / f"{nom}.dot"
        png = SCHEMAS / f"{nom}.png"
        dot.write_text(source, encoding="utf-8")
        subprocess.run([moteur, "-Tpng", "-Gdpi=200", str(dot), "-o", str(png)], check=True)
        sorties[nom] = png
    return sorties


def images():
    """Les morceaux de captures (nouvelle interface) : à fabriquer d'abord avec images_seance3.py."""
    noms = ("mire_panneau_et_feuille", "reglages_robot", "fenetre_recalage")
    sorties = {nom: IMAGES / f"{nom}.png" for nom in noms}
    manquantes = [str(chemin) for chemin in sorties.values() if not chemin.exists()]
    if manquantes:
        raise SystemExit("Images absentes : lance d'abord « ~/robot-g1/.venv-projet/bin/python images_seance3.py »\n  "
                         + "\n  ".join(manquantes))
    return sorties


# =====================================================================================================
# L'avancement du projet, au 13/12/2026
# =====================================================================================================

AVANCEMENT = [
    ("Logiciel en simulation (lieux, carte, itinéraires, Gazebo + Nav2, foule, guide, accompagnement, mires et "
     "recalage, mode course)", 25, 97,
     "fait et vérifié sans robot (48 / 48 à la recette du 13/12)"),
    ("Interface (accueil Simulation / Réel, rubans, carte 3D, écrans des vagues 6 et 7)", 10, 95,
     "refaite à la vague 7, deux revues corrigées ; à essayer par toi"),
    ("Scan réel → carte", 10, 70,
     "inchangé : scan du 27/10 retraité ; pas de nouveau scan ; deux taches de la carte à regarder sur place"),
    ("Liaison avec le vrai robot (pont, conteneur du Jetson, repérage, premier trajet)", 25, 45,
     "le 10/11 : « Vérifier le robot », l'image sur le Jetson, les seuils ; **pas encore faits** : sécurité du "
     "pont, repérage, premier trajet"),
    ("Guide réel avec des visiteurs et évitement de la foule réel", 15, 10, "seulement en simulation"),
    ("Caméra, détection des visiteurs et parties de l'équipe (chatbot, voix)", 10, 60,
     "caméra de la tête essayée sur le robot le 19/11 (une mire vue) ; voix et détection prêtes sur le PC ; "
     "chatbot de l'équipe en attente"),
    ("Démo finale, réglages sur place, documentation finale", 5, 70,
     "démo complète en simulation, recalage compris ; rapport technique écrit ; à faire avec le robot"),
]
DATE_AVANCEMENT = "13/12"           # jour de l'estimation (vague 7, après la recette : 48 / 48)
JOUR_PROJET, JOURS_PROJET = 54, 59  # le 13/12 est le jour 54 du projet (21/10 → 18/12/2026)
ARRONDI_AVANCEMENT = "environ 63 %"


def total_avancement():
    return sum(poids * fait / 100 for _, poids, fait, _ in AVANCEMENT)


def encadre_avancement(f, avec_avis=False):
    total = total_avancement()                                       # 63
    temps = round(100 * JOUR_PROJET / JOURS_PROJET)                  # 92
    cellule = f.encadre("info", None, insecable=False)
    q = f.p("", cellule, apres=0)
    police_run(q.add_run("Avancement du projet : "), POLICE, 15, True, couleur=C["bleu_fonce"])
    police_run(q.add_run(ARRONDI_AVANCEMENT), POLICE, 22, True, couleur=C["bleu_fonce"])
    f.p(f"Estimation de l'intégrateur (Claude) : environ 50 % le 31/10, environ 55 % le 10/11 ; mise à jour le "
        f"{DATE_AVANCEMENT} après la vague 7 (recette : 48 / 48), avec les mêmes poids. Cinq parts ont augmenté : le "
        f"logiciel en simulation, l'interface, la liaison avec le robot, la caméra et la démo. Calcul exact : "
        f"**{nombre(total)} %**.", cellule, taille=10, couleur=C["texte2"], apres=6)
    largeur_jauge = LARGEUR - 0.6
    f.p(f"**Travail fait** : {nombre(total)} % du projet", cellule, taille=10, apres=1, garder=True)
    f.jauge(cellule, total / 100, C["bleu_vif"], C["bleu_clair"], largeur_jauge)
    f.p(f"**Temps passé** : {temps} % (jour {JOUR_PROJET} sur {JOURS_PROJET} le {DATE_AVANCEMENT}, du 21/10 au "
        "18/12/2026)", cellule, taille=10, avant=5, apres=1, garder=True)
    f.jauge(cellule, JOUR_PROJET / JOURS_PROJET, C["gris_temps"], C["gris_temps_pale"], largeur_jauge)
    f.p("Chaque partie du projet a un **poids** (sa part du travail total) et une part **faite**. "
        "Points = poids × fait. Le total des points donne l'avancement.", cellule, taille=10, avant=6, apres=4)
    largeurs = [4.85, 1.6, 1.3, 1.6]
    largeurs.append(largeur_jauge - sum(largeurs))
    t = f.table(largeurs, cellule)
    f.ligne(t, ("Partie", "Poids", "Fait", "Points", "Pourquoi"), entete=True, taille=9.5)
    for partie, poids, fait, pourquoi in AVANCEMENT:
        f.ligne(t, (partie, f"{poids} %", f"{fait} %", nombre(poids * fait / 100), pourquoi), taille=9.5)
    f.ligne(t, ("**Total pondéré**", "**100 %**", "", f"**{nombre(total)}**",
                f"**{nombre(total)} %, soit « {ARRONDI_AVANCEMENT} »**"), taille=9.5, fond=C["bleu_clair"])
    f.p(f"**Ce que ça veut dire.** Au {DATE_AVANCEMENT}, on est au jour {JOUR_PROJET} sur {JOURS_PROJET} ({temps} % "
        f"du temps) pour {nombre(total)} % du travail. Le logiciel est prêt et vérifié sans robot ; **c'est le "
        "travail avec le vrai robot qui est en retard** : aucun repérage et aucun trajet n'ont encore été faits sur "
        "le vrai G1. Presque tout ce qui reste se fait avec le robot : cette séance est la dernière avant la démo "
        "du 18/12.", cellule, taille=10, avant=6, apres=3)
    if not avec_avis:
        f.p("**Pour la démo du 18/12, dans l'ordre d'importance** : la sécurité du pont (étape C), le repérage (E), "
            "un aller-retour seul (F), puis le recalage sur les mires (K, R). Si le recalage ne marche pas "
            "aujourd'hui, la démo reste possible sans lui : la mire est un plus, jamais une condition.", cellule,
            taille=10, apres=2)
    if avec_avis:
        t2 = f.table([5.6, 2.4, largeur_jauge - 8.0], cellule, couleur=C["bleu"])
        row = f.ligne(t2, ("**Ton avis après la séance :**", None, None), hauteur=1.6, taille=10.5)
        row.cells[0].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        ombrer_cellule(row.cells[1], C["blanc"])
        q = row.cells[1].paragraphs[0]
        q.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        police_run(q.add_run("%"), POLICE, 11, True, couleur=C["bleu_fonce"])
        row.cells[1].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.BOTTOM
        ombrer_cellule(row.cells[2], C["blanc"])
        q = row.cells[2].paragraphs[0]
        police_run(q.add_run("Pourquoi : "), POLICE, 9.5, False, True, C["texte2"])
        row.cells[2].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
    return cellule


def mots_avancement(f, conteneur=None, court=False):
    if court:
        f.p("Les mots du tableau sont expliqués dans « Ce qu'il faut faire » (`Seance3_A_faire.docx`, section 1 et "
            "lexique).", conteneur, taille=9.5, couleur=C["texte2"], avant=4)
        return
    f.p("**Mots du tableau.** Gazebo : le simulateur 3D du robot. Nav2 : le logiciel de navigation. Recette : "
        "48 essais automatiques, sans robot. Pont, Jetson, repérage, mire, recalage : voir le lexique, à la fin.",
        conteneur, taille=9.5, couleur=C["texte2"], avant=4)


__all__ = ["g2", "ICI", "SCHEMAS", "IMAGES", "fabriquer_schemas", "images", "AVANCEMENT", "DATE_AVANCEMENT",
           "JOUR_PROJET", "JOURS_PROJET", "ARRONDI_AVANCEMENT", "total_avancement", "encadre_avancement",
           "mots_avancement"]
