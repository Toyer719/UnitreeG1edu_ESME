// Menu contextuel de l'Atelier (clic droit sur un élément), dans la page et sans bibliothèque : un petit menu
// générique, habillé comme les menus du ruban (.menu-ruban). Premier usage : la liste des lieux de l'accueil
// (« Supprimer… »).
//
// brancherMenuContextuel(zone, selecteur, choixPour(cible, ev), {libelle}) → {detruire()}
//   Dans zone, le clic droit (ou l'appui long sur une tablette) sur un élément qui répond à selecteur, et la touche
//   Menu ou Maj+F10 quand il a le focus, ouvrent le menu des choix rendus par choixPour (null ou [] : pas de menu,
//   le navigateur garde le sien). libelle : texte ou fonction(cible) → nom du menu pour les lecteurs d'écran.
// ouvrirMenuContextuel(choix, {x, y} ou {ancre: élément}, + {cible, libelle, clavier}) → {element, fermer()} ou null
//   choix : [{id, libelle, icone, danger, desactive, action()}, {separateur: true}, …]. Un choix cliqué ferme le
//   menu, rend le focus à l'élément visé, puis appelle son action.
// fermerMenuContextuel(), menuContextuelOuvert() : un seul menu à la fois.
//
// Clavier : flèches haut et bas (en boucle), Début, Fin, Entrée ou Espace pour choisir, Échap ou Tab pour fermer
// (le focus revient à l'élément visé). Tant que le menu est ouvert, les touches ne vont pas plus loin dans la page ;
// la coque, elle, les voit avant (écoute en capture sur la fenêtre) : Échap envoie toujours l'ARRÊT si le robot
// bouge. Le menu se ferme aussi par un clic ailleurs, quand la page défile, quand la fenêtre change de taille ou
// perd le focus. Il ne sort jamais de la fenêtre (placerMenu).
// Repères : [data-role=menu-contextuel] (role=menu, data-ferme-echap), choix [data-choix=<id>] (role=menuitem) ;
// l'élément visé porte la classe menu-contextuel-cible tant que le menu est ouvert.

import { icone } from './icones.js';

const MARGE = 8;                  // px gardés entre le menu et les bords de la fenêtre
const DELAI_DOUBLON_MS = 700;     // après la touche Menu, le « contextmenu » du navigateur pour le même élément est ignoré

let ouvert = null;                // {menu, cible, clavier, instant, fermer}

function el(balise, classe, texte) {
  const e = document.createElement(balise);
  if (classe) e.className = classe;
  if (texte !== undefined && texte !== null) e.textContent = texte;
  return e;
}

// Coin haut gauche du menu (fonction pure) : au point (x, y) ; s'il dépasserait à droite, il s'ouvre à gauche du
// point ; en bas, au-dessus (du point, ou de yDessus : le haut de l'élément d'ancrage) ; puis il est ramené dans la
// fenêtre, à marge px des bords. Un menu plus grand que la fenêtre part du coin (il défile, hauteur limitée).
export function placerMenu(x, y, largeur, hauteur, largeurFenetre, hauteurFenetre, marge, yDessus) {
  const m = marge === undefined || marge === null ? MARGE : marge;
  let gauche = x + largeur > largeurFenetre - m ? x - largeur : x;
  let haut = y + hauteur > hauteurFenetre - m ? (yDessus === undefined || yDessus === null ? y : yDessus) - hauteur : y;
  gauche = Math.max(m, Math.min(gauche, largeurFenetre - largeur - m));
  haut = Math.max(m, Math.min(haut, hauteurFenetre - hauteur - m));
  return { gauche: Math.round(gauche), haut: Math.round(haut) };
}

export function menuContextuelOuvert() {
  return !!ouvert;
}

export function fermerMenuContextuel() {
  if (ouvert) ouvert.fermer(false);
}

