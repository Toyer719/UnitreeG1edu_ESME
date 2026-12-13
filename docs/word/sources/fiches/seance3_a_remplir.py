#!/usr/bin/env python3
"""
Fiche Word « Séance robot n° 3 : feuille de résultats à remplir » (Seance3_A_remplir.docx).
Mêmes lignes que docs/releves/seance-3.md (13/12/2026, vague 7).
"""
from generer_fiches import (C, POLICE, WD_CELL_VERTICAL_ALIGNMENT, Cm, Fiche, Pt, garder_lignes, ligne_a_cocher,
                            lignes_vierges, ombrer_cellule, police_run, tableau_mesures)
from generer_fiches import tableau_points as tableau_points_seance2
from seance3_commun import encadre_avancement, mots_avancement


def tableau_points(f, lignes, hauteur=None):
    """Le tableau « N° | Point vérifié | Attendu | Constaté | OK / NON » de la séance n° 2, gardé entier sur une
    page (avec son titre) : une étape ne se coupe pas entre deux pages."""
    t = tableau_points_seance2(f, lignes) if hauteur is None else tableau_points_seance2(f, lignes, hauteur)
    garder_lignes(t)
    return t


def entete(f):
    f.p("ATELIER G1 · SÉANCE ROBOT N° 3", taille=10.5, couleur=C["bleu"], gras=True, avant=0, apres=2)
    f.p("Feuille de résultats à remplir", taille=26, couleur=C["bleu_fonce"], gras=True, apres=2)
    f.p("À remplir au fur et à mesure, en suivant « Ce qu'il faut faire » (`Seance3_A_faire.docx`).",
        taille=11, couleur=C["texte2"], apres=8)
    cellule = f.encadre("neutre", "Comment remplir cette feuille")
    f.puces([
        "Écris dans les **cases blanches** ce que tu as vu : **mot pour mot** quand c'est un message.",
        "Coche **☐ OK** ou **☐ NON** : dans Word, un clic sur la case la coche ; sur papier, une croix.",
        "Pour les mesures (étape M), recopie le tableau affiché par la commande ; s'il y a plus, copie la sortie "
        "dans les notes libres, à la fin. Les mesures au mètre ruban : en centimètres.",
        "Chaque recalage (étapes K, R et N) a aussi sa ligne dans le **tableau des recalages**.",
        "Une case trop petite : continue d'écrire, elle s'agrandit (dans Word). Rien n'est protégé.",
    ], cellule, taille=10)
    f.apres_tableau(8)
    t = f.table([5.4, 11.6])
    for libelle, contenu in (
            ("Date", None), ("Heure de début · heure de fin", None),
            ("Personnes (télécommande · PC · autres)", None),
            ("Batterie au début · à la fin (et aux recharges)",
             "au début :            %          à la fin :            %          recharge :"),
            ("Heures de début des étapes (pour retrouver chaque essai dans le rapport de séance)",
             "A ……  D ……  M ……  C ……  P ……  T ……  E ……  F ……  K ……  R ……  N ……  V ……  Fin ……")):
        row = f.ligne(t, (f"**{libelle}**", None), hauteur=1.05, taille=10)
        ombrer_cellule(row.cells[0], C["bleu_pale"])
        row.cells[0].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        if contenu:
            q = row.cells[1].paragraphs[0]
            police_run(q.add_run(contenu.replace(" ", " ")), POLICE, 9.5, False, True, C["gris"])
            row.cells[1].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    for libelle, cases in (("Services de cartographie arrêtés au début ? (A2)", (("oui", "non"),)),
                           ("Démarrés par « Vérifier le robot » ? (A2)", (("oui", "non, par l'appli"),)),
                           ("Lieu : même croix que le 27/10 ?", (("oui", "non"),))):
        row = f.ligne(t, (f"**{libelle}**", None), hauteur=1.05, taille=10)
        ombrer_cellule(row.cells[0], C["bleu_pale"])
        row.cells[0].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        row.cells[1].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        q = row.cells[1].paragraphs[0]
        for i, (a, b) in enumerate(cases):
            if i:
                police_run(q.add_run("   "), POLICE, 10)
            f.case_word(q, a, 10)
            police_run(q.add_run(" "), POLICE, 10)
            f.case_word(q, b, 10)
    f.apres_tableau(6)
    f.p("Mots utiles : **mire** = la feuille A4 avec le carré noir et blanc ; **recalage** = le robot regarde la "
        "mire et se replace à petits pas ; **fsm** = le mode du robot (501 = marche normale, 802 = course) ; "
        "**pret**, **pas_en_marche** = les états du pont (T3) ; **OK**, **Attention**, **Problème**, **Inconnu** = "
        "les états de « Vérifier le robot ».", taille=9.5, couleur=C["texte2"])


