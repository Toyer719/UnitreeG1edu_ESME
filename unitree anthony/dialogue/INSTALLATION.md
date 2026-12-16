# Installation du dialogue ESME Sudria sur le G1

Emplacement robot : `/home/unitree/Projets/esme-g1/dialogue`.
Le robot n'a pas de partition de données séparée ni de dossier de projets
préexistant identifié. Ce chemin appartient au compte unitree, sur son SSD NVMe,
et distingue ce projet des logiciels livrés par Unitree. Aucun sudo nécessaire.

- `sources/` : archive et sources du moteur.
- `outils/` : CMake autonome 3.28.6 ARM64 ; CMake système inchangé.
- `modeles/` : Qwen3.5-2B Q8_0, repris du téléchargement Ollama du PC.
- `build/` : compilation pour la Jetson et CUDA 11.4, architecture GPU 87.
- `scripts/` : lancement explicite du serveur, sans démarrage automatique système.
- `journaux/` : configuration, compilation et diagnostics de validation.

Sources moteur : https://github.com/ggml-org/llama.cpp
Révision : `e86f5fd1e9f584b0fcec71d7da9a92de44e8bcbf`.
CMake : https://github.com/Kitware/CMake/releases/tag/v3.28.6
SHA256 de son archive ARM64 vérifié contre le fichier officiel :
`7909cc2128ce9442c63ce674a0bfb0e4f4ce04cef667d887e15ad5670d594ba7`.
Modèle : https://ollama.com/library/qwen3.5:2b
SHA256 du fichier GGUF :
`e8bf47d40c5ba68baf8f3e503ee36710da6e8641cb0a670a508cff5b3f0cfbf7`.

Installation locale, sans mise à jour d'Ubuntu, de CUDA ou des services Unitree.
Les logiciels et le modèle sont transférés par SSH depuis le PC.
Le serveur écoute uniquement sur le loopback du robot ; le PC y accède par SSH.
Ce serveur local ne fait aucun appel à un fournisseur de génération payant.
Il n'est relié à aucun moteur, microphone ou caméra.

## Validation réalisée le 27 octobre 2026

- Configuration et compilation CUDA réussies avec le compilateur 11.4 du robot.
- Modèle GGUF vérifié par SHA256 après transfert.
- Démarrage du serveur et chargement du modèle en environ 3,8 secondes.
- CUDA0 identifié comme Orin par le moteur ; activité GR3D observée à 88–99 %
  pendant une génération, confirmant l'utilisation du GPU.
- Salutation en français, réponse signalant un tarif ESME Sudria non documenté,
  et calcul 2 + 2 = 4 : trois échanges en 4,41 secondes, tunnel compris.
- Mesure séparée plafonnée volontairement à 128 tokens : 25,02 tokens/s,
  5,35 secondes au total. La liste de nombres est tronquée par ce plafond de test.
- RAM totale du système autour de 6,3 Go pendant la génération, swap non utilisé.
- Dossier du dialogue : environ 2,8 Go. Serveur lié à 127.0.0.1:18080 uniquement.
- Le terminal du PC calcule les réponses via la Jetson ; aucun moteur du robot,
  microphone ou caméra n'est commandé par ce dialogue.

Les vérifications du client portent aussi sur le décodage des flux Ollama et
llama.cpp et le rejet des réponses vides ou interrompues. La fin du chat ferme
son tunnel SSH ; le serveur reste au premier plan dans son terminal séparé.

Depuis le PC, serveur au premier plan :

```bash
bash ~/Projets/Remi/demarrer-qwen-robot.sh
```

Dans un autre terminal du PC :

```bash
bash ~/Projets/Remi/ouvrir-chat-robot.sh
```

Le serveur reste sur `127.0.0.1:18080` du robot. Le chat établit un tunnel
vers le port `127.0.0.1:18081` du PC et attend que le modèle soit prêt.
`/quit` ferme le chat et son tunnel ; `Ctrl+C` dans le terminal du serveur
arrête le modèle. La compilation est terminée et ces commandes ont été testées.


Pour ouvrir également le serveur dans une fenêtre dédiée depuis le PC :

```bash
bash ~/Projets/Remi/ouvrir-serveur-qwen-robot.sh
```

Si les fenêtres sont déjà ouvertes, utiliser celles-ci. Ne pas démarrer une
seconde instance du serveur sur le même port. Aucun lancement automatique au
redémarrage du robot n'a été configuré. La base ESME reste à enrichir avec des
sources officielles ; ce test valide le déploiement, pas une FAQ institutionnelle.
