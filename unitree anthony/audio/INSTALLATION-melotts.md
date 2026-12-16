# Essai MeloTTS français — 10 novembre 2026

Essai isolé sur la Jetson Orin NX de Rémi. Aucun changement de CUDA, de Python système ni des services constructeur. Depuis l’intégration ci-dessous, MeloTTS est le quatrième choix du site web.

## Emplacements

Tous les chemins robot ci-dessous sont relatifs à `/home/unitree/Projets/esme-g1/audio/`.

| Chemin robot | Rôle |
|---|---|
| `outils/melotts/` | Clone officiel MyShell, commit épinglé, imports linguistiques adaptés |
| `outils/melotts-env/` | Python 3.11 isolé, torch 2.6.0 CPU, torchaudio et dépendances françaises |
| `voix/melotts-fr/` | Configuration et poids français (~199 Mio) |
| `voix/melotts-bert-fr/` | BERT français et tokenizer (~425 Mio) |
| `scripts/tester-melotts.py` | Synthèse et mesures uniquement, sans lecture sonore |
| `scripts/preparer-melotts-fr.py` | Adaptation reproductible du clone isolé |
| `sources/melotts-origine.json` | Dépôt, commits des modèles et SHA256 |
| `sources/melotts-requirements.txt` | Versions installées |
| `echantillons/test-melotts-francais.wav` | Phrase courte pour écoute |
| `echantillons/test-melotts-long.wav` | Texte long de comparaison, sans lecture |
| `echantillons/mesure-melotts-*.json` | Mesures exportées sur le PC dans `audio/rapports/` |

Sur le PC, les sources partageables sont dans `Remi/audio/` : scripts ci-dessus,
`melotts-francais.patch`, `melotts-origine.json`, `melotts-requirements.txt`, ce guide
et les rapports. INSIDE conserve leurs copies ; les environnements et poids ne
sont pas copiés dans les sources destinées à Git.

L’environnement Python occupe environ 1,2 Gio, les deux modèles environ 624 Mio,
et le clone environ 29 Mio, hors caches d’installation. Les premiers gros fichiers
ont été téléchargés sur le PC puis transférés par Ethernet à cause du débit du
robot. Les calculs de synthèse ont tous été faits sur la Jetson.

## Adaptations

MeloTTS importe normalement plusieurs langues à l’initialisation. Notre patch
charge seulement le module de la langue demandée, et permet de fournir un chemin
BERT local via `REMI_MELO_BERT`. Cela évite dictionnaires et téléchargements
japonais/chinois/coréens ; les poids et le calcul de la voix française sont conservés.

L’installation de test utilise les sources par `sys.path`, sans exécuter le setup
upstream et son téléchargement automatique du dictionnaire japonais UniDic.
`librosa==0.10.2.post1` est retenu dans l’environnement isolé. La totalité des
versions réellement installées figure dans le fichier requirements.

Le lanceur définit les chemins locaux et `HF_HUB_OFFLINE=1`, puis choisit CPU et
4 threads par défaut. Aucune connexion distante n’est nécessaire pour les essais
suivants. Le script de benchmark libère sa RAM à la fin. L’intégration web utilise désormais
un service utilisateur séparé, décrit ci-dessous ; le benchmark reste indépendant.

## Relancer une synthèse

Sur le robot :

```bash
/home/unitree/Projets/esme-g1/audio/outils/melotts-env/bin/python \
  /home/unitree/Projets/esme-g1/audio/scripts/tester-melotts.py \
  --threads 4 --repetitions 2
```

Pour un texte personnalisé, ajouter `--texte-stdin` et fournir le texte sur l’entrée
standard. Les deux répétitions synthétisent le même texte ; seule la dernière
sortie WAV est conservée. Le temps `load_seconds` couvre les imports et la création
du modèle acoustique. Le premier `synthesis_seconds` comprend notamment le premier
chargement de BERT ; la répétition suivante garde les modèles chargés. Le temps
d’écriture WAV est exclu de la mesure de synthèse.

## Lecture d’essai

