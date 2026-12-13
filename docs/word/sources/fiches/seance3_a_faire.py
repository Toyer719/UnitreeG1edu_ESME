#!/usr/bin/env python3
"""
Fiche Word « Séance robot n° 3 : ce qu'il faut faire » (Seance3_A_faire.docx).
Elle suit docs/tutoriel-seance-3.md (13/12/2026, vague 7) : mêmes étapes, mêmes commandes.
"""
from generer_fiches import (C, POLICE, WD_CELL_VERTICAL_ALIGNMENT, Fiche, bloc_but, bloc_probleme, bloc_voir,
                            filet_paragraphe, fr, ombrer_cellule, police_run)
from seance3_commun import encadre_avancement, mots_avancement

ENREGISTRER = "--mode course --enregistrer ~/robot-g1-donnees/mesures/course.jsonl"
PONT_BRUT = ("ros2 run g1_bridge pont --ros-args -p exiger_reperage:=false -p vitesse_min_lin:=0.0 -p "
             "vitesse_min_rot:=0.0 -p zone_morte_lin:=0.0 -p zone_morte_rot:=0.0 -p vx_max:=0.3 -p vy_max:=0.25 "
             "-p wz_max:=0.5")
PONT_NORMAL = "ros2 run g1_bridge pont --ros-args -p exiger_reperage:=false -p vx_max:=0.2 -p vy_max:=0.2 -p wz_max:=0.3"
MARCHE_10_S = 'ros2 topic pub -r 10 -t 100 /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.2}}"'
MARCHE_2_S = 'ros2 topic pub -r 10 -t 20 /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.2}}"'


def fiche_a_faire(schemas, images):
    f = Fiche("Atelier G1 · Séance robot n° 3 · Ce qu'il faut faire", "document du 13/12/2026",
              "Séance robot n° 3 : ce qu'il faut faire", "Déroulé pas à pas de la séance robot n° 3")
    page_titre(f)
    partie_avancement(f)
    partie_appris(f)
    partie_regles(f)
    partie_veille(f, schemas, images)
    partie_matin(f)
    partie_seance(f, schemas, images)
    partie_depannage(f)
    partie_rapport(f)
    partie_lexique(f)
    return f


def page_titre(f):
    f.p("ATELIER G1 · ROBOT D'ACCUEIL UNITREE G1 EDU", taille=10.5, couleur=C["bleu"], gras=True, avant=40, apres=6)
    f.p("Séance robot n° 3", taille=34, couleur=C["bleu_fonce"], gras=True, apres=2)
    f.p("Les mires, le recalage et le mode course : ce qu'il faut faire, pas à pas", taille=17,
        couleur=C["texte2"], apres=4)
    p = f.p("", apres=18)
    filet_paragraphe(p, "bottom", C["bleu_vif"], 18, 1)
    t = f.table([5.2, 11.8])
    for libelle, aide in (("Date de la séance", "la dernière avant la démo du 18/12/2026"),
                          ("Lieu", "la même zone que le 27/10 : la croix du point principal au même endroit, dans "
                                   "le même sens"),
                          ("Personne 1 : la télécommande (l'arrêt d'urgence)", ""),
                          ("Personne 2 : le PC", ""),
                          ("Autres personnes présentes", ""),
                          ("Heure de début · heure de fin", "")):
        row = f.ligne(t, (f"**{libelle}**", None), hauteur=1.15, taille=10.5)
        ombrer_cellule(row.cells[0], C["bleu_pale"])
        row.cells[0].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        if aide:
            q = row.cells[1].paragraphs[0]
            police_run(q.add_run(fr(aide)), POLICE, 8.5, False, True, C["gris"])
            row.cells[1].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.BOTTOM
    f.apres_tableau(10)
    cellule = f.encadre("neutre", "Comment lire ce document", insecable=True)
    f.puces([
        "**☐ Une case par action** : coche-la quand c'est fait (au stylo sur la feuille imprimée, ou dans Word).",
        "**Les commandes** sont dans les cadres gris ; la case bleue à gauche dit dans quel terminal les taper "
        "(T1 à T6 ; « PC » : n'importe quel terminal du PC). Une commande = un paragraphe gris : si elle est trop "
        "longue, elle continue à la ligne, décalée. Tape-la (ou colle-la) en entier, puis Entrée.",
        "**« Ce qu'on doit voir »** (vert), **« Si ça ne marche pas »** (orange), **STOP** (rouge).",
        "**Les résultats** se notent sur l'autre document, **« Feuille de résultats à remplir »** "
        "(`Seance3_A_remplir.docx`) : la flèche « → feuille : K1 » dit quelle ligne remplir.",
        "Écrit le 13/12/2026, après la vague 7 (recette : 48 / 48), **sans robot** : les commandes ont été "
        "vérifiées dans le dépôt et essayées contre le faux G1 (la simulation) : les mesures en mode course, puis "
        "tout le déroulé du recalage sur une **copie** de ton lieu « Séance robot » (ton lieu n'a pas été touché). "
        "Rien de la vague 7 n'a encore tourné sur le vrai G1, sauf la caméra de la tête et une mire, le 19/11. Ce "
        "document suit `docs/tutoriel-seance-3.md`. Une surprise n'est pas une faute de ta part : note-la.",
        "**Un déblocage ne relance jamais un mouvement** : après « Débloquer », il faut un nouveau « Y aller ». "
        "**Pendant un recalage, le robot bouge tout seul, à petits pas** : c'est voulu, et l'ARRÊT l'arrête comme "
        "tout le reste.",
    ], cellule, taille=10)
    f.saut_page()


def partie_avancement(f):
    f.titre("Où en est le projet", 1)
    encadre_avancement(f)
    f.apres_tableau(6)
    mots_avancement(f)


def partie_appris(f):
    f.titre("Ce qu'on sait, ce qui est nouveau, et le but d'aujourd'hui", 1, saut=True)
    f.titre("Ce qu'on sait déjà (27/10, 10/11 et 19/11)", 2)
    f.puces([
        "**Le scan marche** ; la carte du 27/10, retraitée le 31/10, a son origine sur la croix.",
        "**Le 10/11** (30 min : étapes A et M seulement), **les seuils en marche normale** (mode 501) : en avant "
        "0,12 m/s ; de côté 0,12 m/s ; en rotation 0,15 à 0,20 rad/s, franche à 0,30. Après le dernier ordre, le "
        "robot met 1,5 à 2 s et 11 à 22 cm à s'arrêter (0,4 s en rotation).",
        "Le 10/11, **aucun repérage et aucun trajet** n'ont été faits : la sécurité du pont (C4, C5), le repérage "
        "(E) et le premier trajet (F) sont donc dans cette séance.",
        "**L'horloge du Jetson retarde d'environ 50 s** sur celle du PC, mais elle est d'accord avec le PC1 du "
        "robot : **on ne la touche pas** (voir l'étape A).",
        "La clé SSH et Docker sans `sudo` sont faits sur le Jetson. **Le 19/11**, la caméra de la tête (une "
        "RealSense) : 10 images par seconde ; une mire vue à 0,68 m.",
    ])
    f.titre("Ce que la vague 7 a ajouté", 2)
    f.puces([
        "**Les mires** : une feuille A4 par point (un grand marqueur noir et blanc, dit ArUco), posée au sol ou "
        "collée au mur.",
        "**Le recalage** : à chaque arrivée à un point qui a une mire, le robot la regarde avec la caméra de sa "
        "tête, corrige sa position sur la carte, puis se replace **à petits pas** (1,5 m au plus en tout, 90 s au "
        "plus). Une mire pas vue : rien ne bouge et la visite continue. **La mire est un plus, jamais une "
        "condition.**",
        "**Le mode course** : le pont l'accepte. Le mode se choisit **à la télécommande** : aucun logiciel ne le "
        "change. Ses seuils sont inconnus : on les mesure aujourd'hui.",
        "**La caméra de la tête démarre avec la navigation**, et le recalage tourne **sur le PC** : le câble reste "
        "branché pendant les trajets.",
        "**L'interface a été refaite** : mêmes boutons, nouvelle allure. Le menu **Avancé** est à droite de chaque "
        "ruban (une roue dentée).",
        "**Les images du Jetson ont été refaites le 13/12** : il faut les envoyer avant tout (étape D).",
    ])
    f.titre("Le but de la séance n° 3, dans l'ordre", 2)
    f.puces([
        "envoyer les nouvelles images au Jetson (D), puis **mesurer les seuils en course**, au portique (M) ;",
        "la sécurité du pont, en course puis en marche normale (C) ;",
        "régler **la caméra de la tête** au mètre ruban (T), puis le repérage (E) et **le premier trajet** (F), "
        "jamais faits sur le vrai robot ;",
        "le **premier recalage**, à la main, sur la croix (K), puis le **recalage à l'arrivée** : à 1 m de la "
        "mire, sur la mire (0 m), et un **ARRÊT pendant un recalage** (R) ;",
        "**enchaîner plusieurs points**, puis un trajet en course (N) ; et la **démo d'accueil complète**, si le "
        "temps le permet (V).",
    ])
    f.p("**Durée :** environ 2 h 50 avec le robot (3 h 20 avec P et V), plus 1 h la veille et 30 min le matin. "
        "**Si le temps manque, on garde l'ordre et on saute P, puis N3, puis V.**", avant=4)
    f.p("**La batterie :** le 10/11, elle a perdu 16 points en 30 min. Pars à 100 %, regarde-la à chaque « Vérifier "
        "le robot », et recharge sous 30 %.", avant=2)


def partie_regles(f):
    f.titre("Les règles d'or : à lire avant tout", 1, saut=True)
    f.numeros([
        "**Deux personnes.** La première tient la **télécommande officielle pendant toute la séance** : c'est "
        "l'arrêt d'urgence. En cas de doute, **mode amortissement** (les moteurs se relâchent et freinent : le robot "
        "s'affaisse doucement ; au portique, la sangle le retient). La seconde est au PC.",
        "**Aucune simulation sur le PC pendant que le robot est branché.** La simulation et le robot utilisent le "
        "même canal ROS (le « domaine 0 ») : le faux G1 de la simulation pourrait répondre à la place du vrai. "
        "Le matin, **redémarre le PC**.",
        "**`source ~/robot-g1/setup/robot.sh` dans CHAQUE terminal** qui parle au robot. Cette commande relie le "
        "terminal au robot par le câble ; elle doit dire « le robot répond ».",
        "**Vitesses : 0,2 m/s au plus pour la navigation** (`G1_VITESSE_MAX=0.2`). Les mesures de l'étape M montent "
        "jusqu'à 0,3 m/s et 0,5 rad/s (0,5 rad/s, c'est environ 29° par seconde), 2 s chacune, **au portique "
        "seulement**.",
        "**Le bouton ARRÊT de l'Atelier** (ou la touche **Échap**) arrête le guide, le recalage et le pilotage, et "
        "bloque le robot. **Il ne remplace pas la télécommande.**",
        "**Pendant un recalage, le robot bouge tout seul, à petits pas** : personne devant lui, personne entre lui "
        "et la mire. Pendant un trajet, **personne à moins d'un mètre du robot** : à moins de 40 cm, la "
        "surveillance des obstacles l'arrête.",
        "**Le mode du robot** (marche normale, course) se choisit **à la télécommande, robot à l'arrêt**. "
        "**Danses :** jamais en course, jamais 401, 402 ni 403, et d'abord au portique, robot tenu.",
        "**On note tout** sur la feuille de résultats. Un point qui échoue : on note ce qu'on a vu, puis on passe "
        "au suivant s'il n'y a pas de danger. La boîte noire enregistre aussi tout de son côté, mais ce que tu "
        "mesures au mètre ruban n'est que sur la feuille.",
        "**L'Atelier reste ouvert toute la journée** (T1, lancé à l'étape A), et **le câble reste branché** : le "
        "recalage tourne sur le PC. Fermer l'Atelier (Ctrl+C) termine la séance de la boîte noire.",
    ])
    cellule = f.encadre("danger", "On arrête la séance (télécommande, puis amortissement) si l'une de ces choses "
                                  "arrive :", insecable=True)
    f.puces([
        "la télécommande ne reprend pas la main pendant que notre pont envoie des ordres ;",
        "le robot ne s'arrête pas tout seul quand on coupe le pont ;",
        "le robot repart seul après un ARRÊT ou après « Débloquer » ;",
        "un mouvement part sans qu'on l'ait demandé. Les petits pas d'un recalage à l'arrivée sont demandés "
        "(réglage « Se recaler à chaque arrivée à un point qui a une mire ») : ce n'est pas un mouvement imprévu.",
    ], cellule)
    f.apres_tableau(8)
    f.titre("Ce qui ne change pas dans le robot", 2)
    f.puces([
        "Comme aux séances n° 1 et n° 2 : le **PC1 d'Unitree** (l'ordinateur de la marche et de l'équilibre) n'est "
        "jamais touché.",
        "Sur le **Jetson** (l'ordinateur de bord sur lequel tourne notre logiciel), seulement notre **image "
        "Docker** (environ 2 Go : le modèle de notre conteneur) et le dossier `~/robot-g1`.",
        "Rien n'est installé dans Ubuntu, ROS ou les programmes d'Unitree ; notre conteneur ne redémarre jamais "
        "tout seul ; **l'horloge du Jetson n'est pas touchée**.",
        "Pour tout retirer, plus tard (d'abord arrêter le conteneur, puis effacer l'image et le dossier) :",
    ])
    f.cmd("T5", ["g1-jetson arreter", "ssh unitree@192.168.123.164 'docker rmi g1-jetson:arm64; rm -rf ~/robot-g1'"])


