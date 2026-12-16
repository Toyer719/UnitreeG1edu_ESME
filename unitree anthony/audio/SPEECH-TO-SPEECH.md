# Conversation vocale locale — 10 novembre 2026

## Fonctionnement retenu

Le bouton **Conversation en temps réel** du site utilise le **micro du G1**.
La première version fonctionne par tours de parole :

```text
micro du robot → Vosk français → Qwen + fiches ESME → Piper (ou voix choisie)
        écoute                   calcul               micro suspendu
```

Un modèle speech-to-speech unique n’est pas nécessaire pour ce premier essai :
la chaîne conserve Qwen, ses fiches ESME et les synthétiseurs déjà installés.
Ce n’est pas encore une conversation en duplex : on ne peut pas interrompre
Rémi par la voix pendant sa réponse. Le bouton Arrêter reste disponible.

## Utilisation

1. Sur le Wi-Fi REMI, ouvrir `http://192.168.0.105:18082` et actualiser avec Ctrl+F5.
2. Choisir Piper pour commencer, puis cliquer sur Conversation en temps réel.
3. Attendre « Je t’écoute », parler près du robot, puis marquer une pause.
4. La transcription apparaît, puis la réponse et sa lecture sur le haut-parleur du G1.
5. Cliquer sur Arrêter pour terminer. Garder la page visible pendant l’échange.

Le niveau sonore et le texte provisoire permettent de contrôler la réception.
Les autres voix restent sélectionnables, mais Pocket et Melo peuvent fortement
augmenter l’attente. Le moteur et le volume sont choisis avant de lancer la session.
Une conversation utilise le robot entier : le chat texte et le changement de Qwen
sont indisponibles pendant ce temps. Une autre page voit que Rémi est occupé.

## Microphone et reconnaissance

Le flux natif est reçu en lecture seule sur **239.168.123.161:5555**, via eth0,
source 192.168.123.161 : PCM16 mono 16 kHz. Le SDK officiel documente ce flux ;
notre sonde a reçu 32 paquets de 5120 octets en environ 5 secondes.
Il n’est pas nécessaire d’activer l’ASR natif Unitree ni d’utiliser un micro navigateur.

Reconnaissance : **Vosk 0.3.45**, modèle **vosk-model-small-fr-0.22** (archive 42,2 Mo),
CPU, bibliothèques configurées sur un thread. Python 3.11 isolé, aucun changement
du Python système, de CUDA ou du firmware. Aucun service de transcription distant.
Les révisions, dépendances et empreinte du modèle sont enregistrées dans les sources.

L’application ouvre son récepteur uniquement pendant l’écoute et le ferme avant
le calcul et la lecture. Elle ne coupe pas physiquement le microphone constructeur
et ne modifie pas les services audio natifs. Aucun son utilisateur n’est enregistré
sur disque. Le modèle Vosk reste chargé pendant la session, puis le processus
est arrêté et sa mémoire libérée. Aucun processus STT n’est lancé au démarrage
sans activation du bouton.

## Sessions, arrêt et historique

- Une seule session à la fois, via le même verrou que les demandes web Qwen.
- Jeton aléatoire propre à la page ; seuls ses appels reçoivent les transcriptions
  et peuvent arrêter/renouveler sa session. Les états publics n’exposent pas les textes.
- Arrêt lorsque la page devient cachée ou est quittée ; requête keepalive de fermeture.
- Si le navigateur disparaît sans prévenir, arrêt après environ 25 s sans heartbeat.
- Arrêt après environ 90 s sans parole et durée maximale de session de 15 minutes.
- L’arrêt coupe le processus micro immédiatement. Pendant une génération Qwen,
  le calcul déjà engagé peut finir avant libération du verrou ; la voix suivante
  n’est pas lancée. Pendant la lecture, SIGINT interrompt le groupe audio en laissant
  au lecteur Unitree le temps de stopper et restaurer le volume temporaire.
- Une pause de 0,7 s après la voix réduit la reprise d’échos résiduels.
- Historique limité à trois tours et 2400 caractères côté serveur, effacé à la fin.
  La page garde ses messages en mémoire jusqu’à son actualisation/fermeture.

## Réponses orales et ancrage ESME