export function ouvrirMenuContextuel(choix, options) {
  options = options || {};
  fermerMenuContextuel();
  const utiles = (choix || []).filter((c) => c && (c.separateur || c.libelle));
  if (!utiles.some((c) => !c.separateur)) return null;
  const cible = options.cible || null;
  const avant = cible || document.activeElement;      // à qui rendre le focus

  const menu = el('div', 'menu-ruban menu-contextuel');
  menu.setAttribute('role', 'menu');
  menu.setAttribute('data-role', 'menu-contextuel');
  menu.setAttribute('data-ferme-echap', '');          // la coque : Échap sert ici à fermer (pas d'ARRÊT à l'arrêt)
  menu.setAttribute('aria-orientation', 'vertical');
  if (options.libelle) menu.setAttribute('aria-label', options.libelle);
  menu.tabIndex = -1;
  const boutons = [];
  utiles.forEach((c, i) => {
    if (c.separateur) {
      // jamais en tête, en queue, ni deux de suite
      const suivant = utiles[i + 1];
      if (!boutons.length || !suivant || suivant.separateur) return;
      const trait = el('div', 'menu-contextuel-separateur');
      trait.setAttribute('role', 'separator');
      menu.appendChild(trait);
      return;
    }
    const b = el('button', 'menu-ruban-choix menu-contextuel-choix' + (c.danger ? ' menu-contextuel-danger' : ''));
    b.type = 'button';
    b.setAttribute('role', 'menuitem');
    b.tabIndex = -1;
    if (c.id) b.setAttribute('data-choix', c.id);
    if (c.icone) b.appendChild(icone(c.icone, 18));
    b.appendChild(el('span', 'menu-contextuel-libelle', c.libelle));
    if (c.desactive) {
      b.disabled = true;
      b.setAttribute('aria-disabled', 'true');
    }
    b.addEventListener('click', () => {
      fermer(true);
      if (typeof c.action === 'function') c.action();
    });
    // un seul choix en évidence : celui qui a le focus, que la souris donne en passant
    b.addEventListener('pointermove', () => {
      if (!b.disabled && document.activeElement !== b) b.focus({ preventScroll: true });
    });
    boutons.push(b);
    menu.appendChild(b);
  });

  function actifs() {
    return boutons.filter((b) => !b.disabled);
  }

  function fermer(rendreFocus) {
    if (!ouvert || ouvert.menu !== menu) return;
    ouvert = null;
    document.removeEventListener('keydown', clavier, true);
    document.removeEventListener('pointerdown', ailleurs, true);
    document.removeEventListener('mousedown', ailleurs, true);
    document.removeEventListener('scroll', defilement, true);
    window.removeEventListener('resize', fermerSansFocus);
    window.removeEventListener('blur', fermerSansFocus);
    menu.remove();
    if (cible) cible.classList.remove('menu-contextuel-cible');
    if (rendreFocus && avant && avant.focus && document.contains(avant)) {
      try {
        avant.focus({ preventScroll: true });
      } catch (e) {
        // l'élément n'accepte plus le focus : rien de grave
      }
    }
  }

  function fermerSansFocus() {
    fermer(false);
  }

  function ailleurs(ev) {
    if (!menu.contains(ev.target)) fermer(false);
  }

  function defilement(ev) {
    if (!menu.contains(ev.target)) fermer(false);       // le menu lui-même peut défiler (fenêtre très basse)
  }

  function clavier(ev) {
    const liste = actifs();
    const i = liste.indexOf(document.activeElement);
    let geree = true;
    if (ev.key === 'Escape' || ev.key === 'Tab') {
      fermer(true);
    } else if (ev.key === 'ArrowDown') {
      if (liste.length) liste[(i + 1) % liste.length].focus();
    } else if (ev.key === 'ArrowUp') {
      if (liste.length) liste[(i <= 0 ? liste.length : i) - 1].focus();
    } else if (ev.key === 'Home' || ev.key === 'PageUp') {
      if (liste.length) liste[0].focus();
    } else if (ev.key === 'End' || ev.key === 'PageDown') {
      if (liste.length) liste[liste.length - 1].focus();
    } else {
      geree = false;        // Entrée et Espace : le bouton qui a le focus se clique de lui-même
    }
    if (geree) ev.preventDefault();
    ev.stopPropagation();   // menu ouvert : la page derrière ne reçoit pas les touches
  }

  menu.addEventListener('contextmenu', (ev) => ev.preventDefault());     // pas de menu du navigateur sur le nôtre
  document.body.appendChild(menu);
  if (cible) cible.classList.add('menu-contextuel-cible');

  // position : sous l'élément d'ancrage (clavier), sinon au point du clic ; jamais hors de la fenêtre
  const lf = window.innerWidth;
  const hf = window.innerHeight;
  menu.style.maxHeight = Math.max(60, hf - 2 * MARGE) + 'px';
  let x = options.x;
  let y = options.y;
  let yDessus;
  if (options.ancre && options.ancre.getBoundingClientRect) {
    const r = options.ancre.getBoundingClientRect();
    x = r.left + Math.min(24, r.width / 2);
    y = r.bottom;
    yDessus = r.top;
  }
  const place = placerMenu(x || 0, y || 0, menu.offsetWidth, menu.offsetHeight, lf, hf, MARGE, yDessus);
  menu.style.left = place.gauche + 'px';
  menu.style.top = place.haut + 'px';

  ouvert = { menu: menu, cible: cible, clavier: !!options.clavier, instant: Date.now(), fermer: fermer };
  document.addEventListener('keydown', clavier, true);
  document.addEventListener('pointerdown', ailleurs, true);
  document.addEventListener('mousedown', ailleurs, true);
  document.addEventListener('scroll', defilement, true);
  window.addEventListener('resize', fermerSansFocus);
  window.addEventListener('blur', fermerSansFocus);
  // au clavier, le premier choix est prêt ; à la souris, aucun n'est en évidence avant une flèche ou un survol
  const premier = actifs()[0];
  (options.clavier && premier ? premier : menu).focus({ preventScroll: true });
  return { element: menu, fermer: () => fermer(true) };
}

