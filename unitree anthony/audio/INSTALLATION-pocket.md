# Pocket TTS sur Rémi — 3 novembre 2026

L'installation est isolée dans `/home/unitree/Projets/esme-g1/audio/`.
Le Python système 3.8, Ubuntu, CUDA et les services Unitree sont conservés.
Aucun service distant de synthèse n'est utilisé. Les téléchargements initiaux
proviennent de GitHub, PyPI et Hugging Face.

## Fichiers sur le robot

| Chemin relatif à `audio/` | Contenu |
|---|---|
| `outils/uv/` | uv 0.9.8 ARM64, outil d'installation |
| `outils/python/` | CPython 3.11.14 autonome |
| `outils/pocket-tts-env/` | Environnement Python : Pocket TTS 4.0.1, PyTorch 2.6.0 CPU et dépendances |
| `voix/pocket-cache/` | Cache Hugging Face du modèle français et de la voix par défaut |
| `voix/pocket-francais.valide` | Marqueur créé après vérification d'un WAV non silencieux |
| `scripts/generer-phrase.py` | Choix du moteur, synthèse, normalisation et conversion PCM 16 kHz |
| `scripts/parler.py` | Verrou de lecture et appel du lecteur Unitree, volume temporaire |
| `sources/pocket-requirements.txt` | Versions exactes installées |
| `sources/uv-aarch64.tar.gz` | Archive de l'outil d'installation |
| `echantillons/test-pocket-francais.wav` | Premier test de synthèse, sans lecture |
| `cache/uv/` | Cache des téléchargements et installations |

L'environnement, le Python, uv et le modèle représentent environ **1,1 Go**,
hors cache d'installation. Depuis l'optimisation, un service utilisateur local
`remi-pocket-tts.service` conserve le modèle et la voix en mémoire sur CPU.
Il écoute seulement sur `127.0.0.1:18083`. Il est lancé à la première demande
Pocket, sans activation au boot. La première lecture charge le modèle ; les
suivantes évitent les imports et chargements répétés. Le téléchargement est
désactivé (`HF_HUB_OFFLINE=1`). Le service reste en mémoire jusqu'à son arrêt
ou au redémarrage du robot.

Fichier du service : `/home/unitree/.config/systemd/user/remi-pocket-tts.service`.
Sa source sur le PC est `Remi/audio/remi-pocket-tts.service`.
Pour libérer la mémoire, depuis le robot :

```bash
systemctl --user stop remi-pocket-tts.service
```

La prochaine demande Pocket le relancera. Le serveur Qwen utilise toujours son
propre processus sur le GPU ; Pocket ne le remplace pas.


## Modifications du dialogue

Sous `/home/unitree/Projets/esme-g1/dialogue/client/` :

- `chat.py` accepte le moteur vocal transmis par le serveur web.
- `web.py` valide les trois moteurs et le volume de 1 à 100.
- `web.html` présente le menu Piper / Pocket TTS / eSpeak NG et le volume.

Cocher « Faire parler Rémi », choisir le moteur puis envoyer la question.
Piper reste le choix initial. Le volume revient à sa valeur antérieure après
lecture. Le débit des commandes du terminal n'est pas appliqué à Pocket TTS.
Le sélecteur et le volume concernent les prochaines réponses, pas une lecture
déjà en cours. Les lectures restent sérialisées.

## Mesures et limites

Premier essai français : 2,64 secondes d'audio générées en 4,71 secondes,
hors import Python, chargement et téléchargement. Ce résultat est plus lent
que le temps réel sur notre Jetson ; il ne reprend pas les performances des
démonstrations faites sur d'autres processeurs.
Le résultat exact des trois lectures web figure dans
`../dialogue_esme/rapports/verification-trois-voix.json` après validation.
L'intelligibilité et la préférence de voix nécessitent une écoute humaine.

## Origine et réinstallation

Projet : https://github.com/kyutai-labs/pocket-tts (code sous licence MIT).
Utilisation : https://kyutai-labs.github.io/pocket-tts/CLI%20Commands/generate/.
Les conditions des poids et voix sont celles de leurs cartes de modèles ;
les dépendances et poids volumineux sont exclus des copies destinées à Git.

L'installation a utilisé uv avec `UV_PYTHON_INSTALL_DIR` et `UV_CACHE_DIR`
pointant vers les répertoires du tableau, puis :

```bash
audio/outils/uv/uv venv --python 3.11 audio/outils/pocket-tts-env
audio/outils/uv/uv pip install --python audio/outils/pocket-tts-env/bin/python \
  pocket-tts==4.0.1 torch==2.6.0
```

