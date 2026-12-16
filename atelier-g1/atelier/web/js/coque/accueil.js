// Écran d'accueil (« Nouveau document » de SolidWorks) : deux grandes cartes Simulation et Robot réel,
// la liste des lieux, « Nouveau lieu », la case « Répétition sans robot (faux G1) » et les
// vérifications du mode Réel (GET /api/robot/liaison), puis « Ouvrir » (vague 5, section 12.2 du
// plan). Module de l'agent Coquille.
//
// afficherAccueil(racine, {surOuvrir({mode, repetition, lieu, etage, telecommande}), surPilotageSansLieu(),
//   mode, repetition, lieu, etage, surTheme(), modeArret}) → {fermer(), arreter(raison), formulaireOuvert()}
// Quand quelque chose tourne encore (navigation, répétition, pilotage, simulation : /ws/etat), l'en-tête
// montre le bouton ARRÊT (modeArret : le mode envoyé), et Échap l'envoie (la coque l'appelle).
// Un clic choisit une carte, un double-clic ou Entrée ouvre. Clic droit sur un lieu (ou touche Menu, Maj+F10) :
// menu « Supprimer… », puis une confirmation ; le lieu n'est pas effacé, son dossier va dans la corbeille de
// l'Atelier (DELETE /api/lieux/<id>). Repères : [data-role=accueil],
// [data-role=mode-simu], [data-role=mode-reel] (aria-pressed), [data-role=repetition] (case),
// [data-role=verifications] avec [data-verif=ros|cable|robot|telecommande] (data-etat=ok|non|inconnu),
// [data-role=liste-lieux] avec [data-lieu=<id>], [data-role=nouveau-lieu], [data-role=ouvrir],
// [data-role=pilotage-sans-lieu] ; [data-role=menu-contextuel] et son choix [data-choix=supprimer-lieu].

import { api } from '../api.js';
import { abonner } from '../direct.js';
import { idDepuisNom, verifierId } from '../geometrie.js';
import { etatMouvement, monterArret } from './arret.js';
import { demanderConfirmation } from './confirmation.js';
import { monterDiagnosticAccueil } from './diagnostic.js';
import { icone } from './icones.js';
import { logoSinan } from './marque.js';
import { brancherMenuContextuel, fermerMenuContextuel } from './menu_contextuel.js';

const PERIODE_LIAISON_MS = 4000;
const TEXTES_MODES = {
  simu: { titre: 'Simulation', texte: 'Dessiner un lieu et essayer le guide sur l\'ordinateur, sans robot.' },
  reel: { titre: 'Robot réel', texte: 'Scanner le bâtiment, placer les salles et guider le vrai G1.' },
};
const VERIFICATIONS = {
  ros: { reel: 'Atelier lancé avec robot.sh', repetition: 'ROS 2 actif' },
  cable: { reel: 'Câble du robot branché' },
  robot: { reel: 'PC1 et Jetson répondent' },
  telecommande: { reel: 'Télécommande en main' },
};

function el(balise, classe, texte) {
  const e = document.createElement(balise);
  if (classe) e.className = classe;
  if (texte !== undefined && texte !== null) e.textContent = texte;
  return e;
}

function lireMemoire(cle) {
  try {
    return localStorage.getItem(cle);
  } catch (e) {
    return null;
  }
}

function oublierMemoire(cle) {
  try {
    localStorage.removeItem(cle);
  } catch (e) {
    // stockage bloqué : rien à oublier
  }
}

function ms(v) {
  return v === null || v === undefined ? '?' : String(v < 10 ? Math.round(v * 10) / 10 : Math.round(v)).replace('.', ',');
}