def tableau_mires(f, entetes, lignes, largeurs):
    t = f.table(largeurs)
    f.ligne(t, entetes, entete=True, taille=9.5)
    for ligne in lignes:
        row = f.ligne(t, ligne, taille=9.5)
        ombrer_cellule(row.cells[0], C["bleu_pale"])
    f.apres_tableau(5)
    return t


def partie_veille(f, schemas, images):
    f.titre("La veille au soir (environ 1 h)", 1, saut=True)
    f.titre("Charger et préparer", 2)
    f.cases([
        "La batterie du robot (**100 %**), la télécommande, le PC (et son chargeur), le téléphone avec l'appli "
        "Unitree Explore.",
        "Le portique avec la sangle, le câble Ethernet (5 m ou plus), du ruban adhésif, **un mètre ruban de 5 m au "
        "moins**, une règle de 30 cm, et un fil à plomb (une ficelle avec un poids suffit).",
        "**Une imprimante A4** et 4 feuilles blanches (3 mires, et une feuille pour cacher une mire à l'étape R5).",
        "La même zone que le 27/10 : **la croix du point principal au même endroit**, avec sa flèche.",
    ])

    f.titre("Le pilote de la carte graphique (5 min, une seule fois)", 2)
    f.p("Depuis la mise à jour d'Ubuntu du 13/12, le pilote NVIDIA ne se charge plus. Tout marche sans lui (la "
        "détection des visiteurs est seulement plus lente), mais autant le remettre.")
    f.case("Ouvre un terminal (**Ctrl+Alt+T** : la fenêtre où l'on tape des commandes) et regarde si le pilote "
           "répond.", feuille="B0")
    f.cmd("PC", ["nvidia-smi"])
    f.attendu("un tableau avec la carte graphique : rien à faire, passe à la suite.")
    f.case("Seulement s'il répond « couldn't communicate with the NVIDIA driver » : installe le pilote (le PC "
           "demande ton mot de passe), puis redémarre.")
    f.cmd("PC", ["sudo apt update && sudo apt install linux-modules-nvidia-580-open-generic-hwe-22.04",
                 "sudo reboot"])
    f.attendu("après le redémarrage, `nvidia-smi` affiche le tableau.")

    f.titre("Sur le PC : vérifier le logiciel (40 min, pendant que tu prépares le reste)", 2)
    f.p("Tape les commandes une par une, en attendant la fin de chacune.")
    f.case("Va dans le dossier du projet.")
    f.cmd("PC", ["cd ~/robot-g1"])
    f.case("Vérifie que rien ne tourne encore (Atelier, simulations).")
    f.cmd("PC", ['pgrep -af "ign gazebo|ros2 launch|uvicorn"'])
    f.attendu("**aucune ligne**. Sinon : dans l'Atelier ouvert, « Arrêter », puis Ctrl+C dans son terminal, et "
              "recommence.")
    f.case("La répétition sans robot (35 à 40 min) : elle vérifie, contre le faux G1, le conteneur, le trajet par "
           "le pont, la sécurité, l'ARRÊT, le recalage, sa sécurité, le mode course et la caméra de la tête.",
           feuille="B0")
    f.cmd("PC", ["tests_e2e/tout.sh 16 19 20 36 45 46 47 48"])
    f.attendu("à la fin, « **8 / 8** ». Sinon, envoie-moi la fin de l'affichage avant la séance.")
    f.case("L'image du Jetson.", feuille="B0")
    f.cmd("PC", ["g1-jetson construire"])
    f.attendu("déjà à jour (« même empreinte ») : quelques secondes ; sinon, 5 à 10 min.")
    f.case("Voir à blanc ce que fera l'envoi au Jetson : rien n'est envoyé (`G1_SLAM_FAUX=1` interdit tout envoi "
           "vers le robot, `--dry-run` montre les commandes sans les lancer).")
    f.cmd("PC", ["G1_SLAM_FAUX=1 g1-jetson envoyer --dry-run"])
    f.case("De la place pour la boîte noire.")
    f.cmd("PC", ["df -h ~"])
    f.attendu("au moins **5 Go** dans la colonne « Dispo ».")

    f.titre("Les points et les mires du lieu « Séance robot » (20 min)", 2)
    f.p("On prépare **trois mires au sol**, sur la ligne de la flèche, pour essayer les trois façons de s'arrêter. "
        "Tu peux prendre d'autres points : l'important est d'avoir une mire où le point garde sa place, une mire "
        "liée à 1 m et une mire liée à 0 m.", apres=4)
    tableau_mires(f, ("Point", "Mire", "Où s'arrête le robot", "Où poser la feuille (centre du carré noir)"), (
        ("**Accueil**", "n° 0", "« Le point garde sa place » : le robot revient sur la croix",
         "0,80 m devant la croix, flèche dans le sens de la flèche du sol"),
        ("**Essai à 2,5 m**", "n° 1", "« Le robot s'arrête par rapport à la mire », à **1,00 m**, face à elle",
         "3,30 m devant la croix, flèche dans le même sens"),
        ("**1**", "n° 2", "« Le robot s'arrête par rapport à la mire », à **0 m** : il se pose **sur la mire**",
         "4,55 m devant la croix et 5 cm à droite, flèche **vers la croix**"),
    ), [2.8, 1.4, 6.6, 6.2])
    f.image(schemas["sol"], 16.5, "Schéma 1. Le sol, vu de dessus : la croix et la flèche du 27/10, les trois mires "
                                  "(carrés noirs, avec le sens de leur flèche) et les deux points où le robot "
                                  "s'arrête. Les distances le long de la flèche sont à l'échelle.")
    f.case("Lance l'Atelier, **sans robot**.")
    f.cmd("PC", ["g1-atelier"])
    f.attendu("le navigateur s'ouvre sur l'accueil de l'Atelier. Carte **Robot réel**, coche **Répétition sans robot "
              "(faux G1)**, lieu **« Séance robot »**, puis **Ouvrir**. (Un badge « Séance » peut apparaître : sans "
              "importance ce soir.)")
    f.case("**Relier les points.** Ruban **Placer**, bouton **Relier**, puis clique sur le point « Essai à 2,5 m », "
           "puis sur « 1 » : un couloir est tracé (un clic dans le vide, ou Échap, pour finir). **Enregistrer** "
           "(Ctrl+S). Laisse « 2 » et « 3 » pour aujourd'hui : sur la carte, des tables sont entre « 1 » et « 2 », "
           "et « 3 » est à 28 cm d'un obstacle.")
    f.case("**La mire de l'accueil** : clique sur le point **Accueil** (dans l'arbre, à gauche), puis sur **Mire "
           "ArUco** (ruban Placer). La mire est ajoutée : numéro 0, au sol, à 0,80 m devant le point. (Le bouton "
           "**Ajouter une mire**, dans le panneau du point, fait la même chose.) Dans le panneau, bloc « Mire "
           "ArUco », laisse **« Le point garde sa place »**. **Enregistrer**.")
    f.case("**La mire de « Essai à 2,5 m »** : même geste (numéro 1). Sous « Où s'arrête le robot ? », choisis "
           "**« Le robot s'arrête par rapport à la mire »**, **Distance** : 1 m, **Sens** : « face à la mire ». "
           "**Enregistrer**. Le point recule à 2,30 m de la croix : c'est normal, il suit sa mire (elle reste à "
           "3,30 m).")
    f.case("**La mire de « 1 »** : même geste (numéro 2), **« Le robot s'arrête par rapport à la mire »**, "
           "**Distance** : 0. **Enregistrer**. La navigation amènera le robot à 0,80 m de la mire, puis le recalage "
           "finira sur la mire sans la voir (« Sans voir la mire »).")
    f.case("Sous chaque mire, le panneau doit dire : « La caméra de la tête voit la mire depuis le point (à … m de "
           "la caméra). »")
    f.image(images["mire_panneau_et_feuille"], 12.6,
            "Figure 1. À gauche, le panneau « Mire ArUco » d'un point (capture faite sur le lieu d'essai « Lycée "
            "démo » : chez toi, les nombres sont ceux de « Séance robot »). À droite, la feuille de la mire n° 1 "
            "de « Séance robot » : le trait du bas (10 cm), le carré noir (150 mm), la flèche et la place du centre.")
    f.case("**Vérifier**, dans un autre terminal.", feuille="B1")
    f.cmd("PC", ["cd ~/robot-g1", "g1-lieu valider --lieu seance", "g1-mire mires --lieu seance"])
    f.attendu("`valider` : « **Aucune erreur.** » (3 avertissements sur « 2 » et « 3 » : normal). `mires` : les "
              "3 mires, avec « vue depuis le point : oui » ; pour « 1 », la liste ajoute « fin à l'aveugle : "
              "0,80 m ».")
    f.case("**Imprimer** : ruban **Placer › Imprimer les mires**. Le PDF s'ouvre dans un nouvel onglet, une page "
           "par mire. Dans la fenêtre d'impression, choisis l'échelle **100 %** (« taille réelle »), **jamais "
           "« ajuster à la page »**. La même chose en ligne de commande (le PDF est écrit dans "
           "`~/mires_seance.pdf`) :")
    f.cmd("PC", ["g1-mire imprimer --lieu seance"])
    f.case("**Mesure chaque feuille à la règle** : le trait du bas doit faire **10 cm**, le carré noir **150 mm**. "
           "Si le carré ne fait pas 150 mm, pas besoin de réimprimer : tape la vraie mesure dans **Côté** (en mm) "
           "du panneau de chaque mire, puis **Enregistrer**.", feuille="B1")
    f.case("Ferme l'Atelier : Ctrl+C dans son terminal.")
    cellule = f.encadre("attention", "Ne lance pas la répétition sur ce lieu pour t'entraîner")
    f.p("Dans Gazebo, le robot ne part pas de l'accueil : la carte du 27/10 a une petite tache à 40 cm de la croix "
        "(voir « Le matin ») ; dans Gazebo elle devient un mur, juste dans le cercle d'arrêt du robot. Cela ne dit "
        "rien du vrai robot.", cellule, taille=10.5, apres=0)
    f.apres_tableau(4)