export function brancherMenuContextuel(zone, selecteur, choixPour, options) {
  options = options || {};

  function cibleDe(ev) {
    const c = ev.target && ev.target.closest ? ev.target.closest(selecteur) : null;
    return c && zone.contains(c) ? c : null;
  }

  function ouvrirPour(cible, ou, ev) {
    const choix = choixPour(cible, ev);
    if (!choix || !choix.length) return false;
    const libelle = typeof options.libelle === 'function' ? options.libelle(cible) : options.libelle;
    return !!ouvrirMenuContextuel(choix, Object.assign({ cible: cible, libelle: libelle }, ou));
  }

  function clicDroit(ev) {
    const cible = cibleDe(ev);
    if (!cible) return;
    // la touche Menu vient d'ouvrir ce menu (surTouche) : le « contextmenu » que le navigateur envoie aussi ne
    // le rouvre pas à un autre endroit
    if (ouvert && ouvert.clavier && ouvert.cible === cible && Date.now() - ouvert.instant < DELAI_DOUBLON_MS) {
      ev.preventDefault();
      return;
    }
    if (ouvrirPour(cible, { x: ev.clientX, y: ev.clientY }, ev)) ev.preventDefault();
  }

  function touche(ev) {
    if (ev.key !== 'ContextMenu' && !(ev.key === 'F10' && ev.shiftKey)) return;
    const cible = cibleDe(ev);
    if (!cible) return;
    if (ouvrirPour(cible, { ancre: cible, clavier: true }, ev)) {
      ev.preventDefault();
      ev.stopPropagation();
    }
  }

  zone.addEventListener('contextmenu', clicDroit);
  zone.addEventListener('keydown', touche);
  return {
    detruire: () => {
      zone.removeEventListener('contextmenu', clicDroit);
      zone.removeEventListener('keydown', touche);
      if (ouvert && ouvert.cible && zone.contains(ouvert.cible)) ouvert.fermer(false);
    },
  };
}
