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

## Dossier technique des outils et du code (15/12/2026, mis à jour deux fois le même jour)

`Atelier_G1_dossier_technique_outils_et_code.docx` : dossier technique (32 pages, 20 figures) qui explique, outil
par outil, comment le logiciel est fait : ROS 2, le réseau (DDS, câble ou Wi-Fi, débits), Gazebo, RViz, Nav2
(cartes de coût, carte vivante, MPPI, Collision Monitor), le LiDAR et le nuage de points, le pont de marche, puis
les mesures de la séance du 14/12 (premiers trajets autonomes). Il cite le code important (avec le nom des
fichiers) et ses courbes sont tracées à partir des enregistrements du robot. Il complète le rapport technique.

Mise à jour du 15/12 après-midi (30 → 32 pages, 19 → 20 figures), après les corrections du code du même jour
(`g1_nav/carte_vivante.py`, `guide.py`, `routeur.py`, `nav2_g1_reel.yaml` ; journal :
`~/robot-g1-donnees/capteurs_avant_carte/analyse/journal_15_12.md`) :

- **nouvelle section 6.5, « La carte vivante : le robot se fie à ses capteurs avant la carte »** (deux pages, 17 à
  19) : le blocage du 14/12 à 0,35 m d'un obstacle de la carte, la chaîne `map_server → /map → carte_vivante →
  /carte_vivante → carte de coût globale` (nouveau schéma `schemas/carte_vivante.dot`), les trois règles et leurs
  chiffres (**texte refait en fin d'après-midi, voir ci-dessous**), ce qui ne change pas (la carte de coût locale
  et le Collision Monitor ne lisent que le LiDAR), l'arrivée en deux temps, les couloirs oubliés, ce qui est
  vérifié et les limites ; les anciennes sections 6.5 et 6.6 deviennent 6.6 et 6.7 ;
- **phrases corrigées** : la couche statique lit `/carte_vivante` (tableau des couches, section 6.3), les
  couloirs marqués bloqués (6.2), l'état des défauts de la séance et « La suite » (9.3, 9.5) ; renvois ajoutés
  aux chapitres 4, 7 et 8, à la couverture, au chapitre 1 et aux annexes (commande, fichier, glossaire) ; les
  schémas `outils.dot` et `chaine_nuage.dot` montrent la carte vivante ;
- **ce que le document dit clairement** : rien de ces corrections n'a encore été essayé sur le vrai robot ;
- **vérifications de cette version-là** : validateur OOXML du skill docx (« All validations PASSED! ») ; dans le
  PDF de contrôle, les 54 titres de la table des matières sont à la page annoncée, les figures (1 à 20) et les
  tableaux (1 à 15) se suivent, tous les renvois « section » et « chapitre » tombent sur le bon titre ; les pages
  changées ont été regardées (aucune page presque vide).

Mise à jour du 15/12 en fin d'après-midi (toujours 32 pages et 20 figures), après la relecture du code : le
comportement de `carte_vivante` a changé, et la section 6.5 décrit maintenant le comportement final (référence :
l'en-tête de `ws/src/g1_nav/g1_nav/carte_vivante.py`) :

- **règle 1** (là où le robot se tient) : le disque de 0,40 m autour de la position actuelle du robot ; un mur ou
  un gros obstacle n'est ignoré que tant que le robot est là, seules les petites taches (100 cases au plus) le
  restent 20 s après son passage ; **règle 2** (là où le LiDAR voit le sol) : **désactivée par défaut**, avec un
  encadré qui dit pourquoi (dans `/points`, un objet bas de 10 à 20 cm est indiscernable du sol, et ni la carte
  de coût locale ni le Collision Monitor ne le voient : la carte du lieu est la seule protection) ; **règle 3**
  (autour des points placés) : pas de disque à moins de 0,25 m d'un mur ou d'un gros obstacle ;
- le nœud corrige 2 fois par seconde au plus, il est relancé par `ros2 launch` s'il s'arrête, il oublie ses
  corrections quand le repérage saute ou est retrouvé, et son état (`/carte_vivante/etat`) est décrit champ par
  champ ;
- **la limite dite clairement** : règle 2 désactivée, une fausse tache de la carte loin du robot reste un obstacle
  pour le calcul du chemin ; ce qui est corrigé, c'est le refus de calculer un chemin parce que le robot ou un
  point placé est près d'un obstacle de la carte ; rien n'a encore été essayé sur le vrai robot ;
- **le tableau « ce qui est vérifié »** ne donne plus aucun nombre de tests ni de liste de critères : il renvoie
  au journal de l'Atelier (`docs/journal-atelier.md`, entrée du 15/12/2026) pour les scénarios de bout en bout
  rejoués après la correction ; l'essai en simulation sur la carte abîmée exprès a été refait avec la version
  finale (aucun refus de Nav2, arrivée à 0,20 m du point et 5° de la flèche) ;
- **schémas** : `carte_vivante.dot` (la position du robot entre dans le nœud ; la flèche « le sol vu » est en
  pointillés, « règle 2, désactivée par défaut »), `chaine_nuage.dot` (même flèche en pointillés) et `outils.dot`
  (« la carte donnée au calcul du chemin ») ;
- **phrases corrigées ailleurs** : l'encadré de la section 6.4 (« Le LiDAR ajoute des obstacles, il n'en efface
  aucun » : c'est toujours vrai par défaut), les chapitres 4 et 7 (le sol ramené au sol cache aussi les objets
  bas), le chapitre 10 (commande, fichier, glossaire), et `docs/jetson.md` ;
- **vérifications de cette version** : le `.docx` s'ouvre avec python-docx et la section 6.5 contient le nouveau
  texte (25 phrases cherchées, toutes trouvées ; plus de « douze scénarios » ni de phrase qui dise que le LiDAR
  écarte les taches par défaut) ; validateur OOXML du skill docx (« All validations PASSED! ») ; PDF de contrôle
  de 32 pages ; les pages 3, 17 à 20 et 24 ont été regardées (les trois schémas refaits, aucun tableau coupé,
  aucune page presque vide). Les renvois « section » et « chapitre » n'ont pas été recontrôlés un par un (aucun
  titre n'a changé) ; les tests et les essais cités dans le tableau n'ont pas été relancés pour ce document.

Sources dans `sources/dossier_technique/` (la référence) ; dossier de travail et PDF de contrôle :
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

Pour une simple correction du texte (`contenu/`) ou d'un schéma (`schemas/*.dot`), comme le 15/12 après-midi : on
modifie les sources ici, on les recopie dans le dossier de travail, on ne relance que la dernière commande, puis
on recopie le `.docx` ici (le générateur écrit le `.docx` à côté de lui, dans le dossier de travail) :

```bash
rsync -a --exclude __pycache__ ~/robot-g1/docs/word/sources/dossier_technique/ ~/robot-g1-donnees/dossier_technique/
cd ~/robot-g1-donnees/dossier_technique && ~/robot-g1-donnees/venv-docx/bin/python generer.py --images
cp ~/robot-g1-donnees/dossier_technique/Atelier_G1_dossier_technique_outils_et_code.docx ~/robot-g1/docs/word/
```

Mise à jour du 15/12 au soir (contrôleur allégé) : section 6.6 (`batch_size` 1 000 au lieu de 2 000, encadré « Mesuré
le 14/12 : le Jetson peinait à suivre ; allégé le 15/12 »), limites de la section 6.5, tableau 15 et section 9.5.
Toujours 32 pages ; les pages 19, 20 et 30 du PDF de contrôle ont été regardées.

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

Mise à jour du 15/12 au soir : le contrôleur MPPI essaie 1 000 trajectoires par calcul au lieu de 2 000 (chapitre 8,
tableau des éléments de Nav2) ; les chiffres du dépôt sont recalculés par le générateur (141 commits, 796 fonctions
de test des paquets ROS 2). 53 pages.