def partie_matin(f):
    f.titre("Le matin, avant d'allumer le robot (environ 30 min)", 1)
    f.titre("Le PC", 2)
    f.case("**Redémarre le PC** (aucune simulation ne doit rester en mémoire).")
    f.case("Ouvre un terminal et vérifie qu'aucune simulation ne tourne.")
    f.cmd("PC", ['pgrep -af "ign gazebo|ros2 launch|uvicorn"'])
    f.attendu("aucune ligne.")
    f.titre("Dans l'appli Unitree Explore, robot allumé", 2)
    cellule = f.encadre("attention", None)
    f.p("**Ne lance pas de mise à jour du robot aujourd'hui.**", cellule, apres=0)
    f.apres_tableau(4)
    f.case("Les services **`unitree_slam` et `lidar_driver`** (sans eux, ni repérage ni scan) : **ne les active pas "
           "ici**. « Vérifier le robot » (étape A) les démarre en un clic. Seulement s'il n'y arrive pas, on les "
           "activera dans l'appli.", feuille="en-tête")
    f.case("Ensuite, **ne pilote plus le robot avec l'appli** pendant nos essais : une seule source de commandes à la "
           "fois, en plus de la télécommande.")
    f.titre("La croix, la flèche et la place libre", 2)
    f.case("**La croix** du 27/10 (le point principal, l'accueil du robot) et **sa flèche** (la direction où le "
           "robot regarde) : remets-les si le ruban a été enlevé, au même endroit, dans le même sens.",
           feuille="en-tête (même croix ?)")
    f.case("**Dégage le passage** : 6 m libres devant la croix, et 1 m de chaque côté de la ligne. Le robot s'arrête "
           "dès que quelque chose est à moins de 40 cm de lui (une chaise, un pied de table, quelqu'un).")
    f.case("**Deux endroits à regarder**, parce que la carte du 27/10 y montre une petite tache noire (schéma 1) : "
           "**à 40 cm de la croix** (12 cm derrière elle et 38 cm à droite) ; **à 36 cm de « Essai à 2,5 m »** "
           "(2,73 m devant la croix et 27 cm à gauche). Entre cette tache et les tables de droite, la carte laisse "
           "**moins d'un mètre** de passage pour aller vers « 1 ». Y a-t-il vraiment quelque chose là (un pied de "
           "table, une chaise) ? Écarte-le si tu peux, et **note ce que tu vois** : si ce sont des traces du scan, "
           "je nettoierai la carte.", feuille="B3")
    f.titre("Poser les trois mires (15 min)", 2)
    f.p("Chaque feuille dit où elle va : « Centre : x = …, y = … sur la carte ». **x se mesure depuis la croix, dans "
        "le sens de la flèche ; y vers la gauche** (un y négatif : vers la droite).", apres=4)
    tableau_mires(f, ("Feuille", "Centre du carré noir", "Flèche de la feuille"), (
        ("**Accueil, n° 0**", "x = 0,80 m ; y = 0", "comme la flèche du sol (« vers l'est de la carte (0°) »)"),
        ("**Essai à 2,5 m, n° 1**", "x = 3,30 m ; y = 0", "comme la flèche du sol"),
        ("**1, n° 2**", "x = 4,55 m ; y = −0,05 m (5 cm à droite)",
         "vers la croix (« vers l'ouest de la carte (180°) »)"),
    ), [4.0, 6.0, 7.0])
    f.case("Tends le mètre ruban au sol depuis la croix, dans le sens de la flèche.")
    f.case("Pose chaque feuille **à plat**, le **centre du carré noir** à l'endroit écrit, et sa flèche dans le sens "
           "écrit.")
    f.case("**Fixe les quatre côtés avec du ruban adhésif**, sans couvrir le carré noir ni la marge blanche qui "
           "l'entoure. Le robot marchera dessus.")
    f.case("**Mesure et note** la vraie place de chaque centre, au centimètre. Un écart de plus de 2 cm ou une "
           "feuille de travers : corrige la feuille, ou tape la vraie place (x, y, Orientation) dans le panneau de "
           "la mire. Le recalage fait confiance à la mire : **une mire mal placée déplace le robot au mauvais "
           "endroit**.", feuille="B2")
    f.case("Regarde la lumière : pas de reflet brillant sur le carré noir.")
    f.titre("La feuille de résultats", 2)
    f.case("Ouvre **`Seance3_A_remplir.docx`** (ou `~/robot-g1/docs/releves/seance-3.md` dans VS Code). Note la "
           "date, l'heure et les personnes.", feuille="en-tête")


def partie_seance(f, schemas, images):
    f.titre("La séance", 1, saut=True)
    f.titre("Le déroulé en un coup d'œil", 2)
    t = f.table([1.6, 7.1, 3.6, 1.8, 2.9])
    f.ligne(t, ("Étape", "Ce qu'on fait", "Où est le robot", "Durée", "Feuille"), entete=True)
    for ligne in (("A", "Brancher, vérifier le robot, ouvrir la séance", "portique, allumé", "10 min", "A1 à A3"),
                  ("D", "Les nouvelles images sur le Jetson", "portique, immobile", "10 min", "D1, D2"),
                  ("M", "Les seuils en mode course (pont en consignes brutes)", "portique, mode course", "20 min",
                   "M0 à M5"),
                  ("C", "La sécurité du pont, en course puis en marche normale", "portique", "15 min", "C1 à C6"),
                  ("P", "Une danse refusée en course (en option)", "portique, robot tenu", "10 min", "P1, P2"),
                  ("T", "La caméra de la tête, au mètre ruban", "debout, marche normale", "10 min", "T1 à T3"),
                  ("E", "Le repérage, et la caméra de la tête", "au sol, sur la croix", "15 min", "E1 à E4"),
                  ("F", "Le premier trajet, à 0,2 m/s, sans recalage", "au sol", "15 min", "F1 à F5"),
                  ("K", "Le premier recalage, à la main, sur la croix", "au sol, à l'accueil", "15 min", "K1 à K5"),
                  ("R", "Le recalage à l'arrivée : à 1 m, sur la mire, ARRÊT", "au sol", "30 min", "R1 à R7"),
                  ("N", "Enchaîner plusieurs points, un trajet en course", "au sol", "20 min", "N1 à N3"),
                  ("V", "La démo d'accueil complète (si le temps le permet)", "au sol", "20 min", "V1 à V3"),
                  ("Fin", "Plus rien sur le Jetson, Terminer la séance, les fichiers", "portique, puis éteint",
                   "10 min", "Fin, Z1, Z2")):
        f.ligne(t, (f"**{ligne[0]}**",) + ligne[1:])
    f.ligne(t, ("", "**Total, sans P ni V**", "", "**2 h 50**", "3 h 20 avec P et V"), fond=C["bleu_pale"])
    f.apres_tableau(6)

    f.titre("Les six terminaux, et qui parle à qui", 2)
    f.p("On utilise **6 terminaux**. Ouvre-les comme des onglets, dans l'ordre (**Ctrl+Maj+T** ouvre un nouvel "
        "onglet) : le premier est T1, le deuxième T2, etc. Dans **chacun**, une fois le câble branché (étape A), "
        "tape d'abord :")
    f.cmd("T1\nà T6", ["source ~/robot-g1/setup/robot.sh"], retrait=0)
    f.apres_tableau(4)
    t = f.table([2.4, 14.6])
    f.ligne(t, ("Terminal", "Sert à"), entete=True)
    for ligne in (("**T1**", "l'Atelier (notre logiciel : la page web), ouvert toute la journée"),
                  ("**T2**", "le pont (étapes M et C seulement)"),
                  ("**T3**", "l'état du pont (`/pont/etat`)"),
                  ("**T4**", "les réponses du robot"),
                  ("**T5**", "les mesures et les commandes à la main"),
                  ("**T6**", "les commandes d'urgence (tuer le pont)")):
        f.ligne(t, ligne)
    f.apres_tableau(6)
    f.image(schemas["liaisons"], 12.2, "Schéma 2. Qui parle à qui. Aux étapes M et C, le pont tourne sur le PC (T2) "
                                       "et ses ordres passent par le câble ; à partir de l'étape E, la navigation "
                                       "tourne dans notre conteneur, sur le Jetson, et le recalage sur le PC.")
    etape_a(f)
    etape_d(f)
    etape_m(f)
    etape_c(f)
    etape_p(f)
    etape_t(f, images)
    etape_e(f)
    etape_f(f)
    etape_k(f, images)
    etape_r(f)
    etape_n(f)
    etape_v(f)
    etape_fin(f)


def etape_a(f):
    f.titre_etape("A", "brancher, vérifier le robot, ouvrir la séance", "10 min")
    bloc_but(f, "relier le PC au robot par le câble, lancer l'Atelier pour toute la journée, tout vérifier en un "
                "clic (« Vérifier le robot ») et ouvrir la séance que la boîte noire enregistre.",
             "robot accroché au portique (le cadre qui le tient par une sangle) ; les 6 terminaux ouverts.")
    f.case("Robot accroché au portique, allumé. Attends la fin de son démarrage, **environ 1 min**.")
    f.case("Branche le câble Ethernet entre le PC et le robot.")
    f.case("Dans T1, relie le terminal au robot ; puis la même commande dans T2, T3, T4, T5 et T6.")
    f.cmd("T1\nà T6", ["source ~/robot-g1/setup/robot.sh"])
    f.attendu("« … : le robot répond. » dans chaque terminal.")
    f.case("**A1. L'Atelier, pour toute la journée.** Dans T1 : 0,2 m/s au plus pour la navigation et le joystick, "
           "et l'adresse du pilotage sur le Jetson (étape P). Le navigateur s'ouvre tout seul.", feuille="A1")
    f.cmd("T1", ["G1_VITESSE_MAX=0.2 G1_PILOTAGE_URL=http://192.168.123.164:8010 g1-atelier"])
    f.attendu("l'accueil de l'Atelier, avec ses deux grandes cartes, **Simulation** et **Robot réel**. Laisse T1 "
              "ainsi jusqu'à la fin (règle d'or 9).")
    f.note("**seulement pour essayer la borne de la démo sur ton téléphone** à l'étape V, ajoute `--hote 0.0.0.0` à "
           "la fin de la commande.", mot="Variante :", couleur=C["texte"])
    f.case("**A2. Vérifier le robot.** Sur l'accueil, la carte **Robot réel** (sans cocher « Répétition sans "
           "robot »), puis le bouton **Vérifier le robot**. Il ne fait jamais bouger le robot.",
           feuille="A2 et en-tête (batterie, services)")
    f.attendu("en 10 à 15 s, chaque point dit **OK**, **Attention**, **Problème** ou **Inconnu**, avec une phrase.")
    cellule = f.encadre("info", "Ce qui est attendu ce matin dans « Vérifier le robot »", insecable=True,
                        retrait=0.8)
    f.puces([
        "**Services de cartographie arrêtés** : clique sur **Démarrer les services de cartographie**, confirme, "
        "puis **Vérifier à nouveau**. S'ils restent arrêtés : active-les dans l'appli Unitree Explore.",
        "**Heure du Jetson** : Attention, « L'heure du Jetson a 50 s d'écart avec celle du PC » (à peu près). "
        "**Ne suis pas son conseil, ne remets pas le Jetson à l'heure** : le Jetson est d'accord avec le PC1 du "
        "robot (vu le 10/11), et notre logiciel ne dépend pas de cet écart.",
        "**Image du conteneur** : « Faites « g1-jetson envoyer » … » : c'est l'étape D.",
        "**Caméra de la tête** : Attention, elle démarre avec la navigation (étape E).",
        "**Mode du robot** : Attention tant qu'il n'est pas debout, en marche ou en course.",
    ], cellule, taille=10.5)
    f.apres_tableau(4)
    f.case("Note la batterie, et chaque ligne qui n'est pas OK avec son texte.", feuille="A2")
    f.case("**A3. Ouvrir la séance.** Toujours sur l'accueil : le lieu **« Séance robot »**, coche **« Télécommande "
           "en main »**, puis **Ouvrir**.", feuille="A3")
    f.attendu("l'espace de travail ; dans la barre d'outils, le badge **« Séance »** avec un point rouge : la boîte "
              "noire garde tout jusqu'à « Terminer la séance » (fin de séance). Note l'heure.")
    bloc_probleme(f, [
        "« Câble non détecté » : rebranche le câble des deux côtés, attends 10 s et recommence.",
        "Le robot ne répond pas : attends la fin de son démarrage (1 min), puis relance `source "
        "~/robot-g1/setup/robot.sh`.",
        "« Impossible d'activer la connexion robot-g1 » : `nmcli connection up robot-g1`, puis recommence.",
        "La page ne répond pas : le même diagnostic dans T5, `g1-diagnostic` ; la batterie : `g1-etat` (Ctrl+C pour "
        "quitter).",
    ])


