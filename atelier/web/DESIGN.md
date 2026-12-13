# Fiche de style de l'Atelier G1

Refonte du 13/12/2026. But : un logiciel de bureau professionnel, dans la famille de SolidWorks, CATIA et
MATLAB : sobre, dense, précis. L'Atelier est un outil de travail utilisé debout à côté du robot, dans une
salle éclairée : il doit se lire d'un coup d'œil et ne jamais faire douter du mode (simulation ou vrai robot).

Tout se règle dans `css/theme.css` (les jetons). Les autres feuilles n'ont aucune couleur en dur.

## 1. Ce qui fait l'identité

**Les couleurs et le logo de l'équipe Sinan.** La charte (dossier `Sinan-logo`, rappelée dans
`marque/LISEZMOI.md`) donne cinq couleurs, et le logiciel n'en sort pas : un bleu nuit profond, un bleu signature
franc, des neutres froids. Peu de couleurs, beaucoup d'espace.

**La barre de titre dit le mode.** Elle est toujours bleu nuit. Avec le vrai robot, un liseré orange la surmonte
sur toute la largeur de la fenêtre et l'étiquette du mode devient pleine et orange.

| Mode | Barre de titre | Étiquette du mode |
|---|---|---|
| Simulation | bleu nuit (`--entete`) | « Simulation », discrète |
| Robot réel | bleu nuit + liseré orange de 3 px tout en haut de la fenêtre (`--entete-signal`) | « Robot réel », pleine, orange |
| Répétition | comme Robot réel | « Répétition », pleine, orange |

On sait donc sans lire si un clic peut faire marcher le vrai robot.

