"""
Mesures du pont et du robot pour les séances 2 et 3 (vague 5, section 12.12 ; vague 7, 14.6).

  python3 -m g1_bridge.mesure marche [--vx 0.2] [--vy 0.0] [--duree 2] [--mode marche|course]
  python3 -m g1_bridge.mesure rotation [--wz 0.3] [--duree 3] [--mode marche|course]
  python3 -m g1_bridge.mesure seuil [--axe vx|vy|wz] [--de 0.1] [--a 0.3] [--pas 0.05]
                                    [--duree 2] [--pause 2] [--mode marche|course]
  python3 -m g1_bridge.mesure cap [--pendant 20]
  (marche, rotation et seuil : --enregistrer FICHIER.jsonl ajoute chaque mesure au fichier)

marche et rotation : un échelon de vitesse sur /cmd_vel, donc toujours à travers le pont (plafonds,
vitesse minimale, verrou, repérage, mode du robot), puis plus rien : le pont arrête le robot 0,3 s
après. La mesure lit l'odométrie du robot (/state_estimator/odom_pelvis, comme le relais) et les
requêtes du pont (/api/sport/request) ; elle affiche, en français :
  - le mode du robot lu par le pont (« marche normale » ou « course ») ;
  - le retard : du premier 7105 non nul à l'instant où le robot atteint la moitié de la vitesse ;
  - la montée : de 10 % à 90 % de la vitesse atteinte ;
  - la vitesse atteinte (moyenne sur la seconde moitié de l'échelon) ;
  - l'arrêt : du dernier /cmd_vel à l'instant où le robot est arrêté ;
  - le dépassement : la distance (ou l'angle) parcourue après l'arrêt du dernier 7105 non nul.
seuil (vague 7) : une suite d'échelons de plus en plus rapides (--de, --a, --pas) sur un axe, une
pause robot arrêté entre deux ; pour chacun, la vitesse atteinte et si le robot a vraiment marché ;
puis le seuil : la plus petite consigne qui le fait marcher. Pour mesurer sous la vitesse minimale
du pont (0,2 m/s, 0,3 rad/s), le pont doit être lancé sans elle, au portique (config/pont.yaml) :
sinon la mesure est refusée, car le pont monterait la consigne et l'on ne mesurerait que son
minimum.
--mode (vague 7) : la mesure n'est faite que si le robot est dans ce mode (lu par le pont, 7001) ;
le logiciel ne change jamais le mode du robot : mettez-le en course à la télécommande. Les seuils
en course sont inconnus (le 27/10, à 0,1 m/s en course : aucun pas) : à mesurer à la séance 3.
cap : n'envoie rien ; suit le cap pendant un essai fait à côté (par exemple une rotation de 90°
par l'action Spin de Nav2) et affiche l'angle tourné, et le dépassement par rapport à --angle.

Sécurité : rien n'est envoyé si /pont/etat n'est pas « pret » (robot repéré, ou pont lancé avec
exiger_reperage:=false au portique) ; vitesses plafonnées à 0,3 m/s et 0,6 rad/s, échelon de 5 s
au plus, 8 échelons au plus pour un seuil ; Ctrl+C : /cmd_vel à zéro tout de suite. Télécommande
en main.

Les calculs (analyser, vitesses, verifier_mode, consignes_seuil, refus_minimums, marche_vue,
texte_seuil, ligne_journal) sont sans ROS, testés par test/test_mesure.py.
"""
import argparse
import datetime
import json
import math
import sys
import threading
import time

