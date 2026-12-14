# Séance robot n° 3 : les mires, le recalage et le mode course (avant la démo du 18/12/2026)

Ce tutoriel suit toute la journée, dans l'ordre :

1. la veille au soir ;
2. le matin, avant d'allumer le robot ;
3. la séance elle-même, en dix étapes (A, D, M, C, T, E, F, K, R, N), plus deux options (P : une danse
   refusée en course ; V : la démo d'accueil complète) et la fin ;
4. quoi faire si ça ne marche pas ;
5. ce qu'il faut me rapporter.

Il a été écrit le 13/12/2026, après la vague 7, **sans robot**. Les commandes ont été essayées contre le
faux G1, dans Gazebo : les mesures en mode course, puis tout le déroulé du recalage sur une **copie** de
ton lieu « Séance robot » (ton lieu n'a pas été touché). Rien de la vague 7 n'a encore tourné sur le vrai
G1, sauf `g1-camera-tete` et `g1-mire` le 19/11. La liste des points à vérifier est dans les sections
14.10 et 14.14 du plan. La feuille de résultats est prête : `docs/releves/seance-3.md` (ou la fiche Word
`docs/word/Seance3_A_remplir.docx`).

**Ce qu'on sait déjà** (27/10, 10/11 et 19/11) :

- le scan marche ; la carte du 27/10, retraitée le 31/10, a son origine sur la croix ;
- le 10/11 (30 min : étapes A et M seulement), les **seuils en marche normale** (mode 501) : en avant
  0,12 m/s ; de côté 0,12 m/s ; en rotation 0,15 à 0,20 rad/s, franche à 0,30. Le seuil vaut pour chaque
  axe. Après le dernier ordre, le robot met 1,5 à 2 s et 11 à 22 cm à s'arrêter (0,4 s en rotation) ;
- le 10/11, **aucun repérage et aucun trajet** n'ont été faits : la sécurité du pont (C4, C5), le
  repérage (E) et le premier trajet (F) sont donc dans cette séance ;
- l'horloge du Jetson retarde d'environ 50 s sur celle du PC, mais elle est d'accord avec le PC1 du
  robot : **on ne la touche pas** (voir l'étape A) ;
- la clé SSH et Docker sans `sudo` sont faits sur le Jetson ;
- le 19/11, la caméra de la tête (RealSense) : 10 images par seconde ; une mire vue à 0,68 m.

**Ce que la vague 7 a ajouté** (section 14 du plan) :

- **les mires** : une feuille A4 par point (un grand marqueur ArUco), posée au sol ou collée au mur ;
- **le recalage** : à chaque arrivée à un point qui a une mire, le robot la regarde avec la caméra de sa
  tête, corrige sa position sur la carte, puis se replace **à petits pas** (1,5 m au plus en tout, 90 s
  au plus). Une mire pas vue : rien ne bouge et la visite continue. La mire est un plus, jamais une
  condition ;
- **le mode course** : le pont l'accepte (le robot navigue en marche normale comme en course). Le mode se
  choisit **à la télécommande** : aucun logiciel ne le change. Les seuils en course sont inconnus : on
  les mesure aujourd'hui ;
- **la caméra de la tête démarre avec la navigation**, et le recalage tourne **sur le PC** : le câble
  reste branché pendant les trajets ;
- **l'interface a été refaite** : mêmes boutons, nouvelle allure. Le menu **Avancé** est à droite de
  chaque ruban (une roue dentée) ;
- **les images du Jetson ont été refaites le 13/12** : il faut les envoyer avant tout (étape D).

**But de la séance**, dans l'ordre :

- envoyer les nouvelles images au Jetson (D) ;
- **mesurer les seuils en mode course**, au portique (M) ;
- la sécurité du pont, en course puis en marche normale (C) ;
- régler **la caméra de la tête** au mètre ruban (T) ;
- le repérage (E) et **le premier trajet** (F), jamais faits sur le vrai robot ;
- le **premier recalage**, à la main, sur la croix (K) ;
- le **recalage à l'arrivée** : à 1 m de la mire, puis sur la mire (0 m), et un **ARRÊT pendant un
  recalage** (R) ;
- **enchaîner plusieurs points**, puis un trajet en course (N) ;
- la **démo d'accueil complète**, si le temps le permet (V).

**Durée :** environ 2 h 50 avec le robot (3 h 20 avec P et V), plus 1 h la veille et 30 min le matin.
Si le temps manque, on garde l'ordre et on saute P, puis N3, puis V. Le cœur de la séance : D, M, C, E,
F, K et R.

**La batterie :** le 10/11, elle a perdu 16 points en 30 min. Pars à 100 %, regarde-la à chaque
« Vérifier le robot », et recharge (ou change de batterie) sous 30 %.

**Ce qui ne change pas dans le robot :** comme aux séances n° 1 et n° 2. Le PC1 d'Unitree n'est jamais
touché ; sur le Jetson, seulement notre image Docker (environ 2 Go) et le dossier `~/robot-g1` ; rien
n'est installé dans Ubuntu, ROS ou les programmes d'Unitree ; notre conteneur ne redémarre jamais tout
seul. Pour tout retirer : d'abord `g1-jetson arreter`, puis
`ssh unitree@192.168.123.164 'docker rmi g1-jetson:arm64; rm -rf ~/robot-g1'`.

---

## Les règles d'or : à lire avant tout

1. **Deux personnes.**
   - La première tient la **télécommande officielle pendant toute la séance**. C'est l'arrêt
     d'urgence : en cas de doute, mode amortissement.
   - La seconde est au PC.
2. **Aucune simulation sur le PC pendant que le robot est branché** (même canal ROS, domaine 0). Le
   matin, **redémarre le PC**.
3. **`source ~/robot-g1/setup/robot.sh` dans CHAQUE terminal** qui parle au robot. Il doit dire
   « le robot répond ».
4. **Vitesses :** 0,2 m/s au plus pour la navigation (`G1_VITESSE_MAX=0.2`). Les mesures de l'étape M
   montent jusqu'à 0,3 m/s et 0,5 rad/s, 2 s chacune, **au portique seulement**.
5. **Le bouton ARRÊT de l'Atelier** (ou la touche **Échap**) arrête le guide, le recalage et le
   pilotage, et bloque le robot. **Il ne remplace pas la télécommande.**
6. **Pendant un recalage, le robot bouge tout seul, à petits pas** : personne devant lui, personne
   entre lui et la mire. Pendant un trajet, **personne à moins d'un mètre du robot** : à moins de
   40 cm, la surveillance des obstacles l'arrête.
7. **Le mode du robot** (marche normale, course) se choisit **à la télécommande, robot à l'arrêt**.
   **Danses :** jamais en course, jamais 401, 402 ni 403, et d'abord au portique, robot tenu.
8. **On note tout** dans `docs/releves/seance-3.md`. Un point qui échoue : on note ce qu'on a vu, puis
   on passe au suivant s'il n'y a pas de danger. La boîte noire enregistre aussi tout de son côté, mais
   ce que tu mesures au mètre ruban n'est que dans la feuille.
9. **L'Atelier reste ouvert toute la journée** (T1, lancé à l'étape A), et **le câble reste branché** :
   le recalage tourne sur le PC. Fermer l'Atelier (Ctrl+C) termine la séance de la boîte noire.

**On arrête la séance** (télécommande, puis amortissement) si l'une de ces choses arrive :

- la télécommande ne reprend pas la main pendant que notre pont envoie des ordres ;
- le robot ne s'arrête pas tout seul quand on coupe le pont ;
- le robot repart seul après un ARRÊT ou après « Débloquer » ;
- un mouvement part sans qu'on l'ait demandé. Les petits pas d'un recalage à l'arrivée sont demandés
  (réglage « Se recaler à chaque arrivée à un point qui a une mire ») : ce n'est pas un mouvement
  imprévu.

---

## 1. La veille au soir (environ 1 h)

### 1.1 Charger et préparer

- [ ] la batterie du robot (100 %), la télécommande, le PC (et son chargeur), le téléphone avec l'appli
  Unitree Explore ;
- [ ] le portique avec la sangle, le câble Ethernet (5 m ou plus), du ruban adhésif, **un mètre ruban
  de 5 m au moins**, une règle de 30 cm, et un fil à plomb (une ficelle avec un poids suffit) ;
- [ ] **une imprimante A4** et 4 feuilles blanches (3 mires, et une feuille pour cacher une mire à
  l'étape R5) ;
- [ ] la même zone que le 27/10 : **la croix du point principal au même endroit**, avec sa flèche.

### 1.2 Le pilote de la carte graphique (5 min, une seule fois)

Depuis la mise à jour d'Ubuntu du 13/12, le pilote NVIDIA ne se charge plus. Tout marche sans lui (la
détection des visiteurs est seulement plus lente), mais autant le remettre :

```bash
nvidia-smi          # s'il affiche un tableau avec la carte : rien à faire
```

S'il répond « couldn't communicate with the NVIDIA driver » :

```bash
sudo apt update && sudo apt install linux-modules-nvidia-580-open-generic-hwe-22.04
sudo reboot
```

Après le redémarrage, `nvidia-smi` doit afficher le tableau.

### 1.3 Sur le PC : vérifier le logiciel (40 min, pendant que tu prépares le reste)

Ouvre un terminal (Ctrl+Alt+T) et tape les commandes une par une.

```bash
cd ~/robot-g1

# 1) Arrêter tout ce qui tourne encore. Attendu : aucune ligne
pgrep -af "ign gazebo|ros2 launch|uvicorn"

# 2) Vérifier, en répétition : le conteneur, le trajet par le pont, la sécurité, l'ARRÊT, le
#    recalage, sa sécurité, le mode course et la caméra de la tête (35 à 40 min).
#    Attendu à la fin : « 8 / 8 »
tests_e2e/tout.sh 16 19 20 36 45 46 47 48

# 3) L'image du Jetson. Déjà à jour (« même empreinte ») : quelques secondes ; sinon, 5 à 10 min.
g1-jetson construire

# 4) Voir à blanc ce que fera l'envoi au Jetson (rien n'est envoyé)
G1_SLAM_FAUX=1 g1-jetson envoyer --dry-run

# 5) De la place pour la boîte noire : au moins 5 Go libres (colonne « Dispo »)
df -h ~
```

Si `tout.sh` n'affiche pas « 8 / 8 », envoie-moi la fin de l'affichage avant la séance.

### 1.4 Les points et les mires du lieu « Séance robot » (20 min)

On prépare **trois mires au sol**, sur la ligne de la flèche, pour essayer les trois façons de s'arrêter :

| Point | Mire | Où s'arrête le robot | Où poser la feuille (centre du carré noir) |
|---|---|---|---|
| Accueil | n° 0 | « Le point garde sa place » : le robot revient sur la croix | 0,80 m devant la croix, flèche dans le sens de la flèche du sol |
| Essai à 2,5 m | n° 1 | « Le robot s'arrête par rapport à la mire », à **1,00 m**, face à elle | 3,30 m devant la croix, flèche dans le même sens |
| 1 | n° 2 | « Le robot s'arrête par rapport à la mire », à **0 m** : il se pose **sur la mire** | 4,55 m devant la croix et 5 cm à droite, flèche **vers la croix** |

Tu peux prendre d'autres points : l'important est d'avoir une mire où le point garde sa place, une mire
liée à 1 m et une mire liée à 0 m.

1. Lance l'Atelier, sans robot :

   ```bash
   g1-atelier
   ```

   Sur l'accueil : carte **Robot réel**, coche **Répétition sans robot (faux G1)**, lieu **« Séance
   robot »**, puis **Ouvrir**. (Un badge « Séance » peut apparaître : sans importance ce soir.)
2. Ruban **Placer**. **Relier les points** : bouton **Relier**, puis clique sur le point « Essai à
   2,5 m », puis sur « 1 » : un couloir est tracé (un clic dans le vide, ou Échap, pour finir).
   **Enregistrer** (Ctrl+S). Laisse « 2 » et « 3 » pour aujourd'hui : sur la carte, des tables sont
   entre « 1 » et « 2 » (un couloir tout droit est refusé : « il traverse un obstacle de la carte »),
   et il ne reste qu'une allée de moins d'un mètre pour y aller ; « 3 » est à 28 cm d'un obstacle.
3. **La mire de l'accueil** : clique sur le point **Accueil** (dans l'arbre, à gauche), puis sur **Mire
   ArUco** (ruban Placer). La mire est ajoutée : numéro 0, au sol, à 0,80 m devant le point. (Le
   bouton **Ajouter une mire**, dans le panneau du point, fait la même chose.) Dans le panneau, bloc
   « Mire ArUco », laisse **« Le point garde sa place »**. **Enregistrer**.
4. **La mire de « Essai à 2,5 m »** : même geste (numéro 1). Sous « Où s'arrête le robot ? », choisis
   **« Le robot s'arrête par rapport à la mire »**, **Distance** : 1 m, **Sens** : « face à la
   mire ». **Enregistrer**. Le point recule à 2,30 m de la croix : c'est normal, il suit sa mire (elle
   reste à 3,30 m).