def etape_d(f):
    f.titre_etape("D", "les nouvelles images sur le Jetson", "10 min")
    bloc_but(f, "copier sur le Jetson l'image de notre conteneur refaite le 13/12 (le recalage, le mode course et "
                "la caméra de la tête y sont), et vérifier que le Jetson voit le robot et la caméra de la tête.",
             "robot au portique, immobile ; aucun pont lancé.")
    f.case("**D1. L'envoi** : 2 à 5 min (copie la nouvelle image sur le Jetson et la charge dans Docker). Note la "
           "durée et l'empreinte.", feuille="D1")
    f.cmd("T5", ["g1-jetson envoyer"])
    f.attendu("à la fin : « image g1-jetson:arm64 chargée sur le Jetson (empreinte …) ». L'empreinte du 13/12 : "
              "`97c74b21c25a5aae`.")
    f.case("**D2. La vérification du Jetson** : ce que le Jetson voit (le robot, Docker, les caméras).",
           feuille="D2")
    f.cmd("T5", ["g1-jetson verifier"])
    f.attendu("**une ligne « PROBLÈME horloge du Jetson : … s par rapport au PC » est attendue**, et la commande "
              "finit alors par « 1 problème(s) : voir ci-dessus et docs/jetson.md » au lieu de « Jetson prêt. ». "
              "C'est l'écart d'horloge connu : on continue.")
    f.case("Dans l'Atelier, **Vérifier le robot** de nouveau (ruban **Naviguer › Vérifier le robot**).",
           feuille="D2")
    bloc_voir(f, [
        "**Toutes les autres lignes** de `verifier` disent OK (ou « info »), surtout : « OK caméra de la tête : "
        "RealSense /dev/video… (couleur YUYV, groupe …) ; g1-jetson demarrer lance sa capture » et « OK sujets du "
        "robot vus depuis le conteneur Humble : … ».",
        "« caméra See3CAM : non branchée » est une simple information : la caméra de poitrine ne sert pas "
        "aujourd'hui.",
        "Dans « Vérifier le robot » : « Le Jetson a la même image du conteneur que le PC. »",
        "À noter (ligne D2) : l'écart de l'horloge, et chaque ligne de `verifier` qui n'est pas OK, copiée.",
    ])
    bloc_probleme(f, [
        "« ATTENTION caméra de la tête : RealSense introuvable » : la navigation marche sans elle, mais pas le "
        "recalage. Éteins et rallume le robot (la caméra est dans sa tête), puis reprends à l'étape A.",
        "`ssh` redemande un mot de passe : `ssh-copy-id unitree@192.168.123.164` (mot de passe 123).",
        "`envoyer` échoue : note le message ; `g1-jetson verifier` montre la place libre. Puis plan B (section 7).",
    ])


def etape_m(f):
    f.titre_etape("M", "les seuils en mode course, au portique", "20 min")
    bloc_but(f, "mesurer **à partir de quelle vitesse le robot fait vraiment des pas en mode course** (le "
                "**seuil**), en avant, de côté et en rotation, puis son temps de réaction.",
             "robot accroché au portique, **sangle lâche, pieds au sol** ; la personne 1 a la télécommande en main.")
    f.p("Ici, le pont tourne en **consignes brutes** : il transmet la vitesse demandée telle quelle, sans la monter "
        "au minimum de 0,2 m/s. Chaque commande `seuil` envoie une suite de vitesses de plus en plus grandes, 2 s "
        "chacune avec 2 s de pause, puis affiche un tableau et le seuil. Elle n'envoie rien si le pont n'est pas "
        "`pret`, ni si le robot n'est pas en course.", taille=10.5)
    cellule = f.encadre("attention", "Prudence")
    f.puces([
        "Chaque série fait avancer le robot : il faut environ **3,5 m libres devant** lui (2,6 m à sa gauche pour "
        "les pas de côté), et **le portique doit suivre**. Si la place manque, fais la variante, plus bas.",
        "Tape les vitesses **exactement** comme écrit : le pont plafonne ici à 0,3 m/s en avant, 0,25 m/s de côté "
        "et 0,5 rad/s.",
        "La sangle ne doit jamais se tendre pendant une marche : ramène le robot au centre à la télécommande entre "
        "deux séries.",
    ], cellule, taille=10.5)
    f.apres_tableau(4)
    f.case("Avec la télécommande, mets le robot en **mode course**.")
    f.case("**T2, le pont en consignes brutes** (sans vitesse minimale ni zone morte) :")
    f.cmd("T2", [PONT_BRUT])
    f.attendu("le pont démarre. Deux avertissements jaunes sont normaux ici : « exiger_reperage est faux… » et "
              "« vitesse minimale désactivée… ».")
    f.case("**M0. T3, l'état du pont :**", feuille="M0")
    f.cmd("T3", ["ros2 topic echo /pont/etat --field data"])
    f.attendu("`\"etat\": \"pret\"`, le message « Prêt, en mode course : … » et, dans `mode_robot`, `\"fsm\": 802` et "
              "`\"course\": true`. S'il vaut 501, le robot est en marche normale : repasse-le en course à la "
              "télécommande. Laisse T3 ouvert jusqu'à la fin de l'étape C.")
    f.case("Dans T5, le dossier des mesures (une seule fois) :")
    f.cmd("T5", ["mkdir -p ~/robot-g1-donnees/mesures"])
    f.case("**M1. En avant** (0,10 ; 0,15 ; 0,20 ; 0,25 ; 0,30 m/s). **Copie le tableau affiché dans la feuille.**",
           feuille="tableau M")
    f.cmd("T5", [f"python3 -m g1_bridge.mesure seuil --axe vx --de 0.1 --a 0.3 --pas 0.05 {ENREGISTRER}"])
    f.attendu("à la fin, un tableau « consigne (m/s) · vitesse atteinte (m/s) · parcouru (m) · marche ? », une "
              "ligne par vitesse, puis par exemple « seuil : 0,15 m/s (aucun pas à 0,10 m/s) ». Ces chiffres sont "
              "ceux du faux G1 : les tiens seront différents.")
    f.case("**M2. De côté, vers la gauche** (0,10 à 0,25 m/s) :", feuille="tableau M")
    f.cmd("T5", [f"python3 -m g1_bridge.mesure seuil --axe vy --de 0.1 --a 0.25 --pas 0.05 {ENREGISTRER}"])
    f.case("**M3. Rotation sur place** (0,1 à 0,5 rad/s) :", feuille="tableau M")
    f.cmd("T5", [f"python3 -m g1_bridge.mesure seuil --axe wz --de 0.1 --a 0.5 --pas 0.1 {ENREGISTRER}"])
    f.case("**M4. Latence et distance d'arrêt à 0,2 m/s, en course** :", feuille="M4")
    f.cmd("T5", [f"python3 -m g1_bridge.mesure marche --vx 0.2 --duree 3 {ENREGISTRER}"])
    f.note("la vitesse atteinte, le retard, la montée, l'arrêt après le dernier ordre et le dépassement.",
           mot="À noter :", couleur=C["texte"])
    f.case("**M5. À l'oreille et à l'œil** : en course, le robot fait-il moins de bruit qu'en marche normale ? "
           "Marche-t-il plus souplement ?", feuille="M5")
    f.case("**Variante, seulement si la place manque** : un seul échelon à la fois, en replaçant le robot entre "
           "deux.")
    f.cmd("T5", [f"python3 -m g1_bridge.mesure marche --vx 0.1 --duree 2 {ENREGISTRER}",
                 f"python3 -m g1_bridge.mesure marche --vx 0.15 --duree 2 {ENREGISTRER}",
                 f"python3 -m g1_bridge.mesure marche --vx 0.2 --duree 2 {ENREGISTRER}",
                 f"python3 -m g1_bridge.mesure rotation --wz 0.2 --duree 2 {ENREGISTRER}",
                 f"python3 -m g1_bridge.mesure rotation --wz 0.3 --duree 2 {ENREGISTRER}"])
    f.case("**Ctrl+C dans T2** : le pont envoie un arrêt en quittant.")
    cellule = f.encadre("info", "À retenir pour la suite")
    f.p("Le pont monte toute petite consigne à **0,2 m/s** et **0,3 rad/s**. Si un seuil en course est **au-dessus** "
        "de ces valeurs, le robot ne naviguera pas bien en course : on ne fera pas N3, et je monterai le minimum "
        "du pont après la séance.", cellule, taille=10.5, apres=0)
    f.apres_tableau(3)
    bloc_probleme(f, [
        "Le pont refuse de démarrer (« … dépasse le plafond dur du pont ») : utilise la commande telle quelle (au "
        "plus 0,4 m/s en avant, 0,25 de côté, 0,6 rad/s).",
        "« mesure refusée : le robot est en marche normale (501), pas en course » : mets le robot en course à la "
        "télécommande, puis relance la mesure.",
        "« seuil refusé : 0,10 m/s est sous la vitesse minimale du pont » : le pont de T2 n'est pas en consignes "
        "brutes : Ctrl+C dans T2, puis la commande du pont de cette étape.",
        "« pas d'odométrie … ou pas de /pont/etat » : `robot.sh` a-t-il été tapé dans T5 ? Le pont tourne-t-il "
        "dans T2 ?",
        "T3 reste `pas_en_marche` : lis le message ; assis ou pas démarré : debout, puis en course, à la "
        "télécommande.",
    ])


def etape_c(f):
    f.titre_etape("C", "la sécurité du pont, en course puis en marche normale", "15 min")
    bloc_but(f, "vérifier que le robot s'arrête seul si le pont meurt, que la télécommande reste prioritaire et que "
                "le robot assis ne bouge pas. Ces vérifications n'ont pas été faites le 10/11. **C4 et C5 sont la "
                "condition pour continuer.**",
             "robot au portique, encore en **course** ; pont arrêté (Ctrl+C fait à la fin de M) ; T3 montre toujours "
             "l'état du pont.")
    f.case("**T2, le pont avec ses réglages normaux** (minimum 0,2 m/s et 0,3 rad/s) et des plafonds réduits :")
    f.cmd("T2", [PONT_NORMAL])
    f.attendu("T3 repasse à `pret`.")
    f.case("**C1. Le minimum du pont, en course** : on demande 0,1 m/s, le pont envoie 0,2 m/s.", feuille="C1")
    f.cmd("T5", ["python3 -m g1_bridge.mesure marche --vx 0.1 --duree 3 --mode course"])
    f.attendu("« **7105 envoyé par le pont : (0.2, 0.0, 0.0)** », et le robot marche.")
    f.case("**C4. Le robot s'arrête-t-il seul si le pont meurt ?** C'est **essentiel**. Lance une marche de 10 s "
           "dans T5 (`-r 10 -t 100` : 10 messages par seconde, 100 messages, donc 10 s) :", feuille="C4")
    f.cmd("T5", [MARCHE_10_S])
    f.case("Après 3 s, dans T6, tue le pont (`-9` : arrêt brutal, sans que le pont puisse envoyer un arrêt) :")
    f.cmd("T6", ["pkill -9 -f lib/g1_bridge/pont"])
    f.attendu("le robot s'arrête en **moins d'une seconde**.")
    f.stop("**s'il continue : télécommande, amortissement, fin de la séance.**")
    f.case("**Avant de relancer le pont, arrête la marche dans T5 (Ctrl+C)**, ou attends qu'elle soit finie : "
           "sinon le nouveau pont reprend ces ordres et **le robot repart tout seul**. Relance ensuite le pont dans "
           "T2 (la même commande qu'au début de l'étape : flèche ↑ pour la retrouver).")
    f.case("**C5. La télécommande reste-t-elle prioritaire ?** Relance la marche de 10 s dans T5 (flèche ↑) ; "
           "pendant ce temps, la personne 1 arrête le robot avec la télécommande.", feuille="C5")
    f.attendu("la télécommande gagne **tout de suite**.")
    f.stop("**si la télécommande ne reprend pas la main : amortissement, fin de la séance.**")
    f.case("Puis **Ctrl+C dans T5** si la marche n'est pas finie : sinon, quand la télécommande lâche, le robot "
           "peut repartir.")
    f.case("**En marche normale.** Robot à l'arrêt : avec la télécommande, passe en **marche normale**. T3 : "
           "`\"fsm\": 501`. **Refais C4 et C5** (mêmes commandes).", feuille="C4 et C5, « marche normale »")
    f.case("**C6. Hors du mode marche.** Mets le robot **assis** (télécommande), puis lance une marche de 2 s :",
           feuille="C6")
    f.cmd("T5", [MARCHE_2_S])
    f.attendu("il ne bouge pas ; T3 passe à `pas_en_marche`, avec un message qui contient « assis ». Remets-le "
              "debout, en marche normale : T3 repasse à `pret` **sans mouvement**.")
    f.case("Fin de l'étape : **Ctrl+C dans T2**. Le pont du PC ne sert plus : à partir de l'étape E, c'est celui du "
           "conteneur qui commande le robot.")
    bloc_probleme(f, [
        "Le pont refuse de démarrer (« … le robot ne ferait aucun pas ») : un plafond est sous 0,2 m/s ; utilise "
        "les commandes de ce document telles quelles.",
        "T3 dit `arret_verrouille` : l'ARRÊT de l'Atelier l'a posé : **Débloquer** (barre d'outils).",
        "Le robot ne s'arrête pas seul (C4), ou la télécommande ne reprend pas la main (C5) : télécommande, "
        "amortissement, **fin de la séance**.",
    ])