VITESSE_LIN_MAX = 0.3       # m/s : une mesure ne demande jamais plus
VITESSE_ROT_MAX = 0.6       # rad/s
DUREE_MAX_S = 5.0
APRES_S = 3.0               # observation après le dernier /cmd_vel
SEUIL_ARRETE = 0.1          # part de la vitesse atteinte sous laquelle le robot est arrêté
FENETRE_VITESSE_S = 0.1     # vitesse calculée sur cette fenêtre de l'odométrie
# Vague 7 (section 14.6) : modes du robot (7001), copies de atelier.lieu.pilotage (le pont tourne
# sans atelier ; test/test_mesure.py compare)
MODES_MARCHE = (500, 501, 801)
MODES_COURSE = (802,)
MODES_VOULUS = {'marche': MODES_MARCHE, 'course': MODES_COURSE}
NOMS_VOULUS = {'marche': 'marche normale', 'course': 'course'}
# Seuil : au plus tant d'échelons ; le robot « marche » s'il a parcouru au moins tant (et atteint
# au moins cette part de la consigne)
ECHELONS_MAX = 8
PARCOURU_MIN = {'lin': 0.05, 'rot': 0.10}       # m, rad
PART_VITESSE_MIN = 0.25
PAUSE_MIN_S = 1.0


def angle_normal(a):
    return (a + math.pi) % (2.0 * math.pi) - math.pi


def vitesses(poses, fenetre=FENETRE_VITESSE_S):
    """
    Poses [(t, x, y, cap)] → [(t, vitesse linéaire, vitesse de rotation)].

    Chaque vitesse est une différence sur fenetre secondes (au moins deux poses), datée au milieu.
    """
    sortie = []
    j = 0
    for i in range(len(poses)):
        while j < len(poses) and poses[j][0] - poses[i][0] < fenetre:
            j += 1
        if j >= len(poses):
            break
        (t0, x0, y0, c0), (t1, x1, y1, c1) = poses[i], poses[j]
        dt = t1 - t0
        if dt <= 0:
            continue
        sortie.append(((t0 + t1) / 2.0, math.hypot(x1 - x0, y1 - y0) / dt,
                       angle_normal(c1 - c0) / dt))
    return sortie


def parcouru(poses, t0, rotation=False):
    """Distance (ou angle absolu) parcourue depuis t0, d'après les poses."""
    suite = [p for p in poses if p[0] >= t0]
    if len(suite) < 2:
        return 0.0
    if rotation:
        return abs(sum(angle_normal(b[3] - a[3]) for a, b in zip(suite, suite[1:])))
    return sum(math.hypot(b[1] - a[1], b[2] - a[2]) for a, b in zip(suite, suite[1:]))


def premier(echantillons, t0, condition):
    """Premier instant après t0 où condition(valeur) est vraie, ou None."""
    for t, v in echantillons:
        if t >= t0 and condition(v):
            return t
    return None


def analyser(poses, t_ordre, t_fin_ordre, t_dernier_envoi, rotation=False):
    """
    Échelon mesuré → dict des mesures (secondes, m/s ou rad/s, m ou rad), None si inconnu.

    poses : odométrie [(t, x, y, cap)] ; t_ordre : premier 7105 non nul ; t_fin_ordre : dernier
    /cmd_vel ; t_dernier_envoi : dernier 7105 non nul. rotation : mesures sur le cap.
    """
    v = vitesses(poses)
    serie = [(t, abs(w) if rotation else lin) for t, lin, w in v]
    pendant = [x for t, x in serie if t_ordre + (t_fin_ordre - t_ordre) / 2.0 <= t <= t_fin_ordre]
    atteinte = sum(pendant) / len(pendant) if pendant else None
    mesures = {'vitesse': atteinte, 'retard_s': None, 'montee_s': None, 'arret_s': None,
               'depassement': None, 'parcouru': parcouru(poses, t_ordre, rotation)}
    if not atteinte or atteinte <= 0:
        return mesures
    t_moitie = premier(serie, t_ordre, lambda x: x >= 0.5 * atteinte)
    t_10 = premier(serie, t_ordre, lambda x: x >= 0.1 * atteinte)
    t_90 = premier(serie, t_ordre, lambda x: x >= 0.9 * atteinte)
    if t_moitie is not None:
        mesures['retard_s'] = t_moitie - t_ordre
    if t_10 is not None and t_90 is not None:
        mesures['montee_s'] = t_90 - t_10
    t_arrete = premier(serie, t_fin_ordre, lambda x: x < SEUIL_ARRETE * atteinte)
    if t_arrete is not None:
        mesures['arret_s'] = t_arrete - t_fin_ordre
    if t_dernier_envoi is not None:
        mesures['depassement'] = parcouru(poses, t_dernier_envoi, rotation)
    return mesures