5. **La mire de « 1 »** : même geste (numéro 2), **« Le robot s'arrête par rapport à la mire »**,
   **Distance** : 0. **Enregistrer**. La navigation amènera le robot à 0,80 m de la mire, puis le
   recalage finira sur la mire sans la voir (« Sans voir la mire »).
6. Sous chaque mire, le panneau doit dire : « La caméra de la tête voit la mire depuis le point (à
   … m de la caméra). »
7. **Vérifier**, dans un autre terminal :

   ```bash
   cd ~/robot-g1
   g1-lieu valider --lieu seance      # attendu : « Aucune erreur. » (3 avertissements sur « 2 » et « 3 » : normal)
   g1-mire mires --lieu seance        # les 3 mires : arrivée, arrêt, « vue depuis le point : oui »
   ```

   Pour « 1 », la liste ajoute « fin à l'aveugle : 0,80 m ».
8. **Imprimer** : ruban **Placer › Imprimer les mires**. Le PDF s'ouvre dans un nouvel onglet, une page
   par mire. Dans la fenêtre d'impression, choisis l'échelle **100 %** (« taille réelle »), **jamais
   « ajuster à la page »**. La même chose en ligne de commande :
   `g1-mire imprimer --lieu seance` (le PDF est écrit dans `~/mires_seance.pdf`).
9. **Mesurer chaque feuille à la règle** : le trait du bas doit faire **10 cm**, le carré noir
   **150 mm**. Si le carré ne fait pas 150 mm, pas besoin de réimprimer : tape la vraie mesure dans
   **Côté** (en mm) du panneau de chaque mire, puis **Enregistrer**. Note les mesures (ligne B1 de la
   feuille).
10. Ferme l'Atelier : Ctrl+C dans son terminal.

**Ne lance pas la répétition sur ce lieu pour t'entraîner** : dans Gazebo, le robot ne part pas de
l'accueil. La carte du 27/10 a une petite tache à 40 cm de la croix (voir 2.3) ; dans Gazebo elle
devient un mur, juste dans le cercle d'arrêt du robot. Cela ne dit rien du vrai robot.

---

## 2. Le matin, avant d'allumer le robot (environ 30 min)

### 2.1 Le PC

1. **Redémarre le PC.**
2. Ouvre un terminal et vérifie qu'aucune simulation ne tourne :

   ```bash
   pgrep -af "ign gazebo|ros2 launch|uvicorn"       # attendu : aucune ligne
   ```

