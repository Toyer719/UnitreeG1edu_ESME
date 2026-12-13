# Feuille de résultats : séance robot n° 3 (date : …)

Tutoriel : `docs/tutoriel-seance-3.md`. Remplis au fur et à mesure : ce que tu as vu, mot pour mot quand
c'est un message, et OK ou NON. Pour les mesures (étape M), **copie le tableau affiché par la commande**
dans les notes libres, en bas. Les mesures au mètre ruban : en centimètres.

**Batterie au début / à la fin (et aux recharges) :**
**Lieu : même croix que le 27/10 ? (oui / non) :**
**Services `unitree_slam` et `lidar_driver` : arrêtés au début ? démarrés par « Vérifier le robot » (A2) ? :**
**Heures de début des étapes** (pour retrouver chaque essai dans le rapport de séance) : A … · D … · M … ·
C … · P … · T … · E … · F … · K … · R … · N … · V … · Fin …

## Avant la séance (la veille et le matin)

| N° | Point vérifié | Attendu | Constaté | OK ? |
|---|---|---|---|---|
| B0 | La veille : `tests_e2e/tout.sh 16 19 20 36 45 46 47 48` ; `g1-jetson construire` ; `nvidia-smi` | « 8 / 8 » ; image à jour ; le tableau de la carte graphique | | |
| B1 | Les 3 mires imprimées à 100 %, mesurées à la règle | trait : 100 mm ; carré noir : 150 mm (sinon, la vraie mesure, tapée dans « Côté ») | | |
| B2 | Les 3 mires posées : place du centre du carré, mesurée depuis la croix | n° 0 : x 0,80 ; y 0 · n° 1 : x 3,30 ; y 0 · n° 2 : x 4,55 ; y −0,05 (flèche vers la croix) ; à 2 cm près | | |
| B3 | Les deux taches de la carte : à 40 cm de la croix (12 cm derrière, 38 cm à droite) ; à 2,73 m devant la croix et 27 cm à gauche | ce qu'il y a là en vrai (rien, un pied de table, une chaise…) ; largeur libre du passage vers « 1 » | | |

## La séance

