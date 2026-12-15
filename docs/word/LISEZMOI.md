# Documents Word de l'Atelier G1

| Fichier | Contenu | Pages |
|---|---|---|
| `Seance3_A_faire.docx` | Séance robot n° 3 (les mires, le recalage, le mode course ; dernière séance avant la démo du 18/12) : ce qu'il faut faire, pas à pas (la veille, le matin, les étapes A à V, commandes exactes, cases à cocher, dépannage, lexique), avec l'avancement du projet au 13/12 | 28 |
| `Seance3_A_remplir.docx` | Séance robot n° 3 : feuille de résultats à remplir (mêmes lignes que `docs/releves/seance-3.md`, seuils en mode course, caméra de la tête, tableau des recalages, messages d'erreur, notes) | 16 |
| `Seance2_A_faire.docx` | Séance robot n° 2 : ce qu'il faut faire (préparation, étapes, commandes, cases à cocher), avec l'avancement du projet | 26 |
| `Seance2_A_remplir.docx` | Séance robot n° 2 : feuille de résultats à remplir (mêmes lignes que `docs/releves/seance-2.md`, mesures des seuils, voix, notes) | 14 |
| `Atelier_G1_documentation_logiciel.docx` | Document complet sur le logiciel : technologies, code, sécurité, construction, revues et recettes des vagues 5 et 6, interface (vague 5) et chapitre de la vague 6, avec leurs captures | 82 |

**Fiches de la séance n° 3 : vague 7, nuit du 13 au 14/12/2026**, après la recette (48 / 48) ; agent Documents.
Les deux fiches `Seance3_…` sont nouvelles. Celles de la séance n° 2 et le document du logiciel ne sont pas refaits
(le document du logiciel décrit les vagues 5 et 6 ; pour les mires, le recalage et la nouvelle interface, voir le
rapport technique, à la fin de ce fichier).

- **la fiche « à faire »** (28 pages) suit `docs/tutoriel-seance-3.md`, écrit la même nuit : où en est le projet ; ce
  qu'on sait depuis le 27/10, le 10/11 et le 19/11, ce que la vague 7 a ajouté, le but de la séance ; les 9 règles
  d'or ; **la veille** (charger, remettre le pilote NVIDIA, la répétition `tests_e2e/tout.sh 16 19 20 36 45 46 47 48`,
  l'image du Jetson, les trois mires du lieu « Séance robot » à placer dans l'Atelier, à imprimer à 100 % et à mesurer
  à la règle) ; **le matin** (la croix, la place libre, les deux taches de la carte à regarder, poser les mires au
  mètre ruban) ; **la séance**, 13 étapes, 2 h 50 sans les deux options : A (brancher, « Vérifier le robot », ouvrir la
  séance), D (`g1-jetson envoyer` : les images refaites le 13/12), M (les seuils en mode course, pont en consignes
  brutes, au portique), C (la sécurité du pont, en course puis en marche normale), P (une danse refusée en course, en
  option), T (la caméra de la tête au mètre ruban, « Réglages du robot »), E (le repérage, la caméra de la tête), F (le
  premier trajet, à 0,2 m/s), K (le premier recalage, à la main, sur la croix), R (le recalage à l'arrivée : à 1 m de
  la mire, sur la mire, ARRÊT pendant un recalage, une mire cachée), N (plusieurs points à la suite, un trajet en
  course), V (la démo d'accueil complète, en option), Fin ; « Si ça ne marche pas » (32 lignes et le plan B au câble) ;
  ce qu'il faut me rapporter ; un lexique de 23 mots ;
- **la feuille « à remplir »** (16 pages) a les lignes de `docs/releves/seance-3.md` (B0 à B3, A1 à A3, D1, D2, M0 à
  M5, C1, C4 à C6, P1, P2, T1 à T3, E1 à E4, F1 à F5, K1 à K5, R1 à R7, N1 à N3, V1 à V3, Fin, Z1, Z2), les tableaux
  des mesures (les trois mires, les lignes de « Vérifier le robot », les seuils en course, la caméra de la tête, la
  précision du repérage, la rotation finale, les réglages lus sur la mire), **le tableau des recalages** (une ligne
  par recalage des étapes K, R et N), les messages d'erreur et les notes ;
- **l'avancement du projet** est recalculé avec les mêmes poids que le 31/10 et le 10/11 : **environ 63 %** du travail
  pour 92 % du temps (jour 54 sur 59) ; le logiciel est fait et vérifié sans robot, c'est le travail avec le vrai
  robot qui est en retard (aucun repérage ni trajet sur le vrai G1 à ce jour) ;
- **les images** : deux schémas Graphviz (qui parle à qui ; le sol vu de dessus avec la croix, la flèche et les trois
  mires) et trois morceaux de captures de la **nouvelle** interface (le panneau « Mire ArUco » avec une feuille de
  mire, la fenêtre « Réglages du robot », la fenêtre « Recalage sur les mires ») : captures de la recette et du
  rapport technique, prises sur le lieu d'essai « Lycée démo » (les légendes le disent) ; aucune capture de l'ancienne
  interface ;
- **vérifications** : les commandes sont celles du tutoriel (comparées par un script, commentaires retirés : sur les
  68 lignes des blocs du tutoriel, 62 sont dans la fiche à l'identique ; les 6 autres sont un exemple d'affichage,
  résumé en une phrase, et les deux `ros2 param set /guide …`, où la fiche écrit D et T à la place des valeurs à
  calculer), elles-mêmes vérifiées dans le dépôt et essayées contre le faux G1 ; les deux fichiers passent le validateur OOXML du skill docx (« All validations
  PASSED! ») ; **chaque page** du PDF de contrôle a été regardée (planches de 6 pages) et la mise en page corrigée
  (aucun tableau coupé dans la feuille à remplir, aucune page presque vide, le lexique sur une page) ;
- **ce que ces fiches ne peuvent pas garantir** : elles sont écrites sans le robot. Rien de la vague 7 n'a tourné sur
  le vrai G1, sauf la caméra de la tête et une mire le 19/11 : les durées et les « Attendu » viennent de la
  simulation. En cas d'écart entre la fiche et le tutoriel, suivre le tutoriel.

Sources des fiches de la séance n° 3 : `sources/fiches/generer_fiches_seance3.py` (à lancer),
`seance3_commun.py` (schémas, avancement), `seance3_a_faire.py`, `seance3_a_remplir.py`, `images_seance3.py`
(découpe des captures, avec Pillow), `schemas_seance3/`, `rendu/rendre_seance3.sh` et `rendu/planches.py` ; la mise en
page vient de `generer_fiches.py` (le générateur de la séance n° 2, importé tel quel, non modifié). Dossier de
travail : `~/robot-g1-donnees/vague7/travail/documents/fiches/` (les captures sont lues dans
`~/robot-g1-donnees/vague7/captures/` et `~/robot-g1-donnees/rapport_technique/captures/`, hors du dépôt). Pour les
refaire, puis recopier les deux `.docx` ici :

```bash
~/robot-g1/.venv-projet/bin/python ~/robot-g1-donnees/vague7/travail/documents/fiches/images_seance3.py
~/robot-g1-donnees/vague7/travail/documents/fiches/rendu/rendre_seance3.sh
~/robot-g1/.venv-projet/bin/python ~/robot-g1-donnees/vague7/travail/documents/fiches/rendu/planches.py Seance3_A_faire Seance3_A_remplir
cp ~/robot-g1-donnees/vague7/travail/documents/fiches/Seance3_A_*.docx ~/robot-g1/docs/word/
```

**Version de la vague 6, du 10/11/2026**, après la recette (42 / 42, 2 885 tests réussis, 0 échec) ; agent Documents :

- **la fiche « à faire »** suit `docs/tutoriel-seance-2.md` mis à jour le même jour : « Vérifier le robot » remplace les
  vérifications à la main (`g1-etat`, la liste de l'accueil, les services dans l'appli, le premier `g1-jetson verifier`)
  et démarre les services de cartographie (l'appli en secours) ; l'Atelier est lancé une seule fois, à l'étape A
  (`G1_VITESSE_MAX=0.2 G1_PILOTAGE_URL=http://192.168.123.164:8010 g1-atelier`, `--hote 0.0.0.0` en variante pour la
  borne sur un téléphone), et la séance de la boîte noire s'ouvre avec l'espace ; « Naviguer › Arrêter » garde tout seul
  le journal du conteneur (la commande à la main reste en secours ; seul le journal du pilotage, étape P, se garde à la
  main) ; nouvelle étape V en option (la voix à 20 %, puis de 10 en 10, enregistrée avant la démo ; la démo avec la
  borne, une visite, puis la pause sur ARRÊT) ; fin : « Terminer la séance », le rapport, `g1-seance liste` et
  `exporter` ; veille : 12 critères (37, 38, 40, 42 en plus) et la place libre ; dépannage, lexique et « à me
  rapporter » à jour ; l'avancement est recalculé (environ 55 %, jour 21 sur 59) ;
- **la feuille « à remplir »** a les lignes A1 à A3, P5, V1 (avec un tableau volume par volume), V2, Fin, Z1 et Z2,
  les heures de début des étapes et les services de cartographie démarrés par « Vérifier le robot » ;
- **le document du logiciel** a un chapitre 12 nouveau, « Diagnostic, boîte noire et démo d'accueil (vague 6) », avec
  3 schémas et les 8 captures de la recette (`~/robot-g1-donnees/vague6/captures/`) ; les anciens chapitres 12 à 15
  deviennent 13 à 16 ; tout le reste est mis à jour (chiffres, avancement, technologies, arborescence, pièces du code,
  sécurité, construction, tests et 42 critères, onze recettes, glossaire, annexes des commandes, routes, sujets,
  réglages, variables et ordres du robot) ; la table des matières tient sur deux pages ;
- les trois fichiers sont vérifiés par le validateur OOXML du skill docx (« All validations PASSED! ») ; les pages
  changées ont été relues dans le PDF de contrôle (mise en page corrigée : tableau de l'avancement, table des matières,
  schéma d'ensemble moins large, figures du chapitre 12 sans pages à moitié vides).

**Version finale de la vague 5, du 01/11/2026**, après la recette (36 / 36, 2 281 tests réussis, 0 échec) :

- le document du logiciel donne les chiffres finals (chapitres 10 et 12 : suites de tests et leurs durées,
  durée de chacun des 36 critères, commits 5bb9e95 → 31c4350), la revue (30 défauts, dont 4 graves : 28
  corrigés, 2 écartés avec leur raison) et la recette ; le chapitre 11 décrit l'interface d'après les 9
  captures finales (`~/robot-g1-donnees/vague5/captures/`), vérifiée dans le code ;
- la fiche « à faire » suit la version actuelle de `docs/tutoriel-seance-2.md` (plafonds de l'étape M, C4,
  Échap, journaux complets `seance-2_navigation.log`, `seance-2_pilotage.log` et `seance-2_conteneur.log`,
  E3 par `/reperage/etat`, « Correction des distances », groupe video en nombre, message de `carte-unitree`,
  `g1-jetson arreter` avant `docker rmi`) et ce que la recette a changé (durée de la répétition, image du
  Jetson à jour, avertissement de la salle « 3 » de `seance`, pastille « À repérer », couleurs des cadres de
  la caméra).

**Fiches de la séance 2 refaites le 01/11 au soir, après la correction du verrou** (section 12.15 du plan) :
à F3, « Débloquer » ne relance plus l'ancien trajet du guide ; la précaution de la touche Échap avant
« Débloquer » n'est plus utile et a été retirée ; F3 dit maintenant ce qu'on doit voir (trajet annulé, « Y aller »
grisé pendant le blocage, rien ne bouge au « Débloquer »). Le document du logiciel n'avait pas été refait (il l'est
ensuite, ci-dessous).

**Refaits dans la nuit du 01 au 02/11, après la relecture de la correction du verrou** (section 12.15 du plan) :

- la fiche « à faire » : la touche Échap envoie l'ARRÊT pendant l'attente du retour automatique, même avec un
  menu ouvert (règle d'or 5, F2) ; à C4, un pont relancé suit tout ordre frais ; à F3, il faut refaire
  « Y aller » après « Débloquer », et un robot qui repartirait seul arrête la séance ; à P3, le joystick tenu
  pendant une assise ou un amortissement ne relance pas le robot à la remise en marche ; la répétition de la
  veille dure environ 12 min (22 pages ; la feuille à remplir ne change pas : son fichier n'est pas recopié) ;
- le document du logiciel : chapitre 9 (la barrière « Aucune reprise seule », la correction du verrou et sa
  relecture, ce qui reste à surveiller), chapitre 10 (chronologie, la correction du verrou, un problème de
  plus) et annexe C (le guide et le pilotage écoutent le verrou) ; refait : 66 pages (64 avant), la table des
  matières tient toujours sur deux pages ;
- `docs/tutoriel-seance-2.md` a repris les précautions que la fiche avait en plus (ci-dessous) : la fiche et
  le tutoriel disent maintenant la même chose.

**Relus le 01/11 au soir** (relecture critique : chaque affirmation confrontée au dépôt, toutes les pages lues) :

- la fiche « à faire » ajoute des précautions au tutoriel, et dit de la suivre en cas d'écart : à C5,
  Ctrl+C de la marche de 10 s ; le journal gardé avant chaque arrêt du conteneur (`seance-2_relances.log` pour
  un arrêt en cours de route) ; au plan B, vérifier d'abord qu'aucun conteneur ne tourne (un seul pont), et le
  retour automatique annoncé ; la confirmation « Lancer sur le robot » ; le diagnostic de `g1-etat` ;
- le document du logiciel corrige la marge du critère 25 (limite de 300 s, pas 180), la procédure pour tout
  retirer du Jetson (`g1-jetson arreter` d'abord), ce qui n'est pas dans Git (`third_party/`, FAST-LIO2, pilote
  du LiDAR), les schémas du repérage et du pilotage, et le nombre de lignes de code (sans les générateurs de ces
  documents).

Le nombre de pages est celui du PDF de contrôle (LibreOffice, Lato à la place de Calibri) : dans Word, il peut
y en avoir une ou deux de moins. À l'ouverture du document du logiciel, Word propose de mettre à jour les
champs : répondre **Oui** (table des matières et numéros de page).

Les documents sont produits par des scripts Python (python-docx) : `sources/` (générateurs, contenu, schémas
Graphviz, polices et scripts du rendu de contrôle ; mode d'emploi et points incertains dans
`sources/logiciel/NOTES.md`). Ils se régénèrent depuis `~/robot-g1-donnees/vague5/documents/` (dossier de
travail, avec le venv `~/robot-g1-donnees/venv-docx` ; les captures sont lues dans `~/robot-g1-donnees/vague5/captures/`
et `~/robot-g1-donnees/vague6/captures/`) :

```bash
~/robot-g1-donnees/venv-docx/bin/python ~/robot-g1-donnees/vague5/documents/logiciel/generer.py --images
~/robot-g1-donnees/vague5/documents/fiches/rendu/rendre.sh
```

## Dossier technique des outils et du code (15/12/2026)

`Atelier_G1_dossier_technique_outils_et_code.docx` : dossier technique (30 pages, 19 figures) qui explique, outil
par outil, comment le logiciel est fait : ROS 2, le réseau (DDS, câble ou Wi-Fi, débits), Gazebo, RViz, Nav2
(cartes de coût, MPPI, Collision Monitor), le LiDAR et le nuage de points, le pont de marche, puis les mesures de
la séance du 14/12 (premiers trajets autonomes). Il cite le code important (avec le nom des fichiers) et ses
courbes sont tracées à partir des enregistrements du robot. Il complète le rapport technique.

Sources dans `sources/dossier_technique/` ; dossier de travail et PDF de contrôle :
`~/robot-g1-donnees/dossier_technique/`. Regénérer, depuis ce dossier de travail :

```bash
~/robot-g1/.venv-projet/bin/python extraire.py          # séries tirées des boîtes noires → travail/seance3.npz
~/robot-g1/.venv-projet/bin/python figures_dossier.py   # les courbes (figures/)
rviz/capturer_simulation.sh rviz ; rviz/capturer_simulation.sh gazebo    # captures de RViz et de Gazebo
~/robot-g1-donnees/venv-docx/bin/python generer.py --images
```

- `extraire.py` lit les boîtes noires `journaux/seances/2026-12-14_13h27` et `_14h17` (hors Git) ; le résultat,
  `travail/seance3.npz`, est dans les sources. Deux figures lisent aussi l'échantillon du LiDAR et les cartes
  d'avant et d'après nettoyage, gardés dans `~/robot-g1-donnees/seance3/`.
- Les captures de RViz utilisent les configurations du dépôt, `outils/rviz/navigation.rviz` (vue d'ensemble) et
  `navigation_de_pres.rviz` (vue qui suit le robot) ; les fenêtres sont prises avec `xwd`, dans une simulation à
  part (domaine ROS 170, port 8170).
- `controle/fonts.conf` remplace Calibri par Lato pour le PDF de contrôle (ce PC n'a pas Calibri).

## Rapport technique (12/12/2026, mis à jour les 13, 14 et 15/12/2026)

`Atelier_G1_rapport_technique.docx` : rapport technique du logiciel pour le rapport de projet (53 pages,
52 figures) : technologies, services d'Unitree, scan 3D, placement des points, Gazebo, Nav2, pont et
sécurité, mires ArUco et recalage, accueil, outils de séance, validation. Sources dans
`sources/rapport_technique/` ; dossier de travail et PDF de contrôle : `~/robot-g1-donnees/rapport_technique/`.
Regénérer : `~/robot-g1/.venv-projet/bin/python figures.py` puis
`~/robot-g1-donnees/venv-docx/bin/python generer.py` depuis `~/robot-g1-donnees/rapport_technique/`.

Mise à jour du 13/12 : nouvelle interface (section 1.3 « L'interface », les 35 captures d'écran refaites en
1600 × 900, thème clair), mires et recalage après les revues (chapitre 10 : seuils 0,9 m et 25°, petits pas
surveillés par Nav2, « Annuler », vue incohérente, fenêtre « Réglages du robot », mesures du 13/12),
revues et corrections (section 13.2). Les captures sont dans `~/robot-g1-donnees/rapport_technique/captures/`
(fichiers `v2_…`), hors du dépôt comme avant ; les scripts qui les reprennent, dans un Atelier à part
(port 8170, domaine ROS 170), sont dans `~/robot-g1-donnees/rapport_technique/v2/scripts/` (`env.sh`,
`captures_a.py`, `captures_b.py`, `captures_c.py`).

Mise à jour du 14/12 : la section 13.2 donne le résultat de la recette de la vague 7 (48 critères sur 48,
2 326 tests de l'Atelier réussis sur le code final, 31 défauts des revues et 5 de la recette corrigés).

Mise à jour du 15/12 : la séance du 14/12 est ajoutée aux essais sur le robot (premiers trajets autonomes), et une
phrase inexacte est corrigée : l'arrêt du robot « pont coupé » n'a pas été essayé le 10/11 ; ce jour-là, on a
mesuré qu'il s'arrête 1,5 à 2 s après le dernier ordre (chapitres 9 et 13). Le rapport fait 53 pages.