### 2.2 Dans l'appli Unitree Explore, robot allumé

**Ne lance pas de mise à jour du robot aujourd'hui.**

- [ ] Les services **`unitree_slam` et `lidar_driver`** : **ne les active pas ici**. « Vérifier le
  robot » (étape A) les démarre en un clic. Seulement s'il n'y arrive pas, on les activera dans l'appli.
- [ ] Ensuite, **ne pilote plus le robot avec l'appli** pendant nos essais.

### 2.3 La croix, la flèche et la place libre

La **croix** du 27/10 (le point principal, l'accueil du robot) et sa **flèche** (la direction où le
robot regarde). Remets-les si le ruban a été enlevé : au même endroit, dans le même sens.

**Dégage le passage** : 6 m libres devant la croix, et 1 m de chaque côté de la ligne. Le robot
s'arrête dès que quelque chose est à moins de 40 cm de lui (une chaise, un pied de table, quelqu'un).

**Deux endroits à regarder**, parce que la carte du 27/10 y montre une petite tache noire :

- à 40 cm de la croix : 12 cm derrière elle et 38 cm à droite ;
- à 36 cm de « Essai à 2,5 m » : 2,73 m devant la croix et 27 cm à gauche. Entre cette tache et les
  tables de droite, la carte laisse **moins d'un mètre** de passage pour aller vers « 1 ».

Y a-t-il vraiment quelque chose à ces deux endroits (un pied de table, une chaise) ? Écarte-le si tu
peux, et **note ce que tu vois** (ligne B3) : si ce sont des traces du scan, je nettoierai la carte.

### 2.4 Poser les trois mires (15 min)

Chaque feuille dit où elle va : « Centre : x = …, y = … sur la carte ». **x se mesure depuis la croix,
dans le sens de la flèche ; y vers la gauche** (un y négatif : vers la droite).

1. Tends le mètre ruban au sol depuis la croix, dans le sens de la flèche.
2. Pose chaque feuille **à plat**, le **centre du carré noir** à l'endroit écrit, et sa flèche dans le
   sens écrit : « vers l'est de la carte (0°) » = le sens de la flèche du sol ; « vers l'ouest de la
   carte (180°) » = vers la croix.

   | Feuille | Centre du carré noir | Flèche de la feuille |
   |---|---|---|
   | Accueil, n° 0 | x = 0,80 m ; y = 0 | comme la flèche du sol |
   | Essai à 2,5 m, n° 1 | x = 3,30 m ; y = 0 | comme la flèche du sol |
   | 1, n° 2 | x = 4,55 m ; y = −0,05 m (5 cm à droite) | vers la croix |

3. **Fixe les quatre côtés avec du ruban adhésif**, sans couvrir le carré noir ni la marge blanche qui
   l'entoure. Le robot marchera dessus.
4. **Mesure et note** la vraie place de chaque centre, au centimètre (ligne B2). Un écart de plus de
   2 cm ou une feuille de travers : corrige la feuille, ou tape la vraie place (x, y, Orientation) dans
   le panneau de la mire. Le recalage fait confiance à la mire : **une mire mal placée déplace le
   robot au mauvais endroit**.
5. Regarde la lumière : pas de reflet brillant sur le carré noir.

### 2.5 La feuille de résultats

Ouvre `~/robot-g1/docs/releves/seance-3.md` dans VS Code (ou imprime `Seance3_A_remplir.docx`).

---

## 3. La séance

On utilise **6 terminaux**. Dans **chacun**, tape d'abord :

```bash
source ~/robot-g1/setup/robot.sh
```

| Terminal | Sert à |
|---|---|
| T1 | l'Atelier (la page web), ouvert toute la journée |
| T2 | le pont (étapes M et C seulement) |
| T3 | l'état du pont |
| T4 | les réponses du robot |
| T5 | les mesures et les commandes à la main |
| T6 | les commandes d'urgence (tuer le pont) |

### Étape A : brancher, vérifier le robot, ouvrir la séance (10 min)

1. Robot accroché au portique, allumé. Attends la fin de son démarrage, environ 1 min.
2. Branche le câble Ethernet entre le PC et le robot.
3. **A1. L'Atelier, pour toute la journée.** Dans T1 :

   ```bash
   source ~/robot-g1/setup/robot.sh      # attendu : « … le robot répond. »
   G1_VITESSE_MAX=0.2 G1_PILOTAGE_URL=http://192.168.123.164:8010 g1-atelier
   ```

   Le navigateur s'ouvre sur l'Atelier. Il reste ouvert jusqu'à la fin (règle d'or 9). Si `robot.sh`
   ne dit pas « le robot répond » : le robot a-t-il fini de démarrer ? Le câble est-il branché ?
   Relance `source ~/robot-g1/setup/robot.sh`, puis recommence (section 4).

   **Variante**, seulement pour essayer la borne sur ton téléphone à l'étape V : ajoute
   `--hote 0.0.0.0` à la fin de la commande.
4. **A2. Vérifier le robot.** Sur l'accueil de l'Atelier, carte **Robot réel** (sans « Répétition »),
   clique sur **Vérifier le robot**. En 10 à 15 s, chaque point dit **OK**, **Attention**, **Problème**
   ou **Inconnu**, avec une phrase. Ce qui est **attendu** ce matin :
   - **Services de cartographie arrêtés** : **Démarrer les services de cartographie**, confirme, puis
     **Vérifier à nouveau**. S'ils restent arrêtés : active-les dans l'appli Unitree Explore.
   - **Heure du Jetson** : Attention, « L'heure du Jetson a 50 s d'écart avec celle du PC » (à peu
     près). **Ne suis pas son conseil, ne remets pas le Jetson à l'heure** : le Jetson est d'accord
     avec le PC1 du robot (vu le 10/11), et notre logiciel ne dépend pas de cet écart.
   - **Image du conteneur** : « Faites « g1-jetson envoyer » … » : c'est l'étape D.
   - **Caméra de la tête** : Attention, elle démarre avec la navigation (étape E).
   - **Mode du robot** : Attention tant qu'il n'est pas debout, en marche ou en course.

   Note la batterie, et chaque ligne qui n'est pas OK avec son texte (ligne A2). Si la page ne répond
   pas : le même diagnostic dans T5, `g1-diagnostic`.
5. **A3. Ouvrir la séance.** Toujours sur l'accueil : le lieu **« Séance robot »**, coche
   **« Télécommande en main »**, puis **Ouvrir**. La séance s'ouvre seule : badge « Séance » avec un
   point rouge, dans la barre d'outils. La boîte noire garde tout jusqu'à « Terminer la séance » (étape
   Fin). Note l'heure (ligne A3).

### Étape D : les nouvelles images sur le Jetson (10 min)

Le robot reste au portique, immobile. Dans T5 :

```bash
g1-jetson envoyer         # 2 à 5 min : copie la nouvelle image sur le Jetson et la charge
g1-jetson verifier        # ce que le Jetson voit : le robot, Docker, les caméras
```

- `envoyer` finit par : « image g1-jetson:arm64 chargée sur le Jetson (empreinte …) ». Note la durée
  et l'empreinte (le 13/12 : `97c74b21c25a5aae`) (ligne D1).
- `verifier` : **une ligne « PROBLÈME horloge du Jetson : … s par rapport au PC » est attendue**, et la
  commande finit alors par « 1 problème(s) : voir ci-dessus et docs/jetson.md » au lieu de « Jetson
  prêt. ». C'est l'écart d'horloge connu : on continue. **Toutes les autres lignes** doivent dire OK
  (ou « info »), surtout :
  - « OK caméra de la tête : RealSense /dev/video… (couleur YUYV, groupe …) ; g1-jetson demarrer lance
    sa capture » ;
  - « OK sujets du robot vus depuis le conteneur Humble : … ».

  Copie les lignes qui ne sont pas OK (ligne D2). « caméra See3CAM : non branchée » est une simple
  information : la caméra de poitrine ne sert pas aujourd'hui.