| N° | Point vérifié | Attendu | Constaté | OK ? |
|---|---|---|---|---|
| A1 | Branchement, `robot.sh`, l'Atelier lancé pour la journée | « le robot répond » ; l'Atelier s'ouvre | | |
| A2 | Vérifier le robot (accueil, carte Robot réel) | batterie ; services de cartographie démarrés en … s ; lignes pas OK et leur texte (attendues : heure du Jetson, image du conteneur, caméra de la tête, mode) | | |
| A3 | Ouvrir la séance (lieu « Séance robot ») | badge « Séance » avec un point rouge ; heure | | |
| D1 | `g1-jetson envoyer` | « image g1-jetson:arm64 chargée sur le Jetson (empreinte …) » ; durée ; empreinte | | |
| D2 | `g1-jetson verifier`, puis Vérifier le robot | seule ligne PROBLÈME : l'horloge du Jetson (écart : … s) ; « OK caméra de la tête : RealSense /dev/video… » ; sujets du robot vus ; « Le Jetson a la même image du conteneur que le PC. » | | |
| M0 | Robot en course, pont en consignes brutes, `/pont/etat` | `pret`, « Prêt, en mode course », `fsm` 802, `course` true | | |
| M1 | Seuil en avant, en course : 0,10 à 0,30 m/s | le tableau ; « seuil : … m/s » | | |
| M2 | Seuil de côté, en course : 0,10 à 0,25 m/s | le tableau ; « seuil : … m/s » | | |
| M3 | Seuil de rotation, en course : 0,1 à 0,5 rad/s | le tableau ; « seuil : … rad/s » | | |
| M4 | Latence et arrêt à 0,2 m/s, en course | vitesse atteinte, retard, montée, arrêt, dépassement (m) | | |
| M5 | En course, à l'oreille et à l'œil | moins de bruit ? marche plus souple ? | | |
| C1 | Pont normal, en course : 0,1 m/s demandé | 7105 à (0,2 ; 0 ; 0), le robot marche | | |
| C4 | Pont tué pendant la marche : en course, puis en marche normale | **arrêt seul en moins de 1 s**, deux fois | | |
| C5 | Télécommande pendant que le pont envoie : en course, puis en marche normale | **la télécommande gagne**, deux fois | | |
| C6 | Robot assis, ordre de marche | `pas_en_marche` (« assis »), aucun pas ; retour en marche : `pret` sans mouvement | | |
| P1 | Option : danse 604 demandée en course (robot tenu au portique) | refusée : « Le robot est en mode course : … Passez en marche normale à la télécommande, puis recommencez. » ; rien ne bouge | | |
| P2 | Option : danse 604 en marche normale ; journal gardé, `g1-jetson arreter` | elle se joue ; durée ; mode à la fin (501 ou 801) ; `seance-3_pilotage.log` écrit | | |
| T1 | Hauteur de la caméra de la tête (du sol au centre de l'objectif) | … cm (réglage d'avant : 120) | | |
| T2 | Avance de la caméra (fil à plomb → milieu des chevilles) | … cm (réglage d'avant : 6) | | |
| T3 | Réglages du robot enregistrés | hauteur, avance ; « Se recaler à chaque arrivée… » décoché | | |
| E1 | Lancer, puis Repérer (1804) depuis l'Atelier | « Repéré » en moins de 20 s ; texte de la réponse ; durée | | |
| E2 | `/unitree/slam_relocation/odom` | fréquence | | |
| E3 | Précision du repérage, 2 mesures au mètre ruban | moins de 10 cm | | |
| E4 | Caméra de la tête : fréquence, image dans le navigateur, Vérifier le robot | environ 10 images par seconde ; la mire n° 0 entière dans l'image ; ligne « Caméra de la tête » OK | | |
| F1 | Y aller « Essai à 2,5 m » à 0,2 m/s (sans recalage) | « Arrivé » ; durée ; écart au point (2,30 m de la croix) | | |
| F2 | Retour seul à l'accueil, rotation finale | une seule rotation ; écart à la croix (cm) et à la flèche (°) | | |
| F3 | ARRÊT à mi-chemin, puis Débloquer | arrêt net ; « Débloquer » ; rien ne repart (il faut refaire « Y aller ») | | |
| F4 | Écart à la croix au retour, sans recalage | moins de 30 cm | | |
| F5 | Spin de 90° (si F2 oscille) | dépassement (°) ; réglages du guide ; une seule rotation ensuite | | |
| K1 | Recaler maintenant, sur la croix (mire n° 0) | « Recalé à … cm (Accueil) » ; Écart (position corrigée ?) ; Précision ; Petits pas ; durée ; écart à la croix au mètre ruban : 6 cm et 4° au plus | | |
| K2 | « Mire vue : à … m » comparé au mètre ruban (objectif → centre de la mire) | à 5 cm près ; pixels de côté | | |
| K3 | Ce que la mire dit des réglages (journal : `cohérence`) | `z_m`, `inclinaison_deg`, `tangage_deg` proches de 0 ; ou le message « … penche de N° … » | | |
| K4 | Robot reculé de 30 cm et tourné de 10°, Recaler maintenant | il revient sur la croix ; nombre de pas ; durée ; écart final (cm, °) | | |
| K5 | Navigation relancée, recalage automatique recoché | inclinaison retenue : … ° ; « Repéré » ; K3 relu si l'inclinaison a changé | | |
| R1 | Y aller « Essai à 2,5 m » : recalage à 1 m de la mire n° 1 | « Recalé à … cm » ; Écart ; Précision ; Petits pas ; durée ; distance pieds → mire : 1,00 m à 6 cm près, face à la mire | | |
| R2 | Retour seul, recalage à l'accueil | « au retour à l'accueil » ; « Recalé à … cm (Accueil) » ; écart à la croix : 6 cm au plus | | |
| R3 | Y aller « 1 » : arrêt sur la mire n° 2 (0 m) | « Sans voir la mire : 0,8 m » ; écart pieds → centre de la mire : 10 cm au plus ; angle avec la flèche ; la feuille a-t-elle glissé ? | | |
| R4 | **ARRÊT pendant un recalage** | arrêt tout de suite ; « Recalage annulé par l'ARRÊT » ; **rien ne bouge** pendant 20 s, ni après « Débloquer » (20 s) | | |
| R5 | Mire n° 1 cachée par une feuille blanche | « Mire pas vue : on continue sans recalage » ; le robot ne se replace pas ; le retour part | | |
| R6 | Option : « Annuler » pendant un recalage | « Recalage annulé : le robot ne se replace plus… » ; le retour part quand même | | |
| R7 | Sur toute l'étape : la mire vue du premier coup ? | nombre d'arrivées, de « Mire pas vue », de « position corrigée » ; robot trop tourné à l'arrivée ? | | |
| N1 | Un tour sans attendre : Essai à 2,5 m → 1 → Accueil | à chaque arrivée : état du recalage, écart au mètre ruban ; durée du tour | | |
| N2 | Le même tour deux fois de suite | les écarts ne grandissent pas | | |
| N3 | Un trajet en course (si les seuils de M le permettent) | pastille « Robot prêt, course » puis « En course » ; arrivée ; recalage : glisse-t-il plus ? | | |
| V1 | Option : la voix par le haut-parleur du robot, à 20 % puis de 10 en 10 | son net ; volume retenu | | |
| V2 | Option : démo d'accueil, une visite « Essai à 2,5 m », une visite « 1 » | salutation, accompagnement, arrivée, recalage, retour seul | | |
| V3 | Option : ARRÊT pendant une visite | arrêt net ; démo « en pause » ; rien ne repart après « Débloquer » ; « Ramener à l'accueil » | | |
| Fin | Plus rien sur le Jetson (`g1-jetson etat`) | « aucun conteneur g1-jetson » (sinon journal gardé, puis `g1-jetson arreter`) | | |
| Z1 | Terminer la séance, rapport de séance | rapport en moins d'une minute ; les recalages dans la chronologie ; ce qui étonne | | |
| Z2 | `g1-seance exporter derniere --sortie …` ; copie de `course.jsonl` | `seance-3_boite_noire.zip` et `seance-3_course.jsonl` dans `docs/releves/` ; taille | | |

## Les mesures en course (étape M)

| Consigne | Vitesse atteinte | Parcouru | Marche ? |
|---|---|---|---|
| en avant 0,10 m/s | | | |
| en avant 0,15 m/s | | | |
| en avant 0,20 m/s | | | |
| en avant 0,25 m/s | | | |
| en avant 0,30 m/s | | | |
| de côté 0,10 m/s | | | |
| de côté 0,15 m/s | | | |
| de côté 0,20 m/s | | | |
| de côté 0,25 m/s | | | |
| rotation 0,1 rad/s | | | |
| rotation 0,2 rad/s | | | |
| rotation 0,3 rad/s | | | |
| rotation 0,4 rad/s | | | |
| rotation 0,5 rad/s | | | |

**Seuils en course :** en avant … m/s · de côté … m/s · rotation … rad/s
(rappel, en marche normale, le 10/11 : 0,12 m/s · 0,12 m/s · 0,15 à 0,20 rad/s)

## Les recalages (étapes K, R et N)

| Essai | Point | Résultat affiché | Écart carte / mire | Précision affichée | Petits pas | Durée | Mesure au mètre ruban |
|---|---|---|---|---|---|---|---|
| K1 | Accueil (à la main) | | | | | | |
| K4 | Accueil (reculé de 30 cm) | | | | | | |
| R1 | Essai à 2,5 m (1 m) | | | | | | |
| R2 | Accueil (au retour) | | | | | | |
| R3 | 1 (sur la mire) | | | | | | |
| N1 | Essai à 2,5 m | | | | | | |
| N1 | 1 | | | | | | |
| N1 | Accueil | | | | | | |
| N2 | Essai à 2,5 m | | | | | | |
| N2 | 1 | | | | | | |
| N2 | Accueil | | | | | | |
| N3 | Essai à 2,5 m (en course) | | | | | | |

## Notes libres

(tableaux des mesures copiés tels quels, messages d'erreur mot pour mot, ce qui a surpris, durées…)
