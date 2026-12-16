# Comparer Qwen 2B et 4B sur Rémi

Depuis le Wi-Fi REMI, ouvrir http://192.168.0.105:18082 et actualiser la page.
Le menu « Modèle de Rémi » choisit le modèle pour tout le robot, donc aussi
pour les autres visiteurs. La génération est bloquée pendant le changement.
Le modèle actif est indiqué explicitement. Chaque réponse affiche le modèle
utilisé et son délai de génération, hors lecture vocale.

Le panneau de ressources indique CPU, GPU, RAM utilisée/disponible et swap.
Ces mesures concernent tout le robot, donc aussi les caméras, la voix et les
services natifs. La RAM affichée correspond à MemTotal - MemAvailable, pour
tenir compte du cache récupérable. Sur Jetson, elle inclut la mémoire partagée
avec le GPU. Le CPU est la moyenne des cœurs ; le GPU vient du compteur Jetson
`/sys/devices/gpu.0/load`. Ce ne sont pas des mesures électriques en watts.

Les compteurs sont échantillonnés chaque seconde et affichés environ toutes
les 1,5 secondes. Pour chaque réponse, la page montre le temps de calcul,
le délai jusqu'à son affichage (incluant la voix lorsqu'elle est cochée),
ainsi que les pics GPU et RAM globale échantillonnés pendant la génération.
Un pic plus court que l'intervalle d'échantillonnage peut être manqué.
Le compteur d'attente tourne pendant la requête.

## Modèles disponibles

| Choix | Poids sur le robot | Quantification |
|---|---|---|
| Qwen3.5 2B | `dialogue/modeles/qwen3.5-2b-q8_0.gguf` | Q8_0, installation initiale |
| Qwen3.5 4B | `dialogue/modeles/qwen3.5-4b-q4_k_m.gguf` | Q4_K_M, 2 740 937 888 octets |

Le 4B vient de `unsloth/Qwen3.5-4B-GGUF`, révision
`e87f176479d0855a907a41277aca2f8ee7a09523`, fichier `Qwen3.5-4B-Q4_K_M.gguf`.
SHA256 vérifié après téléchargement :
`00fe7986ff5f6b463e62455821146049db6f9313603938a70800d1fb69ef11a4`.
Origine et métadonnées dans `deploiement-jetson/qwen4b-origine.json`.
Le modèle d'origine est https://huggingface.co/Qwen/Qwen3.5-4B ; les poids
quantifiés sont disponibles sur https://huggingface.co/unsloth/Qwen3.5-4B-GGUF.
Le téléchargement et les inférences sont locaux/gratuits, sans API payante.

## Un seul moteur chargé

`client/models.py` demande l'arrêt de `remi-qwen.service` et attend sa fin
avant de charger l'autre modèle sur le même port local 18080. Les processus
du service sont tous arrêtés (KillMode=control-group). Un contrôle refuse le
chargement si un autre moteur du projet est encore présent hors de ce service.

Après arrêt, un conseil d'éviction POSIX vise uniquement le cache disque des
poids inactifs, sans purge globale des caches du robot. Le modèle inutilisé
reste sur le SSD pour pouvoir le recharger, sans processus ni allocation GPU.
Le contrôle final avec le 4B actif a constaté : un unique `llama-server`, aucun
mappage des poids 2B, zéro page des poids 2B résidente dans le cache disque,
et aucune utilisation du swap.

La page et les caméras restent disponibles pendant une bascule. Une génération
web en cours empêche le changement de modèle, ainsi qu'une bascule déjà en cours.
Une révision identifie chaque chargement : la page efface l'historique après
un changement global et le serveur refuse un ancien historique dont la révision
ne correspond plus. Le dernier choix est conservé dans `dialogue/modele-actif.txt`.
Au boot, le serveur web relance le modèle choisi.

## Conditions de comparaison

Même moteur llama.cpp CUDA existant, même contexte 4096, une requête à la fois,
quatre threads CPU, couches GPU 99, réflexion désactivée. Depuis la refonte d’accueil, les requêtes web et console partagent la
configuration `dialogue_config.py` : température 0,5, top-p 0,9, top-k 20,
pénalité de répétition 1,05, présence 0 et sortie maximale 256 tokens, avec
les mêmes fiches, consignes et limite d’historique. Les tailles et quantifications sont différentes :
il s'agit de comparer deux configurations utilisables, pas d'isoler l'effet
du nombre de paramètres à précision égale.

Avant la refonte d’accueil et à température 0,2, sur deux questions du test initial, les délais hors voix étaient 5,32 / 3,66 s
pour le 2B et 8,54 / 13,48 s pour le 4B. Les réponses n'avaient pas la même longueur.
Ces essais ne suffisent pas à conclure que le 4B est plus fiable : relire les
réponses et les références. Rapport complet :
`rapports/comparaison-qwen-2b-4b.json`. Les commandes « Dis… » sont traitées
localement ; elles ne permettent pas de comparer la qualité des modèles.

## Emplacements modifiés

Sous `/home/unitree/Projets/esme-g1/dialogue/` :

- `client/models.py` : contrôleur de chargement exclusif.
- `client/metrics.py` : échantillonnage léger des ressources, sans tegrastats permanent.
- `client/web.py`, `client/web.html` : API, sélecteur, historique et délai.
- `scripts/servir-jetson.sh` : lance le modèle choisi.
- `scripts/servir-web-jetson.sh` : lance la page, le moteur étant séparé.
- `scripts/discuter-jetson.sh` : console réutilisant le même service unique.
- `modele-actif.txt` : dernier choix ; `modeles/` : poids sur le SSD.
- `sources/qwen4b-origine.json` : origine exacte des poids.
- `sources/avant-selection-modele-20261106/client-et-scripts.tar.gz` : sauvegarde
  du programme avant cette modification.

Le service utilisateur est dans
`/home/unitree/.config/systemd/user/remi-qwen.service`, source conservée dans
`deploiement-jetson/remi-qwen.service`. Il est lancé par la page ou la console,
sans seconde instance. Le service web existant reste activé au boot.

Les sources sont copiées dans `Remi/INSIDE`. Les poids volumineux ne sont pas
dupliqués dans la partie destinée à Git. Les scripts PC « démarrer Qwen »
suivent les journaux du service plutôt que lancer un moteur concurrent.
Le lanceur d'arrêt web du PC arrête aussi ce nouveau service Qwen.