- Dans l'Atelier, **Vérifier le robot** de nouveau (ruban **Naviguer › Vérifier le robot**) : « Le
  Jetson a la même image du conteneur que le PC. »

### Étape M : les seuils en mode course, au portique (20 min)

On mesure **à partir de quelle vitesse le robot fait vraiment des pas en mode course**. Le pont tourne
ici en **consignes brutes** : il transmet la vitesse demandée telle quelle.

1. **Robot accroché au portique**, sangle lâche, pieds au sol. Avec la télécommande, mets-le en **mode
   course**. Chaque série fait avancer le robot : il faut environ **3,5 m libres devant** lui (2,6 m à
   sa gauche pour les pas de côté), et le portique doit suivre. Si la place manque, fais la variante
   du point 5.
2. **T2, le pont en consignes brutes** (plafonds : 0,3 m/s en avant, 0,25 m/s de côté, 0,5 rad/s) :

   ```bash
   ros2 run g1_bridge pont --ros-args -p exiger_reperage:=false -p vitesse_min_lin:=0.0 -p vitesse_min_rot:=0.0 -p zone_morte_lin:=0.0 -p zone_morte_rot:=0.0 -p vx_max:=0.3 -p vy_max:=0.25 -p wz_max:=0.5
   ```

3. **T3, l'état du pont :**

   ```bash
   ros2 topic echo /pont/etat --field data
   ```

   Attendu : `"etat": "pret"`, le message « Prêt, en mode course : … » et, dans `mode_robot`,
   `"fsm": 802` et `"course": true`. Note le `fsm` (ligne M0). S'il vaut 501, le robot est en marche
   normale : repasse-le en course à la télécommande.
4. **T5, les mesures.** Chaque commande envoie une suite de vitesses de plus en plus grandes, 2 s
   chacune avec 2 s de pause, puis affiche un tableau et le seuil. Elle n'envoie rien si le pont n'est
   pas `pret`, ni si le robot n'est pas en course. **Copie chaque tableau dans la feuille.**

   ```bash
   mkdir -p ~/robot-g1-donnees/mesures
   ```

   **M1. En avant** (0,10 ; 0,15 ; 0,20 ; 0,25 ; 0,30 m/s) :

   ```bash
   python3 -m g1_bridge.mesure seuil --axe vx --de 0.1 --a 0.3 --pas 0.05 --mode course --enregistrer ~/robot-g1-donnees/mesures/course.jsonl
   ```

   Ce que tu dois voir à la fin (ici avec le faux G1, tes chiffres seront différents) :

   ```
   seuil de marche, robot en course (802) :
     consigne (m/s)   vitesse atteinte (m/s)   parcouru (m)   marche ?
         0,10               0,000                   0,000        non
         0,15               0,153                   0,306        oui
         …
   seuil : 0,15 m/s (aucun pas à 0,10 m/s)
   ```

   **M2. De côté, vers la gauche** (0,10 à 0,25 m/s) :

   ```bash
   python3 -m g1_bridge.mesure seuil --axe vy --de 0.1 --a 0.25 --pas 0.05 --mode course --enregistrer ~/robot-g1-donnees/mesures/course.jsonl
   ```

   **M3. Rotation sur place** (0,1 à 0,5 rad/s) :

   ```bash
   python3 -m g1_bridge.mesure seuil --axe wz --de 0.1 --a 0.5 --pas 0.1 --mode course --enregistrer ~/robot-g1-donnees/mesures/course.jsonl
   ```

   **M4. Latence et distance d'arrêt à 0,2 m/s, en course** :

   ```bash
   python3 -m g1_bridge.mesure marche --vx 0.2 --duree 3 --mode course --enregistrer ~/robot-g1-donnees/mesures/course.jsonl
   ```

   Note la vitesse atteinte, le retard, la montée, l'arrêt après le dernier ordre et le dépassement.

   **M5. À l'oreille et à l'œil** : en course, le robot fait-il moins de bruit qu'en marche normale ?
   Marche-t-il plus souplement ? (ligne M5)
5. **Variante, si la place manque** : un seul échelon à la fois, en replaçant le robot entre deux.

   ```bash
   python3 -m g1_bridge.mesure marche --vx 0.1 --duree 2 --mode course --enregistrer ~/robot-g1-donnees/mesures/course.jsonl
   python3 -m g1_bridge.mesure marche --vx 0.15 --duree 2 --mode course --enregistrer ~/robot-g1-donnees/mesures/course.jsonl
   python3 -m g1_bridge.mesure marche --vx 0.2 --duree 2 --mode course --enregistrer ~/robot-g1-donnees/mesures/course.jsonl
   python3 -m g1_bridge.mesure rotation --wz 0.2 --duree 2 --mode course --enregistrer ~/robot-g1-donnees/mesures/course.jsonl
   python3 -m g1_bridge.mesure rotation --wz 0.3 --duree 2 --mode course --enregistrer ~/robot-g1-donnees/mesures/course.jsonl
   ```

6. **Ctrl+C dans T2** (le pont envoie un arrêt en quittant).

**À retenir pour la suite :** le pont monte toute petite consigne à **0,2 m/s** et **0,3 rad/s**. Si un
seuil en course est **au-dessus** de ces valeurs, le robot ne naviguera pas bien en course : on ne fera
pas N3, et je monterai le minimum du pont après la séance.

### Étape C : la sécurité du pont, en course puis en marche normale (15 min)

Ces vérifications n'ont pas été faites le 10/11. **C4 et C5 sont la condition pour continuer.**

1. **T2, le pont avec ses réglages normaux** (minimum 0,2 m/s et 0,3 rad/s) et des plafonds réduits :

   ```bash
   ros2 run g1_bridge pont --ros-args -p exiger_reperage:=false -p vx_max:=0.2 -p vy_max:=0.2 -p wz_max:=0.3
   ```

   T3 doit repasser à `pret`. Le robot est encore en **course**.
2. **C1. Le minimum du pont, en course** (ligne C1) : on demande 0,1 m/s, le pont envoie 0,2 m/s.

   ```bash
   python3 -m g1_bridge.mesure marche --vx 0.1 --duree 3 --mode course
   ```

   Attendu : « 7105 envoyé par le pont : (0.2, 0.0, 0.0) », et le robot marche.