def texte_mesures(m, rotation=False, consigne=None):
    """Les mesures en français, une par ligne."""
    unite, unite_d = ('rad/s', 'rad') if rotation else ('m/s', 'm')

    def f(x, unite, chiffres=3):
        """Valeur et unité (« 0,20 m/s »), ou « inconnu » (le robot n'a pas bougé)."""
        if x is None:
            return 'inconnu'
        return f'{x:.{chiffres}f}'.replace('.', ',') + f' {unite}'

    def degres(x):
        return '' if not rotation or x is None else f' ({f(math.degrees(x), "°", 1)})'.replace(
            ' °', '°')
    lignes = []
    if consigne is not None:
        lignes.append(f'consigne demandée : {f(consigne, unite, 2)}')
    lignes += [f'vitesse atteinte : {f(m["vitesse"], unite)}',
               f'retard (premier ordre → moitié de la vitesse) : {f(m["retard_s"], "s", 2)}',
               f'montée (10 % → 90 %) : {f(m["montee_s"], "s", 2)}',
               f'arrêt (dernier /cmd_vel → arrêté) : {f(m["arret_s"], "s", 2)}',
               f'dépassement après le dernier ordre : {f(m["depassement"], unite_d)}'
               + degres(m['depassement']),
               f'parcouru en tout : {f(m["parcouru"], unite_d)}' + degres(m['parcouru'])]
    return '\n'.join(lignes)


def _fr(x, chiffres=2):
    return f'{x:.{chiffres}f}'.replace('.', ',')


def nom_du_mode(mode_robot):
    """« course (802) », « marche normale (501) » ou « inconnu » (mode_robot de /pont/etat)."""
    fsm = (mode_robot or {}).get('fsm')
    if fsm is None:
        return 'inconnu'
    if fsm in MODES_COURSE:
        return f'course ({fsm})'
    if fsm in MODES_MARCHE:
        return f'marche normale ({fsm})'
    return f'{(mode_robot or {}).get("nom") or "mode"} ({fsm})'


def verifier_mode(etat, voulu):
    """
    (ok, message) : le robot est-il dans le mode voulu (« marche », « course », ou None).

    etat : le dernier /pont/etat (dict). None : tout mode convient (on dit seulement lequel). Un
    mode inconnu (lecture du mode désactivée, ou pas encore lu) refuse une mesure qui exige un
    mode.
    """
    mode = etat.get('mode_robot') or {}
    fsm = mode.get('fsm')
    if voulu is None:
        return True, f'mode du robot : {nom_du_mode(mode)}'
    if fsm is None:
        return False, (f'mode du robot inconnu : impossible de vérifier qu\'il est en '
                       f'{NOMS_VOULUS[voulu]} (le pont lit-il le mode ? lire_mode:=true)')
    if fsm not in MODES_VOULUS[voulu]:
        return False, (f'le robot est en {nom_du_mode(mode)}, pas en {NOMS_VOULUS[voulu]} : '
                       f'mettez-le en {NOMS_VOULUS[voulu]} à la télécommande (le logiciel ne '
                       'change jamais le mode du robot), puis relancez la mesure')
    return True, f'mode du robot : {nom_du_mode(mode)}'


