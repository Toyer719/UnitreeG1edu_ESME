// Étape 5b — copie de 05_suivi_vision : 180° en lacet, rapport des engrenages pris en compte.
// Le PC (suivi_nacelle.py) envoie par USB les angles de CAMÉRA à atteindre, une ligne par ordre :
//   A <lacet> <tangage>   degrés autour du centre, ex. "A 12.5 -4" (+ = droite / bas)
//   C                     retour au centre
// Sans ordre pendant DELAI_SECURITE_MS, la caméra s'arrête là où elle est.
// Côté PC, lancer avec --lim-lacet 90 pour profiter des 180°, et --vitesse = VITESSE_MAX.
// Câblage : SG90 (tangage) jaune -> GPIO19, DM996 (lacet) jaune -> GPIO18,
//           rouges -> + batterie, marrons -> − batterie, − batterie relié au GND de l'ESP32.
#include <Arduino.h>
#include <ESP32Servo.h>
#include <Preferences.h>

// ---------- Réglages ----------
int CENTRE_PITCH_US = 1060;            // caméra droite : relu au démarrage (zéro de 00_calibrage_tourelle)
int CENTRE_YAW_US = 1410;              // caméra de face : idem, 1500 si aucun zéro enregistré
const float RAPPORT_YAW = 2.0f;        // roues 40/20 dents : 1° de servo = 2° de caméra
const float US_DEG_PITCH = 10.5f;      // SG90, prise directe : µs par degré de caméra
// Mesuré le 15/12 sur la tourelle : de face 1410 µs, −90° à 830 µs, +90° à 2050 µs
const float US_DEG_YAW_DROITE = 7.1f;          // (2050 − 1410) / 90 : µs par degré de caméra vers la droite
const float US_DEG_YAW_GAUCHE = 6.4f;          // (1410 − 830) / 90 : µs par degré de caméra vers la gauche
const float JEU_YAW_US = 0.0f;                 // jeu des engrenages (µs) : 0 = pas de compensation, essayer 40 à 70
const int SENS_PITCH = 1;              // -1 si le SG90 tourne à l'envers
const int SENS_YAW = 1;                // -1 si le DM996 tourne à l'envers
const int PITCH_US_BAS = 1000;         // butée basse du SG90 (16/12, baissée à la demande de Julo) ; moins de µs = plus bas
const float LIM_PITCH = 25.0f;         // butées logicielles de la caméra (deg)
const float LIM_YAW = 90.0f;           // ±90° = 180° au total (±45° côté servo)
const float ZONE_DOUCE = 10.0f;        // ralentit dans les 10 derniers degrés avant la butée
const float VITESSE_MAX = 90.0f;       // deg/s de caméra, identique à --vitesse côté PC
const float LISSAGE = 0.0f;            // 0 = aucun ; 0.3 à 0.6 = plus doux mais plus lent
const uint32_t DELAI_SECURITE_MS = 3000;   // assez long pour finir un mouvement de 180° à 90 °/s

Servo sg90, dm996;
float yaw = 0, pitch = 0, cibleYaw = 0, ciblePitch = 0;
uint32_t dernierOrdre = 0;
bool enAttente = true;                 // aucun ordre récent
char ligne[48];
int n = 0;

// Limite douce : la consigne ralentit en approchant de la butée au lieu de la taper.
float saturer(float x, float lim) {
  float debut = lim - ZONE_DOUCE, a = fabsf(x);
  if (a <= debut) return x;
  float s = debut + ZONE_DOUCE * tanhf((a - debut) / ZONE_DOUCE);
  return x > 0 ? s : -s;
}

void traiter(char *l) {
  while (*l == ' ') l++;
  if (*l == 'C' || *l == 'c') {
    cibleYaw = ciblePitch = 0;
  } else if (*l == 'A' || *l == 'a') {
    char *fin1, *fin2;
    float y = strtof(l + 1, &fin1);
    float p = strtof(fin1, &fin2);
    if (fin1 == l + 1 || fin2 == fin1) { Serial.println("ERREUR : ecrire A <lacet> <tangage>"); return; }
    cibleYaw = saturer(constrain(y, -LIM_YAW, LIM_YAW), LIM_YAW);
    ciblePitch = saturer(constrain(p, -LIM_PITCH, LIM_PITCH), LIM_PITCH);
  } else {
    Serial.println("ERREUR : ordres A <lacet> <tangage> ou C");
    return;
  }
  dernierOrdre = millis();
  enAttente = false;
  Serial.printf("OK lacet=%.1f tangage=%.1f\n", cibleYaw, ciblePitch);
}

void ecrireServos() {
  // Compensation du jeu : on retient le sens du dernier vrai mouvement
  static float yawPrec = 0; static int sensMvt = 0;
  if (yaw > yawPrec + 0.2f) { sensMvt = 1; yawPrec = yaw; }
  else if (yaw < yawPrec - 0.2f) { sensMvt = -1; yawPrec = yaw; }
  float y = SENS_YAW * yaw;
  float us = y * (y >= 0 ? US_DEG_YAW_DROITE : US_DEG_YAW_GAUCHE) + SENS_YAW * sensMvt * 0.5f * JEU_YAW_US;
  dm996.writeMicroseconds(CENTRE_YAW_US + (int)lroundf(us));
  int usPitch = CENTRE_PITCH_US + (int)lroundf(SENS_PITCH * pitch * US_DEG_PITCH);
  sg90.writeMicroseconds(max(usPitch, PITCH_US_BAS));
}

void setup() {
  Serial.begin(115200);
  Preferences prefs;
  prefs.begin("tourelle", true);
  CENTRE_YAW_US = prefs.getInt("yaw_us", CENTRE_YAW_US);
  CENTRE_PITCH_US = prefs.getInt("pitch_us", CENTRE_PITCH_US);
  prefs.end();
  sg90.setPeriodHertz(50);  sg90.attach(19, 500, 2400);
  dm996.setPeriodHertz(50); dm996.attach(18, 500, 2500);
  ecrireServos();                      // caméra de face
  Serial.printf("Zero : lacet %d us, tangage %d us\n", CENTRE_YAW_US, CENTRE_PITCH_US);
  Serial.println("PRET - ordres : A <lacet> <tangage> (degres de camera) ou C (centre)");
}

void loop() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') {
      if (n > 0) { ligne[n] = 0; traiter(ligne); n = 0; }
    } else if (c >= ' ' && n < (int)sizeof(ligne) - 1) {   // ignore les caractères parasites
      ligne[n++] = c;
    }
  }
  // Sécurité : sans ordre récent (PC planté, câble débranché), la caméra s'arrête là où elle est
  if (!enAttente && millis() - dernierOrdre > DELAI_SECURITE_MS) {
    cibleYaw = yaw; ciblePitch = pitch;
    enAttente = true;
    Serial.println("ATTENTION : plus d'ordre du PC - camera arretee");
  }

  // Rampe : au plus VITESSE_MAX deg/s, puis lissage optionnel
  static uint32_t avant = millis();
  uint32_t maintenant = millis();
  float pas = VITESSE_MAX * (maintenant - avant) / 1000.0f;
  avant = maintenant;
  float y = yaw + constrain(cibleYaw - yaw, -pas, pas);
  float p = pitch + constrain(ciblePitch - pitch, -pas, pas);
  yaw = LISSAGE * yaw + (1 - LISSAGE) * y;
  pitch = LISSAGE * pitch + (1 - LISSAGE) * p;

  ecrireServos();
  delay(5);
}
