// S-pill the tea v2.1 - prova al banco con Arduino Uno: una ruota, zero, pesata, servo.
// Hardware: 28BYJ-48 + ULN2003, microinterruttore dello zero, cella 100 g + HX711, servo SG90 con la leva (pezzo 24).
//
// Collegamenti
//   ULN2003 IN1..IN4 -> D8, D9, D10, D11 (5 V e GND del driver all'alimentatore 5 V 2 A, GND in comune)
//   microinterruttore dello zero: tra D2 e GND, contatto NO. Premuto dalla camma della croce,
//     libero quando la levetta entra nella tacca (scomparto 0, quello pieno, sul varco).
//   HX711: DT -> D4, SCK -> D5 (modulo a 10 campioni/s: piedino RATE a GND, di solito e' gia' cosi')
//   servo SG90: segnale -> D6, alimentazione dal 5 V esterno (non dall'Arduino)
//   pulsante: tra D3 e GND. Una pressione = una dose.
//   condensatore da 470-1000 uF sui 5 V vicino al driver (quelli recuperati dall'alimentatore vanno bene)
//
// Libreria: "HX711" di Bogdan Necula (bogde), dal Gestore librerie.
//
// Seriale a 115200:
//   z = cerca lo zero          d = una dose completa       t = tara
//   c = taratura con un peso noto (scrivi poi i grammi, es. 20.0)
//   m = massa attesa della dose in mg (es. m 102)   v = prova del servo (versa e torna)
//   k = misura i mezzi passi per giro (15 dosi di fila, serve la ruota vuota)
//   p = stampa il peso ogni mezzo secondo (p di nuovo per fermare)

#include <Servo.h>
#include "HX711.h"

const uint8_t BOB[4] = {8, 9, 10, 11};
const uint8_t PIN_ZERO = 2, PIN_TASTO = 3, PIN_DT = 4, PIN_SCK = 5, PIN_SERVO = 6;

// ---------- costanti dal CAD v2.1 (controlli_v21.py) ----------
long MEZZI_PASSI_GIRO = 4076;          // 28BYJ-48 (riduzione reale 63,68:1). Il comando k lo misura sul TUO motore.
const long DOPO_TACCA = 1653;          // dalla tacca (levetta libera) a meta' della sosta: 146 gradi di manovella
const long INDIETRO_SBLOCCO = 1711;    // manovella indietro di 151 gradi: la ruota torna indietro di 5 gradi
const int DIREZIONE = 1;               // se la ruota gira al contrario (gli scomparti devono arrivare al varco dall'alto) metti -1
const unsigned int US_PASSO = 1500;    // 667 mezzi passi/s: margine di coppia ~2.8 volte. Se perde passi, aumenta.
const int SERVO_RIPOSO = 20;           // gradi: leva orizzontale, 3.5 mm sotto la coda
const int SERVO_VERSA = 50;            // +30 gradi: la vaschetta va a 45 gradi (ne servono 27, 3 di margine per l'attrito)
const float FINESTRA_MIN_MG = 2.5;     // finestra minima della pesata

HX711 cella;
Servo servo;
float scala = 13.0;                    // conteggi per mg (cella 0,6 mV/V, guadagno 128): si misura con il comando c
float attesa_mg = 0;                   // massa attesa della dose (0 = non controllare)
float sigma_dose_mg = 1.5;             // incertezza della dose: dal peso delle 10 compresse di prova (vedi LEGGIMI)
int fase = 0;

void bobine(uint8_t s) {               // sequenza a mezzo passo
  static const uint8_t SEQ[8] = {0b1000, 0b1100, 0b0100, 0b0110, 0b0010, 0b0011, 0b0001, 0b1001};
  for (int i = 0; i < 4; i++) digitalWrite(BOB[i], (SEQ[s] >> (3 - i)) & 1);
}
void spegni() { for (int i = 0; i < 4; i++) digitalWrite(BOB[i], LOW); }   // a motore fermo SEMPRE spente: la croce tiene la ruota