Une courte phrase a été envoyée au lecteur PCM Unitree existant, après conversion
44,1 kHz vers mono 16 kHz et normalisation des pics. Volume temporaire 80 %, puis
restauration confirmée par le SDK à 73 %. Le fichier PCM temporaire a été supprimé.
Cela valide le chemin logiciel jusqu’au service audio ; l’appréciation de la voix
et l’écoute effective restent à confirmer par Anthony. Le long texte n’a pas été lu.

Le texte long est l’ancienne réponse erronée de Qwen à « Qui es-tu ? » : conservé
uniquement le temps du benchmark pour comparer au test Pocket du 9 novembre,
pas ajouté aux connaissances ESME. Il contient 1067 caractères, SHA256
`c360824c3d1fbccf25b6e2526fbac27edd6aa0ff91104b5ff32c5375ec7c189e`.

## Sources

- [MeloTTS officiel](https://github.com/myshell-ai/MeloTTS)
- [Poids français](https://huggingface.co/myshell-ai/MeloTTS-French)
- [BERT français](https://huggingface.co/dbmdz/bert-base-french-europeana-cased)

Les SHA256 des deux gros fichiers ont été vérifiés sur le PC et le robot contre
les métadonnées LFS des dépôts officiels. Les révisions sont consignées dans
`melotts-origine.json`.


## Résultats à quatre threads CPU

| Texte | Premier passage | Passage suivant | Durée audio suivante | Pic RSS du processus |
|---|---:|---:|---:|---:|
| Phrase courte, 44 caractères | 10,41 s | 3,10 s | 2,94 s | 1,76 Gio |
| Réponse longue, 1067 caractères | 64,40 s | 59,17 s | 58,08 s | 3,38 Gio |

Ajouter environ 6 s d’import/création du modèle à chaque lancement du script,
avant le premier passage. Les deux premières colonnes sont uniquement les temps
de synthèse. La première comprend le chargement initial de BERT ; pas la seconde.
Les RSS sont des maxima du processus (ni des poids sur disque ni la RAM globale).

Pocket avait généré le même long texte en 72,77 s, pour 48,04 s de parole.
Melo réduit la synthèse d’environ 19 %, mais parle plus longtemps. Avec l’ancien
chemin qui attend toute la synthèse puis toute la lecture avant d’afficher,
le gain total attendu serait nettement plus petit : Qwen + 59 + 58 secondes,
au lieu de Qwen + 73 + 48, hors chargements. Ce n’est pas une mesure web de bout
en bout : Melo n’est pas intégré au site et le long texte n’a pas été lu.

Les mesures sont ponctuelles, sans entraînement ni test GPU. La répétition utilise
la même graine mais les durées synthétisées varient légèrement : ne pas en déduire
un classement universel des moteurs. Rapports sur le PC dans `audio/rapports/`.


## Réinstallation : principes

Prérequis : les outils uv et CPython 3.11 isolés déjà présents dans `audio/outils/`.
Créer `outils/melotts-env` avec ce Python ; cloner le dépôt officiel dans
`outils/melotts`, se placer au commit de `melotts-origine.json`, puis exécuter
`preparer-melotts-fr.py outils/melotts`. Le fichier patch décrit exactement les
changements apportés au clone.

Installer torch/torchaudio 2.6.0 depuis `https://download.pytorch.org/whl/cpu`, puis
les dépendances épinglées dans `sources/melotts-requirements.txt` avec PyPI et cet
index CPU. Ne pas installer dans Pocket ni dans le Python système. Ne pas lancer
le setup multilingue upstream pour cet environnement français.

Placer les fichiers des modèles, aux révisions du manifeste, dans les dossiers du
tableau : Melo `config.json` + `checkpoint.pth`, BERT `config.json` + `vocab.txt` +
`tokenizer_config.json` + `pytorch_model.bin`. Vérifier les SHA256 des poids.
Les téléchargements en cache ne constituent pas une sauvegarde ; pour restaurer
sans réseau, conserver séparément les environnements et poids dans une archive.


## Essai à huit threads

Même texte long et mêmes sorties audio : premier passage 59,95 s, suivant
**53,43 s**, pour 58,08 s de parole. Pic RSS 3,47 Gio. Le processus se termine à
l’issue du test ; environ 9,3 Gio de RAM étaient à nouveau disponibles, sans swap.
Le fichier `melotts-long-8threads-2026-11-10.json` contient la mesure brute.

Par rapport à Pocket, cela réduit la synthèse d’environ 27 %, mais pas le temps
de parole : une attente synthèse + lecture complète reste d’environ 111,5 s,
contre 120,8 s pour Pocket, hors Qwen et chargements. Le premier appel du script
ajoute encore environ 6 s de chargement du modèle acoustique et le surcoût du
premier BERT. Un service persistant serait nécessaire pour profiter des mesures
chaudes au quotidien. Le service persistant ajouté au menu web réalise ce maintien en mémoire.

Pour reproduire la configuration la plus rapide testée, ajouter `--threads 8` à
la commande. Le défaut du script reste 4, pour conserver la référence initiale.
La production moyenne à 8 threads est légèrement plus rapide que la lecture
(RTF 0,92) sur ce texte ; une lecture progressive et ses tampons restent à tester,
et ne sont pas ajoutés ici. Les différences de voix/prosodie nécessitent un avis humain.


## Intégration au menu web — 10 novembre 2026

Le menu propose désormais Piper, Pocket TTS, MeloTTS et eSpeak NG. Piper reste le
choix initial ; cocher « Faire parler Rémi », puis choisir MeloTTS. Le curseur de
volume est appliqué temporairement puis restauré comme pour les autres moteurs.
La lecture se fait sur le haut-parleur du robot, pas dans le navigateur.

Fichiers supplémentaires sur le robot :

- `audio/scripts/servir-melotts.py` : serveur HTTP interne et modèles persistants.
- `/home/unitree/.config/systemd/user/remi-melotts.service` : unité utilisateur.
- `audio/scripts/generer-phrase.py`, `parler.py` : quatrième moteur et délais adaptés.
- `dialogue/client/chat.py`, `web.py`, `web.html` : moteur autorisé et option du menu.

Le serveur Melo écoute seulement sur **127.0.0.1:18085**, CPU, 8 threads. Il charge
Melo et BERT et effectue un préchauffage silencieux avant de répondre à `/health`.
`POST /tts` reçoit du JSON (texte et vitesse), renvoie un WAV mono PCM16 44,1 kHz ;
le générateur existant convertit et normalise vers 16 kHz pour le lecteur Unitree.
Les synthèses du modèle sont sérialisées ; requêtes concurrentes refusées. Pas de
journalisation des textes et pas de téléchargement pendant les réponses.

L’unité est **lancée à la première demande**, sans activation au boot. Les modèles
restent en RAM après fermeture de la page et entre réponses ; premier appel plus
lent après reboot. Pour libérer leur mémoire, sur le robot :

```bash
systemctl --user stop remi-melotts.service
```

Une nouvelle demande Melo les recharge. Le script de benchmark ne dépend pas de
ce service. Les API internes et le service ne sont pas publiés sur le réseau.
Melo n’active ni GPU ni capteurs ni moteurs du robot.

L’affichage progressif du texte et les temps détaillés préparés le 9 novembre
restent **non déployés**. Leur travail est conservé dans
`dialogue_esme/patches/affichage-avant-voix-2026-11-09.patch` (à adapter aux ajouts
Melo avant application). Cette mise à jour du menu ne diffuse pas encore la voix
ni le texte progressivement.


Validation du menu : option servie en HTTP, répétition locale demandée via `/chat`
avec `engine=melotts`, lecture réussie sans erreur. Premier appel 20,43 s, incluant
le démarrage froid et la lecture ; synthèse HTTP suivante 3,42 s pour 2,89 s d’audio.
Le PID du service est resté identique. Ces mesures ne comprennent aucun calcul Qwen
(commande « Dis … »). Quatre tests locaux couvrent les moteurs autorisés, le refus
d’un moteur inconnu, les paramètres invalides et la sérialisation Melo. L’écoute
sur loopback a été vérifiée avec `ss`, et l’unité est statique, non activée au boot.
Rapport : `audio/rapports/verification-menu-melotts-2026-11-10.json`.