def consignes_seuil(de, a, pas, axe):
    """Consignes d'un seuil, de de à a (compris) par pas ; ValueError en français si absurde."""
    maximum = VITESSE_ROT_MAX if axe == 'wz' else VITESSE_LIN_MAX
    unite = 'rad/s' if axe == 'wz' else 'm/s'
    if not all(math.isfinite(v) for v in (de, a, pas)):
        raise ValueError('de, a et pas doivent être des nombres')
    if not 0 < de <= a <= maximum + 1e-9:
        raise ValueError(f'il faut 0 < de ≤ a ≤ {_fr(maximum, 1)} {unite} (une mesure ne demande '
                         'jamais plus)')
    if pas <= 0:
        raise ValueError('le pas doit être plus grand que 0')
    consignes, i = [], 0
    while de + i * pas <= a + 1e-9:
        consignes.append(round(de + i * pas, 4))
        i += 1
    if len(consignes) > ECHELONS_MAX:
        raise ValueError(f'{len(consignes)} échelons : {ECHELONS_MAX} au plus (agrandissez le '
                         'pas)')
    return consignes


def refus_minimums(etat, axe, plus_petite):
    """
    Raison de refuser un seuil (texte), ou None.

    Le pont monte toute consigne sous sa vitesse minimale (et met à zéro sous sa zone morte) : la
    mesure ne dirait rien sous ces valeurs. Il faut le relancer sans eux, au portique.
    """
    m = etat.get('minimums') or {}
    genre, unite = ('rot', 'rad/s') if axe == 'wz' else ('lin', 'm/s')
    minimum = float(m.get(f'vitesse_min_{genre}') or 0.0)
    zone = float(m.get(f'zone_morte_{genre}') or 0.0)
    if minimum > 0 and plus_petite < minimum - 1e-9:
        raison = f'la vitesse minimale du pont ({_fr(minimum)} {unite})'
    elif zone > 0 and plus_petite < zone - 1e-9:
        raison = f'la zone morte du pont ({_fr(zone)} {unite})'
    else:
        return None
    return (f'seuil refusé : {_fr(plus_petite)} {unite} est sous {raison}, le pont changerait la '
            'consigne. Relancez le pont au portique avec ros2 run g1_bridge pont --ros-args -p '
            'exiger_reperage:=false -p vitesse_min_lin:=0.0 -p vitesse_min_rot:=0.0 -p '
            'zone_morte_lin:=0.0 -p zone_morte_rot:=0.0')


def marche_vue(mesures, consigne, rotation=False):
    """Vrai si le robot a vraiment marché (ou tourné) pendant l'échelon."""
    parcouru_min = PARCOURU_MIN['rot' if rotation else 'lin']
    vitesse = mesures.get('vitesse') or 0.0
    return (mesures.get('parcouru') or 0.0) >= parcouru_min \
        and vitesse >= PART_VITESSE_MIN * abs(consigne)


def texte_seuil(lignes, rotation=False, mode=None):
    """
    Le tableau d'un seuil et sa conclusion, en français.

    lignes : [(consigne, mesures, marche)] dans l'ordre des échelons.
    """
    unite, unite_d = ('rad/s', 'rad') if rotation else ('m/s', 'm')
    sortie = [f'seuil {"de rotation" if rotation else "de marche"}'
              + (f', robot en {mode}' if mode else '') + ' :',
              f'  consigne ({unite})   vitesse atteinte ({unite})   parcouru ({unite_d})   '
              'marche ?']
    for consigne, m, marche in lignes:
        vitesse = m.get('vitesse')
        sortie.append(f'  {_fr(consigne):>8}            '
                      f'{"inconnue" if vitesse is None else _fr(vitesse, 3):>8}'
                      f'                 {_fr(m.get("parcouru") or 0.0, 3):>7}        '
                      f'{"oui" if marche else "non"}')
    premieres = [c for c, _, marche in lignes if marche]
    if not premieres:
        sortie.append(f'le robot n\'a marché à aucune consigne (jusqu\'à {_fr(lignes[-1][0])} '
                      f'{unite}) : seuil au-dessus')
    else:
        seuil = premieres[0]
        sous = [c for c, _, marche in lignes if not marche and c < seuil]
        sortie.append(f'seuil : {_fr(seuil)} {unite}'
                      + (f' (aucun pas à {_fr(sous[-1])} {unite})' if sous else
                         ' (il marchait déjà à la plus petite consigne)'))
        if [c for c, _, marche in lignes if not marche and c > seuil]:
            sortie.append('attention : il n\'a pas marché à toutes les consignes au-dessus du '
                          'seuil ; refaites la mesure')
    return '\n'.join(sortie)