void passi(long n) {                   // n > 0 avanti, n < 0 indietro
  int verso = (n > 0 ? 1 : -1) * DIREZIONE;
  for (long i = 0; i < labs(n); i++) {
    fase = (fase + verso + 8) % 8;
    bobine(fase);
    delayMicroseconds(US_PASSO);
  }
  spegni();
}

void passo1(int v) {                  // un mezzo passo senza spegnere le bobine (per i cicli di ricerca)
  fase = (fase + v * DIREZIONE + 8) % 8;
  bobine(fase);
  delayMicroseconds(US_PASSO);
}

bool in_tacca() { return digitalRead(PIN_ZERO) == HIGH; }   // levetta libera = dentro la tacca

bool cerca_zero() {
  // gira finche' la levetta entra nella tacca, poi va a meta' sosta. Al massimo 16 giri di manovella.
  if (in_tacca()) {                    // gia' nella tacca: esci e rientra per essere sicuri della posizione
    long k = 0;
    while (in_tacca() && k < MEZZI_PASSI_GIRO * 2) { passo1(-1); k++; }
    spegni();
  }
  long k = 0;
  while (!in_tacca() && k < MEZZI_PASSI_GIRO * 16) { passo1(1); k++; }
  spegni();
  if (!in_tacca()) { Serial.println(F("ERRORE: tacca non trovata. Controlla il microinterruttore.")); return false; }
  passi(DOPO_TACCA);
  Serial.println(F("Zero trovato: scomparto 0 (pieno) sul varco."));
  return true;
}

float mediana(float *a, int n) {
  for (int i = 1; i < n; i++) { float v = a[i]; int j = i - 1; while (j >= 0 && a[j] > v) { a[j + 1] = a[j]; j--; } a[j + 1] = v; }
  return (n % 2) ? a[n / 2] : (a[n / 2 - 1] + a[n / 2]) / 2;
}
float leggi_mg(int n) {                // mediana di n letture (10 campioni/s)
  float v[20]; n = min(n, 20);
  for (int i = 0; i < n; i++) v[i] = cella.read() / scala;
  return mediana(v, n);
}

void versa() {
  servo.attach(PIN_SERVO);
  for (int a = SERVO_RIPOSO; a <= SERVO_VERSA; a++) { servo.write(a); delay(12); }   // ~0.4 s
  delay(800);
  for (int k = 0; k < 2; k++) { servo.write(SERVO_VERSA - 6); delay(120); servo.write(SERVO_VERSA); delay(150); }  // piccola scossa
  for (int a = SERVO_VERSA; a >= SERVO_RIPOSO; a--) { servo.write(a); delay(10); }
  delay(200);
  servo.detach();                      // servo staccato: non deve toccare la coda durante la pesata
}

void dose() {
  delay(300);
  float tara = leggi_mg(10);           // 1. tara subito prima
  passi(MEZZI_PASSI_GIRO);             // 2. un giro di manovella = uno scomparto
  delay(1500);                         // 3. le pillole si fermano e la cella si assesta
  float d = leggi_mg(16) - tara;       // 4. misura
  Serial.print(F("Peso caduto: ")); Serial.print(d, 1); Serial.println(F(" mg"));
  if (attesa_mg > 0) {
    float fin = max(3.0 * sigma_dose_mg, FINESTRA_MIN_MG);
    for (int t = 0; t < 2 && d < attesa_mg - fin; t++) {
      Serial.println(F("Peso basso: provo a sbloccare lo scomparto."));
      passi(-INDIETRO_SBLOCCO); passi(INDIETRO_SBLOCCO);     // la ruota oscilla di 5 gradi e torna in sosta
      delay(1500);
      d = leggi_mg(16) - tara;
      Serial.print(F("Peso dopo lo sblocco: ")); Serial.print(d, 1); Serial.println(F(" mg"));
    }
    if (fabs(d - attesa_mg) > fin) {
      Serial.print(F("DOSE NON GIUSTA (attesi ")); Serial.print(attesa_mg, 1); Serial.print(F(" +- ")); Serial.print(fin, 1);
      Serial.println(F(" mg): non verso, avviso il caregiver."));
      return;
    }
  }
  float resto = 0;
  for (int t = 0; t < 3; t++) {        // nelle simulazioni le capsule a volte restano: un secondo versamento le fa scendere
    versa();
    delay(1200);
    resto = leggi_mg(10) - tara;
    Serial.print(F("Rimasto nella vaschetta: ")); Serial.print(resto, 1); Serial.println(F(" mg"));
    if (resto <= max(FINESTRA_MIN_MG, attesa_mg * 0.1)) break;
  }
  if (resto > max(FINESTRA_MIN_MG, attesa_mg * 0.1)) Serial.println(F("ATTENZIONE: qualcosa e' rimasto nella vaschetta: avviso il caregiver."));
}