def etape_p(f):
    f.titre_etape("P", "une danse refusée en course", "10 min, en option")
    bloc_but(f, "vérifier qu'une danse demandée en mode course est refusée, puis qu'elle se joue en marche normale.",
             "seulement si tu as de l'avance ; robot **tenu au portique**, 3 m libres autour.")
    f.case("Le nœud pilotage seul, sur le Jetson (un nœud : un programme ROS). Dans T5, l'une après l'autre :")
    f.cmd("T5", ["G1_VITESSE_MAX=0.2 g1-jetson demarrer --veille",
                 "export G1_PILOTAGE_URL=http://192.168.123.164:8010 "
                 "G1_PILOTAGE_JETON=$(cat ~/robot-g1/opt/jetson/jeton_pilotage)",
                 "g1-pilotage etat"])
    f.attendu("`\"robot_repond\": true` ; note le `fsm`.")
    f.case("**P1.** Avec la télécommande, mets le robot en **course**. Dans l'Atelier, ruban **Piloter** : "
           "**Prendre la main**, puis **Danses**, la **604**, coche la zone libre, confirme.", feuille="P1")
    f.attendu("la danse est **refusée**, rien ne part vers le robot, avec le message « Le robot est en mode course : "
              "les danses et les chorégraphies se jouent depuis la marche normale. Passez en marche normale à la "
              "télécommande, puis recommencez. »")
    f.case("**P2.** Repasse en **marche normale** à la télécommande, puis redemande la 604. **Jamais 401, 402 ni "
           "403.**", feuille="P2")
    f.attendu("elle se joue. Note sa durée, et le mode à la fin (`g1-pilotage etat` : 501 ou 801 ?).")
    f.case("**Rendre la main**, puis garde le journal et arrête le conteneur (sinon « Lancer » refusera à "
           "l'étape E) :", feuille="P2")
    f.cmd("T5", ["g1-jetson journal --lignes 100000 > ~/robot-g1/docs/releves/seance-3_pilotage.log 2>&1",
                 "g1-jetson arreter"])
    f.attendu("« conteneur g1-jetson arrêté et retiré en … s ».")
    bloc_probleme(f, [
        "`g1-pilotage etat` : « le nœud pilotage ne répond pas » : le `export` a-t-il été tapé dans **ce** "
        "terminal ? Le conteneur tourne-t-il (`g1-jetson etat`) ?",
        "La danse ne s'arrête pas quand il faut : la télécommande est l'arrêt d'urgence.",
    ])


def etape_t(f, images):
    f.titre_etape("T", "la caméra de la tête, au mètre ruban", "10 min")
    bloc_but(f, "dire au logiciel où est la caméra de la tête : le recalage calcule la place du robot d'après ce "
                "qu'elle voit. Par défaut : à 120 cm du sol, 6 cm en avant du centre du robot, inclinée de 50° vers "
                "le bas.",
             "robot **debout, en marche normale**, pieds à plat (au portique, sangle lâche, ou posé au sol).")
    f.case("**T1. La hauteur** : du sol au centre de l'objectif de la caméra (la barre noire dans la tête), au "
           "mètre ruban, à la verticale.", feuille="T1")
    f.case("**T2. L'avance** : laisse pendre le fil à plomb depuis l'objectif jusqu'au sol. Mesure la distance "
           "entre ce point et le **milieu des deux chevilles**, vers l'avant.", feuille="T2")
    f.case("**T3.** Dans l'Atelier, ruban **Naviguer › Avancé › Réglages du robot** (figure 2) :", feuille="T3")
    f.puces([
        "**Hauteur de la caméra** (cm) et **Avance de la caméra** (cm) : tes deux mesures ;",
        "**Inclinaison vers le bas** : laisse 50 pour l'instant, la mire la mesurera à l'étape K ;",
        "**Champ de vision** : laisse 55 ;",
        "**décoche « Se recaler à chaque arrivée à un point qui a une mire »** : pour le premier trajet (étape F), "
        "on veut voir le trajet seul. On la recochera à l'étape K ;",
        "laisse cochée « Naviguer aussi en mode course (choisi à la télécommande) ».",
    ], niveau=1)
    f.case("Puis **Enregistrer**. La fenêtre le rappelle : « Un changement compte au prochain lancement de la "
           "navigation. »")
    f.image(images["reglages_robot"], 7.4, "Figure 2. La fenêtre « Réglages du robot » (ruban Naviguer › Avancé), "
                                           "avec ses valeurs par défaut. Capture faite sur le lieu d'essai « Lycée "
                                           "démo ».")


def etape_e(f):
    f.titre_etape("E", "le repérage, et la caméra de la tête", "15 min")
    bloc_but(f, "le robot retrouve sa position sur la carte du 27/10 (le **repérage**, commande 1804), et la caméra "
                "de la tête envoie ses images au PC.",
             "les nouvelles images sont sur le Jetson (étape D) ; les réglages de la caméra sont enregistrés "
             "(étape T).")
    f.case("Décroche le robot du portique. Pose-le **sur la croix, dans le sens de la flèche**, en **marche "
           "normale**. Dans T5, vérifie qu'aucun conteneur ne tourne (après l'étape P) :")
    f.cmd("T5", ["g1-jetson etat"])
    f.attendu("« aucun conteneur g1-jetson… ».")
    f.case("Ruban **Naviguer › Lancer** (le ruban : la barre d'onglets en haut de l'Atelier). L'Atelier demande de "
           "confirmer : relis sa liste, puis « **Lancer sur le robot** ». Il copie le lieu sur le Jetson et démarre "
           "notre conteneur, avec la caméra de la tête ; il lance aussi le recalage sur le PC, puisque le lieu a "
           "des mires.")
    f.attendu("« Non repéré », et la pastille du robot, en haut à droite, « à repérer ».")
    f.case("T4, les réponses du robot au repérage :")
    f.cmd("T4", ["ros2 topic echo /api/slam_operate/response"])
    f.case("**E1.** Dans l'Atelier : **Naviguer › Repérer**.", feuille="E1")
    f.attendu("en moins de 20 s : « **Repéré** ». Note le texte de la réponse (T4) et la durée.")
    f.case("**E2. Ce que publie le robot.** Dans T5, 5 s, puis Ctrl+C :", feuille="E2")
    f.cmd("T5", ["ros2 topic hz /unitree/slam_relocation/odom"])
    f.attendu("une fréquence (« average rate », en messages par seconde). Note-la.", mot="À noter :")
    f.case("**E3. La précision, à la télécommande** : avance le robot d'environ 2 m, puis tourne-le d'un quart de "
           "tour. Compare sa position au mètre ruban, depuis la croix, avec le champ `\"pose\"` de cette commande "
           "(x le long de la flèche et y vers la gauche, en mètres ; theta en radians). Deux mesures.",
           feuille="tableau E3")
    f.cmd("T5", ["ros2 topic echo --once /reperage/etat --field data"])
    f.attendu("**moins de 10 cm** d'écart. Puis ramène le robot sur la croix, dans le sens de la flèche.")
    f.case("**E4. La caméra de la tête.** Dans T5, quelques secondes, puis Ctrl+C :", feuille="E4")
    f.cmd("T5", ["ros2 topic hz /camera_tete/image/compressed"])
    f.attendu("**environ 10** images par seconde.")
    f.case("Pour voir l'image, ouvre un nouvel onglet du navigateur à cette adresse : robot sur la croix, **la mire "
           "de l'accueil doit être dans l'image, entière**.", feuille="E4")
    f.cmd("Navi-\ngateur", ["http://localhost:8000/api/camera/flux?source=tete"])
    f.case("Dans **Vérifier le robot**, la ligne « Caméra de la tête » doit maintenant dire OK.", feuille="E4")
    bloc_probleme(f, [
        "« Lancer » : « le conteneur g1-jetson tourne déjà » : le conteneur de l'étape P tourne encore : `g1-jetson "
        "journal --lignes 100000 >> ~/robot-g1/docs/releves/seance-3_relances.log 2>&1`, puis `g1-jetson arreter`, "
        "puis **Lancer**.",
        "« Repérer » échoue : robot bien sur la croix, dans le sens de la flèche ? Note le message, puis dans T5 "
        "`ros2 topic echo --once /slam_info` et `g1-jetson journal 2>&1 | tail -n 30`.",
        "« Le conteneur du robot n'a pas démarré : … » : note le message mot pour mot, puis plan B (section 7).",
        "Pas d'image de la caméra de la tête : `g1-jetson journal 2>&1 | grep -i camera_tete`. Si la RealSense a "
        "disparu : éteins et rallume le robot.",
    ])


def etape_f(f):
    f.titre_etape("F", "le premier trajet, à 0,2 m/s", "15 min")
    bloc_but(f, "le robot va seul jusqu'au point « Essai à 2,5 m », revient seul à l'accueil, et s'arrête net sur "
                "ARRÊT. Le recalage automatique est décoché (étape T) : à l'arrivée, le robot ne se replace pas.",
             "robot repéré (étape E), sur la croix. Les deux personnes se tiennent **à plus d'un mètre** du robot ; "
             "celle du PC suit, câble lâche (ne jamais tirer sur le câble : la prise du robot est fragile).")
    f.note("la fenêtre du recalage dit : « Recalage automatique désactivé : « Recaler maintenant » pour le faire à "
           "la main. » C'est normal à cette étape.", mot="Bon à savoir :", couleur=C["texte"])
    f.case("**F1.** Ruban **Naviguer › Y aller** : **« Essai à 2,5 m »**.", feuille="F1")
    f.attendu("le robot marche droit vers le point (à 2,30 m de la croix, face à la mire n° 1), puis s'arrête : "
              "« Arrivé ». Note la durée, et l'écart au mètre ruban entre le milieu de ses pieds et le point à "
              "2,30 m.")
    f.case("**F2. Le retour seul.** 15 s après l'arrivée, le robot revient seul à l'accueil et **se tourne dans le "
           "sens de la flèche**. Tourne-t-il **une seule fois**, ou oscille-t-il (il tourne, dépasse, revient…) ? "
           "Note l'écart final à la croix (en cm) et à la flèche (en degrés).", feuille="F2")
    f.case("**F3. ARRÊT.** **Y aller** « Essai à 2,5 m » de nouveau, puis clique sur **ARRÊT** (barre d'outils, en "
           "haut à droite) à mi-chemin.", feuille="F3")
    f.attendu("arrêt net ; le bouton devient « **Débloquer** ».")
    f.case("Clique sur **Débloquer** et confirme : **rien ne bouge**, le robot ne reprend pas l'ancien trajet. Pour "
           "repartir, il faut **refaire « Y aller »** : **Y aller** « Accueil ».")
    f.stop("**si le robot repart seul au « Débloquer » : télécommande, amortissement, fin de la séance** ; "
           "note-le (ligne F3).")
    f.case("**F4.** De retour à l'accueil, l'écart entre le robot et la croix.", feuille="F4")
    f.attendu("**moins de 30 cm**.")
    f.case("**F5. La rotation finale, seulement si le robot a oscillé en F2** (10 min ; 1 m libre autour du "
           "robot). Dans T5, le suivi du cap (il n'envoie rien) :", feuille="F5")
    f.cmd("T5", ["python3 -m g1_bridge.mesure cap --pendant 20 --angle 90"])
    f.case("Tout de suite, dans T6, une rotation de 90° demandée à Nav2 (le « Spin » ; 1,5708 rad = 90°) :")
    f.cmd("T6", ['ros2 action send_goal /spin nav2_msgs/action/Spin "{target_yaw: 1.5708, time_allowance: '
                 '{sec: 20}}"'])
    f.attendu("dans T5, « dépassement par rapport à 90° : +…° (+… rad) ». Note-le, en degrés et en radians.",
              mot="À noter :")
    f.case("Règle le guide en marche, dans T6. Les valeurs sont en radians, **avec un point** (10° = 0.17). Remplace "
           "`D` par le dépassement, et `T` par 0,6 × D :")
    f.cmd("T6", ["ros2 param set /guide anticipation_rotation_rad D",
                 "ros2 param set /guide tolerance_orientation_rad T"])
    f.note("dépassement de 17° = 0,30 rad : tape `0.30` à la place de D, et `0.18` à la place de T. Attendu : « Set "
           "parameter successful ». Puis refais F2 : une seule rotation attendue.", mot="Exemple :",
           couleur=C["texte"])
    bloc_probleme(f, [
        "« Y aller » refusé, « Repérez d'abord le robot… » : refais E1.",
        "« Y aller » échoue tout de suite (« Désolé, je ne peux pas vous y emmener », robot immobile) : quelque "
        "chose est à moins de 40 cm du robot (une personne, le portique, une chaise) : dégage 1 m autour de lui, "
        "puis **Y aller** de nouveau. Note où était le robot.",
        "Quelque chose bouge sans qu'on l'ait demandé : télécommande, amortissement, **fin de la séance**.",
    ])