**Le logo** est sur l'écran d'accueil (bandeau bleu nuit, version horizontale) et dans la fenêtre « À propos »
(menu ⚙, version empilée). Pas dans la barre de titre de l'espace de travail ni sur la borne visiteur : voir
`marque/LISEZMOI.md` (taille minimale, version avec durag réservée à l'équipe).

## 2. Couleurs

Thème **clair par défaut** (salle éclairée, écran d'ordinateur portable). Thème sombre gardé (bouton ◐, clé
`atelier.theme`). La vue 3D reste sombre (bleu nuit) dans les deux thèmes (`--vue-*`).

Les cinq couleurs de la charte :

| Couleur | Valeur | Rôle dans la charte | Où dans l'Atelier |
|---|---|---|---|
| Bleu nuit | `#0A1730` | texte, fonds sombres | texte, barre de titre, vue 3D, fond du thème sombre |
| Bleu Sinan | `#3062F0` | signature : boutons, liens | bouton principal, liens, outil actif, sélection, épingles des salles |
| Bleu glacier | `#8FD3FF` | accent, seulement sur fond sombre | liens et mode du thème sombre (jamais en thème clair) |
| Gris argent | `#AAB4C3` | textes secondaires, filets, bordures | bords des champs et des boutons ; texte secondaire sur fond sombre |
| Blanc brume | `#F3F5F9` | fonds d'interface | fond de la fenêtre (clair) ; texte (sombre) |

Les jetons du thème :

| Rôle | Jeton | Clair | Sombre |
|---|---|---|---|
| Fond de la fenêtre | `--fond` | `#f3f5f9` blanc brume | `#0a1730` bleu nuit |
| Panneaux, champs | `--surface` | `#ffffff` | `#111f3d` |
| Bandeaux de titre des panneaux | `--surface-2` | `#eff2f7` | `#1a2a4c` |
| Traits | `--bord` | `#cdd3dd` | `#2b3b5e` |
| Bords des champs et des boutons | `--bord-fort` | `#aab4c3` gris argent | `#5d6c8b` |
| Texte | `--texte` | `#0a1730` bleu nuit | `#f3f5f9` blanc brume |
| Texte secondaire | `--texte-doux` | `#4d5a72` | `#aab4c3` gris argent |
| Accent (un seul) | `--accent` | `#3062f0` bleu Sinan | `#3062f0` bleu Sinan |
| Liens, textes d'accent | `--accent-texte` | `#3062f0` bleu Sinan | `#8fd3ff` bleu glacier |
| Fond de sélection | `--accent-doux` | `#ecf2ff` | `#16306e` |
| Barre de titre | `--entete` | `#0a1730` bleu nuit | `#060e20` |
| Danger (ARRÊT, erreurs) | `--danger` | `#c21f1f` | `#d93036` |
| Réussite | `--succes` | `#1c6427` | `#3ccb85` |
| Avertissement | `--avertissement` | `#8a4100` | `#f5a524` |

Les valeurs qui ne sont pas dans la charte sont des paliers de ses couleurs (un trait plus léger que le gris
argent, un bleu nuit éclairci pour les panneaux du thème sombre, un bleu nuit adouci pour le texte secondaire en
clair, parce que le gris argent y est trop pâle : 2,1:1).

Rouge, orange et vert ne sont pas dans la charte. Ce sont des **signaux**, pas de la décoration : le rouge est
réservé à ARRÊT et aux erreurs, l'orange au vrai robot et aux avertissements, le vert aux états « tout va bien ».
Les couleurs des repères de la carte (accueil, robot, zones, mires, nuage) restent aussi des couleurs de carte.

Le bleu Sinan ne sert qu'à quatre choses : la sélection, l'outil actif, l'action principale d'un panneau,
le contour de focus (et les épingles des salles sur la carte). Tout le reste est neutre.

Contraste : tout texte sur tout fond fait au moins 4,5:1 dans les deux thèmes (vérifié par
`atelier/tests/test_coque.py` et `test_contrats_vague5.py`). Le bleu Sinan fait 5,1:1 sur blanc et 4,7:1 sur
blanc brume : c'est pour cela que les fonds du thème clair restent entre le blanc et `#eff2f7`.

## 3. Écriture

- Une seule famille : **Source Sans 3** (copie locale dans `vendor/polices/`, licence OFL : pas d'Internet).
  Le guide de la charte nomme Noto Sans pour les documents et les diapositives ; le logo, lui, est déjà
  vectorisé (on ne retape jamais « SINAN »).
- Deux graisses seulement : 400 (texte) et 600 (titres, libellés forts). ARRÊT est en 700.
- Taille de base 15 px ; jamais moins de 0,8 rem.
- Pas de MAJUSCULES sauf le mot ARRÊT. Pas de lettres espacées.
- Phrases courtes, à l'infinitif ou à l'impératif, sans point médian entre deux informations (une virgule).

## 4. Formes

- Coins : 3 à 4 px (`--rayon-petit`, `--rayon`). Pas de pilule. Seuls sont ronds les voyants d'état et les
  numéros des salles (comme leurs épingles sur la carte) : `--rayon-rond`.
- Pas de dégradé, pas de halo lumineux, pas de flou d'arrière-plan. Une ombre seulement sous ce qui flotte
  (menus, fenêtres, barre de vues).
- Un état (information, réussite, avertissement, erreur) = un cadre complet de 1 px de sa couleur, avec son
  icône. Jamais une barre colorée sur un seul côté.
- Icônes : les dessins au trait de `js/coque/icones.js`, jamais un caractère (✓ ✗ ⚠ ▸) ni un émoji.

## 5. Mise en page

```
barre de titre 42 px   : accueil, lieu, étage, mode, annuler/refaire, enregistrer, états, ARRÊT
onglets du ruban 28 px : sur la couleur de la barre de titre, l'onglet actif rejoint le ruban
ruban 96 px            : groupes de commandes, le nom du groupe écrit dessous (Points, Itinéraires, Zones…)
arbre 252 px | vue centrale | panneau 320 px   : panneaux ancrés, bandeau de titre gris
barre d'état 26 px     : consigne de l'outil, dernier message, coordonnées
```

- Lignes denses : 26 px dans l'arbre, champs de 28 px, boutons de 30 px. Sur un écran tactile
  (`pointer: coarse`), les cibles repassent à 44 px.
- Un panneau = un bandeau de titre + un contenu. Pas de carte dans une carte.
- Les commandes sont dans le ruban ; le panneau de droite montre l'état et les propriétés, avec
  « Enregistrer » et « Annuler » sous son titre.

## 6. Ce qu'on refuse

Ce qui donne un air « fabriqué par une IA » ou « site web » plutôt que logiciel :
dégradés et halos, verre dépoli, grosses cartes arrondies identiques, pilules partout, petits titres en
majuscules espacées, tuiles de chiffres géants, émojis en guise d'icônes, flèches « → » dans les boutons,
violet sur fond presque noir, animations décoratives.

## 7. La borne visiteur

`borne.html` est une autre surface : un écran tactile pour les visiteurs, pas un outil de bureau. Elle garde
ses grands boutons arrondis et son thème sombre ; elle ne partage que les couleurs de `css/theme.css`.
Elle est donc aux couleurs de la charte (bleu nuit, bleu Sinan, bleu glacier), mais **sans logo** : la version
avec durag est réservée à l'équipe (`marque/LISEZMOI.md`).

## 8. Avant d'ajouter un élément

1. Prendre un composant existant (bouton, champ, groupe d'outils, bandeau de titre, message d'état).
2. N'utiliser que des jetons (`var(--…)`), dans les deux thèmes.
3. Regarder le résultat à 1366 × 768 et à 1920 × 1080, en clair et en sombre.
4. Lancer `.venv-projet/bin/python -m pytest -q atelier/tests/test_coque.py atelier/tests/test_contrats_vague5.py`.
