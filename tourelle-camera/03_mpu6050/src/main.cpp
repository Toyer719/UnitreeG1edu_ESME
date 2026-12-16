// Étape 3 — Lecture du MPU6050
// Câblage : VCC -> 3V3, GND -> GND, SDA -> GPIO21, SCL -> GPIO22
#include <Arduino.h>
#include <Wire.h>

const uint8_t MPU = 0x68;
const float DT = 0.005f;      // 200 Hz
const float ALPHA = 0.98f;    // filtre complémentaire

float bgx = 0, bgy = 0, bgz = 0;   // biais du gyro
float tangage = 0, roulis = 0, lacet = 0;

void mpuEcrire(uint8_t reg, uint8_t val) {
  Wire.beginTransmission(MPU); Wire.write(reg); Wire.write(val); Wire.endTransmission();
}

uint8_t mpuLireOctet(uint8_t reg) {
  Wire.beginTransmission(MPU); Wire.write(reg); Wire.endTransmission(false);
  Wire.requestFrom(MPU, (uint8_t)1);
  return Wire.read();
}

void mpuLire(float &ax, float &ay, float &az, float &gx, float &gy, float &gz) {
  Wire.beginTransmission(MPU); Wire.write(0x3B); Wire.endTransmission(false);
  Wire.requestFrom(MPU, (uint8_t)14);
  int16_t v[7];
  for (int i = 0; i < 7; i++) v[i] = (Wire.read() << 8) | Wire.read();
  ax = v[0] / 8192.0f; ay = v[1] / 8192.0f; az = v[2] / 8192.0f;  // ±4 g
  gx = v[4] / 65.5f;   gy = v[5] / 65.5f;   gz = v[6] / 65.5f;    // ±500 °/s
}

void setup() {
  Serial.begin(115200);
  delay(500);
  Wire.begin(21, 22, 400000);

  // 1) Le MPU6050 répond-il ?
  Wire.beginTransmission(MPU);
  if (Wire.endTransmission() != 0) {
    Serial.println("ERREUR : MPU6050 introuvable a l'adresse 0x68. Verifie VCC, GND, SDA (21), SCL (22).");
    while (true) delay(1000);
  }
  Serial.printf("MPU6050 trouve. WHO_AM_I = 0x%02X\n", mpuLireOctet(0x75));

  // 2) Configuration
  mpuEcrire(0x6B, 0x00);  // réveil
  mpuEcrire(0x1A, 0x03);  // passe-bas 44 Hz
  mpuEcrire(0x1B, 0x08);  // gyro ±500 °/s
  mpuEcrire(0x1C, 0x08);  // accéléro ±4 g
  delay(100);

  // 3) Calibration du gyro (ne pas bouger)
  Serial.println("Calibration... ne bouge pas la carte");
  float sx = 0, sy = 0, sz = 0, ax, ay, az, gx, gy, gz;
  for (int i = 0; i < 1000; i++) { mpuLire(ax, ay, az, gx, gy, gz); sx += gx; sy += gy; sz += gz; delay(2); }
  bgx = sx / 1000; bgy = sy / 1000; bgz = sz / 1000;
  tangage = atan2f(-ax, sqrtf(ay * ay + az * az)) * RAD_TO_DEG;
  roulis  = atan2f(ay, az) * RAD_TO_DEG;
  Serial.println("Calibration OK");
}

void loop() {
  static uint32_t prochain = micros();
  while ((int32_t)(micros() - prochain) < 0) {}
  prochain += 5000;

  float ax, ay, az, gx, gy, gz;
  mpuLire(ax, ay, az, gx, gy, gz);
  gx -= bgx; gy -= bgy; gz -= bgz;

  float tAcc = atan2f(-ax, sqrtf(ay * ay + az * az)) * RAD_TO_DEG;
  float rAcc = atan2f(ay, az) * RAD_TO_DEG;
  tangage = ALPHA * (tangage + gy * DT) + (1 - ALPHA) * tAcc;
  roulis  = ALPHA * (roulis  + gx * DT) + (1 - ALPHA) * rAcc;
  lacet  += gz * DT;   // dérive lentement, c'est normal

  static int n = 0;
  if (++n >= 10) {   // 20 Hz
    n = 0;
    Serial.printf("tangage:%.1f,roulis:%.1f,lacet:%.1f\n", tangage, roulis, lacet);
  }
}