void setup() {
  Serial.begin(115200);
  for (int i = 0; i < 4; i++) pinMode(BOB[i], OUTPUT);
  spegni();
  pinMode(PIN_ZERO, INPUT_PULLUP);
  pinMode(PIN_TASTO, INPUT_PULLUP);
  cella.begin(PIN_DT, PIN_SCK);
  servo.attach(PIN_SERVO); servo.write(SERVO_RIPOSO); delay(400); servo.detach();
  Serial.println(F("S-pill v2.1 - prova al banco. Comandi: z d t c m v k p"));
  cerca_zero();
}

bool stampa = false;
void loop() {
  if (digitalRead(PIN_TASTO) == LOW) { delay(40); if (digitalRead(PIN_TASTO) == LOW) { dose(); while (digitalRead(PIN_TASTO) == LOW); delay(3000); } }
  if (stampa) { Serial.println(leggi_mg(5), 1); }
  if (!Serial.available()) return;
  char c = Serial.read();
  if (c == 'z') cerca_zero();
  else if (c == 'd') dose();
  else if (c == 't') { Serial.print(F("Lettura: ")); Serial.println(leggi_mg(10), 1); }
  else if (c == 'v') versa();
  else if (c == 'p') stampa = !stampa;
  else if (c == 'm') { attesa_mg = Serial.parseFloat(); Serial.print(F("Massa attesa: ")); Serial.println(attesa_mg, 1); }
  else if (c == 'c') {
    Serial.println(F("Vaschetta vuota: tara..."));
    long zero = 0; for (int i = 0; i < 16; i++) zero += cella.read() / 16;
    Serial.println(F("Metti il peso noto nella vaschetta e scrivi i grammi (es. 20.0)"));
    while (!Serial.available()); float g = Serial.parseFloat();
    delay(1500); long con = 0; for (int i = 0; i < 16; i++) con += cella.read() / 16;
    scala = (con - zero) / (g * 1000.0);
    Serial.print(F("Scala = ")); Serial.print(scala, 3); Serial.println(F(" conteggi/mg. Scrivila nel codice."));
  }
  else if (c == 'k') {
    // misura i mezzi passi per giro: 15 giri di manovella = un giro di ruota, tra due ingressi nella tacca
    Serial.println(F("Misuro: 15 giri di manovella..."));
    cerca_zero();
    while (in_tacca()) passo1(1);           // esce dalla tacca: da qui si conta
    long tot = 0;
    while (!in_tacca() && tot < 100000) { passo1(1); tot++; }  // 15 giri dopo rientra...
    while (in_tacca() && tot < 100000) { passo1(1); tot++; }   // ...ed esce di nuovo: 15 giri esatti
    spegni();
    Serial.print(F("Mezzi passi per giro di manovella: ")); Serial.println(tot / 15.0, 1);
    Serial.println(F("Scrivi questo numero in MEZZI_PASSI_GIRO."));
  }
}