def ligne_journal(action, mode_robot, consigne, mesures, envoye=None, marche=None, quand=None):
    """Une mesure pour --enregistrer (une ligne JSON par mesure)."""
    quand = quand or datetime.datetime.now().astimezone()
    ligne = {'date': quand.isoformat(timespec='seconds'), 'action': action,
             'mode': {'fsm': (mode_robot or {}).get('fsm'), 'nom': nom_du_mode(mode_robot)},
             'consigne': list(consigne), 'mesures': mesures}
    if envoye is not None:
        ligne['envoye'] = [round(c, 4) for c in envoye]
    if marche is not None:
        ligne['marche'] = bool(marche)
    return ligne


def enregistrer(chemin, lignes):
    """Ajoute les lignes (dicts) au fichier JSON Lines, une par ligne."""
    if not chemin:
        return
    with open(chemin, 'a', encoding='utf-8') as f:
        for ligne in lignes:
            f.write(json.dumps(ligne, ensure_ascii=False) + '\n')


# ---------------------------------------------------------------- avec ROS

class Mesureur:
    """Nœud rclpy dans un fil : odométrie, requêtes du pont, /pont/etat ; publie /cmd_vel."""

    def __init__(self):
        import json
        import rclpy
        from geometry_msgs.msg import Twist
        from nav_msgs.msg import Odometry
        from rclpy.executors import SingleThreadedExecutor
        from rclpy.qos import qos_profile_sensor_data
        from std_msgs.msg import String
        from unitree_api.msg import Request
        self.json, self.Twist, self.rclpy = json, Twist, rclpy
        rclpy.init()
        self.noeud = rclpy.create_node('g1_mesure')
        self.verrou = threading.Lock()
        self.poses, self.envois, self.etat = [], [], {}
        n = self.noeud
        n.create_subscription(Odometry, '/state_estimator/odom_pelvis', self._odom,
                              qos_profile_sensor_data)
        n.create_subscription(Request, '/api/sport/request', self._requete,
                              qos_profile_sensor_data)
        n.create_subscription(String, '/pont/etat', self._etat, 10)
        self.pub = n.create_publisher(Twist, '/cmd_vel', 10)
        self.executeur = SingleThreadedExecutor()
        self.executeur.add_node(n)
        self.fil = threading.Thread(target=self._tourner, daemon=True)
        self.fil.start()

    def _tourner(self):
        try:
            self.executeur.spin()
        except Exception:       # noqa: B902 (fin de la mesure)
            pass

    def _odom(self, m):
        p, q = m.pose.pose.position, m.pose.pose.orientation
        cap = math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))
        with self.verrou:
            self.poses.append((time.monotonic(), p.x, p.y, cap))

    def _requete(self, m):
        if m.header.identity.api_id != 7105:
            return
        try:
            v = self.json.loads(m.parameter)['velocity']
        except (ValueError, KeyError, TypeError):
            return
        with self.verrou:
            self.envois.append((time.monotonic(), tuple(v)))

    def _etat(self, m):
        try:
            self.etat = self.json.loads(m.data)
        except ValueError:
            pass

    def cmd_vel(self, vx, vy, wz):
        t = self.Twist()
        t.linear.x, t.linear.y, t.angular.z = float(vx), float(vy), float(wz)
        self.pub.publish(t)

    def attendre(self, condition, delai):
        fin = time.monotonic() + delai
        while time.monotonic() < fin:
            if condition():
                return True
            time.sleep(0.05)
        return False

    def fermer(self):
        self.executeur.shutdown(timeout_sec=2.0)
        self.fil.join(timeout=2.0)
        self.noeud.destroy_node()
        self.rclpy.try_shutdown()


