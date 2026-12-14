// Les mires ArUco des points dans la carte 3D (vague 7, section 14.7 du plan) : module de l'agent ArUco.
//
// Une mire est dessinée à sa taille, comme la feuille A4 imprimée (210 × 297 mm, le marqueur au milieu, cellule par
// cellule) :
//   - au sol : la feuille à plat, le haut de la page dans le sens de theta (la flèche imprimée), et une flèche au sol
//     qui part du haut de la feuille ;
//   - au mur : la feuille verticale, son centre à hauteur_m, face à la salle (theta : la normale qui sort du mur),
//     posée au pied du mur ; un trait vertical du sol à la feuille et une flèche au sol vers la salle.
// Repère map, z vers le haut ; le groupe est posé en (x, y, 0) et tourné de theta (rotation.z = theta, sans
// conversion). La poignée (disque blanc au bout de la flèche) tourne la mire ; l'anneau la montre choisie.
// Comme les repères des points, les mires sont dessinées par-dessus le nuage (depthTest faux).
// Le trait pointillé va de la mire à son point ; pour un arrêt lié qui finit ailleurs que la pose d'arrivée, un
// fantôme (anneau et flèche translucides) montre où le robot s'arrête. Il est dessiné PAR-DESSUS la feuille et sa
// flèche (revue de la vague 7 : avec l'arrêt « sur la mire », à 0 m, il restait caché dessous), sous l'anneau du
// choix et la poignée ; translucide, il laisse voir le marqueur.

import * as THREE from 'three';
import { cellulesMarqueur, mireComplete } from '../mires/mires.js';

export const LARGEUR_FEUILLE = 0.21;   // m : A4 portrait
export const HAUTEUR_FEUILLE = 0.297;
export const LONGUEUR_FLECHE_MIRE = 0.6;          // m : du centre (sol) ou du pied (mur) au bout de la flèche
const PX_PAR_M = 1400;                             // résolution de la texture de la feuille (≈ 1,4 px par mm)
const Z = { trait: 0.04, feuille: 0.047, fleche: 0.048, fantome: 0.049, anneau: 0.05, poignee: 0.052 };
// Ordres de dessin (renderOrder ; depthTest est faux, c'est l'ordre qui décide) : trait 14, pied 15, feuille 16,
// flèche 17, fantôme 17,5, anneau 18, poignée 19
export const ORDRE_FANTOME = 17.5;

function materiau(couleur, options) {
  const o = options || {};
  return new THREE.MeshBasicMaterial({ color: couleur, transparent: true, opacity: o.opacite === undefined ? 1 : o.opacite,
    depthTest: false, depthWrite: false, side: o.cote || THREE.DoubleSide, map: o.texture || null });
}

function aPlat(geometrie, couleur, z, ordre, options) {
  const m = new THREE.Mesh(geometrie, materiau(couleur, options));
  m.position.z = z;
  m.renderOrder = ordre;
  return m;
}

// Flèche couchée au sol, de x0 à x0 + longueur le long de +x : une tige et une pointe
function fleche(x0, longueur, largeur, couleur, ordre, opacite) {
  const g = new THREE.Group();
  const pointe = Math.min(0.35 * longueur, 0.16);
  const tige = aPlat(new THREE.PlaneGeometry(longueur - pointe, largeur), couleur, 0, ordre, { opacite: opacite });
  tige.position.x = x0 + (longueur - pointe) / 2;
  g.add(tige);
  const forme = new THREE.Shape();
  forme.moveTo(x0 + longueur - pointe, -largeur * 2.2);
  forme.lineTo(x0 + longueur, 0);
  forme.lineTo(x0 + longueur - pointe, largeur * 2.2);
  forme.closePath();
  g.add(aPlat(new THREE.ShapeGeometry(forme), couleur, 0, ordre, { opacite: opacite }));
  return g;
}

