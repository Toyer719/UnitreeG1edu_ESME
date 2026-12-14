# La marque Sinan dans l'Atelier

Logos et couleurs de la charte de l'équipe Sinan (dossier `Sinan-logo` : palette, logos, guide d'utilisation).
Une copie complète du dossier est gardée dans `~/robot-g1-donnees/charte_sinan/`.

Les fichiers de ce dossier sont **ceux de la charte, copiés tels quels**. On ne les redessine pas, on ne les
recolore pas, on ne les déforme pas.

| Fichier | Usage dans l'Atelier |
|---|---|
| `sinan-horizontal_fond-fonce.svg` | bandeau de l'écran d'accueil (sur bleu nuit) |
| `sinan-empile_fond-fonce.svg` | fenêtre « À propos » (menu ⚙ de l'espace de travail), dans un cartouche bleu nuit |
| `sinan-horizontal_fond-clair.svg`, `sinan-empile_fond-clair.svg`, `sinan-symbole_*.svg` | en réserve, pour un fond blanc ou blanc brume |
| `codes-couleurs.txt` | les cinq couleurs de la charte (reprises dans `css/theme.css`) |

Le code qui pose un logo est dans `js/coque/marque.js` (`logoSinan(forme, fond, largeur)`), et nulle part ailleurs.

## Les règles du guide, appliquées ici

- **Couleurs** : bleu nuit `#0A1730` (texte, fonds sombres), bleu Sinan `#3062F0` (boutons, liens), bleu glacier
  `#8FD3FF` (accent, seulement sur fond sombre), gris argent `#AAB4C3` (bords, textes secondaires sur fond sombre),
  blanc brume `#F3F5F9` (fond de l'interface). Voir `css/theme.css` et `DESIGN.md`.
- **Taille minimale à l'écran** : horizontal 120 px de large, empilé 64 px, symbole 48 px. `logoSinan` refuse de
  descendre dessous. C'est pour cela qu'il n'y a pas de logo dans la barre de titre de l'espace de travail (42 px de
  haut) ni dans l'onglet du navigateur : le guide demande pour ces petites tailles les fichiers simplifiés du dossier
  `4-Icones`, qui n'est pas dans le dossier reçu.
- **Zone de protection** : un espace vide égal à la hauteur des capitales de SINAN, tout autour (marges dans
  `css/atelier.css` : `.marque-accueil`, `.apropos-cartouche`).
- **Fonds permis** : blanc ou blanc brume (version « fond clair »), bleu nuit (version « fond foncé »), bleu Sinan
  (version blanche). Sur un autre fond : un cartouche d'une de ces couleurs.
- **À ne pas faire** : étirer, changer les couleurs, faire pivoter, ajouter une ombre ou un effet, poser sur un fond
  chargé sans cartouche, réorganiser les éléments.

## Version avec durag : réservée à l'équipe

Le guide le dit : la version avec durag est **réservée à l'équipe** (stickers, t-shirts, réseaux). Pour le jury,
l'école, les partenaires et les salons, il faut **la même tête sans durag**.

- La **borne visiteur** (`borne.html`), vue par le public, ne porte donc **aucun logo** : seulement les couleurs.
- L'**Atelier** est l'outil de l'équipe : il porte le logo. Mais il est aussi montré le jour de la démonstration.
  Pour passer à la version sans durag : remplacer les fichiers `.svg` de ce dossier par ceux de la version sans
  durag, **en gardant les mêmes noms**. Rien d'autre à changer.