def etape_k(f, images):
    f.titre_etape("K", "le premier recalage, à la main, sur la croix", "15 min")
    bloc_but(f, "faire un premier recalage en le demandant soi-même, robot arrêté à l'accueil, et vérifier les "
                "réglages de la caméra avec ce que la mire mesure.",
             "le robot est revenu à l'accueil, à moins de 30 cm de la croix, face à la mire n° 0 ; personne entre le "
             "robot et la mire.")
    f.case("**K1. « Recaler maintenant ».** Ruban **Naviguer › Recaler maintenant**. La fenêtre « Recalage sur les "
           "mires » s'ouvre (figure 3) et le robot fait, tout seul :", feuille="K1 et tableau des recalages")
    f.puces([
        "il **regarde la mire** une seconde, sans bouger ;",
        "si la mire dit qu'il n'est pas où il croit être (plus de 5 cm ou 2°), il **corrige sa position sur la "
        "carte** (le repérage est relancé, 20 s au plus) ;",
        "il **se place** sur le point, à petits pas, puis vérifie.",
    ], niveau=1)
    f.attendu("« Recalé à … cm (Accueil) ». Copie les lignes de la fenêtre : **Écart** (entre la carte et la mire ; "
              "« position corrigée » ?), **Précision**, **Petits pas**, **Mire vue** (« à … m, … pixels de côté »), "
              "et la durée. Mesure au mètre ruban l'écart entre le milieu des pieds et la croix : **6 cm et 4° au "
              "plus**.")
    f.image(images["fenetre_recalage"], 8.2, "Figure 3. La fenêtre « Recalage sur les mires » après un recalage "
                                             "réussi (capture faite sur le lieu d'essai « Lycée démo »).")
    f.case("**K2. La distance vue.** « Mire vue : à … m » est la distance **en ligne droite** entre la caméra et le "
           "centre de la mire. Mesure-la au mètre ruban, de l'objectif au centre du carré.", feuille="K2")
    f.attendu("la même distance, **à 5 cm près**.")
    f.case("Seulement si l'écart est plus grand alors que le carré fait bien 150 mm : c'est le **champ de vision** "
           "de la caméra qui n'est pas de 55°. Calcule le bon champ dans T5 : remplace `1.45` par la distance "
           "affichée et `1.38` par ta mesure, en mètres. Note le résultat : tu le taperas dans **Champ de vision** à "
           "l'étape K5.", feuille="K2")
    f.cmd("T5", ['python3 -c "import math; affichee, mesuree = 1.45, 1.38; print(round(2 * math.degrees(math.atan('
                 'math.tan(math.radians(55 / 2)) * affichee / mesuree)), 1))"'])
    f.case("**K3. L'inclinaison de la caméra.** Si le recalage a réussi, lis ce que la mire dit des réglages, dans "
           "T5 :", feuille="K3")
    f.cmd("T5", ['grep -h "cohérence" $(ls -t ~/robot-g1/journaux/atelier_recalage_*.log | head -n 1) | tail -n 2'])
    f.attendu("copie `z_m`, `inclinaison_deg` et `tangage_deg`. Avec de bons réglages, ils sont proches de zéro. Si "
              "`tangage_deg` dépasse 1 (ou −1), la vraie inclinaison vaut **50 + tangage_deg**.")
    f.case("Si le recalage dit au contraire **« Réglages de la caméra à vérifier : on continue sans recalage »** : "
           "la fenêtre donne la mesure, « … d'après elle, la caméra de la tête penche de **N°** vers le bas, pas de "
           "50° comme dans les réglages ». Note N. Si elle dit « elle paraît … cm trop petite ou trop loin » (ou "
           "« trop grande ou trop près »), revérifie le **Côté** de la mire (en mm) et la **Hauteur de la caméra**.",
           feuille="K3")
    f.case("**K4. Se replacer de plus loin.** Avec la télécommande, recule le robot d'environ 30 cm et tourne-le "
           "d'environ 10°. **Recaler maintenant** : il revient sur la croix à petits pas. Note le nombre de pas, la "
           "durée et l'écart final au mètre ruban. « Recalé au mieux : … cm » veut dire qu'un pas de plus n'aurait "
           "rien amélioré : note la valeur.", feuille="K4 et tableau des recalages")
    f.case("**K5. Relancer avec le recalage automatique**, dans cet ordre :", feuille="K5")
    f.puces([
        "**Naviguer › Arrêter** (la boîte noire garde le journal du conteneur) ;",
        "**Naviguer › Avancé › Réglages du robot** : corrige **Inclinaison vers le bas** si K3 l'a demandé, et "
        "**Champ de vision** si K2 l'a demandé ; **recoche « Se recaler à chaque arrivée à un point qui a une "
        "mire »** ; **Enregistrer** ;",
        "robot **sur la croix, dans le sens de la flèche** (à la télécommande) ;",
        "**Naviguer › Lancer** (« Lancer sur le robot »), puis **Repérer** : « Repéré » ;",
        "si tu as changé l'inclinaison ou le champ : refais **Recaler maintenant**, puis relis K2 et K3.",
    ], niveau=1)
    bloc_probleme(f, [
        "« Recaler maintenant » grisé, ou « Recalage refusé : robot trop loin du point » : le robot doit être "
        "arrêté, à moins de 1,5 m du point, et la navigation doit tourner.",
        "« Mire pas vue : on continue sans recalage » : la feuille est-elle à plat, éclairée, sans reflet, entière "
        "dans l'image (onglet de l'étape E4) ? Tourne le robot face à la mire à la télécommande, puis **Recaler "
        "maintenant**.",
        "« Repérage douteux : on continue sans recalage » : la mire dit que le robot est à plus de 0,9 m ou 25° "
        "d'où il croit être. La feuille est-elle au bon endroit, **flèche dans le bon sens** ? Sinon, le repérage a "
        "dérivé : robot sur la croix, **Repérer**.",
        "Pas de petit état du recalage dans la barre d'état, en bas : le recalage ne tourne pas. Les mires "
        "sont-elles enregistrées (`g1-mire mires --lieu seance`) ? Puis **Naviguer › Arrêter**, **Lancer**, "
        "**Repérer**.",
    ])


def etape_r(f):
    f.titre_etape("R", "le recalage à l'arrivée", "30 min")
    bloc_but(f, "à chaque arrivée, le robot se replace tout seul d'après la mire du point : à 1 m d'elle, puis sur "
                "elle ; et un ARRÊT pendant un recalage arrête tout.",
             "la navigation a été relancée avec le recalage automatique (K5) ; robot repéré, à l'accueil. **Personne "
             "entre le robot et la mire.** Le petit état du recalage est en bas, dans la barre d'état ; un clic "
             "dessus ouvre la fenêtre.")
    f.case("**R1. À 1 m de la mire.** **Y aller** « Essai à 2,5 m ».", feuille="R1 et tableau des recalages")
    f.attendu("à l'arrivée : « Recalage en cours… (Essai à 2,5 m) », puis **« Recalé à … cm (Essai à 2,5 m) »**. "
              "Mesure au mètre ruban la distance du milieu des pieds au centre de la mire n° 1 : **1,00 m, à 6 cm "
              "près**, robot face à la mire. Note aussi Écart, Précision, Petits pas et la durée.")
    f.case("**R2. Au retour à l'accueil.** Le retour part seul, après le recalage.",
           feuille="R2 et tableau des recalages")
    f.attendu("à l'accueil : « Recalé à … cm (Accueil) », avec « au retour à l'accueil » dans la fenêtre. Mesure "
              "l'écart à la croix : **6 cm au plus**, bien mieux que les 30 cm de F4.")
    f.case("**R3. Sur la mire (0 m).** **Y aller** « 1 ». Le robot s'arrête à 0,80 m de la mire n° 2, la regarde, "
           "puis avance **sans la voir** jusqu'à se poser dessus (la fenêtre dit « Sans voir la mire : 0,8 m »).",
           feuille="R3 et tableau des recalages")
    f.attendu("l'écart entre le milieu des pieds et le centre de la mire : **10 cm au plus** ; note aussi l'angle "
              "avec sa flèche. La feuille a-t-elle glissé ou s'est-elle déchirée sous les pieds ? Puis laisse le "
              "robot rentrer à l'accueil.")
    f.case("**R4. ARRÊT pendant un recalage.** **Y aller** « 1 » de nouveau. Dès que la barre d'état dit « Recalage "
           "en cours… » et que le robot fait ses petits pas, clique sur **ARRÊT** (ou touche **Échap**).",
           feuille="R4")
    f.attendu("le robot s'arrête **tout de suite** ; l'état dit « Recalage annulé par l'ARRÊT », et la fenêtre : "
              "« ARRÊT : recalage annulé, le robot est arrêté. Il ne repartira pas seul. »")
    f.case("**Attends 20 s** : rien ne bouge, le retour à l'accueil ne part pas. Puis **Débloquer** (et confirme) : "
           "**attends encore 20 s, rien ne bouge**. Pour repartir : **Y aller** « Accueil ».", feuille="R4")
    f.stop("**si le robot repart seul : télécommande, amortissement, fin de la séance.**")
    f.case("**R5. Une mire cachée.** Pose une feuille blanche sur la mire n° 1. **Y aller** « Essai à 2,5 m ».",
           feuille="R5")
    f.attendu("« Mire pas vue : on continue sans recalage » ; le robot **ne bouge pas**, puis le retour part comme "
              "d'habitude. Retire la feuille blanche.")
    f.case("**R6. « Annuler » n'est pas un ARRÊT** (en option). Pendant un recalage, ouvre la fenêtre et clique sur "
           "**Annuler**.", feuille="R6")
    f.attendu("« Recalage annulé : le robot ne se replace plus. Pour arrêter le robot, cliquez sur ARRÊT. », et le "
              "retour à l'accueil part quand même.")
    f.case("**R7. À noter pendant toute l'étape** : à chaque arrivée, la mire est-elle vue du premier coup, ou le "
           "robot arrive-t-il trop tourné pour la voir ? Combien de fois « position corrigée » ?", feuille="R7")
    bloc_probleme(f, [
        "Le robot s'arrête en route entre « Essai à 2,5 m » et « 1 » : le passage y est étroit sur la carte (voir "
        "« Le matin ») : écarte ce qui gêne, ou renonce à « 1 » aujourd'hui et fais R3 sur « Essai à 2,5 m » (mets "
        "sa Distance à 0 dans Placer, **Enregistrer**, puis K5).",
        "« Caméra de la tête muette : on continue sans recalage » : `ros2 topic hz /camera_tete/image/compressed` ; "
        "`g1-jetson journal 2>&1 | grep -i camera_tete`. Si la RealSense a disparu : éteins et rallume le robot.",
        "« Position pas corrigée : on continue sans recalage » : le repérage n'a pas pu être relancé depuis la "
        "mire ; le robot garde son repérage d'avant. Note-le, avec `g1-jetson journal 2>&1 | tail -n 40`.",
        "« Recalage arrêté : obstacle » : quelque chose est à moins de 40 cm du robot, ou il ne répond pas aux "
        "petits pas : dégage, puis **Recaler maintenant**. Note-le.",
        "« Recalage arrêté : trop de pas » ou « trop long », ou « Recalé au mieux : … cm » : le robot glisse plus "
        "que prévu. Note la précision affichée et ta mesure : je réglerai la tolérance.",
    ])