def preparer(m, voulu):
    """Attend l'odométrie et un pont prêt, vérifie le mode ; renvoie (code, message du mode)."""
    if not m.attendre(lambda: m.poses and m.etat, 10.0):
        print('pas d\'odométrie (/state_estimator/odom_pelvis) ou pas de /pont/etat : le pont '
              'et le robot sont-ils lancés (même ROS_DOMAIN_ID) ?', file=sys.stderr)
        return 1, ''
    # le mode est lu une fois par seconde : on laisse au pont le temps d'une lecture
    m.attendre(lambda: (m.etat.get('mode_robot') or {}).get('fsm') is not None, 2.5)
    if not m.attendre(lambda: m.etat.get('etat') == 'pret', 5.0):
        print(f'le pont n\'est pas prêt ({m.etat.get("etat")} : {m.etat.get("message")}) : '
              'rien n\'est envoyé', file=sys.stderr)
        return 1, ''
    ok, message = verifier_mode(m.etat, voulu)
    if not ok:
        print(f'mesure refusée : {message}', file=sys.stderr)
        return 1, message
    return 0, message


def faire_echelon(m, consigne, duree, rotation):
    """
    Un échelon par le pont, puis l'observation ; renvoie (mesures, 7105 envoyé) ou (None, None).

    None : aucun 7105 non nul n'est parti (le pont a ignoré /cmd_vel). /cmd_vel à zéro à la fin,
    même sur Ctrl+C.
    """
    debut = time.monotonic()
    dernier = debut
    try:
        while time.monotonic() - debut < duree:
            m.cmd_vel(*consigne)
            dernier = time.monotonic()
            time.sleep(0.05)
    finally:
        for _ in range(3):
            m.cmd_vel(0.0, 0.0, 0.0)
    time.sleep(APRES_S)
    with m.verrou:
        poses, envois = list(m.poses), list(m.envois)
    non_nuls = [(t, v) for t, v in envois if t >= debut and any(abs(c) > 1e-9 for c in v)]
    if not non_nuls:
        return None, None
    mesures = analyser(poses, non_nuls[0][0], dernier, non_nuls[-1][0], rotation)
    return mesures, non_nuls[0][1]


def echelon(args, rotation):
    consigne = (0.0, 0.0, args.wz) if rotation else (args.vx, args.vy, 0.0)
    if math.hypot(consigne[0], consigne[1]) > VITESSE_LIN_MAX + 1e-9 \
            or abs(consigne[2]) > VITESSE_ROT_MAX + 1e-9 or not 0 < args.duree <= DUREE_MAX_S:
        print(f'mesure refusée : au plus {VITESSE_LIN_MAX:g} m/s, {VITESSE_ROT_MAX:g} rad/s et '
              f'{DUREE_MAX_S:g} s (durée plus grande que 0)'.replace('.', ','), file=sys.stderr)
        return 2
    m = Mesureur()
    try:
        code, mode = preparer(m, args.mode)
        if code:
            return code
        mode_robot = dict(m.etat.get('mode_robot') or {})
        print(f'échelon {consigne} pendant {args.duree:g} s, par le pont (Ctrl+C : arrêt) ; '
              f'{mode}', flush=True)
        mesures, envoye = faire_echelon(m, consigne, args.duree, rotation)
        if mesures is None:
            print('aucun 7105 non nul n\'est parti : le pont a-t-il ignoré /cmd_vel ? '
                  f'({m.etat.get("etat")} : {m.etat.get("message")})', file=sys.stderr)
            return 1
        print(mode)
        print(texte_mesures(mesures, rotation, consigne[2] if rotation else
                            math.hypot(consigne[0], consigne[1])))
        print(f'7105 envoyé par le pont : {tuple(round(c, 3) for c in envoye)}')
        enregistrer(args.enregistrer, [ligne_journal('rotation' if rotation else 'marche',
                                                     mode_robot, consigne, mesures, envoye)])
        return 0
    finally:
        m.fermer()