// Toile (canvas) de la feuille A4 : blanche, le marqueur au milieu (cote_mm), une flèche (sol) ou « Haut » (mur)
// en haut de la page, le numéro en bas. Taille : 210 × 297 mm à PX_PAR_M.
export function toileFeuille(numero, coteMm, montage) {
  const l = Math.round(LARGEUR_FEUILLE * PX_PAR_M);
  const h = Math.round(HAUTEUR_FEUILLE * PX_PAR_M);
  const toile = document.createElement('canvas');
  toile.width = l;
  toile.height = h;
  const c = toile.getContext('2d');
  c.fillStyle = '#ffffff';
  c.fillRect(0, 0, l, h);
  const cellules = cellulesMarqueur(numero);
  const cote = Math.min(Number(coteMm) / 1000, 0.18) * PX_PAR_M;
  const x0 = (l - cote) / 2;
  const y0 = (h - cote) / 2 + 0.01 * PX_PAR_M;
  c.fillStyle = '#000000';
  if (cellules) {
    const k = cote / 6;
    cellules.forEach((ligne, i) => ligne.forEach((v, j) => {
      if (v) c.fillRect(Math.floor(x0 + j * k), Math.floor(y0 + i * k), Math.ceil(k) + 1, Math.ceil(k) + 1);
    }));
  }
  // la flèche du sens du robot (sol), ou « Haut » (mur), en haut de la page
  const cx = l / 2;
  const haut = 0.028 * PX_PAR_M;
  const taille = 0.022 * PX_PAR_M;
  c.beginPath();
  c.moveTo(cx, haut);
  c.lineTo(cx + taille * 0.6, haut + taille * 0.55);
  c.lineTo(cx + taille * 0.2, haut + taille * 0.55);
  c.lineTo(cx + taille * 0.2, haut + taille);
  c.lineTo(cx - taille * 0.2, haut + taille);
  c.lineTo(cx - taille * 0.2, haut + taille * 0.55);
  c.lineTo(cx - taille * 0.6, haut + taille * 0.55);
  c.closePath();
  c.fill();
  c.font = 'bold ' + Math.round(0.016 * PX_PAR_M) + 'px sans-serif';
  c.textAlign = 'center';
  c.textBaseline = 'alphabetic';
  if (montage === 'mur') c.fillText('Haut', cx + 0.035 * PX_PAR_M, haut + taille * 0.85);
  c.fillText('n° ' + numero, cx, h - 0.022 * PX_PAR_M);
  return toile;
}

function textureFeuille(numero, coteMm, montage) {
  const t = new THREE.CanvasTexture(toileFeuille(numero, coteMm, montage));
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  return t;
}

// La mire d'un point : un groupe posé en (x, y, 0), tourné de theta. couleurs : {mire, choisi}.
// userData : {montage, hauteur, longueur}. Enfants nommés : feuille, fleche, anneau, poignee (et pied au mur).
export function creerMire3D(mire, couleurs) {
  const m = mireComplete(mire);
  const g = new THREE.Group();
  const mur = m.montage === 'mur';
  const hauteur = Number(m.hauteur_m);
  const texture = textureFeuille(m.numero, m.cote_mm, m.montage);
  const feuille = new THREE.Mesh(new THREE.PlaneGeometry(LARGEUR_FEUILLE, HAUTEUR_FEUILLE),
    materiau(0xffffff, { texture: texture }));
  feuille.name = 'feuille';
  feuille.renderOrder = 16;
  // un liseré de la couleur des mires autour de la feuille : elle se voit sur un sol clair ou une poignée blanche
  const lisere = new THREE.Mesh(new THREE.PlaneGeometry(LARGEUR_FEUILLE + 0.05, HAUTEUR_FEUILLE + 0.05),
    materiau(couleurs.mire));
  lisere.name = 'lisere';
  lisere.renderOrder = 15.9;
  feuille.add(lisere);
  lisere.position.z = -0.001;
  if (mur) {
    // face à la salle (+x local), le haut de la page vers le haut, sa droite vers +y local
    feuille.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(new THREE.Vector3(0, 1, 0),
      new THREE.Vector3(0, 0, 1), new THREE.Vector3(1, 0, 0)));
    feuille.position.set(0.006, 0, hauteur);
    // un trait du sol au bas de la feuille, et la trace du mur au sol
    const pied = new THREE.Mesh(new THREE.PlaneGeometry(0.012, Math.max(hauteur - HAUTEUR_FEUILLE / 2, 0.01)),
      materiau(couleurs.mire, { opacite: 0.8 }));
    pied.quaternion.copy(feuille.quaternion);
    pied.position.set(0.004, 0, Math.max(hauteur - HAUTEUR_FEUILLE / 2, 0.01) / 2);
    pied.renderOrder = 15;
    pied.name = 'pied';
    g.add(pied);
    const trace = aPlat(new THREE.PlaneGeometry(0.03, 0.4), couleurs.mire, Z.feuille, 15, { opacite: 0.9 });
    trace.name = 'trace';
    g.add(trace);
  } else {
    // à plat, le haut de la page dans le sens de la flèche (+x local), sa gauche vers +y local
    feuille.rotation.z = -Math.PI / 2;
    feuille.position.z = Z.feuille;
  }
  g.add(feuille);
  // la flèche au sol : depuis le haut de la feuille (sol), depuis le mur (mur)
  const debut = mur ? 0.04 : HAUTEUR_FEUILLE / 2 + 0.02;
  const f = fleche(debut, LONGUEUR_FLECHE_MIRE - debut, 0.035, couleurs.mire, 17, 1);
  f.position.z = Z.fleche;
  f.name = 'fleche';
  g.add(f);
  const anneau = aPlat(new THREE.RingGeometry(0.24, 0.29, 40), couleurs.choisi, Z.anneau, 18);
  anneau.name = 'anneau';
  anneau.visible = false;
  g.add(anneau);
  const poignee = aPlat(new THREE.CircleGeometry(0.11, 28), couleurs.choisi, Z.poignee, 19);
  const cercle = aPlat(new THREE.RingGeometry(0.11, 0.15, 28), couleurs.mire, -0.001, 19);
  poignee.add(cercle);
  poignee.position.x = LONGUEUR_FLECHE_MIRE;
  poignee.name = 'poignee';
  poignee.visible = false;
  g.add(poignee);
  g.userData = { montage: m.montage, hauteur: mur ? hauteur : 0, longueur: LONGUEUR_FLECHE_MIRE, numero: m.numero,
    cote: Number(m.cote_mm) / 1000 };
  return g;
}