def fiche_a_remplir():
    f = Fiche("Atelier G1 · Séance robot n° 3 · Feuille de résultats", "date : ……… /……… /2026",
              "Séance robot n° 3 : feuille de résultats", "Feuille de résultats à remplir pendant la séance robot n° 3")
    entete(f)

    # ---------------------------------------------------------------- avancement
    f.titre("Où en est le projet", 1, saut=True)
    encadre_avancement(f, avec_avis=True)
    f.apres_tableau(6)
    mots_avancement(f, court=True)

    # ---------------------------------------------------------------- avant la séance
    f.titre("Avant la séance : la veille et le matin", 1, saut=True)
    tableau_points(f, [
        ("B0", "La veille : `tests_e2e/tout.sh 16 19 20 36 45 46 47 48` ; `g1-jetson construire` ; `nvidia-smi`",
         "« 8 / 8 » ; image à jour ; le tableau de la carte graphique"),
        ("B1", "Les 3 mires imprimées à 100 %, mesurées à la règle ; `g1-lieu valider`",
         "trait : 100 mm ; carré noir : 150 mm (sinon, la vraie mesure, tapée dans « Côté ») ; « Aucune erreur. » "
         "(tableau B)"),
        ("B2", "Les 3 mires posées : place du centre du carré, mesurée depuis la croix",
         "à 2 cm près ; flèche dans le bon sens (tableau B)"),
        ("B3", "Les deux taches de la carte : à 40 cm de la croix (12 cm derrière, 38 cm à droite) ; à 2,73 m "
               "devant la croix et 27 cm à gauche",
         "ce qu'il y a là en vrai (rien, un pied de table, une chaise…) ; largeur libre du passage vers « 1 »", 2.3),
    ])
    tableau_mesures(f, "Tableau B : les trois mires (mesures à la règle, puis au mètre ruban depuis la croix)",
                    ("Mire", "Trait de 10 cm : mesuré (mm)", "Carré noir : mesuré (mm)", "Centre posé : x (m)",
                     "y (m)", "Flèche dans le bon sens ?"),
                    [5.0, 2.5, 2.5, 2.4, 2.0, 3.0],
                    [("**n° 0, Accueil** (x 0,80 ; y 0 ; comme la flèche du sol)",),
                     ("**n° 1, Essai à 2,5 m** (x 3,30 ; y 0 ; comme la flèche du sol)",),
                     ("**n° 2, « 1 »** (x 4,55 ; y −0,05 ; vers la croix)",)],
                    (5, "oui", "non"), hauteur=1.2)

    # ---------------------------------------------------------------- étapes
    f.titre("Étape A : brancher, vérifier le robot, ouvrir la séance", 1, saut=True)
    tableau_points(f, [
        ("A1", "Branchement, `robot.sh`, l'Atelier lancé pour la journée", "« le robot répond » ; l'Atelier s'ouvre"),
        ("A2", "Vérifier le robot (accueil, carte Robot réel)",
         "batterie ; services de cartographie démarrés en … s ; lignes pas OK et leur texte (attendues : heure du "
         "Jetson, image du conteneur, caméra de la tête, mode) (tableau A2)", 2.0),
        ("A3", "Ouvrir la séance (lieu « Séance robot »)", "badge « Séance » avec un point rouge ; heure"),
    ])
    tableau_mesures(f, "Tableau A2 : les lignes de « Vérifier le robot » qui ne sont pas OK (au premier clic)",
                    ("Ligne (titre)", "État", "Phrase affichée (mot pour mot)", "Fait ensuite"),
                    [3.6, 2.1, 7.0, 4.7],
                    [(None,), (None,), (None,), (None,), (None,)], hauteur=1.0, etiquette=False,
                    pied=["**Heure du Jetson** : écart affiché :            s  (attendu : environ 50 s ; on ne la "
                          "touche pas)     ·     **batterie** :            %"])

    f.titre("Étape D : les nouvelles images sur le Jetson", 1)
    tableau_points(f, [
        ("D1", "`g1-jetson envoyer`", "« image g1-jetson:arm64 chargée sur le Jetson (empreinte …) » ; durée ; "
                                      "empreinte (le 13/12 : `97c74b21c25a5aae`)"),
        ("D2", "`g1-jetson verifier`, puis Vérifier le robot",
         "seule ligne PROBLÈME : l'horloge du Jetson (écart : … s) ; « OK caméra de la tête : RealSense "
         "/dev/video… » ; sujets du robot vus ; « Le Jetson a la même image du conteneur que le PC. »", 2.4),
    ])

    f.titre("Étape M : les seuils en mode course, au portique", 1)
    tableau_points(f, [
        ("M0", "Robot en course, pont en consignes brutes, `/pont/etat`",
         "`pret`, « Prêt, en mode course », `fsm` 802, `course` true"),
        ("M1", "Seuil en avant, en course : 0,10 à 0,30 m/s", "le tableau ; « seuil : … m/s » (tableau M)"),
        ("M2", "Seuil de côté, en course : 0,10 à 0,25 m/s", "le tableau ; « seuil : … m/s » (tableau M)"),
        ("M3", "Seuil de rotation, en course : 0,1 à 0,5 rad/s", "le tableau ; « seuil : … rad/s » (tableau M)"),
        ("M4", "Latence et arrêt à 0,2 m/s, en course", "vitesse atteinte, retard, montée, arrêt, dépassement (m) "
                                                        "(tableau M4)"),
        ("M5", "En course, à l'oreille et à l'œil", "moins de bruit ? marche plus souple ?"),
    ], hauteur=1.35)
    entetes = ("Consigne", "Vitesse atteinte", "Parcouru", "Marche ?")
    largeurs = [4.6, 4.4, 4.4, 4.0]
    tableau_mesures(f, "Tableau M, en avant (m/s et m ; T5 : `mesure seuil --axe vx … --mode course`)", entetes,
                    largeurs, [("**0,10**",), ("**0,15**",), ("**0,20**",), ("**0,25**",), ("**0,30**",)],
                    (3, "oui", "non"), hauteur=0.9,
                    pied=["**Seuil en avant, en course** :                    m/s          (en marche normale, le "
                          "10/11 : 0,12 m/s)"])
    tableau_mesures(f, "Tableau M, de côté, vers la gauche (m/s et m ; `--axe vy`)", entetes, largeurs,
                    [("**0,10**",), ("**0,15**",), ("**0,20**",), ("**0,25**",)],
                    (3, "oui", "non"), hauteur=0.9,
                    pied=["**Seuil de côté, en course** :                    m/s          (en marche normale, le "
                          "10/11 : 0,12 m/s)"])
    tableau_mesures(f, "Tableau M, rotation sur place (rad/s et rad ; `--axe wz`)", entetes, largeurs,
                    [("**0,1**",), ("**0,2**",), ("**0,3**",), ("**0,4**",), ("**0,5**",)],
                    (3, "oui", "non"), hauteur=0.9,
                    pied=["**Seuil de rotation, en course** :                    rad/s          (en marche normale, "
                          "le 10/11 : 0,15 à 0,20 rad/s)"])
    tableau_mesures(f, "Tableau M4 : latence et distance d'arrêt à 0,2 m/s, en course (m/s et m)",
                    ("Consigne", "Vitesse atteinte", "Retard (s)", "Montée (s)", "Arrêt (s)", "Dépasse­ment (m)",
                     "Remarque"),
                    [2.25, 2.2, 1.7, 1.7, 1.7, 2.75, 5.1], [("**0,20**",)], hauteur=1.3)

    f.titre("Étape C : la sécurité du pont, en course puis en marche normale", 1, saut=True)
    tableau_points(f, [
        ("C1", "Pont normal, en course : 0,1 m/s demandé", "7105 à (0,2 ; 0 ; 0), le robot marche"),
        ("C4", "Pont tué pendant la marche, **en course**", "**arrêt seul en moins de 1 s**"),
        ("C4", "Pont tué pendant la marche, **en marche normale**", "**arrêt seul en moins de 1 s**"),
        ("C5", "Télécommande pendant que le pont envoie, **en course**", "**la télécommande gagne**"),
        ("C5", "Télécommande pendant que le pont envoie, **en marche normale**", "**la télécommande gagne**"),
        ("C6", "Robot assis, ordre de marche", "`pas_en_marche` (« assis »), aucun pas ; retour en marche : `pret` "
                                               "sans mouvement"),
    ], hauteur=1.35)

    f.titre("Étape P : une danse refusée en course (en option)", 1)
    tableau_points(f, [
        ("P1", "Danse 604 demandée en course (robot tenu au portique)",
         "refusée : « Le robot est en mode course : … Passez en marche normale à la télécommande, puis "
         "recommencez. » ; rien ne bouge"),
        ("P2", "Danse 604 en marche normale ; journal gardé, `g1-jetson arreter`",
         "elle se joue ; durée ; mode à la fin (501 ou 801) ; `seance-3_pilotage.log` écrit"),
    ])

    f.titre("Étape T : la caméra de la tête, au mètre ruban", 1)
    tableau_points(f, [
        ("T1", "Hauteur de la caméra de la tête (du sol au centre de l'objectif)", "… cm (réglage d'avant : 120)"),
        ("T2", "Avance de la caméra (fil à plomb → milieu des chevilles)", "… cm (réglage d'avant : 6)"),
        ("T3", "Réglages du robot enregistrés", "hauteur, avance ; « Se recaler à chaque arrivée… » décoché"),
    ], hauteur=1.35)
    tableau_mesures(f, "Tableau T : les réglages de la caméra de la tête (Naviguer › Avancé › Réglages du robot)",
                    ("", "Hauteur (cm)", "Avance (cm)", "Inclinaison vers le bas (°)", "Champ de vision (°)"),
                    [5.4, 2.8, 2.8, 3.4, 3.0],
                    [("**Réglage d'avant**", "120", "6", "50", "55"),
                     ("**Mesuré à l'étape T** (T1, T2)", None, None, "(inchangé : 50)", "(inchangé : 55)"),
                     ("**Retenu après l'étape K** (K2, K3, K5)",)], hauteur=1.0)

    f.titre("Étape E : le repérage, et la caméra de la tête", 1)
    tableau_points(f, [
        ("E1", "Lancer, puis Repérer (1804) depuis l'Atelier", "« Repéré » en moins de 20 s ; texte de la réponse "
                                                               "(T4) ; durée"),
        ("E2", "`/unitree/slam_relocation/odom`", "fréquence (messages par seconde)"),
        ("E3", "Précision du repérage, 2 mesures au mètre ruban", "moins de 10 cm (tableau E3)"),
        ("E4", "Caméra de la tête : fréquence, image dans le navigateur, Vérifier le robot",
         "environ 10 images par seconde ; la mire n° 0 entière dans l'image ; ligne « Caméra de la tête » OK"),
    ])
    tableau_mesures(f, "Tableau E3 : la précision du repérage",
                    ("Mesure", "Déplacement (à la télécommande)", "Position lue (x ; y ; theta)",
                     "Mètre ruban depuis la croix (x ; y)", "Écart (cm)"),
                    [1.9, 4.0, 4.0, 4.6, 2.9],
                    [("**1**",), ("**2**",)], hauteur=1.3)

    f.titre("Étape F : le premier trajet, à 0,2 m/s (sans recalage)", 1)
    tableau_points(f, [
        ("F1", "Y aller « Essai à 2,5 m » à 0,2 m/s", "« Arrivé » ; durée ; écart au point (2,30 m de la croix)"),
        ("F2", "Retour seul à l'accueil, rotation finale", "une seule rotation ; écart à la croix (cm) et à la "
                                                           "flèche (°)"),
        ("F3", "ARRÊT à mi-chemin, puis Débloquer", "arrêt net ; « Débloquer » ; rien ne repart (il faut refaire "
                                                    "« Y aller »)"),
        ("F4", "Écart à la croix au retour, sans recalage", "moins de 30 cm"),
        ("F5", "Spin de 90° (si F2 oscille)", "dépassement (°) ; réglages du guide ; une seule rotation ensuite "
                                              "(tableau F5)"),
    ])
    tableau_mesures(f, "Tableau F5 : la rotation finale (seulement si F2 oscille)",
                    ("Angle tourné (°)", "Dépasse­ment (°)", "Dépasse­ment (rad)", "Anticipation tapée (D)",
                     "Tolérance tapée (T)", "F2 refait : une seule rotation ?"),
                    [2.3, 2.75, 2.75, 2.75, 2.65, 4.2],
                    [(None,)], hauteur=1.4, colonne_cases=(5, "oui", "non"), etiquette=False)

    f.titre("Étape K : le premier recalage, à la main, sur la croix", 1)
    tableau_points(f, [
        ("K1", "Recaler maintenant, sur la croix (mire n° 0)",
         "« Recalé à … cm (Accueil) » ; écart à la croix au mètre ruban : 6 cm et 4° au plus (tableau des "
         "recalages)"),
        ("K2", "« Mire vue : à … m » comparé au mètre ruban (objectif → centre de la mire)",
         "à 5 cm près ; pixels de côté ; sinon, le champ de vision calculé (tableau K)"),
        ("K3", "Ce que la mire dit des réglages (journal : `cohérence`)",
         "`z_m`, `inclinaison_deg`, `tangage_deg` proches de 0 ; ou le message « … penche de N° … » (tableau K)"),
        ("K4", "Robot reculé de 30 cm et tourné de 10°, Recaler maintenant",
         "il revient sur la croix ; nombre de pas ; durée ; écart final (cm, °) (tableau des recalages)"),
        ("K5", "Navigation relancée, recalage automatique recoché",
         "inclinaison et champ retenus (tableau T) ; « Repéré » ; K2 et K3 relus si un réglage a changé"),
    ])
    tableau_mesures(f, "Tableau K : la caméra de la tête, d'après la mire n° 0",
                    ("Mire vue : distance affichée (m)", "Mesurée au mètre ruban (m)", "Pixels de côté",
                     "`z_m`", "`inclinaison_deg`", "`tangage_deg`", "Message « penche de N° » : N"),
                    [2.5, 2.5, 1.7, 1.4, 3.2, 2.5, 3.6],
                    [(None,), (None,)], hauteur=1.2, etiquette=False,
                    pied=["Première ligne : K1 à K3. Seconde ligne : après K5, si l'inclinaison ou le champ a changé."])

    f.titre("Étape R : le recalage à l'arrivée", 1)
    tableau_points(f, [
        ("R1", "Y aller « Essai à 2,5 m » : recalage à 1 m de la mire n° 1",
         "« Recalé à … cm » ; distance pieds → mire : 1,00 m à 6 cm près, face à la mire (tableau des recalages)"),
        ("R2", "Retour seul, recalage à l'accueil",
         "« au retour à l'accueil » ; « Recalé à … cm (Accueil) » ; écart à la croix : 6 cm au plus"),
        ("R3", "Y aller « 1 » : arrêt sur la mire n° 2 (0 m)",
         "« Sans voir la mire : 0,8 m » ; écart pieds → centre de la mire : 10 cm au plus ; angle avec la flèche ; "
         "la feuille a-t-elle glissé ?"),
        ("R4", "**ARRÊT pendant un recalage**",
         "arrêt tout de suite ; « Recalage annulé par l'ARRÊT » ; **rien ne bouge** pendant 20 s, ni après "
         "« Débloquer » (20 s)"),
        ("R5", "Mire n° 1 cachée par une feuille blanche",
         "« Mire pas vue : on continue sans recalage » ; le robot ne se replace pas ; le retour part"),
        ("R6", "Option : « Annuler » pendant un recalage",
         "« Recalage annulé : le robot ne se replace plus… » ; le retour part quand même"),
        ("R7", "Sur toute l'étape : la mire vue du premier coup ?",
         "nombre d'arrivées, de « Mire pas vue », de « position corrigée » ; robot trop tourné à l'arrivée ?"),
    ])

    f.titre("Étape N : enchaîner plusieurs points", 1)
    tableau_points(f, [
        ("N1", "Un tour sans attendre : Essai à 2,5 m → 1 → Accueil",
         "à chaque arrivée : état du recalage, écart au mètre ruban (tableau des recalages) ; durée du tour"),
        ("N2", "Le même tour deux fois de suite", "les écarts ne grandissent pas (tableau des recalages)"),
        ("N3", "Un trajet en course (si les seuils de M le permettent)",
         "pastille « Robot prêt, course » puis « En course » ; arrivée ; recalage : glisse-t-il plus ?"),
    ])

    f.titre("Étape V : la démo d'accueil complète (si le temps le permet)", 1)
    tableau_points(f, [
        ("V1", "La voix par le haut-parleur du robot, à 20 % puis de 10 en 10", "son net ; volume retenu : … %"),
        ("V2", "Démo d'accueil : une visite « Essai à 2,5 m », une visite « 1 »",
         "salutation, accompagnement, arrivée, recalage, retour seul"),
        ("V3", "ARRÊT pendant une visite",
         "arrêt net ; démo « en pause » ; rien ne repart après « Débloquer » ; « Ramener à l'accueil »"),
    ])

    f.titre("Fin de la séance", 1)
    tableau_points(f, [
        ("Fin", "Plus rien sur le Jetson (`g1-jetson etat`)", "« aucun conteneur g1-jetson » (sinon journal gardé, "
                                                              "puis `g1-jetson arreter`)"),
        ("Z1", "Terminer la séance, rapport de séance", "rapport en moins d'une minute ; les recalages dans la "
                                                        "chronologie ; ce qui étonne"),
        ("Z2", "`g1-seance exporter derniere --sortie …` ; copie de `course.jsonl`",
         "`seance-3_boite_noire.zip` et `seance-3_course.jsonl` dans `docs/releves/` ; taille"),
    ])

    f.titre("Tableau des recalages (étapes K, R et N)", 1, saut=True)
    f.p("Une ligne par recalage. « Résultat affiché » : le titre de la fenêtre (« Recalé à … cm », « Recalé au "
        "mieux : … cm », « Mire pas vue… »). « Écart » et « Précision » : les lignes de la fenêtre. La mesure au "
        "mètre ruban : du milieu des pieds à la croix, au point ou au centre de la mire, en cm.", taille=10,
        couleur=C["texte2"])
    t = f.table([1.3, 3.3, 3.2, 2.5, 2.2, 1.3, 1.4, 2.2])
    f.ligne(t, ("Essai", "Point", "Résultat affiché", "Écart carte / mire", "Précision affichée", "Petits pas",
                "Durée (s)", "Mètre ruban (cm, °)"), entete=True, taille=9)
    for essai, point in (("K1", "Accueil (à la main)"), ("K4", "Accueil (reculé de 30 cm)"),
                         ("R1", "Essai à 2,5 m (à 1 m de la mire)"), ("R2", "Accueil (au retour)"),
                         ("R3", "« 1 » (sur la mire)"), ("N1", "Essai à 2,5 m"), ("N1", "« 1 »"),
                         ("N1", "Accueil"), ("N2", "Essai à 2,5 m"), ("N2", "« 1 »"), ("N2", "Accueil"),
                         ("N3", "Essai à 2,5 m (en course)"), ("", ""), ("", "")):
        row = f.ligne(t, (f"**{essai}**" if essai else None, point or None) + (None,) * 6, hauteur=1.35, taille=9.5)
        ombrer_cellule(row.cells[0], C["bleu_pale"])
        for cellule in row.cells[2:] if essai else row.cells:
            f.cellule_vide(cellule, 9.5)
    f.apres_tableau(6)

    # ---------------------------------------------------------------- erreurs, notes, rapport
    f.titre("Messages d'erreur, copiés mot pour mot", 1, saut=True)
    f.p("Un message par ligne : l'étape, l'heure, puis le message **exactement** comme il s'affiche (dans Word, tu "
        "peux le coller ; la case s'agrandit).", taille=10, couleur=C["texte2"])
    t = f.table([1.7, 1.7, 13.6])
    f.ligne(t, ("Étape", "Heure", "Message (mot pour mot)"), entete=True, taille=9.5)
    for _ in range(9):
        row = f.ligne(t, (None, None, None), hauteur=2.25)
        for c in row.cells:
            f.cellule_vide(c)
    f.titre("Notes libres", 1, saut=True)
    f.p("Tableaux des mesures copiés tels quels, ce qui a surpris, les durées, ce que tu as vu aux deux taches de "
        "la carte…", taille=10, couleur=C["texte2"])
    lignes_vierges(f, 26)
    f.titre("Notes libres (suite)", 1, saut=True, numero=False)
    lignes_vierges(f, 14)
    f.titre("À me rapporter après la séance", 1)
    f.p("Dis-moi « **séance 3 faite** », avec :", apres=3)
    ligne_a_cocher(f, "**cette feuille remplie**, enregistrée dans `~/robot-g1/docs/releves/` (par exemple "
                      "`seance-3_resultats.docx` : Fichier › Enregistrer sous), avec les tableaux des mesures "
                      "copiés tels quels ;", 11)
    ligne_a_cocher(f, "**le `.zip` de la boîte noire**, `~/robot-g1/docs/releves/seance-3_boite_noire.zip` (et les "
                      "autres s'il y a eu plusieurs séances) : chaque recalage, chaque trajet, journaux du "
                      "conteneur compris ;", 11)
    ligne_a_cocher(f, "**les mesures en course**, `~/robot-g1/docs/releves/seance-3_course.jsonl` ;", 11)
    ligne_a_cocher(f, "**les journaux gardés à la main**, dans `~/robot-g1/docs/releves/` (coche ceux qui "
                      "existent) :", 11).paragraph_format.keep_with_next = True
    for nom, quand in (("seance-3_pilotage.log", "étape P"),
                       ("seance-3_conteneur.log", "seulement si un conteneur tournait encore à la fin"),
                       ("seance-3_relances.log", "seulement si un conteneur a été arrêté hors de l'Atelier")):
        q = ligne_a_cocher(f, f"`{nom}` ({quand})", 10.5)
        q.paragraph_format.left_indent = Cm(1.8)
        q.paragraph_format.tab_stops.add_tab_stop(Cm(1.8))
        q.paragraph_format.space_after = Pt(2)
    ligne_a_cocher(f, "**les messages d'erreur**, copiés mot pour mot (page « Messages d'erreur ») ;", 11)
    ligne_a_cocher(f, "ce que tu as vu aux **deux taches de la carte** (ligne B3), et une photo des mires au sol si "
                      "tu peux ;", 11)
    ligne_a_cocher(f, "**ton avis sur l'avancement** (section 1 de cette feuille).", 11)
    f.p("Je retrouverai seul les mires et les réglages du lieu (`lieux/seance/`), les journaux de l'Atelier et du "
        "recalage (`journaux/`).", avant=6, taille=10, couleur=C["texte2"])
    return f