// État d'une vérification d'après la réponse de GET /api/robot/liaison : [etat, détail]
export function etatVerification(nom, liaison, repetition) {
  if (!liaison) return ['inconnu', 'vérification en cours…'];
  // [etat, détail affiché, détail technique en infobulle]
  if (nom === 'ros') {
    if (repetition) return liaison.ros.actif ? ['ok', ''] : ['non', 'l\'Atelier ne voit pas ROS 2 : relancez-le'];
    const bon = liaison.ros.domaine === '0' && (!liaison.ros.cyclonedds || liaison.ros.cyclonedds === liaison.interface || (liaison.wifi && liaison.ros.cyclonedds === 'lo'));
    const technique = 'domaine ' + liaison.ros.domaine + (liaison.ros.cyclonedds ? ', interface ' + liaison.ros.cyclonedds : '');
    return bon ? ['ok', 'réglé pour le robot', technique]
      : ['non', 'relancez l\'Atelier après «\u00a0source ~/robot-g1/setup/robot.sh\u00a0»', technique];
  }
  if (liaison.wifi && nom === 'cable') {
    return liaison.pret ? ['ok', 'Wi-Fi REMI'] : ['non', 'liaison Wi-Fi REMI indisponible'];
  }
  if (liaison.wifi && nom === 'robot') {
    return liaison.jetson.repond ? ['ok', 'Jetson joignable'] : ['non', 'Jetson injoignable sur REMI'];
  }
  if (nom === 'cable') {
    const technique = 'interface ' + liaison.interface + (liaison.adresse_pc ? ', adresse ' + liaison.adresse_pc : '');
    return liaison.cable ? ['ok', 'câble détecté', technique] : ['non', 'câble non détecté', technique];
  }
  if (nom === 'robot') {
    if (!liaison.cable) return ['inconnu', 'branchez d\'abord le câble'];
    const pc1 = liaison.pc1.repond;
    const jetson = liaison.jetson.repond;
    if (pc1 && jetson) return ['ok', 'en ' + ms(liaison.pc1.ms) + ' et ' + ms(liaison.jetson.ms) + ' ms'];
    if (pc1) return ['non', 'PC1 répond, le Jetson pas encore'];
    return ['non', 'aucune réponse : le robot est-il allumé ?'];
  }
  return ['inconnu', ''];
}