export function poserMire3D(groupe, x, y, theta) {
  groupe.position.set(x, y, 0);
  groupe.rotation.z = theta || 0;
  groupe.userData.theta = theta || 0;
}

// Anneau de sélection, et poignée de rotation (seulement si poignee n'est pas faux)
export function marquerMireChoisie(groupe, choisie, poignee) {
  const a = groupe.getObjectByName('anneau');
  const p = groupe.getObjectByName('poignee');
  if (a) a.visible = !!choisie;
  if (p) p.visible = !!choisie && poignee !== false;
}

// Les quatre coins de la feuille dans la carte (x, y, z), pour viser la mire : au sol, à plat ; au mur, debout
export function coinsFeuille(groupe) {
  const u = groupe.userData;
  const t = u.theta || 0;
  const c = Math.cos(t);
  const s = Math.sin(t);
  const x = groupe.position.x;
  const y = groupe.position.y;
  const k = groupe.scale.x || 1;
  if (u.montage === 'mur') {
    const l = LARGEUR_FEUILLE / 2 * k;
    const h = HAUTEUR_FEUILLE / 2 * k;
    return [[-l, -h], [l, -h], [l, h], [-l, h]].map((p) => [x - s * p[0], y + c * p[0], u.hauteur + p[1]]);
  }
  const lx = HAUTEUR_FEUILLE / 2 * k;
  const ly = LARGEUR_FEUILLE / 2 * k;
  return [[-lx, -ly], [lx, -ly], [lx, ly], [-lx, ly]].map((p) => [x + c * p[0] - s * p[1], y + s * p[0] + c * p[1], 0]);
}

// Trait pointillé au sol de a à b ({x, y})
export function creerTraitMire(a, b, couleur) {
  const geometrie = new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(a.x, a.y, Z.trait),
    new THREE.Vector3(b.x, b.y, Z.trait)]);
  const trait = new THREE.Line(geometrie, new THREE.LineDashedMaterial({ color: couleur, dashSize: 0.1, gapSize: 0.07,
    transparent: true, opacity: 0.95, depthTest: false, depthWrite: false }));
  trait.computeLineDistances();
  trait.renderOrder = 14;
  trait.userData = { a: [a.x, a.y], b: [b.x, b.y] };
  return trait;
}

// Fantôme de la pose d'arrêt d'un arrêt lié : anneau et flèche translucides au sol, en (x, y), tourné de theta
export function creerFantomeArret(p, couleur) {
  const g = new THREE.Group();
  g.add(aPlat(new THREE.RingGeometry(0.17, 0.22, 36), couleur, Z.fantome, ORDRE_FANTOME, { opacite: 0.55 }));
  const f = fleche(0.0, 0.5, 0.05, couleur, ORDRE_FANTOME, 0.55);
  f.position.z = Z.fantome;
  g.add(f);
  g.position.set(p.x, p.y, 0);
  g.rotation.z = p.theta || 0;
  g.userData = { x: p.x, y: p.y, theta: p.theta || 0 };
  return g;
}