En conversation seulement : une ou deux phrases courtes visées, environ 35 mots,
et plafond de 96 tokens de sortie. Les deux tailles Qwen reçoivent le même réglage.
Le chat texte conserve le plafond et le profil précédents. Le texte de la réponse
est publié dans l’état de session avant la lecture, sans attendre sa fin.
Le temps « calcul + voix » exclut le temps passé à parler au micro et comprend
la courte pause de reprise ; il ne représente pas la latence depuis la fin de phrase.

Le test a révélé qu’une question très générale sur les formations pouvait perdre
tous ses documents au seuil lexical. `documentation.py` sélectionne maintenant les
fiches école, cursus ingénieur et domaines pour ce cas, en conservant le routage
spécifique et les questions de suivi. Ce correctif s’applique aussi au chat texte.
Cela améliore l’ancrage mais ne garantit pas l’absence d’erreurs de Qwen.

## Chemins

Base robot : `/home/unitree/Projets/esme-g1/`.

| Source sur le PC dans Remi | Destination robot | Rôle |
|---|---|---|
| `audio/ecouter-vosk.py` | `audio/scripts/ecouter-vosk.py` | Récepteur micro et reconnaissance, protocole JSON local |
| `audio/vosk-requirements.txt` | `audio/sources/vosk-requirements.txt` | Versions installées |
| `audio/vosk-origine.json` | `audio/sources/vosk-origine.json` | Origine et SHA256 de l’archive |
| `dialogue_esme/conversation.py` | `dialogue/client/conversation.py` | Session, verrou, alternance, arrêt et bail |
| `dialogue_esme/web.py` et `web.html` | `dialogue/client/` | API et bouton |
| `dialogue_esme/chat.py` | `dialogue/client/chat.py` | Lecture interruptible |
| `dialogue_esme/documentation.py` | `dialogue/client/documentation.py` | Récupération des fiches générales |

Environnement : `audio/outils/vosk-env/`. Modèle : `audio/voix/vosk-model-small-fr-0.22/`.
Pas de nouveau service systemd ni de port HTTP : le worker est enfant du serveur
web existant et meurt avec lui. `installer-dialogue-local.sh` inclut les nouvelles
sources ; il n’installe pas les poids/dépendances à partir d’une Jetson vide.
Les copies partageables sont synchronisées dans INSIDE ; les poids et caches restent
exclus des sources Git. La sauvegarde intégrale du 27 octobre est antérieure à cet ajout.

## API et validation

`POST /conversation/start` reçoit moteur, volume, modèle/révision et historique.
`GET /api/conversation?after=N` utilise le header `X-Conversation-Token` pour les
événements privés. `POST /conversation/heartbeat` et `/conversation/stop` reçoivent
le jeton. Les POST externes sont refusés par le contrôle d’origine existant.
Le micro n’est ouvert ni par les requêtes GET ni par un chargement de page.

Vérifications conservées dans `audio/rapports/` :

- Phrase synthétique française de 3,43 s : modèle chargé en 0,45 s, transcription
  du fichier en 1,89 s. Ce n’est pas une mesure de fin de phrase sur une voix humaine.
- Démarrage/arrêt via le vrai site et micro natif : phases loading/listening,
  niveau reçu, worker environ 233 Mio RSS, aucun worker restant après l’arrêt.
- Arrêt d’une lecture réelle demandé à 3 s : retour à 3,95 s, volume 73 avant/après.
- Tests unitaires/HTTP : cycle, exclusion, confidentialité, bail, arrêt pendant Qwen
  et voix, paramètres et origine, questions générales et suivi documentaire.
- Syntaxe JavaScript et cycle d’interface vérifiés avec QuickJS dans un environnement
  DOM simulé ; ce n’est pas un essai automatisé dans Firefox.

Les performances et erreurs de reconnaissance avec la voix d’Anthony, à distance
et dans le bruit des JPO restent à valider. Les noms propres comme ESME peuvent
être mal reconnus. Si cette qualité est insuffisante, comparer ensuite un Whisper
multilingue léger ; ne pas augmenter les modèles sans mesurer mémoire et délais.

Tests PC :

```bash
python3 -m unittest discover -s ~/Projets/Remi/dialogue_esme/tests -v
```

## Sources techniques

- [Vosk : modèles](https://alphacephei.com/vosk/models)
- [SDK Unitree : flux microphone](https://github.com/unitreerobotics/unitree_sdk2/blob/master/example/g1/audio/g1_audio_client_example.cpp)

Le code du SDK complet d’exemple n’est pas exécuté : il contient d’autres actions
audio/éclairage inutiles ici. Notre récepteur est uniquement passif.