Le premier téléchargement de modèle a été réalisé avec `HF_HOME` pointant
sur `audio/voix/pocket-cache`, puis `pocket-tts generate --language french`.
Les révisions des poids sont épinglées par la configuration incluse dans
Pocket TTS 4.0.1. Une sauvegarde complète du robot inclura ces nouveaux fichiers ;
la sauvegarde du 27 octobre ne les contient pas.

## Optimisation de la latence et du rendu

Sur la même phrase et au même volume 80, le temps complet mesuré par le client web
est passé de 16,25 à 9,43 secondes, lecture comprise, avec Pocket déjà chargé.
C'est une mesure ponctuelle ; elle ne décrit pas la première lecture après reboot.
La synthèse attend encore le texte complet et la lecture attend le WAV complet.
Le streaming audio n'a pas été ajouté.

Pour Pocket seulement, `generer-phrase.py` applique un coupe-bas à 110 Hz, une
légère accentuation de présence, un ajustement du niveau moyen et une limitation
douce des pics. Le PCM reste en 16 kHz mono, format du lecteur Unitree. Sur le
premier échantillon conservé, le RMS est passé de 2760 à 6676 avant/après ce
traitement. L'amélioration perçue du timbre reste à confirmer à l'écoute.
Piper et eSpeak gardent leur traitement antérieur.


## Vérification et réglage du 9 novembre 2026

Le service était déjà chaud, environ 8,3 Gio de RAM disponibles et aucun swap utilisé.
La phrase courte prenait environ 4,5 s de synthèse seule, proche des 4,71 s de
l’essai initial. Aucune régression nette établie ; ne pas comparer ce chiffre aux
9,43 s anciens qui incluaient la lecture. Une réponse longue augmente fortement
l’attente puisque le fichier complet est encore attendu avant de lire.

Pocket 4.0.1 exécute `torch.set_num_threads(1)` à l’import : nos variables OMP/MKL
ne fixaient donc pas le nombre de threads effectif demandé. Le nouveau
`scripts/servir-pocket.py` importe le serveur puis applique `REMI_POCKET_THREADS=4`.
L’unité utilisateur appelle ce lanceur ; aucun paquet ni poids n’a été modifié.

Sur la même phrase avec graine 42 (2 essais par configuration) :

| Configuration CPU | Synthèse moyenne |
|---|---:|
| Float32, 1 thread | 4,48 s |
| Float32, 2 threads | 4,50 s |
| Float32, 4 threads, retenu | 3,96 s |
| INT8, 4 threads, rejeté | 4,20 s |

Gain contrôlé environ 12 %, au prix de davantage de parallélisme CPU. L’INT8
fonctionne via QNNPACK mais n’améliore pas la vitesse dans ce test ; il n’est pas
activé. Le RSS maximal cumulatif du processus de benchmark ne mesure pas un
éventuel gain de mémoire INT8. Aucun changement de voix ou de traitement sonore.

Après redémarrage du service : phrase courte 4,10 / 3,86 s ; phrase de 133 caractères
environ 11,07 / 11,12 s, contre 13,39 / 13,58 s avant. La sortie HTTP n’est pas
ensemencée et sa durée varie ; le test contrôlé est la meilleure comparaison.
Rapports : `audio/rapports/benchmark-pocket-2026-11-09.jsonl` et
`audio/rapports/optimisation-pocket-2026-11-09.json` sur le PC.

Le GPU n’a pas été activé. Le PyTorch présent est `2.6.0+cpu` sans CUDA. Pocket
requiert PyTorch 2.5+ et son serveur standard n’expose pas de choix GPU. La matrice
NVIDIA associe les builds 2.5+ à JetPack 6+, tandis que Rémi reste en JetPack 5.
Un portage GPU demande donc une étude d’environnement compatible (ou une autre
implémentation), pas un `--device cuda` ajouté au service. Le gain sur Orin et la
coexistence avec Qwen restent à mesurer. Références :
[Kyutai](https://github.com/kyutai-labs/pocket-tts#running-on-gpu),
[NVIDIA](https://docs.nvidia.com/deeplearning/frameworks/install-pytorch-jetson-platform-release-notes/pytorch-jetson-rel.html).

Pour revenir au parallélisme antérieur sans toucher aux paquets, définir
`Environment=REMI_POCKET_THREADS=1` dans l’unité, puis `systemctl --user daemon-reload`
et `systemctl --user restart remi-pocket-tts.service`, hors lecture en cours.
L’ancienne unité est également conservée sur le robot dans
`audio/sources/remi-pocket-tts-avant-20261109.service`.

La prochaine amélioration de latence à étudier est la lecture progressive avec
un tampon suffisant : sur Orin la synthèse reste plus lente que le temps réel,
donc lire immédiatement le premier fragment sans tampon provoquerait des coupures.