def seuil(args):
    """Échelons de plus en plus rapides sur un axe : la plus petite consigne qui fait marcher."""
    rotation = args.axe == 'wz'
    try:
        consignes = consignes_seuil(args.de, args.a, args.pas, args.axe)
    except ValueError as erreur:
        print(f'seuil refusé : {erreur}', file=sys.stderr)
        return 2
    if not 0 < args.duree <= DUREE_MAX_S or args.pause < PAUSE_MIN_S:
        print(f'seuil refusé : durée de 0 à {DUREE_MAX_S:g} s, pause d\'au moins '
              f'{PAUSE_MIN_S:g} s'.replace('.', ','), file=sys.stderr)
        return 2
    if not rotation:
        place = sum(consignes) * args.duree + 0.3 * len(consignes)
        print(f'il faut environ {_fr(place, 1)} m libres '
              f'{"devant" if args.axe == "vx" else "à gauche de"} le robot', flush=True)
    m = Mesureur()
    lignes, journal = [], []
    try:
        code, mode = preparer(m, args.mode)
        if code:
            return code
        refus = refus_minimums(m.etat, args.axe, consignes[0])
        if refus:
            print(refus, file=sys.stderr)
            return 1
        mode_robot = dict(m.etat.get('mode_robot') or {})
        print(f'{mode} ; {len(consignes)} échelons de {args.duree:g} s sur {args.axe} '
              '(Ctrl+C : arrêt)', flush=True)
        for i, c in enumerate(consignes):
            if i:
                time.sleep(args.pause)
                ok, message = verifier_mode(m.etat, args.mode)
                if m.etat.get('etat') != 'pret' or not ok:
                    print(f'arrêt du seuil : le pont n\'est plus prêt ({m.etat.get("etat")} : '
                          f'{m.etat.get("message")}) ; {message}', file=sys.stderr)
                    break
            consigne = {'vx': (c, 0.0, 0.0), 'vy': (0.0, c, 0.0), 'wz': (0.0, 0.0, c)}[args.axe]
            mesures, envoye = faire_echelon(m, consigne, args.duree, rotation)
            if mesures is None:
                print(f'{_fr(c)} : aucun 7105 non nul n\'est parti ({m.etat.get("etat")} : '
                      f'{m.etat.get("message")}) ; arrêt du seuil', file=sys.stderr)
                break
            marche = marche_vue(mesures, c, rotation)
            print(f'  {_fr(c)} : vitesse atteinte {_fr(mesures["vitesse"] or 0.0, 3)}, parcouru '
                  f'{_fr(mesures["parcouru"], 3)} : {"marche" if marche else "aucun pas"}',
                  flush=True)
            lignes.append((c, mesures, marche))
            journal.append(ligne_journal('seuil', mode_robot, consigne, mesures, envoye, marche))
        if not lignes:
            return 1
        print(texte_seuil(lignes, rotation, nom_du_mode(mode_robot)))
        enregistrer(args.enregistrer, journal)
        return 0
    finally:
        m.fermer()


def cap(args):
    m = Mesureur()
    try:
        if not m.attendre(lambda: m.poses, 10.0):
            print('pas d\'odométrie (/state_estimator/odom_pelvis)', file=sys.stderr)
            return 1
        debut = time.monotonic()
        cap0 = m.poses[-1][3]
        print(f'cap suivi pendant {args.pendant:g} s : lancez la rotation maintenant', flush=True)
        time.sleep(args.pendant)
        with m.verrou:
            poses = [p for p in m.poses if p[0] >= debut]
        tourne = sum(angle_normal(b[3] - a[3]) for a, b in zip(poses, poses[1:]))
        print(f'angle tourné : {math.degrees(tourne):.1f}° ({tourne:.3f} rad) ; cap final '
              f'{math.degrees(angle_normal(poses[-1][3])):.1f}° (départ '
              f'{math.degrees(angle_normal(cap0)):.1f}°)'.replace('.', ','))
        if args.angle is not None:
            ecart = abs(tourne) - math.radians(abs(args.angle))
            print(f'dépassement par rapport à {args.angle:g}° : {math.degrees(ecart):+.1f}° '
                  f'({ecart:+.3f} rad) : réglage anticipation_rotation_rad du guide'
                  .replace('.', ','))
        return 0
    finally:
        m.fermer()