3. **C4. Le robot s'arrête-t-il seul si le pont meurt ?** (ligne C4)
   - Lance une marche de 10 s dans T5 :

     ```bash
     ros2 topic pub -r 10 -t 100 /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.2}}"
     ```

   - Après 3 s, dans T6 :

     ```bash
     pkill -9 -f lib/g1_bridge/pont
     ```

   - Attendu : le robot s'arrête en **moins d'une seconde**.
   - **S'il continue : télécommande, amortissement, fin de la séance.**
   - **Avant de relancer le pont, arrête la marche dans T5 (Ctrl+C)**, ou attends qu'elle soit finie :
     sinon le nouveau pont reprend ces ordres et **le robot repart tout seul**.
   - Relance ensuite le pont dans T2 (même commande qu'au point 1).
4. **C5. La télécommande reste-t-elle prioritaire ?** (ligne C5) Relance la marche de 10 s ; pendant ce
   temps, la personne à la télécommande arrête le robot. Attendu : la télécommande gagne **tout de
   suite**. **Si elle ne reprend pas la main : amortissement, fin de la séance.** Puis **Ctrl+C dans
   T5** si la marche n'est pas finie.
5. **En marche normale.** Robot à l'arrêt : avec la télécommande, passe en **marche normale**. T3 :
   `"fsm": 501`. **Refais C4 et C5** (lignes C4 et C5, colonne « marche »).
6. **C6. Hors du mode marche** (ligne C6). Mets le robot **assis**, puis lance une marche de 2 s :

   ```bash
   ros2 topic pub -r 10 -t 20 /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.2}}"
   ```

   Attendu : il ne bouge pas ; T3 passe à `pas_en_marche`, avec un message qui contient « assis ».
   Remets-le debout, en marche normale : T3 repasse à `pret` **sans mouvement**.
7. Fin de l'étape : **Ctrl+C dans T2**. Le pont du PC ne sert plus : à partir de l'étape E, c'est celui
   du conteneur qui commande le robot.

### Étape P : une danse refusée en course (10 min, en option)

Seulement si tu as de l'avance. Robot **tenu au portique**, 3 m libres autour.

1. Le nœud pilotage seul, sur le Jetson. Dans T5 :

   ```bash
   G1_VITESSE_MAX=0.2 g1-jetson demarrer --veille
   export G1_PILOTAGE_URL=http://192.168.123.164:8010 G1_PILOTAGE_JETON=$(cat ~/robot-g1/opt/jetson/jeton_pilotage)
   g1-pilotage etat                       # robot_repond : true ; noter fsm
   ```

2. Avec la télécommande, mets le robot en **course**. Dans l'Atelier, ruban **Piloter** : **Prendre la
   main**, puis **Danses**, la **604**, coche la zone libre, confirme.
   **P1.** Attendu : la danse est **refusée**, rien ne part vers le robot, avec le message « Le robot
   est en mode course : les danses et les chorégraphies se jouent depuis la marche normale. Passez en
   marche normale à la télécommande, puis recommencez. »
3. **P2.** Repasse en **marche normale** à la télécommande, puis redemande la 604. Attendu : elle se
   joue. Note sa durée, et le mode à la fin (`g1-pilotage etat` : 501 ou 801 ?). **Jamais 401, 402 ni
   403.**
4. **Rendre la main**, puis garde le journal et arrête le conteneur (sinon « Lancer » refusera à
   l'étape E) :

   ```bash
   g1-jetson journal --lignes 100000 > ~/robot-g1/docs/releves/seance-3_pilotage.log 2>&1
   g1-jetson arreter
   ```

### Étape T : la caméra de la tête, au mètre ruban (10 min)

Le recalage calcule la place du robot d'après ce que voit la caméra de sa tête. Il doit savoir où elle
est : par défaut, à 120 cm du sol, 6 cm en avant du centre du robot, inclinée de 50° vers le bas.

1. Robot **debout, en marche normale**, pieds à plat (au portique, sangle lâche, ou posé au sol).
2. **T1. La hauteur** : du sol au centre de l'objectif de la caméra (la barre noire dans la tête), au
   mètre ruban, à la verticale (ligne T1).
3. **T2. L'avance** : laisse pendre le fil à plomb depuis l'objectif jusqu'au sol. Mesure la distance
   entre ce point et le **milieu des deux chevilles**, vers l'avant (ligne T2).
4. Dans l'Atelier, ruban **Naviguer › Avancé › Réglages du robot** :
   - **Hauteur de la caméra** (cm) et **Avance de la caméra** (cm) : tes deux mesures ;
   - **Inclinaison vers le bas** : laisse 50 pour l'instant, la mire la mesurera à l'étape K ;
   - **Champ de vision** : laisse 55 ;
   - **décoche « Se recaler à chaque arrivée à un point qui a une mire »** : pour le premier trajet
     (étape F), on veut voir le trajet seul. On la recochera à l'étape K ;
   - laisse cochée « Naviguer aussi en mode course (choisi à la télécommande) ».

   Puis **Enregistrer**. La fenêtre le rappelle : « Un changement compte au prochain lancement de la
   navigation. » (ligne T3)

### Étape E : le repérage (15 min)

1. Décroche le robot du portique. Pose-le **sur la croix, dans le sens de la flèche**, en **marche
   normale**. Dans T5, vérifie qu'aucun conteneur ne tourne (après l'étape P) :

   ```bash
   g1-jetson etat          # attendu : « aucun conteneur g1-jetson… »
   ```

2. Ruban **Naviguer** : **Lancer**. L'Atelier demande de confirmer : relis sa liste, puis
   « **Lancer sur le robot** ». Il copie le lieu sur le Jetson et démarre notre conteneur, avec la
   caméra de la tête ; il lance aussi le recalage sur le PC, puisque le lieu a des mires. Attendu :
   « Non repéré », et la pastille du robot « à repérer ».
3. Dans T4 : `ros2 topic echo /api/slam_operate/response`. Puis, dans l'Atelier, **Naviguer ›
   Repérer** (ligne E1). Attendu, en moins de 20 s : **« Repéré »**. Note le texte de la réponse et la
   durée.
4. **E2. Ce que publie le robot.** Dans T5 :

   ```bash
   ros2 topic hz /unitree/slam_relocation/odom          # 5 s, puis Ctrl+C
   ```

5. **E3. La précision**, **à la télécommande** : avance le robot d'environ 2 m, tourne-le d'un quart
   de tour. Compare sa position au mètre ruban depuis la croix avec le champ `pose` de (T5) :
   `ros2 topic echo --once /reperage/etat --field data`. Deux mesures. Attendu : **moins de 10 cm**.
   Puis ramène-le sur la croix, dans le sens de la flèche.
6. **E4. La caméra de la tête** (ligne E4). Dans T5 :

   ```bash
   ros2 topic hz /camera_tete/image/compressed          # attendu : environ 10 ; Ctrl+C
   ```

   Pour voir l'image, ouvre un nouvel onglet du navigateur à l'adresse
   `http://localhost:8000/api/camera/flux?source=tete` : robot sur la croix, **la mire de l'accueil
   doit être dans l'image**, entière. Dans **Vérifier le robot**, la ligne « Caméra de la tête » doit
   maintenant dire OK.

### Étape F : le premier trajet, à 0,2 m/s (15 min)

Le recalage automatique est décoché (étape T) : à l'arrivée, le robot ne se replace pas. La fenêtre
du recalage le dit : « Recalage automatique désactivé : « Recaler maintenant » pour le faire à la
main. »

1. Robot repéré, sur la croix. Les deux personnes se tiennent **à plus d'un mètre** du robot ; celle
   du PC suit, câble lâche.
2. **F1.** Ruban **Naviguer › Y aller** : **« Essai à 2,5 m »**. Attendu : le robot marche droit vers
   le point (à 2,30 m de la croix, face à la mire n° 1), puis s'arrête : « Arrivé ». Note la durée, et
   l'écart au mètre ruban entre le milieu de ses pieds et le point à 2,30 m.
3. **F2. Le retour seul.** 15 s après l'arrivée, le robot revient seul à l'accueil et **se tourne dans
   le sens de la flèche**. Tourne-t-il **une seule fois**, ou oscille-t-il ? Note l'écart final à la
   croix (en cm) et à la flèche (en degrés).
4. **F3. ARRÊT.** **Y aller** « Essai à 2,5 m » de nouveau, puis clique sur **ARRÊT** (en haut à
   droite) à mi-chemin. Attendu : arrêt net ; le bouton devient **« Débloquer »**. Clique sur
   **Débloquer** et confirme : **rien ne bouge**, le robot ne reprend pas l'ancien trajet. Pour
   repartir : **Y aller** « Accueil ». **Si le robot repart seul au « Débloquer » : télécommande,
   amortissement, fin de la séance** (ligne F3).
5. **F4.** De retour à l'accueil, l'écart entre le robot et la croix. Attendu : **moins de 30 cm**.
6. **F5. La rotation finale, seulement si le robot a oscillé en F2** (10 min). Dans T5 :

   ```bash
   python3 -m g1_bridge.mesure cap --pendant 20 --angle 90
   ```

   et tout de suite, dans T6 (1 m libre autour du robot) :

   ```bash
   ros2 action send_goal /spin nav2_msgs/action/Spin "{target_yaw: 1.5708, time_allowance: {sec: 20}}"
   ```

   Note le « dépassement par rapport à 90° ». Puis règle le guide en marche (valeurs en radians, avec
   un point ; 10° = 0.17) :

   ```bash
   ros2 param set /guide anticipation_rotation_rad <dépassement en rad>
   ros2 param set /guide tolerance_orientation_rad <0,6 × le dépassement>
   ```

   Refais F2 : une seule rotation attendue.

### Étape K : le premier recalage, à la main, sur la croix (15 min)

Le robot est revenu à l'accueil, à moins de 30 cm de la croix, face à la mire n° 0.

1. **K1. « Recaler maintenant ».** Ruban **Naviguer › Recaler maintenant**. La fenêtre « Recalage sur
   les mires » s'ouvre et le robot fait, tout seul :
   - il **regarde la mire** une seconde, sans bouger ;
   - si la mire dit qu'il n'est pas où il croit être (plus de 5 cm ou 2°), il **corrige sa position sur
     la carte** (le repérage est relancé, 20 s au plus) ;
   - il **se place** sur le point, à petits pas, puis vérifie.

   Attendu : « Recalé à … cm (Accueil) ». Copie les lignes de la fenêtre (ligne K1) : **Écart** (entre
   la carte et la mire ; « position corrigée » ?), **Précision**, **Petits pas**, **Mire vue** (« à
   … m, … pixels de côté »), et la durée. Mesure au mètre ruban l'écart entre le milieu des pieds et la
   croix. Attendu : **6 cm et 4° au plus**.
2. **K2. La distance vue.** « Mire vue : à … m » est la distance **en ligne droite** entre la caméra
   et le centre de la mire. Mesure-la au mètre ruban, de l'objectif au centre du carré. Attendu : à
   5 cm près (ligne K2). Si l'écart est plus grand alors que le carré fait bien 150 mm, c'est le
   **champ de vision** de la caméra qui n'est pas de 55°. Le bon champ se calcule ainsi (remplace 1.45
   par la distance affichée et 1.38 par ta mesure, en mètres) :

   ```bash
   python3 -c "import math; affichee, mesuree = 1.45, 1.38; print(round(2 * math.degrees(math.atan(math.tan(math.radians(55 / 2)) * affichee / mesuree)), 1))"
   ```

   Note le résultat : tu le taperas dans **Champ de vision** à l'étape K5.
