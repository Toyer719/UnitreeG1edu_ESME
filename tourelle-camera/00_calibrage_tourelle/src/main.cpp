// 00_calibrage_tourelle : trouver le zéro des servos, puis tester les débattements.
// Ouvrir le moniteur série (115200) et taper une touche à la fois (pas besoin d'Entrée).
//
// ÉTAPE 1 - ZÉRO (caméra de face et droite)
//   q / d : lacet  -10 / +10 µs      Q / D : lacet  -1 / +1 µs
//   s / z : tangage -10 / +10 µs     S / Z : tangage -1 / +1 µs
//   p     : afficher les valeurs     0     : revenir au zéro mémorisé
//   m     : mémoriser la position actuelle comme zéro, dans la mémoire de l'ESP32
//           (04b et 05b le relisent tout seuls au démarrage)
// ÉTAPE 2 - DÉBATTEMENTS (lents, à partir du zéro mémorisé)
//   g : lacet   zéro -> -90° caméra -> zéro -> +90° caméra -> zéro (pause de 2 s à chaque arrêt)
//   h : tangage zéro -> -25° -> zéro -> +25° -> zéro
//   n'importe quelle touche : ARRÊT immédiat du test (la caméra reste où elle est)
// Au démarrage, les servos ne reçoivent rien tant qu'on n'a pas tapé une touche (pas de saut).
// Les impulsions restent toujours entre 600 et 2400 µs pour ne jamais forcer en butée.
#include <Arduino.h>
#include <ESP32Servo.h>
#include <Preferences.h>

// Mesuré le 15/12 sur la tourelle : de face 1410 µs, −90° à 830 µs, +90° à 2050 µs
const float US_DEG_YAW_DROITE = 7.1f;          // (2050 − 1410) / 90 : µs par degré de caméra vers la droite
const float US_DEG_YAW_GAUCHE = 6.4f;          // (1410 − 830) / 90 : µs par degré de caméra vers la gauche
const float JEU_YAW_US = 0.0f;                 // jeu des engrenages (µs) : 0 = pas de compensation, essayer 40 à 70
const float US_DEG_PITCH = 10.5f;             // µs par degré (tangage, prise directe)
const float VITESSE_TEST = 30.0f;             // deg/s de caméra pendant les tests
const int US_MIN = 600, US_MAX = 2400;

Servo sg90, dm996;
int zeroYaw = 1410, zeroPitch = 1060;          // zéro mesuré le 15/12 (remplacé par celui enregistré avec m)
float yawUs = 1500, pitchUs = 1500;            // position actuelle
bool arret = false;
bool attaches = false;
Preferences prefs;

void ecrire() {
  if (!attaches) {   // première commande : on branche les servos, au zéro mémorisé
    sg90.setPeriodHertz(50);  sg90.attach(19, 500, 2400);
    dm996.setPeriodHertz(50); dm996.attach(18, 500, 2500);
    attaches = true;
  }
  yawUs = constrain(yawUs, US_MIN, US_MAX);
  pitchUs = constrain(pitchUs, US_MIN, US_MAX);
  dm996.writeMicroseconds(lroundf(yawUs));
  sg90.writeMicroseconds(lroundf(pitchUs));
}

void afficher() {
  Serial.printf("lacet %d us (%+.1f deg camera)   tangage %d us (%+.1f deg)   zero memorise : lacet %d, tangage %d\n",
                (int)lroundf(yawUs), (yawUs - zeroYaw) / (yawUs >= zeroYaw ? US_DEG_YAW_DROITE : US_DEG_YAW_GAUCHE),
                (int)lroundf(pitchUs), (pitchUs - zeroPitch) / US_DEG_PITCH, zeroYaw, zeroPitch);
}

// Va lentement vers une position (en µs), en surveillant la touche x.
void aller(float &us, float cible, float usParDeg) {
  float pas = VITESSE_TEST * usParDeg * 0.02f;   // toutes les 20 ms
  while (fabsf(cible - us) > 0.5f) {
    if (Serial.available()) { while (Serial.available()) Serial.read(); arret = true; }
    if (arret) return;
    us += constrain(cible - us, -pas, pas);
    ecrire();
    delay(20);
  }
}

void pause2s() {
  for (int i = 0; i < 100 && !arret; i++) {
    if (Serial.available()) { while (Serial.available()) Serial.read(); arret = true; }
    delay(20);
  }
}

void test(float &us, int zero, float usDroite, float usGauche, float jeu, float angle, const char *nom) {
  arret = false;
  const float etapes[] = {0, -angle, 0, angle, 0};
  for (float a : etapes) {
    Serial.printf("%s -> %+.0f deg camera\n", nom, a);
    float cible = zero + a * (a >= 0 ? usDroite : usGauche);
    cible += (cible > us ? 0.5f : -0.5f) * jeu;   // compense le jeu selon le sens du mouvement
    aller(us, cible, usDroite);
    if (arret) break;
    afficher();
    pause2s();
    if (arret) break;
  }
  Serial.println(arret ? "ARRET demande - la camera reste ici" : "Test termine");
}

void setup() {
  Serial.begin(115200);
  prefs.begin("tourelle", false);
  zeroYaw = prefs.getInt("yaw_us", zeroYaw);
  zeroPitch = prefs.getInt("pitch_us", zeroPitch);
  yawUs = zeroYaw; pitchUs = zeroPitch;
  delay(300);
  Serial.println("\nCALIBRAGE TOURELLE - q/d s/z (10 us), Q/D S/Z (1 us), p, m, 0, g, h. Servos au repos : tape p pour commencer");
  afficher();
}

void loop() {
  if (!Serial.available()) { delay(5); return; }
  char c = Serial.read();
  switch (c) {
    case 'q': yawUs -= 10; break;   case 'd': yawUs += 10; break;
    case 'Q': yawUs -= 1; break;    case 'D': yawUs += 1; break;
    case 's': pitchUs -= 10; break; case 'z': pitchUs += 10; break;
    case 'S': pitchUs -= 1; break;  case 'Z': pitchUs += 1; break;
    case '0': yawUs = zeroYaw; pitchUs = zeroPitch; break;
    case 'm':
      zeroYaw = lroundf(yawUs); zeroPitch = lroundf(pitchUs);
      prefs.putInt("yaw_us", zeroYaw); prefs.putInt("pitch_us", zeroPitch);
      Serial.printf(">>> ZERO ENREGISTRE dans l'ESP32 : lacet %d us, tangage %d us (note-les aussi)\n",
                    zeroYaw, zeroPitch);
      break;
    case 'g': test(yawUs, zeroYaw, US_DEG_YAW_DROITE, US_DEG_YAW_GAUCHE, JEU_YAW_US, 90, "Lacet"); return;
    case 'h': test(pitchUs, zeroPitch, US_DEG_PITCH, US_DEG_PITCH, 0, 25, "Tangage"); return;
    case 'p': break;
    default: return;                 // touche inconnue (Entrée, etc.) : on ignore
  }
  ecrire();
  afficher();
}
