# Rémi — essais de démo sur bomboclat

Prévoir 30 minutes. Choisir le rez-de-chaussée de `bomboclat`. Garder l’allée et la zone d’arrivée libres, avec un opérateur à la télécommande. Le MID‑360 avait manqué un tabouret bas placé à 30 cm. Pour l’essai d’obstacle, utiliser un carton vertical visible à hauteur du LiDAR et laisser Rémi immobile.

## 0–5 min · Démarrage et repérage

1. Connecter le PC au Wi-Fi **REMI**. Si Atelier est déjà ouvert, faire **Naviguer → Arrêter → Lancer** pour recharger le lieu. Rafraîchir la page si la liste des points est ancienne.
2. Si le LiDAR ne publie pas après le démarrage, lancer `bash ~/Projets/Remi/lanceurs/robot/retablir-lidar.sh` et attendre la confirmation pour `/points`.
3. Placer Rémi sur Accueil, orienté comme la flèche, et cliquer **Repérer**. S’il est ailleurs ou orienté autrement, cliquer **Le robot n’est pas sur l’accueil**, puis cliquer-glisser sur le plan dans son orientation réelle. Vérifier que l’avatar est cohérent avec le robot.
4. Vérifier que **Démo allée** et **Approche 1** apparaissent. Dans **Visite guidée**, laisser **Puis retour au point principal** décoché.

## 5–15 min · Essais de marche

| Essai | Action | Critère de réussite |
|---|---|---|
| Démo courte | Depuis Accueil, **Y aller → Démo allée** | Rémi fait environ 1 m tout droit et reste à l’arrivée. |
| Deuxième destination | Depuis Démo allée, **Y aller → Approche 1** | Rémi parcourt environ 50 cm supplémentaires et s’immobilise. Depuis Accueil, ce trajet fait environ 1,5 m. |
| Retour volontaire | Si l’aller est stable et le passage libre, **Y aller → Accueil** | Rémi revient et prend l’orientation de la flèche. Cet essai introduit une rotation. |

Si un essai se bloque, annuler le trajet avant de déplacer Rémi ou de refaire le repérage. Noter l’heure, la destination et le mouvement observé. Faire au plus une reprise du trajet court après avoir vérifié le repérage et le passage.

## 15–25 min · Diagnostic ou extension

- **Démo courte réussie.** Refaire une fois le trajet de 1 m pour vérifier qu’il se répète. Essayer le point 1 seulement si l’arrivée est dégagée.
- **Démo courte bloquée.** Lire les dernières lignes du Jetson avec la commande ci-dessous. Un échec du planificateur et un arrêt anticollision demandent des diagnostics différents.
- **Obstacle visible à l’arrêt.** Pour documenter la perception, présenter un carton vertical à hauteur du LiDAR avec le trajet annulé. Garder les personnes hors de l’allée et enlever le carton avant toute commande de marche.

```bash
cd ~/Projets
G1_HOST=192.168.0.105 bash Remi/lanceurs/robot/connecter-robot.sh \
  -o BatchMode=yes -o ConnectTimeout=5 'docker logs --tail 160 g1-jetson 2>&1' \
  | rg -i 'arret polygon|slowdown|failed to generate|no valid path|progrès|echec|masque'
```

| Dernier signal | Lecture |
|---|---|
| `failed to generate a valid path` | Le planificateur ne trouve plus de trajet complet. Relever la destination et vérifier si l’arrivée est encombrée. |
| `stop due to arret polygon` | Le moniteur anticollision a coupé la marche. Relever si Rémi avançait ou tournait, et ce qui était proche de lui. |
| `slowdown`, puis `aucun progrès` | Le guide a abandonné après une phase de ralentissement. Conserver les lignes intermédiaires. |

## 25–30 min · Démo ou repli

Montrer **Démo allée** si le trajet a réussi. Si la marche reste bloquée, montrer en réel le scan 3D du labo, le point d’Accueil et le repérage de Rémi à l’arrêt. Présenter cette séquence comme une démo de cartographie et de localisation. Le résultat de la marche reste à valider.