3. **K3. L'inclinaison de la caméra.** Deux cas :
   - le recalage a réussi : lis ce que la mire dit des réglages, dans T5 :

     ```bash
     grep -h "cohérence" $(ls -t ~/robot-g1/journaux/atelier_recalage_*.log | head -n 1) | tail -n 2
     ```

     Copie `z_m`, `inclinaison_deg` et `tangage_deg` (ligne K3). Avec de bons réglages, ils sont
     proches de zéro. Si `tangage_deg` dépasse 1 (ou −1), la vraie inclinaison vaut **50 + tangage_deg** ;
   - le recalage dit **« Réglages de la caméra à vérifier : on continue sans recalage »** : la fenêtre
     donne la mesure, « … d'après elle, la caméra de la tête penche de **N°** vers le bas, pas de 50°
     comme dans les réglages ». Note N. Si elle dit « elle paraît … cm trop petite ou trop loin » (ou
     « trop grande ou trop près »), revérifie le **Côté** de la mire (en mm) et la **Hauteur de la
     caméra**.
4. **K4. Se replacer de plus loin.** Avec la télécommande, recule le robot d'environ 30 cm et
   tourne-le d'environ 10°. **Recaler maintenant** : il revient sur la croix à petits pas. Note le
   nombre de pas, la durée et l'écart final au mètre ruban (ligne K4). « Recalé au mieux : … cm » veut
   dire qu'un pas de plus n'aurait rien amélioré : note la valeur.
5. **K5. Relancer avec le recalage automatique.**
   - **Naviguer › Arrêter** (la boîte noire garde le journal du conteneur) ;
   - **Naviguer › Avancé › Réglages du robot** : corrige **Inclinaison vers le bas** si K3 l'a
     demandé, et **Champ de vision** si K2 l'a demandé ; **recoche « Se recaler à chaque arrivée à un
     point qui a une mire »** ; **Enregistrer** ;
   - robot **sur la croix, dans le sens de la flèche** (à la télécommande) ;
   - **Naviguer › Lancer** (« Lancer sur le robot »), puis **Repérer** : « Repéré ».
   - Si tu as changé l'inclinaison ou le champ : refais **Recaler maintenant**, puis relis K2 et K3
     (ligne K5).

### Étape R : le recalage à l'arrivée (30 min)

À partir d'ici, **le robot se replace tout seul en arrivant** : personne entre lui et la mire. Le petit
état du recalage est en bas, dans la barre d'état ; un clic dessus ouvre la fenêtre.

1. **R1. À 1 m de la mire.** **Y aller** « Essai à 2,5 m ». À l'arrivée : « Recalage en cours…
   (Essai à 2,5 m) », puis **« Recalé à … cm (Essai à 2,5 m) »**. Mesure au mètre ruban la distance du
   milieu des pieds au centre de la mire n° 1. Attendu : **1,00 m, à 6 cm près**, robot face à la mire
   (ligne R1 : Écart, Précision, Petits pas, durée, ta mesure).
2. **R2. Au retour à l'accueil.** Le retour part seul, après le recalage. À l'accueil : « Recalé à
   … cm (Accueil) », avec « au retour à l'accueil » dans la fenêtre. Mesure l'écart à la croix.
   Attendu : **6 cm au plus**, bien mieux que les 30 cm de F4 (ligne R2).
3. **R3. Sur la mire (0 m).** **Y aller** « 1 ». Le robot s'arrête à 0,80 m de la mire n° 2, la
   regarde, puis avance **sans la voir** jusqu'à se poser dessus (la fenêtre dit « Sans voir la mire :
   0,8 m »). Mesure l'écart entre le milieu des pieds et le centre de la mire, et l'angle avec sa
   flèche. Attendu : **10 cm au plus**. La feuille a-t-elle glissé ou s'est-elle déchirée sous les
   pieds ? (ligne R3) Puis laisse-le rentrer à l'accueil.
4. **R4. ARRÊT pendant un recalage.** **Y aller** « 1 » de nouveau. Dès que la barre d'état dit
   « Recalage en cours… » et que le robot fait ses petits pas, clique sur **ARRÊT** (ou touche
   **Échap**). Attendu (ligne R4) :
   - le robot s'arrête **tout de suite** ;
   - l'état dit « Recalage annulé par l'ARRÊT », et la fenêtre : « ARRÊT : recalage annulé, le robot
     est arrêté. Il ne repartira pas seul. » ;
   - **attends 20 s** : rien ne bouge, le retour à l'accueil ne part pas ;
   - **Débloquer** (et confirme) : **attends encore 20 s, rien ne bouge** ;
   - pour repartir : **Y aller** « Accueil ».

   **Si le robot repart seul : télécommande, amortissement, fin de la séance.**
5. **R5. Une mire cachée.** Pose une feuille blanche sur la mire n° 1. **Y aller** « Essai à 2,5 m ».
   Attendu : « Mire pas vue : on continue sans recalage » ; le robot **ne bouge pas**, puis le retour
   part comme d'habitude. Retire la feuille blanche (ligne R5).
6. **R6. « Annuler » n'est pas un ARRÊT** (en option). Pendant un recalage, ouvre la fenêtre et clique
   sur **Annuler**. Attendu : « Recalage annulé : le robot ne se replace plus. Pour arrêter le robot,
   cliquez sur ARRÊT. », et le retour à l'accueil part quand même (ligne R6).