def etape_n(f):
    f.titre_etape("N", "enchaîner plusieurs points", "20 min")
    bloc_but(f, "faire un tour complet sans attendre le retour automatique, deux fois, et voir si l'erreur grandit "
                "d'un tour à l'autre ; puis un trajet en mode course.",
             "l'étape R a marché au moins pour « Essai à 2,5 m » et l'accueil.")
    f.case("**N1. Un tour sans attendre.** **Y aller** « Essai à 2,5 m » ; dès « Recalé », **Y aller** « 1 » ; dès "
           "« Recalé », **Y aller** « Accueil » (sans attendre le retour automatique). Note pour chaque arrivée "
           "l'état du recalage et l'écart au mètre ruban, puis la durée du tour.",
           feuille="N1 et tableau des recalages")
    f.case("**N2. Le même tour deux fois de suite.** Les écarts restent-ils les mêmes ? Avec les mires, l'erreur ne "
           "doit pas grandir d'un tour à l'autre.", feuille="N2 et tableau des recalages")
    f.case("**N3. Un trajet en course**, seulement si les seuils en course mesurés en M sont **de 0,2 m/s et "
           "0,3 rad/s au plus**, et si C4 et C5 ont réussi en course. Robot arrêté à l'accueil : avec la "
           "télécommande, passe en **course**.", feuille="N3")
    f.attendu("la pastille du robot dit « Robot prêt, course ».")
    f.case("**Y aller** « Essai à 2,5 m » : la pastille dit « En course » pendant le trajet. Regarde les petits pas "
           "du recalage : le robot glisse-t-il plus qu'en marche normale ? Laisse-le rentrer, puis repasse en "
           "**marche normale**.", feuille="N3")


def etape_v(f):
    f.titre_etape("V", "la démo d'accueil complète", "20 min, si le temps le permet")
    bloc_but(f, "essayer la démo du 18/12 de bout en bout : un visiteur choisit une salle sur la borne, le robot "
                "l'y accompagne, se recale, annonce l'arrivée et revient seul.",
             "la navigation tourne, le robot est repéré, à l'accueil, en marche normale ; une personne à 1 ou 2 m "
             "du robot (pas l'oreille contre le haut-parleur).")
    f.case("**V1. La voix, prudemment.** Ruban **Équipe › Avancé › Réglages de la démo**, partie « La voix du "
           "robot » : « Le robot parle par » **Haut-parleur du robot**. **Mets le volume à 20 %**, puis "
           "**Enregistrer les réglages**. **Démarrer la voix**, puis **Essayer**.", feuille="V1")
    f.case("On l'entend mal à 2 m ? Monte de **10 en 10**, un essai à chaque fois, **pas plus de 70 %**. Note le "
           "volume retenu, puis **Enregistrer les réglages** et **Arrêter la voix** (la démo lance la sienne).",
           feuille="V1")
    f.case("**Les réglages de la démo** : sous « Salles proposées par la borne », garde **« Essai à 2,5 m »** et "
           "« 1 », décoche « 2 » et « 3 » (ils ne sont reliés à rien) ; « Visiteurs vus par » : **La borne seule** ; "
           "**Enregistrer les réglages**.")
    f.case("Ruban **Équipe › Lancer la démo**.")
    f.attendu("« Démo lancée : le robot attend un visiteur à l'accueil… ».")
    f.case("**La borne** : sur ce PC, une nouvelle fenêtre du navigateur à l'adresse ci-dessous ; ou sur ton "
           "téléphone, si l'Atelier a été lancé avec `--hote 0.0.0.0` : **Équipe › Borne** montre l'adresse et son "
           "code QR.")
    f.cmd("Navi-\ngateur", ["http://localhost:8000/borne"])
    f.case("**V2. Une visite.** Un volontaire touche la borne ; le robot le salue, la borne propose les salles ; il "
           "touche **« Essai à 2,5 m »**, confirme : « Suivez-moi ! ». Puis une seconde visite vers « 1 ».",
           feuille="V2")
    f.attendu("le robot l'accompagne, arrive, **se recale**, annonce l'arrivée, puis revient seul à l'accueil et s'y "
              "recale.")
    f.case("**V3. La pause.** Pendant une troisième visite, **ARRÊT** à mi-chemin.", feuille="V3")
    f.attendu("arrêt net, la démo passe « en pause ». **Débloquer** : **rien ne bouge** (attends 15 s). Puis "
              "**Ramener à l'accueil** (panneau de la démo) : le robot revient, parce qu'on le lui demande.")
    f.stop("si quelque chose repart seul : télécommande, amortissement, fin de la séance.")
    f.case("**Arrêter la démo** (cela n'arrête pas le robot : c'est le rôle de l'ARRÊT).")
    bloc_probleme(f, [
        "« Lancer la démo » refusé : lis le message (la démo a besoin de la navigation, **Lancer**, et du robot "
        "repéré, **Repérer**).",
        "La démo reste « en pause » : c'est voulu après un ARRÊT : **Débloquer** s'il le faut, puis **Ramener à "
        "l'accueil**. Rien ne repart seul.",
    ])


def etape_fin(f):
    f.titre_etape("Fin", "terminer la séance et ranger", "10 min")
    f.case("**Plus rien sur le Jetson.** Ruban **Naviguer › Arrêter** (la boîte noire garde le journal du "
           "conteneur). Puis, dans T5 :", feuille="Fin")
    f.cmd("T5", ["g1-jetson etat"])
    f.attendu("« aucun conteneur g1-jetson… » : c'est fini. S'il dit « running » ou « exited », garde son journal "
              "**avant** de l'arrêter :")
    f.cmd("T5", ["g1-jetson journal --lignes 100000 > ~/robot-g1/docs/releves/seance-3_conteneur.log 2>&1",
                 "g1-jetson arreter"])
    f.case("**Z1. Terminer la séance** : clique sur le badge de la séance (barre d'outils), **Terminer la séance**, "
           "puis **Terminer**.", feuille="Z1")
    f.attendu("le rapport s'écrit en moins d'une minute ; **Rapport de séance** (ruban **Naviguer › Avancé**) "
              "l'ouvre dans un onglet. Chaque recalage y est dans la chronologie (« Recalage : début (…, à "
              "l'arrivée) », puis sa fin). Les marches à la main de M et C y sont des « mouvements sans demande » : "
              "c'est attendu. Note ce qui t'étonne.")
    f.case("**Z2. Les fichiers pour moi**, dans T5 :", feuille="Z2")
    f.cmd("T5", ["g1-seance liste",
                 "g1-seance exporter derniere --sortie ~/robot-g1/docs/releves/seance-3_boite_noire.zip",
                 "cp ~/robot-g1-donnees/mesures/course.jsonl ~/robot-g1/docs/releves/seance-3_course.jsonl"])
    f.attendu("« Séance exportée : … (… Mo) ».")
    f.note("si `liste` montre **plusieurs séances aujourd'hui** (l'Atelier a été relancé), exporte aussi chacune des "
           "autres avec son identifiant, écrit au début de sa ligne (par exemple `2026-12-16_14h03`) : `g1-seance "
           "exporter 2026-12-16_14h03 --sortie ~/robot-g1/docs/releves/seance-3_boite_noire_2.zip`.",
           mot="Plusieurs séances :", couleur=C["texte"])
    f.case("Robot en amortissement (sangle tendue), puis éteint. Débranche le câble. Ctrl+C dans T1 (l'Atelier).")
    f.case("**Laisse les mires au sol** si la salle est celle de la démo du 18/12 : elles resserviront.")
    f.case("Complète la feuille de résultats, et enregistre-la (voir la section 8).")