export function afficherAccueil(racine, options) {
  options = options || {};
  let mode = options.mode === 'reel' ? 'reel' : (options.mode === 'simu' ? 'simu'
    : (lireMemoire('atelier.mode') === 'reel' ? 'reel' : 'simu'));
  let repetition = options.repetition !== undefined ? !!options.repetition : lireMemoire('atelier.repetition') === '1';
  let lieux = [];
  let lieuChoisi = options.lieu || lireMemoire('atelier.lieu');
  let etageChoisi = options.etage || lireMemoire('atelier.etage');
  let liaison = null;
  let diagnosticAccueil = null;     // vague 6 : {rafraichir, detruire} de diagnostic.js
  let lieuxCharges = false;
  let dossiers = null;              // {lieux, corbeille} de GET /api/etat : où sont les lieux, où vont les supprimés
  let telecommande = false;
  let minuterie = null;
  let ferme = false;

  racine.textContent = '';
  const page = el('div', 'accueil');
  page.setAttribute('data-role', 'accueil');
  // en-tête
  const entete = el('header', 'accueil-entete');
  // le logo de l'équipe (version horizontale, sur le bleu nuit de la barre), puis le nom du logiciel
  const marque = el('div', 'marque marque-accueil');
  marque.appendChild(logoSinan('horizontal', 'fonce', 135));
  marque.appendChild(el('span', 'barre-separateur'));
  marque.appendChild(el('span', 'marque-nom', 'Atelier G1'));
  entete.appendChild(marque);
  entete.appendChild(el('span', 'espace-flexible'));
  const etatServeur = el('span', 'accueil-serveur', 'Serveur…');
  etatServeur.setAttribute('data-role', 'etat-serveur');
  entete.appendChild(etatServeur);
  // ARRÊT, seulement quand quelque chose tourne encore (on est revenu à l'accueil pendant une navigation…)
  const zoneArret = el('div', 'zone-arret accueil-arret');
  zoneArret.hidden = true;
  const tourneEncore = el('span', 'accueil-tourne', 'Le robot tourne encore');
  zoneArret.appendChild(tourneEncore);
  entete.appendChild(zoneArret);
  const boutonTheme = el('button', 'bouton-icone');
  boutonTheme.type = 'button';
  boutonTheme.setAttribute('data-role', 'theme');
  boutonTheme.title = 'Thème clair ou sombre';
  boutonTheme.appendChild(icone('theme', 20));
  boutonTheme.addEventListener('click', () => { if (options.surTheme) options.surTheme(); });
  entete.appendChild(boutonTheme);
  page.appendChild(entete);

  const corps = el('main', 'accueil-corps');
  corps.appendChild(el('h1', 'accueil-titre', 'Avec quoi travaillez-vous aujourd\'hui ?'));
  // les deux cartes
  const modes = el('div', 'accueil-modes');
  modes.setAttribute('role', 'radiogroup');
  modes.setAttribute('aria-label', 'Mode de travail');
  const cartes = {};
  ['simu', 'reel'].forEach((m) => {
    const b = el('button', 'carte-mode carte-mode-' + m);
    b.type = 'button';
    b.setAttribute('data-role', 'mode-' + m);
    b.setAttribute('role', 'radio');
    const image = el('span', 'carte-mode-image');
    image.appendChild(icone(m === 'simu' ? 'mode-simulation' : 'mode-reel', 48));
    b.appendChild(image);
    const textes = el('span', 'carte-mode-textes');
    textes.appendChild(el('span', 'carte-mode-titre', TEXTES_MODES[m].titre));
    textes.appendChild(el('span', 'carte-mode-texte', TEXTES_MODES[m].texte));
    b.appendChild(textes);
    const coche = el('span', 'carte-mode-coche');
    coche.appendChild(icone('coche', 14));
    b.appendChild(coche);
    b.addEventListener('click', () => choisirMode(m));
    b.addEventListener('dblclick', () => {
      choisirMode(m);
      ouvrir();
    });
    cartes[m] = b;
    modes.appendChild(b);
  });
  corps.appendChild(modes);

  const bas = el('div', 'accueil-bas');
  // lieux
  const blocLieux = el('section', 'accueil-lieux');
  const titreLieux = el('div', 'accueil-section-titre');
  titreLieux.appendChild(el('h2', '', 'Lieu'));
  const boutonNouveau = el('button', 'bouton bouton-discret');
  boutonNouveau.type = 'button';
  boutonNouveau.setAttribute('data-role', 'nouveau-lieu');
  boutonNouveau.appendChild(icone('plus', 18));
  boutonNouveau.appendChild(el('span', '', 'Nouveau lieu'));
  titreLieux.appendChild(boutonNouveau);
  blocLieux.appendChild(titreLieux);
  const liste = el('div', 'liste-lieux');
  liste.setAttribute('data-role', 'liste-lieux');
  liste.setAttribute('role', 'listbox');
  liste.setAttribute('aria-label', 'Lieux');
  liste.appendChild(el('p', 'panneau-note', 'Chargement…'));
  blocLieux.appendChild(liste);
  // nouveau lieu
  const formulaire = el('form', 'nouveau-lieu');
  formulaire.setAttribute('data-role', 'formulaire-lieu');
  formulaire.hidden = true;
  const ligneNom = el('label', 'champ champ-empile');
  ligneNom.appendChild(el('span', 'champ-libelle', 'Nom du nouveau lieu'));
  const champNom = el('input');
  champNom.type = 'text';
  champNom.placeholder = 'ex. Lycée Victor Hugo';
  champNom.setAttribute('data-role', 'nom-lieu');
  ligneNom.appendChild(champNom);
  formulaire.appendChild(ligneNom);
  const tailles = el('div', 'nouveau-lieu-taille');
  tailles.setAttribute('data-role', 'taille-lieu');
  const champLargeur = el('input');
  champLargeur.type = 'number';
  champLargeur.min = '3';
  champLargeur.step = '1';
  champLargeur.value = '20';
  champLargeur.setAttribute('aria-label', 'Largeur en mètres');
  const champProfondeur = el('input');
  champProfondeur.type = 'number';
  champProfondeur.min = '3';
  champProfondeur.step = '1';
  champProfondeur.value = '15';
  champProfondeur.setAttribute('aria-label', 'Profondeur en mètres');
  tailles.appendChild(el('span', 'champ-libelle', 'Monde de'));
  tailles.appendChild(champLargeur);
  tailles.appendChild(el('span', '', '×'));
  tailles.appendChild(champProfondeur);
  tailles.appendChild(el('span', 'champ-unite', 'm'));
  formulaire.appendChild(tailles);
  const lignesBoutons = el('div', 'formulaire-ligne');
  const creer = el('button', 'bouton bouton-principal', 'Créer');
  creer.type = 'submit';
  creer.setAttribute('data-role', 'creer-lieu');
  const renoncer = el('button', 'bouton', 'Annuler');
  renoncer.type = 'button';
  lignesBoutons.appendChild(creer);
  lignesBoutons.appendChild(renoncer);
  formulaire.appendChild(lignesBoutons);
  blocLieux.appendChild(formulaire);
  bas.appendChild(blocLieux);

  // options du mode
  const blocMode = el('section', 'accueil-options');
  blocMode.setAttribute('data-role', 'options-mode');
  bas.appendChild(blocMode);
  corps.appendChild(bas);

  // actions
  const actions = el('div', 'accueil-actions');
  const sansLieu = el('button', 'bouton-lien', 'Piloter le robot sans lieu');
  sansLieu.type = 'button';
  sansLieu.setAttribute('data-role', 'pilotage-sans-lieu');
  sansLieu.title = 'Postures, gestes et joysticks, sans carte (au portique par exemple)';
  sansLieu.addEventListener('click', () => { if (options.surPilotageSansLieu) options.surPilotageSansLieu(); });
  actions.appendChild(sansLieu);
  const message = el('p', 'accueil-message');
  message.setAttribute('data-role', 'accueil-message');
  message.setAttribute('aria-live', 'polite');
  actions.appendChild(message);
  const boutonOuvrir = el('button', 'bouton-go');
  boutonOuvrir.type = 'button';
  boutonOuvrir.setAttribute('data-role', 'ouvrir');
  boutonOuvrir.appendChild(el('span', '', 'Ouvrir'));
  boutonOuvrir.appendChild(icone('chevron', 22));
  boutonOuvrir.addEventListener('click', () => ouvrir());
  actions.appendChild(boutonOuvrir);
  corps.appendChild(actions);
  page.appendChild(corps);
  racine.appendChild(page);

  const arret = monterArret(zoneArret, { mode: options.modeArret || null, message: (t, g) => dire(t, g === 'avertissement' ? 'info' : g) });
  const NOMS_TOURNE = { simulation: 'la simulation', navigation: 'la navigation', faux_slam: 'la répétition',
    pilotage: 'le pilotage', scan: 'un scan', pont: 'le robot', guide: 'le guide', fleches: 'les flèches' };
  const desabonner = abonner((d) => {
    const m = etatMouvement(d, false);
    const montrer = m.enMouvement || m.tourne.length > 0 || arret.bloque();
    zoneArret.hidden = !montrer;
    if (montrer) {
      const noms = m.tourne.map((n) => NOMS_TOURNE[n] || n).filter((n, i, l) => l.indexOf(n) === i);
      tourneEncore.textContent = noms.length ? 'En cours : ' + noms.slice(0, 2).join(', ') : 'Robot bloqué';
      zoneArret.title = 'Quelque chose tourne encore : ARRÊT (ou Échap) arrête le robot tout de suite.';
    }
  });

  // ---------------------------------------------------------------- mode et vérifications

  function choisirMode(m) {
    mode = m;
    ['simu', 'reel'].forEach((k) => {
      cartes[k].setAttribute('aria-pressed', k === m ? 'true' : 'false');
      cartes[k].setAttribute('aria-checked', k === m ? 'true' : 'false');
      cartes[k].classList.toggle('choisie', k === m);
    });
    page.setAttribute('data-mode', m);
    tailles.hidden = m !== 'simu';
    dessinerOptions();
    suivreLiaison();
    majOuvrir();
  }

  function dessinerOptions() {
    blocMode.textContent = '';
    detruireDiagnostic();
    if (mode === 'simu') {
      const titre = el('div', 'accueil-section-titre');
      titre.appendChild(el('h2', '', 'En simulation'));
      blocMode.appendChild(titre);
      const ul = el('ul', 'accueil-astuces');
      ['Dessinez les murs et les meubles, la carte se fait seule.', 'Placez l\'accueil et les salles.',
        'Lancez la simulation, puis « Y aller » : le robot y va.'].forEach((t, i) => {
        const li = el('li');
        li.appendChild(el('span', 'accueil-astuce-numero', String(i + 1)));
        li.appendChild(el('span', '', t));
        ul.appendChild(li);
      });
      blocMode.appendChild(ul);
      return;
    }
    const titre = el('div', 'accueil-section-titre');
    titre.appendChild(el('h2', '', 'Avant de commencer'));
    const reverifier = el('button', 'bouton-icone petit');
    reverifier.type = 'button';
    reverifier.title = 'Vérifier à nouveau';
    reverifier.setAttribute('data-role', 'reverifier');
    reverifier.appendChild(icone('refaire', 18));
    reverifier.addEventListener('click', () => lireLiaison());
    titre.appendChild(reverifier);
    blocMode.appendChild(titre);
    const caseRepetition = el('label', 'case-repetition');
    const c = el('input');
    c.type = 'checkbox';
    c.checked = repetition;
    c.setAttribute('data-role', 'repetition');
    c.addEventListener('change', () => {
      repetition = c.checked;
      dessinerOptions();
      majOuvrir();
    });
    caseRepetition.appendChild(c);
    const textes = el('span', 'case-repetition-textes');
    textes.appendChild(el('strong', '', 'Répétition sans robot (faux G1)'));
    textes.appendChild(el('span', '', 'La chaîne du vrai robot, avec un faux G1 dans Gazebo.'));
    caseRepetition.appendChild(textes);
    blocMode.appendChild(caseRepetition);
    const ul = el('ul', 'verifications');
    ul.setAttribute('data-role', 'verifications');
    Object.keys(VERIFICATIONS).forEach((nom) => {
      const libelle = VERIFICATIONS[nom][repetition ? 'repetition' : 'reel'];
      if (!libelle) return;
      const li = el('li', 'verification');
      li.setAttribute('data-verif', nom);
      const pastille = el('span', 'verification-pastille');
      pastille.setAttribute('aria-hidden', 'true');
      li.appendChild(pastille);
      if (nom === 'telecommande') {
        const l = el('label', 'verification-case');
        const t = el('input');
        t.type = 'checkbox';
        t.checked = telecommande;
        t.addEventListener('change', () => {
          telecommande = t.checked;
          majVerifications();
        });
        l.appendChild(t);
        l.appendChild(el('span', 'verification-libelle', libelle));
        li.appendChild(l);
        li.appendChild(el('span', 'verification-detail', 'elle reste l\'arrêt d\'urgence'));
      } else {
        li.appendChild(el('span', 'verification-libelle', libelle));
        li.appendChild(el('span', 'verification-detail', ''));
      }
      ul.appendChild(li);
    });
    blocMode.appendChild(ul);
    const note = el('p', 'verification-message panneau-note');
    note.setAttribute('data-role', 'message-liaison');
    blocMode.appendChild(note);
    // vague 6 (section 13.7) : « Vérifier le robot » (module diagnostic.js de l'agent Diagnostic)
    const zoneDiagnostic = el('div', 'zone-diagnostic-accueil');
    zoneDiagnostic.setAttribute('data-role', 'zone-diagnostic-accueil');
    blocMode.appendChild(zoneDiagnostic);
    monterDiagnostic(zoneDiagnostic);
    majVerifications();
  }

  function detruireDiagnostic() {
    if (!diagnosticAccueil) return;
    try {
      diagnosticAccueil.detruire();
    } catch (e) {
      console.error(e);
    }
    diagnosticAccueil = null;
  }

  function monterDiagnostic(zone) {
    detruireDiagnostic();
    try {
      diagnosticAccueil = monterDiagnosticAccueil(zone, { mode: 'reel', repetition: repetition, lieu: lieuChoisi,
        etage: etageChoisi, api: api, message: (texte, genre) => dire(texte, genre),
        confirmer: (texte, o) => demanderConfirmation(texte, o), ouvrirCommande: () => false });
    } catch (e) {
      console.error(e);
    }
  }

  function majVerifications() {
    blocMode.querySelectorAll('[data-verif]').forEach((li) => {
      const nom = li.getAttribute('data-verif');
      let etat;
      let detail;
      if (nom === 'telecommande') {
        etat = telecommande ? 'ok' : 'non';
        detail = 'elle reste l\'arrêt d\'urgence';
      } else {
        const r = etatVerification(nom, liaison, repetition);
        etat = r[0];
        detail = r[1];
        li.title = r[2] || '';
      }
      if (!repetition && liaison?.wifi) {
        const libellesWifi = { ros: 'ROS 2 sur REMI', cable: 'Liaison Wi-Fi REMI', robot: 'Jetson' };
        if (libellesWifi[nom]) li.querySelector('.verification-libelle').textContent = libellesWifi[nom];
      }
      li.setAttribute('data-etat', etat);
      li.querySelector('.verification-detail').textContent = detail;
    });
    const note = blocMode.querySelector('[data-role=message-liaison]');
    if (note) {
      note.textContent = repetition ? 'Rien n\'est envoyé au robot : tout tourne sur ce PC.'
        : (liaison ? liaison.message : 'Vérification de la liaison avec le robot…');
    }
  }

  async function lireLiaison() {
    try {
      liaison = await api.lire('/api/robot/liaison');
    } catch (e) {
      liaison = null;
      const note = blocMode.querySelector('[data-role=message-liaison]');
      if (note) note.textContent = e.message;
    }
    if (!ferme) majVerifications();
  }

  function suivreLiaison() {
    if (minuterie) clearInterval(minuterie);
    minuterie = null;
    if (mode !== 'reel') return;
    lireLiaison();
    minuterie = setInterval(() => { if (!document.hidden) lireLiaison(); }, PERIODE_LIAISON_MS);
  }

  // ---------------------------------------------------------------- lieux

  function dessinerLieux() {
    liste.textContent = '';
    if (!lieux.length) {
      liste.appendChild(el('p', 'panneau-note', 'Aucun lieu pour l\'instant : créez-en un avec « Nouveau lieu ».'));
      return;
    }
    lieux.forEach((l) => {
      const b = el('button', 'ligne-lieu');
      b.type = 'button';
      b.setAttribute('role', 'option');
      b.setAttribute('data-lieu', l.id);
      b.title = 'Double-clic pour ouvrir, clic droit pour supprimer';
      const choisi = l.id === lieuChoisi;
      b.setAttribute('aria-selected', choisi ? 'true' : 'false');
      b.appendChild(icone('lieu', 20));
      const textes = el('span', 'ligne-lieu-textes');
      textes.appendChild(el('span', 'ligne-lieu-nom', l.nom));
      const etages = l.erreur ? 'fichier invalide' : l.etages.map((e) => e.nom).join(', ');
      textes.appendChild(el('span', 'ligne-lieu-detail', l.id + (etages ? ', ' + etages : '')));
      b.appendChild(textes);
      const scan = l.etages.some((e) => e.source_carte === 'scan');
      if (scan) b.appendChild(el('span', 'puce puce-scan', 'scanné'));
      b.addEventListener('click', () => choisirLieu(l.id));
      b.addEventListener('dblclick', () => {
        choisirLieu(l.id);
        ouvrir();
      });
      liste.appendChild(b);
      if (choisi && l.etages.length > 1) {
        const etages2 = el('div', 'ligne-lieu-etages');
        l.etages.forEach((e) => {
          const p = el('button', 'puce puce-etage' + (e.id === etageChoisi ? ' choisie' : ''), e.nom);
          p.type = 'button';
          p.setAttribute('data-etage', e.id);
          p.addEventListener('click', () => {
            etageChoisi = e.id;
            dessinerLieux();
          });
          etages2.appendChild(p);
        });
        liste.appendChild(etages2);
      }
    });
    const choisi = liste.querySelector('[aria-selected=true]');
    if (choisi) choisi.scrollIntoView({ block: 'nearest' });
  }

  function choisirLieu(id) {
    lieuChoisi = id;
    const l = lieux.find((x) => x.id === id);
    if (l && !l.etages.some((e) => e.id === etageChoisi)) etageChoisi = l.etages.length ? l.etages[0].id : null;
    dessinerLieux();
    majOuvrir();
  }

  async function chargerLieux() {
    try {
      lieux = await api.lire('/api/lieux');
    } catch (e) {
      lieux = [];
      liste.textContent = '';
      liste.appendChild(el('p', 'panneau-alerte', e.message));
      majOuvrir();
      return;
    }
    if (ferme) return;
    lieuxCharges = true;
    if (!lieux.some((l) => l.id === lieuChoisi)) lieuChoisi = lieux.length ? lieux[0].id : null;
    choisirLieu(lieuChoisi);
  }

  // ---------------------------------------------------------------- supprimer un lieu (clic droit)

  async function lireDossiers() {
    if (dossiers) return dossiers;
    try {
      const e = await api.lire('/api/etat');
      dossiers = { lieux: e.lieux || null, corbeille: e.corbeille || null };
    } catch (e) {
      // serveur injoignable : la fenêtre le dira sans le chemin, et la suppression échouera avec son message
    }
    return dossiers || { lieux: null, corbeille: null };
  }

  async function supprimerLieu(l) {
    const d = await lireDossiers();
    if (ferme) return;
    const texte = 'Supprimer le lieu « ' + l.nom + ' » (' + l.id + ') ?\n\n'
      + 'Son dossier, avec ses cartes, ses scans et ses salles, sera déplacé dans la corbeille de l\'Atelier'
      + (d.corbeille ? ' :\n' + d.corbeille : '.') + '\n\n'
      + 'Rien n\'est effacé : pour retrouver le lieu, il suffira de remettre ce dossier à sa place'
      + (d.lieux ? ' :\n' + d.lieux + '/' + l.id : ', dans le dossier des lieux.');
    const oui = await demanderConfirmation(texte, { titre: 'Supprimer le lieu', ok: 'Supprimer', annuler: 'Annuler',
      danger: true });
    if (!oui || ferme) return;
    try {
      const r = await api.supprimer('/api/lieux/' + encodeURIComponent(l.id));
      if (lireMemoire('atelier.lieu') === l.id) {
        oublierMemoire('atelier.lieu');
        oublierMemoire('atelier.etage');
      }
      if (lieuChoisi === l.id) {
        lieuChoisi = null;
        etageChoisi = null;
      }
      await chargerLieux();
      if (ferme) return;
      dire(r.detail, 'succes');
      // la ligne supprimée avait le focus : il va au lieu choisi, sinon à « Nouveau lieu »
      (liste.querySelector('[aria-selected=true]') || boutonNouveau).focus();
    } catch (e) {
      dire(e.message, 'erreur');          // le refus du serveur, tel quel (lieu en service, lieu des tests…)
      if (e.statut === 404) chargerLieux();
    }
  }

  const menuLieux = brancherMenuContextuel(liste, '[data-lieu]', (cible) => {
    const l = lieux.find((x) => x.id === cible.getAttribute('data-lieu'));
    if (!l) return null;
    return [{ id: 'supprimer-lieu', libelle: 'Supprimer…', icone: 'corbeille', danger: true,
      action: () => supprimerLieu(l) }];
  }, { libelle: (cible) => 'Lieu ' + cible.getAttribute('data-lieu') });

  boutonNouveau.addEventListener('click', () => {
    formulaire.hidden = !formulaire.hidden;
    if (!formulaire.hidden) champNom.focus();
  });
  renoncer.addEventListener('click', () => { formulaire.hidden = true; });
  formulaire.addEventListener('submit', async (ev) => {
    ev.preventDefault();
    const nom = champNom.value.trim();
    if (!nom) {
      dire('Donnez un nom au nouveau lieu.', 'erreur');
      champNom.focus();
      return;
    }
    const id = idDepuisNom(nom);
    const refus = verifierId(id, lieux.map((l) => l.id), 'un lieu');
    if (refus) {
      dire(refus, 'erreur');
      return;
    }
    creer.disabled = true;
    try {
      const corpsDemande = { id: id, nom: nom };
      if (mode === 'simu') {
        corpsDemande.largeur = Math.max(3, parseFloat(champLargeur.value) || 20);
        corpsDemande.profondeur = Math.max(3, parseFloat(champProfondeur.value) || 15);
      }
      await api.envoyer('/api/lieux', corpsDemande);
      formulaire.hidden = true;
      champNom.value = '';
      lieuChoisi = id;
      etageChoisi = null;
      await chargerLieux();
      dire('Lieu « ' + nom + ' » créé : « Ouvrir » pour y travailler.', 'succes');
    } catch (e) {
      dire(e.message, 'erreur');
    } finally {
      creer.disabled = false;
    }
  });

  // ---------------------------------------------------------------- ouvrir

  function dire(texte, genre) {
    message.textContent = texte || '';
    message.setAttribute('data-genre', genre || 'info');
  }

  function majOuvrir() {
    boutonOuvrir.disabled = !lieuChoisi;
    boutonOuvrir.title = lieuChoisi ? 'Ouvrir le lieu (touche Entrée)' : 'Choisissez un lieu ou créez-en un';
    if (lieuxCharges && !lieux.length) dire('Créez d\'abord un lieu avec « Nouveau lieu ».', 'info');
  }

  function ouvrir() {
    if (!lieuChoisi) {
      dire('Choisissez un lieu, ou créez-en un.', 'erreur');
      return;
    }
    if (options.surOuvrir) {
      options.surOuvrir({ mode: mode, repetition: mode === 'reel' && repetition, lieu: lieuChoisi,
        etage: etageChoisi, telecommande: telecommande });
    }
  }

  function clavier(ev) {
    const cible = ev.target;
    if (ev.key === 'Escape' && !formulaire.hidden) {
      formulaire.hidden = true;
      return;
    }
    if (cible && (cible.tagName === 'INPUT' || cible.tagName === 'TEXTAREA' || cible.tagName === 'SELECT')) return;
    if (ev.key === 'Enter' && !(cible && cible.tagName === 'BUTTON' && cible !== boutonOuvrir)) {
      ev.preventDefault();
      ouvrir();
    } else if (ev.key === 'ArrowLeft' || ev.key === 'ArrowRight') {
      if (cible && cible.closest && cible.closest('.liste-lieux')) return;
      choisirMode(ev.key === 'ArrowLeft' ? 'simu' : 'reel');
      cartes[mode].focus();
    }
  }
  document.addEventListener('keydown', clavier);

  api.lire('/api/etat').then((e) => {
    dossiers = { lieux: e.lieux || null, corbeille: e.corbeille || null };
    etatServeur.textContent = e.ros && e.ros.actif ? 'Serveur prêt, ROS 2 actif' : 'Serveur prêt, sans ROS 2';
    etatServeur.setAttribute('data-genre', e.ros && e.ros.actif ? 'ok' : 'partiel');
  }).catch(() => {
    etatServeur.textContent = 'Serveur injoignable';
    etatServeur.setAttribute('data-genre', 'ko');
  });
  choisirMode(mode);
  chargerLieux();

  return {
    fermer: () => {
      ferme = true;
      menuLieux.detruire();
      fermerMenuContextuel();
      detruireDiagnostic();
      if (minuterie) clearInterval(minuterie);
      document.removeEventListener('keydown', clavier);
      desabonner();
      arret.detruire();
      racine.textContent = '';
    },
    arreter: (raison) => arret.arreter(raison),
    formulaireOuvert: () => !formulaire.hidden,
  };
}
