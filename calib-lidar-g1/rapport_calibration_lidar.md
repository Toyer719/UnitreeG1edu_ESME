# Répétabilité du LiDAR sur le G1 EDU en équilibre debout

**Jiajun Shen · ESME · 14 décembre 2026 · Paris**

Le balayage natif présente 12 intervalles supérieurs à 150 ms. Sur la même séance, le nuage 3D reste sous 116 ms entre deux trames. La coupe à 90 secteurs donne la dispersion médiane la plus faible, **123 mm**, avec une résolution angulaire de 4°. Pour la prochaine séance, conserver les deux flux afin de comparer leur précision sur une cible de distance connue.

## Conditions et posture

L’enregistrement `static_20261214_153455` couvre 120 s, de 15 h 35 min 35,752 s à 15 h 37 min 35,752 s, heure de Paris. Il contient 577 444 messages, sans image ni vidéo. Les résultats proviennent de l’analyse hors ligne de cette seule prise sur le robot réel.

Sur les 125 003 messages de `/lowstate`, la composante de tangage de `imu_state.rpy` varie de 1,753° à 2,245°, soit **0,492° crête à crête**. Le roulis varie de 0,097° crête à crête. Entre deux fenêtres adjacentes de 100 ms, la plus grande variation du tangage médian atteint 0,0625°. Ces observations ne suffisent pas à attribuer les variations de distance aux mouvements du robot.

## Régularité des trames

Pour chaque flux, on soustrait les horodatages d’en-tête de deux messages consécutifs dans l’ordre d’enregistrement. Le seuil retenu est strictement supérieur à 150 ms. La fréquence moyenne est le nombre d’intervalles divisé par la durée entre le premier et le dernier horodatage.

| Flux | Trames | Fréquence | Intervalle médian | Maximum | Au-delà de 150 ms |
|---|---:|---:|---:|---:|---:|
| `/scan` | 1 182 | 9,85 Hz | 100,32 ms | 301,07 ms | 12 |
| `/utlidar/cloud_livox_mid360` | 1 196 | 9,96 Hz | 100,25 ms | 115,87 ms | 0 |

![Intervalles entre trames et instants des douze dépassements sur le balayage natif](figures/intervalles.svg)

L’intervalle le plus long commence à 42,75 s sur `/scan`. Les deux coupes sont calculées hors ligne à partir des mêmes 1 196 nuages. Le résultat de zéro dépassement concerne ce flux commun. En l’absence de numéros de séquence, on ne peut pas déduire le nombre de trames perdues.

## Répétabilité des distances

Le balayage natif comporte 360 directions dans `base_link`. On écarte les valeurs non finies et les distances hors de la plage de 0,20 à 20,00 m, sans interpolation.

Dans `livox_frame`, on sélectionne les points de coordonnées finies dont la hauteur est comprise entre −5 et +5 cm et dont la distance horizontale est strictement positive. On conserve la distance horizontale minimale dans chaque secteur de 4° ou de 2,65° environ. Les centres des secteurs sont espacés de 360° / N, de +x vers +y autour de +z.

Pour chaque direction comportant au moins deux retours valides, on calcule l’écart-type des distances avec le diviseur n − 1. La médiane de ces écarts-types décrit la dispersion. La référence de chaque direction est sa propre distance médiane sur les 120 s. Une direction compte une fois comme anomalie si elle ne fournit aucun retour valide ou si l’écart absolu à sa référence dépasse 100 mm.

![Dispersion médiane et part des directions en anomalie pour le balayage natif et les deux coupes](figures/repetabilite.svg)

| Représentation | Écart-type médian | Sans retour | Écart > 100 mm | Total moyen par trame | Part des directions |
|---|---:|---:|---:|---:|---:|
| `/scan` · 360 directions | 294,95 mm | 44,92 | 84,33 | 129,25 | 35,90 % |
| Coupe · 90 secteurs | 123,30 mm | 13,07 | 8,86 | 21,93 | 24,37 % |
| Coupe · 136 secteurs | 161,04 mm | 22,52 | 13,81 | 36,32 | 26,71 % |

Les moyennes sont arrondies séparément. La dispersion repose respectivement sur 321, 90 et 134 directions. Les taux d’anomalie prennent en compte toutes les directions, y compris celles sans retour.

## Interprétation et suite

La part de directions en anomalie diminue de **11,53 points** pour la coupe à 90 secteurs et de **9,19 points** pour celle à 136 secteurs. La coupe à 90 secteurs regroupe davantage de directions voisines. Cette réduction de la résolution angulaire peut masquer des détails étroits. Le repère, les occultations et les règles de sélection des retours changent aussi entre les représentations.

Aucune distance de référence externe n’a été relevée. Les 295 mm observés sur `/scan` décrivent la dispersion médiane par direction. Ils ne mesurent pas une erreur absolue de 295 mm.

Après les congés, mesurer au mètre ruban la distance entre un repère fixe du LiDAR et une cible plane, à 0,80, 1,00, 2,00 et 3,00 m. Documenter le décalage entre le repère physique et l’origine du capteur, conserver la même orientation et répéter les prises de 30 s. Sur les directions qui voient la cible, comparer les distances dans un repère commun et publier séparément le biais signé, la dispersion et la part de retours manquants.

[Mesures agrégées au format CSV](mesures.csv) · [Procédure d’acquisition](README.md)
