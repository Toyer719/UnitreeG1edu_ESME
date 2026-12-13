// La marque Sinan dans l'Atelier (13/12/2026) : les logos de la charte de l'équipe, copiés tels quels dans
// web/marque/ (jamais redessinés, recolorés ni déformés). Les règles du guide sont rappelées dans
// web/marque/LISEZMOI.md : largeur minimale à l'écran (horizontal 120 px, empilé 64 px, symbole 48 px), zone de
// protection (la hauteur des capitales de SINAN, tout autour : les marges sont dans css/atelier.css), fonds
// permis (blanc ou blanc brume, bleu nuit, bleu Sinan). Changer de logo (par exemple la version sans durag,
// pour le jury) : remplacer les fichiers de web/marque/ en gardant leurs noms, rien d'autre.

const DOSSIER = '/marque/';

// rapport largeur / hauteur des fichiers, et largeur minimale à l'écran (px) donnée par le guide
export const FORMES_LOGO = {
  horizontal: { rapport: 797.36 / 248, mini: 120 },
  empile: { rapport: 355.46 / 354.8, mini: 64 },
  symbole: { rapport: 1, mini: 48 },
};

// Un logo de la charte. forme : horizontal, empile ou symbole ; fond sur lequel il est posé : clair ou fonce ;
// largeur en px (jamais sous la largeur minimale du guide).
export function logoSinan(forme, fond, largeur) {
  const f = FORMES_LOGO[forme] ? forme : 'horizontal';
  const l = Math.max(FORMES_LOGO[f].mini, Math.round(largeur || FORMES_LOGO[f].mini));
  const img = document.createElement('img');
  img.className = 'logo-sinan logo-sinan-' + f;
  img.src = DOSSIER + 'sinan-' + f + '_fond-' + (fond === 'fonce' ? 'fonce' : 'clair') + '.svg';
  img.alt = 'Sinan';
  img.width = l;
  img.height = Math.round(l / FORMES_LOGO[f].rapport);
  img.draggable = false;
  img.setAttribute('data-role', 'logo-sinan');
  return img;
}

// Le contenu de la fenêtre « À propos » : le logo empilé dans son cartouche bleu nuit, puis deux phrases
export function contenuAPropos() {
  const bloc = document.createElement('div');
  bloc.className = 'apropos';
  const cartouche = document.createElement('div');
  cartouche.className = 'apropos-cartouche';
  cartouche.appendChild(logoSinan('empile', 'fonce', 148));
  bloc.appendChild(cartouche);
  const nom = document.createElement('p');
  nom.className = 'apropos-nom';
  nom.textContent = 'Atelier G1';
  bloc.appendChild(nom);
  return bloc;
}

export const TEXTE_A_PROPOS = 'Le logiciel de l\'équipe Sinan pour son robot d\'accueil, un Unitree G1 EDU : scanner le '
  + 'bâtiment, placer les salles, guider les visiteurs.\n\nSinan, c\'est la boussole chinoise : celle qui guide.';