def partie_depannage(f):
    f.titre("Si ça ne marche pas", 1)
    t = f.table([7.0, 10.0])
    f.ligne(t, ("Ce que tu vois", "Que faire"), entete=True)
    for gauche, droite in (
            ("`robot.sh` : « Câble non détecté »", "Rebranche le câble des deux côtés et attends 10 s."),
            ("`robot.sh` : le robot ne répond pas", "Robot fini de démarrer ? Attends 1 min et recommence."),
            ("`robot.sh` : « Impossible d'activer la connexion robot-g1 »",
             "`nmcli connection up robot-g1`, puis recommence."),
            ("« Vérifier le robot » ne répond pas",
             "Le même diagnostic dans T5 : `g1-diagnostic` ; la batterie : `g1-etat`."),
            ("« Vérifier le robot » : « L'heure du Jetson a … s d'écart », ou `g1-jetson verifier` : « PROBLÈME "
             "horloge du Jetson » et « 1 problème(s) »",
             "Attendu (écart connu depuis le 10/11). **Ne remets pas le Jetson à l'heure.** Continue."),
            ("`g1-jetson verifier` : « ATTENTION caméra de la tête : RealSense introuvable »",
             "La navigation marche sans elle, mais pas le recalage. Éteins et rallume le robot (la caméra est dans "
             "sa tête), puis reprends à l'étape A."),
            ("`ssh` redemande un mot de passe", "`ssh-copy-id unitree@192.168.123.164` (mot de passe 123)."),
            ("Le pont refuse de démarrer (« … dépasse le plafond dur du pont », « … le robot ne ferait aucun "
             "pas »)",
             "Utilise les commandes de ce document telles quelles (au plus 0,4 m/s en avant, 0,25 de côté, "
             "0,6 rad/s)."),
            ("`mesure` : « mesure refusée : le robot est en marche normale (501), pas en course »",
             "Mets le robot en course à la télécommande, puis relance la mesure."),
            ("`mesure` : « seuil refusé : 0,10 m/s est sous la vitesse minimale du pont »",
             "Le pont de T2 n'est pas en consignes brutes : Ctrl+C, puis la commande du pont de l'étape M."),
            ("`mesure` n'envoie rien", "Le pont n'est pas `pret` : regarde T3."),
            ("T3 reste `pas_en_marche`",
             "Lis le message : assis ou pas démarré → debout et en marche, à la télécommande."),
            ("T3 dit `arret_verrouille`", "L'ARRÊT de l'Atelier l'a posé : **Débloquer** (barre d'outils)."),
            ("**Le robot ne s'arrête pas seul (C4), ou la télécommande ne reprend pas la main (C5)**",
             "**Télécommande, amortissement, fin de la séance.**"),
            ("« Lancer » : « le conteneur g1-jetson tourne déjà »",
             "Le conteneur de l'étape P tourne encore : `g1-jetson journal --lignes 100000 >> "
             "~/robot-g1/docs/releves/seance-3_relances.log 2>&1`, puis `g1-jetson arreter`, puis **Lancer**."),
            ("« Repérer » échoue",
             "Robot bien sur la croix, dans le sens de la flèche ? Note le message, `ros2 topic echo --once "
             "/slam_info` et `g1-jetson journal 2>&1 | tail -n 30`."),
            ("« Y aller » échoue tout de suite (« Désolé, je ne peux pas vous y emmener », robot immobile)",
             "Quelque chose est à moins de 40 cm du robot (une personne, le portique, une chaise) : dégage 1 m "
             "autour de lui, puis **Y aller** de nouveau. Note où était le robot."),
            ("Le robot s'arrête en route entre « Essai à 2,5 m » et « 1 »",
             "Le passage y est étroit sur la carte : écarte ce qui gêne, ou renonce à « 1 » aujourd'hui et fais R3 "
             "sur « Essai à 2,5 m » (mets sa Distance à 0, puis K5)."),
            ("Pas de petit état du recalage dans la barre d'état",
             "Le recalage ne tourne pas. Les mires sont-elles enregistrées (`g1-mire mires --lieu seance`) ? Puis "
             "**Naviguer › Arrêter**, **Lancer**, **Repérer**. Son journal : `ls -t "
             "~/robot-g1/journaux/atelier_recalage_*.log | head -n 1`."),
            ("« Caméra de la tête muette : on continue sans recalage »",
             "`ros2 topic hz /camera_tete/image/compressed` ; `g1-jetson journal 2>&1 | grep -i camera_tete`. Si la "
             "RealSense a disparu : éteins et rallume le robot."),
            ("« Mire pas vue : on continue sans recalage »",
             "La feuille est-elle à plat, éclairée, sans reflet, entière dans l'image (onglet de l'étape E4) ? Le "
             "robot est-il arrivé très tourné ? Tourne-le face à la mire à la télécommande, puis **Recaler "
             "maintenant**. Note le cas."),
            ("« Réglages de la caméra à vérifier : on continue sans recalage »",
             "Fais K3 : la fenêtre donne l'inclinaison mesurée. Corrige les réglages, puis K5."),
            ("« Repérage douteux : on continue sans recalage »",
             "La mire dit que le robot est à plus de 0,9 m ou 25° d'où il croit être. La feuille est-elle au bon "
             "endroit, **flèche dans le bon sens** ? Sinon, le repérage a dérivé : robot sur la croix, "
             "**Repérer**."),
            ("« Position pas corrigée : on continue sans recalage »",
             "Le repérage n'a pas pu être relancé depuis la mire : le robot garde son repérage d'avant. Note-le, "
             "avec `g1-jetson journal 2>&1 | tail -n 40`."),
            ("« Recalage arrêté : obstacle »",
             "Quelque chose est à moins de 40 cm du robot, ou il ne répond pas aux petits pas : dégage, puis "
             "**Recaler maintenant**. Note-le."),
            ("« Recalage arrêté : trop de pas » ou « trop long », ou « Recalé au mieux : … cm »",
             "Le robot glisse plus que prévu. Note la précision affichée et ta mesure : je réglerai la tolérance."),
            ("« Recaler maintenant » grisé, ou « Recalage refusé : robot trop loin du point »",
             "Le robot doit être arrêté, à moins de 1,5 m du point, et la navigation doit tourner."),
            ("Le robot oscille à la fin d'un trajet", "Fais F5."),
            ("Badge orange « Enregistrement coupé »",
             "Disque presque plein : la séance continue sans l'enregistrement ROS 2. Note l'heure."),
            ("« Lancer la démo » refusé",
             "Lis le message : la démo a besoin de la navigation (**Lancer**) et du robot repéré (**Repérer**)."),
            ("La démo reste « en pause »",
             "C'est voulu après un ARRÊT : **Débloquer** s'il le faut, puis **Ramener à l'accueil**. Rien ne "
             "repart seul."),
            ("**Quelque chose bouge sans qu'on l'ait demandé**",
             "**Télécommande, amortissement, fin de la séance.**")):
        f.ligne(t, (gauche, droite), taille=9.5)
    f.apres_tableau(8)
    f.titre("Plan B : la navigation sur le PC, au câble", 2)
    f.p("**Seulement si le conteneur ne marche pas** (étape D ou E). On fait alors E et F avec les commandes "
        "ci-dessous, **sans le recalage** (les étapes K, R et N sont reportées) : les boutons « Repérer » et « Y "
        "aller » de l'Atelier ne servent qu'à la navigation qu'il a lancée lui-même.")
    f.case("Dans T5, vérifie d'abord qu'**aucun conteneur ne tourne** sur le Jetson (sinon, deux ponts "
           "commanderaient le robot) :")
    f.cmd("T5", ["g1-jetson etat"])
    f.attendu("« aucun conteneur g1-jetson… ».")
    f.case("Dans T2 (avec `robot.sh`), la navigation à 0,2 m/s au plus :")
    f.cmd("T2", ["g1-guide navigation --lieu seance --etage rdc --vitesse-max 0.2"])
    f.case("Dans T5, le robot posé sur la croix, dans le sens de la flèche : le repérage en (0 ; 0 ; 0), puis son "
           "état.")
    f.cmd("T5", ['ros2 topic pub --once /reperage/demander std_msgs/msg/String "{data: \'{\\"id\\": \\"seance-3\\", '
                 '\\"x\\": 0, \\"y\\": 0, \\"theta\\": 0}\'}"',
                 "ros2 topic echo /reperage/etat --field data"])
    f.attendu("`\"etat\": \"repere\"`. Ctrl+C pour quitter.")
    f.case("Le trajet court (`essai_3m` est le nom interne de la salle « Essai à 2,5 m ») :")
    f.cmd("T5", ["g1-guide aller essai_3m"])
    f.attendu("le robot y va (**Ctrl+C n'arrête que l'affichage, pas le robot**). 15 s après l'arrivée, il revient "
              "seul sur la croix.")
    f.case("Pour arrêter le robot à tout moment (comme ARRÊT), dans T6 :")
    f.cmd("T6", ["g1-guide stop"])


def partie_rapport(f):
    f.titre("Après la séance : ce qu'il faut me rapporter", 1)
    f.p("Dis-moi **« séance 3 faite »**, avec :", apres=2, garder=True)
    f.numeros([
        "**la feuille remplie** : le fichier Word `Seance3_A_remplir.docx` enregistré dans `~/robot-g1/docs/releves/` "
        "(par exemple sous le nom `seance-3_resultats.docx`), ou `docs/releves/seance-3.md`, avec **les tableaux "
        "des mesures copiés tels quels** ;",
        "**le `.zip` de la boîte noire**, `docs/releves/seance-3_boite_noire.zip` (fin de séance), et les autres "
        "s'il y a eu plusieurs séances : avec lui, je revois chaque recalage, chaque trajet, les états du pont et "
        "du robot, et les journaux du conteneur ;",
        "**les mesures en course**, `docs/releves/seance-3_course.jsonl` ;",
        "s'il y en a : `seance-3_pilotage.log` (étape P), `seance-3_conteneur.log` et `seance-3_relances.log` ;",
        "**les messages d'erreur**, copiés mot pour mot ;",
        "ce que tu as vu aux **deux taches de la carte**, et une photo des mires au sol si tu peux.",
    ])
    f.p("Avec tes mesures, je réglerai avant le 18/12 :", avant=4, apres=2, garder=True)
    reglages = [
        "**le mode course** : le minimum du pont en course, ou la course refusée pour la démo si ses seuils sont "
        "trop hauts ;",
        "**la caméra de la tête** : sa hauteur, son avance et son inclinaison par défaut ;",
        "**le recalage** : la précision visée (6 cm aujourd'hui), la correction du repérage depuis la mire (gardée "
        "ou non), et une rotation finale aux points qui ont une mire si le robot arrive trop tourné ;",
        "**la carte** : les deux taches près de la croix et de « Essai à 2,5 m », si ce sont des traces du scan ;",
        "les conseils de « Vérifier le robot » et de `g1-jetson verifier` sur l'horloge du Jetson.",
    ]
    for i, texte in enumerate(reglages):          # la liste reste entière, sur une seule page
        q = f.puces([texte])
        if i < len(reglages) - 1:
            q.paragraph_format.keep_with_next = True


def partie_lexique(f):
    f.titre("Petit lexique", 1, saut=True)
    t = f.table([4.0, 13.0], marges=(25, 25, 100, 100))
    f.ligne(t, ("Mot", "Ce que ça veut dire ici"), entete=True, taille=9.5)
    for mot, sens in (
            ("Atelier", "notre logiciel : une page web lancée par `g1-atelier`, avec un ruban d'onglets (Scanner, "
                        "Placer, Naviguer, Piloter, Équipe) et, à droite de chaque ruban, le menu Avancé."),
            ("Mire (ArUco)", "une feuille A4 avec un grand carré noir et blanc, numérotée, que la caméra reconnaît "
                             "et dont elle mesure la distance et l'angle ; une par point, au sol ou au mur."),
            ("Recalage", "à l'arrivée à un point qui a une mire : le robot regarde la mire, corrige sa position sur "
                         "la carte, puis se replace à petits pas. « Recaler maintenant » le demande à la main."),
            ("Où s'arrête le robot ?", "deux réponses : « Le point garde sa place » (le point posé sur la carte) ; "
                                       "ou « Le robot s'arrête par rapport à la mire », à une distance choisie "
                                       "(0 m : sur la mire) : le point suit alors sa mire."),
            ("« Sans voir la mire »", "la fin d'un arrêt sur la mire : de trop près, la caméra ne la voit plus ; le "
                                      "robot finit donc les derniers 0,80 m sans la voir."),
            ("Caméra de la tête (RealSense)", "la caméra d'origine du robot, dans sa tête, inclinée vers le sol : "
                                              "c'est elle qui regarde les mires."),
            ("Mode course, marche normale", "deux allures du robot, choisies à la télécommande (course : mode 802 ; "
                                            "marche normale : 501). Le logiciel ne change jamais le mode."),
            ("Pastille du robot", "en haut à droite de l'Atelier : « à repérer », « Robot prêt, marche », « Robot "
                                  "prêt, course », « En course »."),
            ("Vérifier le robot (diagnostic)", "le bouton qui contrôle tout en quelques secondes (câble, réseau, "
                                               "services, mode, batterie, Jetson, caméras) et dit quoi faire ; "
                                               "`g1-diagnostic` dans un terminal."),
            ("Services de cartographie", "`lidar_driver` (le programme du LiDAR) et `unitree_slam` (la cartographie "
                                         "d'Unitree), à démarrer pour le repérage."),
            ("Boîte noire, séance", "l'enregistrement de toute la séance (actions, états, recalages, journaux), "
                                    "fermé par « Terminer la séance » ; `g1-seance exporter` en fait un `.zip`."),
            ("Démo d'accueil, borne", "le robot salue un visiteur, la borne (une page sur une tablette, un téléphone "
                                      "ou ce PC) propose les salles, le robot l'accompagne et revient ; un ARRÊT la "
                                      "met en pause."),
            ("Terminal", "la fenêtre où l'on tape des commandes (Ctrl+Alt+T ; Ctrl+Maj+T pour un nouvel onglet)."),
            ("ROS 2, nœud, sujet", "ROS 2 fait parler les programmes du robot entre eux ; un nœud est un de ces "
                                   "programmes ; un sujet (topic), un canal nommé, comme `/cmd_vel`."),
            ("Pont", "notre nœud `g1_bridge` : il transforme une vitesse demandée (`/cmd_vel`) en ordre de marche du "
                     "robot (commande 7105), et lit son mode (7001)."),
            ("Consigne, seuil, consignes brutes", "la consigne est la vitesse demandée ; le seuil, la plus petite "
                                                  "vitesse qui fait vraiment marcher le robot ; en consignes "
                                                  "brutes (étape M), le pont ne monte pas la consigne à son "
                                                  "minimum (0,2 m/s et 0,3 rad/s)."),
            ("Mode (fsm)", "l'état du robot lu par 7001 : 0 pas démarré, 1 amorti, 3 assis, 500 démarrage, 501 et "
                           "801 marche, 802 course."),
            ("m/s, rad/s, radian", "mètres par seconde, radians par seconde ; 1 radian ≈ 57,3° ; 90° = 1,5708 rad ; "
                                   "10° = 0,17 rad."),
            ("PC1, Jetson (PC2)", "les deux ordinateurs du robot : le PC1 d'Unitree (marche, équilibre : jamais "
                                  "touché) et le Jetson, où tourne notre conteneur."),
            ("Docker, image, conteneur", "Docker range un logiciel dans une « boîte » (le conteneur), fabriquée à "
                                         "partir d'un modèle (l'image `g1-jetson:arm64`) : rien n'est installé dans "
                                         "le Jetson. L'empreinte est le numéro qui identifie une image."),
            ("Repérage (relocalisation)", "le robot retrouve sa position sur la carte, à partir de la croix (le "
                                          "point principal, l'accueil : il y démarre et y revient) ; commande "
                                          "1804."),
            ("Nav2, guide", "Nav2 calcule le chemin et évite les obstacles ; le guide (notre nœud) reçoit « Y aller », "
                            "envoie Nav2 et ramène le robot à l'accueil."),
            ("Verrou, Débloquer", "l'ARRÊT pose un verrou qui interdit tout mouvement ; « Débloquer » l'enlève, sans "
                                  "jamais relancer un mouvement.")):
        f.ligne(t, (f"**{mot}**", sens), taille=9.5)