TRADUCTIONS = [('usage:', 'usage :'), ('positional arguments', 'arguments'),
               ('options:', 'options :'),
               ('show this help message and exit', 'affiche cette aide'),
               ('the following arguments are required:', 'il manque :'),
               ('invalid choice:', 'choix inconnu :'), ('choose from', 'possibles :'),
               ('invalid float value:', 'nombre attendu :'), ('error:', 'erreur :')]


class Analyseur(argparse.ArgumentParser):
    """ArgumentParser qui parle français."""

    def format_help(self):
        texte = super().format_help()
        for anglais, francais in TRADUCTIONS:
            texte = texte.replace(anglais, francais)
        return texte

    def error(self, message):
        for anglais, francais in TRADUCTIONS:
            message = message.replace(anglais, francais)
        self.print_usage(sys.stderr)
        self.exit(2, f'mesure : {message}\n')


def _options_communes(s):
    """--mode et --enregistrer (vague 7) : marche, rotation et seuil."""
    s.add_argument('--mode', choices=['marche', 'course'],
                   help='ne mesurer que si le robot est dans ce mode (lu par le pont) : marche '
                        'normale ou course ; il se choisit à la télécommande')
    s.add_argument('--enregistrer', metavar='FICHIER',
                   help='ajoute chaque mesure à ce fichier (une ligne JSON par mesure), par ex. '
                        '~/robot-g1-donnees/mesures/course.jsonl')


def main(argv=None):
    p = Analyseur(prog='python3 -m g1_bridge.mesure',
                  description='Mesures du pont et du robot (séances 2 et 3), en marche ou en '
                              'course.')
    sous = p.add_subparsers(dest='action', required=True, parser_class=Analyseur)
    s = sous.add_parser('marche', help='échelon de marche par /cmd_vel')
    s.add_argument('--vx', type=float, default=0.2, help='vitesse en avant, m/s (défaut 0.2)')
    s.add_argument('--vy', type=float, default=0.0,
                   help='vitesse de côté, m/s, positive à gauche (défaut 0)')
    s.add_argument('--duree', type=float, default=2.0, help='durée de l\'échelon, s (défaut 2)')
    _options_communes(s)
    s = sous.add_parser('rotation', help='échelon de rotation par /cmd_vel')
    s.add_argument('--wz', type=float, default=0.3,
                   help='vitesse de rotation, rad/s, positive à gauche (défaut 0.3)')
    s.add_argument('--duree', type=float, default=3.0, help='durée de l\'échelon, s (défaut 3)')
    _options_communes(s)
    s = sous.add_parser('seuil', help='échelons de plus en plus rapides : le seuil de marche')
    s.add_argument('--axe', choices=['vx', 'vy', 'wz'], default='vx',
                   help='vx (en avant, défaut), vy (de côté, à gauche) ou wz (rotation)')
    s.add_argument('--de', type=float, default=0.1, help='première consigne (défaut 0.1)')
    s.add_argument('--a', type=float, default=0.3, help='dernière consigne (défaut 0.3)')
    s.add_argument('--pas', type=float, default=0.05,
                   help='écart entre deux consignes (défaut 0.05)')
    s.add_argument('--duree', type=float, default=2.0,
                   help='durée de chaque échelon, s (défaut 2)')
    s.add_argument('--pause', type=float, default=2.0,
                   help='pause robot arrêté entre deux échelons, s (défaut 2, au moins 1)')
    _options_communes(s)
    s = sous.add_parser('cap', help='suit le cap pendant un essai fait à côté')
    s.add_argument('--pendant', type=float, default=20.0,
                   help='durée du suivi du cap, s (défaut 20)')
    s.add_argument('--angle', type=float, help='angle demandé (degrés) : affiche le dépassement')
    args = p.parse_args(argv)
    if args.action == 'cap':
        return cap(args)
    if args.action == 'seuil':
        return seuil(args)
    return echelon(args, rotation=args.action == 'rotation')


if __name__ == '__main__':
    sys.exit(main())