7. **R7. À noter pendant toute l'étape** : à chaque arrivée, la mire est-elle vue du premier coup, ou
   le robot arrive-t-il trop tourné pour la voir ? Combien de fois « position corrigée » ? (ligne R7)

### Étape N : enchaîner plusieurs points (20 min)

1. **N1. Un tour sans attendre.** **Y aller** « Essai à 2,5 m » ; dès « Recalé », **Y aller** « 1 » ;
   dès « Recalé », **Y aller** « Accueil » (sans attendre le retour automatique). Note pour chaque
   arrivée l'état du recalage et l'écart au mètre ruban, puis la durée du tour (ligne N1).
2. **N2. Le même tour deux fois de suite.** Les écarts restent-ils les mêmes ? Avec les mires, l'erreur
   ne doit pas grandir d'un tour à l'autre (ligne N2).
3. **N3. Un trajet en course**, seulement si les seuils en course mesurés en M sont **de 0,2 m/s et
   0,3 rad/s au plus**, et si C4 et C5 ont réussi en course. Robot arrêté à l'accueil : avec la
   télécommande, passe en **course**. La pastille du robot dit « Robot prêt, course ». **Y aller**
   « Essai à 2,5 m » : la pastille dit « En course » pendant le trajet. Regarde les petits pas du
   recalage : le robot glisse-t-il plus qu'en marche normale ? Laisse-le rentrer, puis repasse en
   **marche normale** (ligne N3).

### Étape V : la démo d'accueil complète (20 min, si le temps le permet)

La navigation tourne, le robot est repéré, à l'accueil, en marche normale.

1. **V1. La voix, prudemment.** Ruban **Équipe › Avancé › Réglages de la démo**, partie « La voix du
   robot » : « Le robot parle par » **Haut-parleur du robot**. **Mets le volume à 20 %**, puis
   **Enregistrer les réglages**. **Démarrer la voix**, puis **Essayer**. On l'entend mal à 2 m ? Monte
   de 10 en 10, un essai à chaque fois, **pas plus de 70 %**. Note le volume retenu (ligne V1), puis
   **Enregistrer les réglages** et **Arrêter la voix** (la démo lance la sienne).
2. **Les réglages de la démo** : sous « Salles proposées par la borne », garde **« Essai à 2,5 m »** et
   « 1 », décoche « 2 » et « 3 » (ils ne sont reliés à rien) ; « Visiteurs vus par » : **La borne
   seule** ; **Enregistrer les réglages**.
3. **Équipe › Lancer la démo**. Attendu : « Démo lancée : le robot attend un visiteur à l'accueil… ».
4. **La borne** : sur ce PC, une nouvelle fenêtre du navigateur à l'adresse
   `http://localhost:8000/borne` ; ou sur ton téléphone, si l'Atelier a été lancé avec
   `--hote 0.0.0.0` : **Équipe › Borne** montre l'adresse et son code QR.
5. **V2. Une visite.** Un volontaire touche la borne ; le robot le salue, la borne propose les salles ;
   il touche **« Essai à 2,5 m »**, confirme : « Suivez-moi ! ». Le robot l'accompagne, arrive, **se
   recale**, annonce l'arrivée, puis revient seul à l'accueil et s'y recale. Une seconde visite vers
   « 1 » (ligne V2).
6. **V3. La pause.** Pendant une troisième visite, **ARRÊT** à mi-chemin. Attendu : arrêt net, la démo
   passe « en pause ». **Débloquer** : **rien ne bouge** (attends 15 s). Puis **Ramener à l'accueil**
   (panneau de la démo) : le robot revient, parce qu'on le lui demande. **Si quelque chose repart
   seul : télécommande, amortissement, fin de la séance** (ligne V3).
7. **Arrêter la démo** (cela n'arrête pas le robot : c'est le rôle de l'ARRÊT).

### Fin (10 min)

1. **Plus rien sur le Jetson.** **Naviguer › Arrêter** (la boîte noire garde le journal du conteneur).
   Puis, dans T5 :

   ```bash
   g1-jetson etat
   ```

   « aucun conteneur g1-jetson… » : c'est fini. S'il dit « running » ou « exited », garde son journal
   **avant** de l'arrêter :

   ```bash
   g1-jetson journal --lignes 100000 > ~/robot-g1/docs/releves/seance-3_conteneur.log 2>&1
   g1-jetson arreter
   ```

2. **Z1. Terminer la séance** : clique sur le badge de la séance (barre d'outils), **Terminer la
   séance**, puis **Terminer**. Le rapport s'écrit en moins d'une minute : **Rapport de séance** (ruban
   **Naviguer › Avancé**) l'ouvre dans un onglet. Chaque recalage y est dans la chronologie
   (« Recalage : début (…, à l'arrivée) », puis sa fin). Les marches à la main de M et C y sont des
   « mouvements sans demande » : c'est attendu. Note ce qui t'étonne (ligne Z1).
3. **Z2. Les fichiers pour moi.** Dans T5 :

   ```bash
   g1-seance liste
   g1-seance exporter derniere --sortie ~/robot-g1/docs/releves/seance-3_boite_noire.zip
   cp ~/robot-g1-donnees/mesures/course.jsonl ~/robot-g1/docs/releves/seance-3_course.jsonl
   ```

   Attendu : « Séance exportée : … (… Mo) » (ligne Z2). Si `liste` montre **plusieurs séances
   aujourd'hui** (l'Atelier a été relancé), exporte aussi chacune des autres avec son identifiant,
   écrit au début de sa ligne (par exemple `2026-12-16_14h03`) :
   `g1-seance exporter 2026-12-16_14h03 --sortie ~/robot-g1/docs/releves/seance-3_boite_noire_2.zip`.
4. Robot en amortissement, puis éteint. Débranche le câble. Ctrl+C dans T1 (l'Atelier).
5. **Laisse les mires au sol** si la salle est celle de la démo du 18/12 : elles resserviront.
6. Complète la feuille de résultats.

---

## 4. Si ça ne marche pas

| Ce que tu vois | Que faire |
|---|---|
| `robot.sh` : « Câble non détecté » | Rebranche le câble des deux côtés et attends 10 s. |
| `robot.sh` : le robot ne répond pas | Robot fini de démarrer ? Attends 1 min et recommence. |
| `robot.sh` : « Impossible d'activer la connexion robot-g1 » | `nmcli connection up robot-g1`, puis recommence. |
| « Vérifier le robot » ne répond pas | Le même diagnostic dans T5 : `g1-diagnostic` ; la batterie : `g1-etat`. |
| « Vérifier le robot » : « L'heure du Jetson a … s d'écart », ou `g1-jetson verifier` : « PROBLÈME horloge du Jetson » et « 1 problème(s) » | Attendu (écart connu depuis le 10/11). **Ne remets pas le Jetson à l'heure.** Continue. |
| `g1-jetson verifier` : « ATTENTION caméra de la tête : RealSense introuvable » | La navigation marche sans elle, mais pas le recalage. Éteins et rallume le robot (la caméra est dans sa tête), puis reprends à l'étape A. |
| `ssh` redemande un mot de passe | `ssh-copy-id unitree@192.168.123.164` (mot de passe 123). |
| Le pont refuse de démarrer (« … dépasse le plafond dur du pont », « … le robot ne ferait aucun pas ») | Utilise les commandes de ce tutoriel telles quelles (au plus 0,4 m/s en avant, 0,25 de côté, 0,6 rad/s). |
| `mesure` : « mesure refusée : le robot est en marche normale (501), pas en course » | Mets le robot en course à la télécommande, puis relance la mesure. |
| `mesure` : « seuil refusé : 0,10 m/s est sous la vitesse minimale du pont » | Le pont de T2 n'est pas en consignes brutes : Ctrl+C, puis la commande du point 2 de l'étape M. |
| `mesure` n'envoie rien | Le pont n'est pas `pret` : regarde T3. |
| T3 reste `pas_en_marche` | Lis le message : assis ou pas démarré → debout et en marche, à la télécommande. |
| T3 dit `arret_verrouille` | L'ARRÊT de l'Atelier l'a posé : **Débloquer** (barre d'outils). |
| Le robot ne s'arrête pas seul (C4), ou la télécommande ne reprend pas la main (C5) | Télécommande, amortissement, **fin de la séance**. |
| « Lancer » : « le conteneur g1-jetson tourne déjà » | Le conteneur de l'étape P tourne encore : `g1-jetson journal --lignes 100000 >> ~/robot-g1/docs/releves/seance-3_relances.log 2>&1`, puis `g1-jetson arreter`, puis **Lancer**. |
| « Repérer » échoue | Robot bien sur la croix, dans le sens de la flèche ? Note le message, `ros2 topic echo --once /slam_info` et `g1-jetson journal 2>&1 \| tail -n 30`. |
| « Y aller » échoue tout de suite (« Désolé, je ne peux pas vous y emmener », robot immobile) | Quelque chose est à moins de 40 cm du robot (une personne, le portique, une chaise) : dégage 1 m autour de lui, puis **Y aller** de nouveau. Note où était le robot. |
| Le robot s'arrête en route entre « Essai à 2,5 m » et « 1 » | Le passage y est étroit sur la carte (section 2.3) : écarte ce qui gêne, ou renonce à « 1 » aujourd'hui et fais R3 sur « Essai à 2,5 m » (mets sa Distance à 0, puis K5). |
| Pas de petit état du recalage dans la barre d'état | Le recalage ne tourne pas. Les mires sont-elles enregistrées (`g1-mire mires --lieu seance`) ? Puis **Naviguer › Arrêter**, **Lancer**, **Repérer**. Son journal : `ls -t ~/robot-g1/journaux/atelier_recalage_*.log \| head -n 1`. |
| « Caméra de la tête muette : on continue sans recalage » | `ros2 topic hz /camera_tete/image/compressed` ; `g1-jetson journal 2>&1 \| grep -i camera_tete`. Si la RealSense a disparu : éteins et rallume le robot. |
| « Mire pas vue : on continue sans recalage » | La feuille est-elle à plat, éclairée, sans reflet, entière dans l'image (onglet de l'étape E4) ? Le robot est-il arrivé très tourné ? Tourne-le face à la mire à la télécommande, puis **Recaler maintenant**. Note le cas. |
| « Réglages de la caméra à vérifier : on continue sans recalage » | Fais K3 : la fenêtre donne l'inclinaison mesurée. Corrige les réglages, puis K5. |
| « Repérage douteux : on continue sans recalage » | La mire dit que le robot est à plus de 0,9 m ou 25° d'où il croit être. La feuille est-elle au bon endroit, **flèche dans le bon sens** (section 2.4) ? Sinon, le repérage a dérivé : robot sur la croix, **Repérer**. |
| « Position pas corrigée : on continue sans recalage » | Le repérage n'a pas pu être relancé depuis la mire : le robot garde son repérage d'avant. Note-le, avec `g1-jetson journal 2>&1 \| tail -n 40`. |
| « Recalage arrêté : obstacle » | Quelque chose est à moins de 40 cm du robot, ou il ne répond pas aux petits pas : dégage, puis **Recaler maintenant**. Note-le. |
| « Recalage arrêté : trop de pas » ou « trop long », ou « Recalé au mieux : … cm » | Le robot glisse plus que prévu. Note la précision affichée et ta mesure : je réglerai la tolérance. |
| « Recaler maintenant » grisé, ou « Recalage refusé : robot trop loin du point » | Le robot doit être arrêté, à moins de 1,5 m du point, et la navigation doit tourner. |
| Le robot oscille à la fin d'un trajet | Fais F5. |
| Badge orange « Enregistrement coupé » | Disque presque plein : la séance continue sans l'enregistrement ROS 2. Note l'heure. |
| « Lancer la démo » refusé | Lis le message : la démo a besoin de la navigation (**Lancer**) et du robot repéré (**Repérer**). |
| La démo reste « en pause » | C'est voulu après un ARRÊT : **Débloquer** s'il le faut, puis **Ramener à l'accueil**. Rien ne repart seul. |
| Quelque chose bouge sans qu'on l'ait demandé | Télécommande, amortissement, **fin de la séance**. |

**Plan B : la navigation sur le PC, au câble**, seulement si le conteneur ne marche pas (étape D ou
E). On fait alors E et F avec les commandes ci-dessous, **sans le recalage** (les étapes K, R et N sont
reportées) : les boutons « Repérer » et « Y aller » de l'Atelier ne servent qu'à la navigation qu'il a
lancée lui-même.

1. Dans T5, vérifie qu'**aucun conteneur ne tourne** sur le Jetson (sinon, deux ponts commanderaient le
   robot) :

   ```bash
   g1-jetson etat          # attendu : « aucun conteneur g1-jetson… »
   ```

2. Dans T2 (avec `robot.sh`), la navigation à 0,2 m/s au plus :

   ```bash
   g1-guide navigation --lieu seance --etage rdc --vitesse-max 0.2
   ```

3. Dans T5, le robot posé sur la croix, dans le sens de la flèche : le repérage en (0 ; 0 ; 0), puis
   son état (Ctrl+C pour quitter) :

   ```bash
   ros2 topic pub --once /reperage/demander std_msgs/msg/String "{data: '{\"id\": \"seance-3\", \"x\": 0, \"y\": 0, \"theta\": 0}'}"
   ros2 topic echo /reperage/etat --field data       # attendu : "etat": "repere"
   ```

4. Le trajet court (`essai_3m` est le nom interne de la salle « Essai à 2,5 m ») :

   ```bash
   g1-guide aller essai_3m
   ```

   **Ctrl+C n'arrête que l'affichage, pas le robot.** 15 s après l'arrivée, le robot revient seul sur
   la croix.
5. Pour arrêter le robot à tout moment (comme ARRÊT), dans T6 :

   ```bash
   g1-guide stop
   ```

---

## 5. Après la séance : ce qu'il faut me rapporter

Dis-moi **« séance 3 faite »**, avec :

1. la feuille remplie, `docs/releves/seance-3.md` (ou la fiche Word `Seance3_A_remplir.docx`
   enregistrée dans `docs/releves/`), avec **les tableaux des mesures copiés tels quels** ;
2. **le `.zip` de la boîte noire**, `docs/releves/seance-3_boite_noire.zip` (étape Fin), et les autres
   s'il y a eu plusieurs séances : avec lui, je revois chaque recalage, chaque trajet, les états du
   pont et du robot, et les journaux du conteneur ;
3. **les mesures en course**, `docs/releves/seance-3_course.jsonl` ;
4. s'il y en a : `seance-3_pilotage.log` (étape P), `seance-3_conteneur.log` et
   `seance-3_relances.log` ;
5. les messages d'erreur, copiés mot pour mot ;
6. ce que tu as vu aux deux taches de la carte (section 2.3), et une photo des mires au sol si tu peux.

Avec tes mesures, je réglerai avant le 18/12 :

- **le mode course** : le minimum du pont en course, ou la course refusée pour la démo si ses seuils
  sont trop hauts ;
- **la caméra de la tête** : sa hauteur, son avance et son inclinaison par défaut ;
- **le recalage** : la précision visée (6 cm aujourd'hui), la correction du repérage depuis la mire
  (gardée ou non), et une rotation finale aux points qui ont une mire si le robot arrive trop tourné ;
- **la carte** : les deux taches près de la croix et de « Essai à 2,5 m », si ce sont des traces du
  scan ;
- les conseils de « Vérifier le robot » et de `g1-jetson verifier` sur l'horloge du Jetson.
