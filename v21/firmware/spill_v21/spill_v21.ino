/*
  S-pill the tea v2.1 - programma per ESP32-S3
  (scritto e provato sul computer con il simulatore in ../test; NON ancora provato su una scheda vera)

  Meccanica v2.1: due ruote da 14 scomparti mosse da croci di Malta (28BYJ-48 + ULN2003), sensore ottico sulla
  manovella (un impulso per giro), microinterruttore dello zero sulla camma della croce, vaschetta pesata (cella
  100 g + HX711) che un servo SG90 ribalta nel bicchierino, sensore di Hall che vede il bicchierino.

  Tutta la logica delle dosi e' in logica.h (la stessa che gira nel simulatore). Qui c'e' solo l'hardware,
  Blistra, il display, la voce e i comandi dal monitor seriale.

  Librerie (Gestore librerie): ArduinoJson 7 (Benoit Blanchon), U8g2, ESP32Servo, RTClib (Adafruit),
  DFRobotDFPlayerMini. Scheda: "ESP32S3 Dev Module" (core esp32 3.x), USB CDC On Boot: Enabled.

  Pulsante:  breve = prendi la dose (versa nel bicchierino)
             5 s   = caregiver: risolve un blocco (le dosi saltate vanno nel bicchierino, da togliere)
             10 s  = caregiver, a riposo: ricarica (le ruote tornano a zero, carichi, poi un tocco)
  Seriale 115200: s sensori | t tara | c<g> taratura (es. c8.5) | v versa | g0 / g1 un giro sx/dx
                  o0 / o1 oscilla | z ruote a zero | r ricaricata adesso | j giornale | k misura i passi per giro
*/
#include <Arduino.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>
#include <Preferences.h>
#include <ArduinoJson.h>
#include <Wire.h>
#include <time.h>
#include <sys/time.h>
#include <ESP32Servo.h>
#include "config.h"
#include "logica.h"
#include "certificati.h"
#if USA_RTC
#include <RTClib.h>
RTC_DS3231 rtc;
#endif
#if USA_OLED
#include <U8g2lib.h>
U8G2_SSD1306_128X64_NONAME_F_HW_I2C oled(U8G2_R0, U8X8_PIN_NONE);
#endif
#if USA_VOCE
#include <DFRobotDFPlayerMini.h>
DFRobotDFPlayerMini voce;
#endif

#define VERSIONE "2.1.0"
using namespace sp;

Preferences nvs;
Servo servo;
float scala = SCALA_INIZIALE;
long zero_cella = 0;
bool ntp_ok = false, rtc_ok = false, in_ricarica = false;
String stato_app = "idle", esito_app = "", ultimo_evento = "accesa";
String saltate_app[3]; int n_saltate = 0;
unsigned long ultimo_battito = 0;

// ============================================================ motori
const uint8_t PIN_M[2][4] = {{PIN_SX_1, PIN_SX_2, PIN_SX_3, PIN_SX_4}, {PIN_DX_1, PIN_DX_2, PIN_DX_3, PIN_DX_4}};
const int DIR[2] = {DIREZIONE_SX, DIREZIONE_DX};
const uint8_t PIN_MAN[2] = {PIN_MAN_SX, PIN_MAN_DX};
const uint8_t PIN_ZERO[2] = {PIN_ZERO_SX, PIN_ZERO_DX};
const uint8_t SEQ[8] = {0b1000, 0b1100, 0b0100, 0b0110, 0b0010, 0b0011, 0b0001, 0b1001};
int fase_m[2] = {0, 0};

void bobine(int r, uint8_t s) { for (int i = 0; i < 4; i++) digitalWrite(PIN_M[r][i], (SEQ[s] >> (3 - i)) & 1); }
void spegni(int r) { for (int i = 0; i < 4; i++) digitalWrite(PIN_M[r][i], LOW); }   // sempre spente da fermo
void mezzo_passo(int r, int v) { fase_m[r] = (fase_m[r] + v * DIR[r] + 8) % 8; bobine(r, fase_m[r]); delayMicroseconds(US_PASSO); }
bool braccio(int r) { return digitalRead(PIN_MAN[r]) == LOW; }   // il modulo TCRT5000 porta l'uscita a LOW quando vede il braccio
bool tacca(int r) { return digitalRead(PIN_ZERO[r]) == HIGH; }   // levetta libera = nella tacca dello scomparto 0

// Un giro di manovella: esce dal sensore, gira finche' lo rivede, poi va a meta' sosta. Mai piu' di 1,3 giri.
bool giro(int r, int verso) {
  long limite = (long)(MEZZI_PASSI_GIRO * 1.3), n = 0;
  while (braccio(r) && n < limite) { mezzo_passo(r, verso); n++; if ((n & 255) == 0) yield(); }
  while (!braccio(r) && n < limite) { mezzo_passo(r, verso); n++; if ((n & 255) == 0) yield(); }
  if (n >= limite) { spegni(r); return false; }
  for (int i = 0; i < DOPO_SENSORE; i++) mezzo_passo(r, verso);
  spegni(r);
  return true;
}

// ============================================================ cella di carico (HX711 letto a mano, guadagno 128)
long hx_grezzo() {
  unsigned long t0 = millis();
  while (digitalRead(PIN_HX_DT) == HIGH) { if (millis() - t0 > 500) return 0; delay(1); }
  long v = 0;
  noInterrupts();
  for (int i = 0; i < 24; i++) { digitalWrite(PIN_HX_SCK, HIGH); delayMicroseconds(1); v = (v << 1) | digitalRead(PIN_HX_DT); digitalWrite(PIN_HX_SCK, LOW); delayMicroseconds(1); }
  digitalWrite(PIN_HX_SCK, HIGH); delayMicroseconds(1); digitalWrite(PIN_HX_SCK, LOW);
  interrupts();
  if (v & 0x800000) v |= 0xFF000000;
  return v;
}
float mediana(float* a, int n) {
  for (int i = 1; i < n; i++) { float x = a[i]; int j = i - 1; while (j >= 0 && a[j] > x) { a[j + 1] = a[j]; j--; } a[j + 1] = x; }
  return n % 2 ? a[n / 2] : (a[n / 2 - 1] + a[n / 2]) / 2;
}
float peso(int n) { float v[24]; n = constrain(n, 1, 24); for (int i = 0; i < n; i++) v[i] = (hx_grezzo() - zero_cella) / scala; return mediana(v, n); }

// ============================================================ tempo
// giorno assoluto (dal 1/1/1970) di una data del calendario civile
long giorni_da_civile(int y, int m, int d) { y -= m <= 2; long era = (y >= 0 ? y : y - 399) / 400; unsigned yoe = y - era * 400;
  unsigned doy = (153 * (m + (m > 2 ? -3 : 9)) + 2) / 5 + d - 1; unsigned doe = yoe * 365 + yoe / 4 - yoe / 100 + doy; return era * 146097 + doe - 719468; }

// ============================================================ Blistra
#if USA_BLISTRA
const String BASE_DOC = String("projects/") + FIREBASE_PROGETTO + "/databases/(default)/documents";
const String BASE_URL = String("https://firestore.googleapis.com/v1/") + BASE_DOC;
String gettone = "", persona = "", nome_scatola = "S-pill";
unsigned long gettone_alle = 0;
JsonDocument pesi;   // id del farmaco -> mg di una compressa

// Connessione cifrata e verificata con i certificati di Google. Nel monitor seriale non si stampano mai
// password, gettoni o nomi di farmaci.
bool chiedi(const char* metodo, const String& url, const String& corpo, JsonDocument& risp, bool conGettone) {
  if (WiFi.status() != WL_CONNECTED) return false;
  WiFiClientSecure client; client.setCACert(CERT_GOOGLE);
  HTTPClient http; http.useHTTP10(true); http.setTimeout(12000);
  if (!http.begin(client, url)) return false;
  http.addHeader("Content-Type", "application/json");
  if (conGettone) http.addHeader("Authorization", "Bearer " + gettone);
  int codice = http.sendRequest(metodo, corpo);
  bool ok = codice >= 200 && codice < 300;
  if (ok) { if (deserializeJson(risp, http.getStream())) ok = false; }
  else Serial.printf("Blistra HTTP %d\n", codice);
  http.end();
  return ok;
}
bool accedi() {
  if (gettone.length() && millis() - gettone_alle < 50UL * 60UL * 1000UL) return true;
  JsonDocument c, r; c["email"] = BLISTRA_EMAIL; c["password"] = BLISTRA_PASSWORD; c["returnSecureToken"] = true;
  String t; serializeJson(c, t);
  if (!chiedi("POST", String("https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key=") + FIREBASE_API_KEY, t, r, false)) { gettone = ""; return false; }
  gettone = r["idToken"].as<String>(); gettone_alle = millis();
  return gettone.length() > 0;
}
String doc_scatola() { return String("/families/") + BLISTRA_CERCHIA + "/devices/" + BLISTRA_SCATOLA; }
int minuti_di(const String& s) { return s.length() == 5 ? s.substring(0, 2).toInt() * 60 + s.substring(3).toInt() : -1; }

void leggi_impostazioni(Logica& L) {
  if (!accedi()) return;
  JsonDocument r;
  if (!chiedi("GET", BASE_URL + doc_scatola(), "", r, true)) return;
  JsonObject f = r["fields"];
  int i = 0;
  for (JsonObject v : f["times"]["arrayValue"]["values"].as<JsonArray>()) if (i < 4) { L.imp.orari[i++] = minuti_di(v["stringValue"] | ""); }
  persona = f["patientId"]["stringValue"] | "";
  nome_scatola = f["name"]["stringValue"] | "S-pill";
  pesi.clear();
  for (JsonPair kv : f["weights"]["mapValue"]["fields"].as<JsonObject>()) pesi[kv.key()] = String(kv.value()["integerValue"] | "0").toInt();
}

// farmaci della persona per giorno della settimana (lunedi' = 0) e numero della dose. Se segna, li registra come presi.
long farmaci_dose(Logica& L, int giorno_sett, int dose, bool segna, const char* data, const char* ora) {
  if (!accedi() || persona == "") return 0;
  JsonDocument lista;
  String url = BASE_URL + "/families/" + BLISTRA_CERCHIA + "/meds?pageSize=100"
               "&mask.fieldPaths=patientId&mask.fieldPaths=times&mask.fieldPaths=days&mask.fieldPaths=units&mask.fieldPaths=stock";
  if (!chiedi("GET", url, "", lista, true)) return 0;
  JsonDocument corpo; JsonArray scr = corpo["writes"].to<JsonArray>();
  JsonObject reg = scr.add<JsonObject>();
  reg["update"]["name"] = BASE_DOC + "/families/" + BLISTRA_CERCHIA + "/logs/" + data;
  JsonObject voci = reg["update"]["fields"]["entries"]["mapValue"]["fields"].to<JsonObject>();
  JsonArray mask = reg["updateMask"]["fieldPaths"].to<JsonArray>();
  long atteso = 0; bool noto = true; int quante = 0;
  char ms[24]; snprintf(ms, sizeof ms, "%llu", (unsigned long long)time(nullptr) * 1000ULL);
  for (JsonObject d : lista["documents"].as<JsonArray>()) {
    JsonObject f = d["fields"];
    if (persona != (f["patientId"]["stringValue"] | "")) continue;
    bool g_ok = false;
    for (JsonObject g : f["days"]["arrayValue"]["values"].as<JsonArray>()) if (String(g["integerValue"] | "-1").toInt() == giorno_sett) g_ok = true;
    if (!g_ok) continue;
    String nome = d["name"].as<String>(), id = nome.substring(nome.lastIndexOf('/') + 1);
    double unita = !f["units"]["integerValue"].isNull() ? String(f["units"]["integerValue"] | "1").toDouble() : (double)(f["units"]["doubleValue"] | 1.0);
    int qui = 0;
    for (JsonObject v : f["times"]["arrayValue"]["values"].as<JsonArray>()) {
      String t = v["stringValue"] | "";
      int m = minuti_di(t), migliore = -1, dist = 100000;
      for (int k = 0; k < 4; k++) if (L.imp.orari[k] >= 0 && abs(L.imp.orari[k] - m) < dist) { dist = abs(L.imp.orari[k] - m); migliore = k; }
      if (migliore != dose) continue;
      qui++;
      if (segna) {
        String chiave = id + "_" + t.substring(0, 2) + t.substring(3, 5);
        JsonObject e = voci[chiave]["mapValue"]["fields"].to<JsonObject>();
        e["at"]["stringValue"] = ora; e["by"]["stringValue"] = "box"; e["byName"]["stringValue"] = nome_scatola; e["ts"]["integerValue"] = ms;
        mask.add(String("entries.`") + chiave + "`");
      }
    }
    if (!qui) continue;
    quante += qui;
    long mg = pesi[id] | 0;
    if (mg > 0) atteso += lround(mg * unita * qui); else noto = false;
    if (segna && (!f["stock"]["mapValue"]["fields"]["count"]["integerValue"].isNull() || !f["stock"]["mapValue"]["fields"]["count"]["doubleValue"].isNull())) {
      JsonObject tr = scr.add<JsonObject>();
      tr["transform"]["document"] = nome;
      JsonObject ft = tr["transform"]["fieldTransforms"].add<JsonObject>();
      ft["fieldPath"] = "stock.count"; ft["increment"]["doubleValue"] = -unita * qui;
    }
  }
  if (segna && quante) { String t; serializeJson(corpo, t); JsonDocument r; chiedi("POST", BASE_URL + ":commit", t, r, true); }
  return noto ? atteso : 0;
}

void manda_stato(Logica& L) {
  if (!accedi()) return;
  JsonDocument c, r;
  JsonObject st = c["fields"]["status"]["mapValue"]["fields"].to<JsonObject>();
  char ms[24]; snprintf(ms, sizeof ms, "%llu", (unsigned long long)time(nullptr) * 1000ULL);
  st["lastSeen"]["integerValue"] = ms;
  st["state"]["stringValue"] = stato_app;
  if (esito_app.length()) st["outcome"]["stringValue"] = esito_app;
  st["lastEvent"]["stringValue"] = ultimo_evento;
  st["fw"]["stringValue"] = VERSIONE;
  st["timeOk"]["booleanValue"] = rtc_ok || ntp_ok;
  if (L.g.fase == BLOCCATA) { JsonObject w = st["wheels"]["mapValue"]["fields"].to<JsonObject>(); w["sx"]["stringValue"] = "check"; w["dx"]["stringValue"] = "check"; }
  JsonArray sk = st["skipped"]["arrayValue"]["values"].to<JsonArray>();
  for (int i = 0; i < n_saltate; i++) { JsonObject o = sk.add<JsonObject>()["mapValue"]["fields"].to<JsonObject>(); o["time"]["stringValue"] = saltate_app[i].substring(11); o["day"]["stringValue"] = saltate_app[i].substring(0, 10); }
  String t; serializeJson(c, t);
  chiedi("PATCH", BASE_URL + doc_scatola() + "?updateMask.fieldPaths=status", t, r, true);
}
#endif

// ============================================================ l'hardware per la logica
struct HwEsp : Hw {
  int64_t adesso() override { return (int64_t)time(nullptr); }
  bool ora_sicura() override { return (rtc_ok || ntp_ok) && time(nullptr) > 1767225600; }   // dopo il 1/1/2026
  void locale(int64_t t, int& g, int& m) override {
    time_t tt = (time_t)t; struct tm l; localtime_r(&tt, &l);
    g = (int)giorni_da_civile(l.tm_year + 1900, l.tm_mon + 1, l.tm_mday); m = l.tm_hour * 60 + l.tm_min;
  }
  bool giro_manovella(int r, int v) override { return giro(r, v); }
  bool manovella_a_riposo(int r) override { return braccio(r); }
  bool oscilla(int r) override {
    for (long i = 0; i < INDIETRO_SBLOCCO; i++) mezzo_passo(r, -1);
    bool ok = true; long n = 0;
    while (!braccio(r) && n < INDIETRO_SBLOCCO * 2) { mezzo_passo(r, +1); n++; }
    if (!braccio(r)) ok = false;
    for (int i = 0; i < DOPO_SENSORE; i++) mezzo_passo(r, +1);
    spegni(r); delay(1500);
    return ok;
  }
  float peso_mg(int n) override { return peso(n); }
  void versa() override {
    servo.attach(PIN_SERVO);
    for (int a = SERVO_RIPOSO; a <= SERVO_VERSA; a++) { servo.write(a); delay(12); }
    delay(800);
    for (int k = 0; k < 2; k++) { servo.write(SERVO_VERSA - 6); delay(120); servo.write(SERVO_VERSA); delay(150); }
    for (int a = SERVO_VERSA; a >= SERVO_RIPOSO; a--) { servo.write(a); delay(10); }
    delay(300); servo.detach(); delay(1200);
  }
  bool bicchiere() override { return digitalRead(PIN_HALL) == LOW; }
  int bicchiere_vuoto() override {
#if USA_SENSORE_BICCHIERE
    return digitalRead(PIN_BICCH_IR) == LOW ? 0 : 1;      // vede qualcosa di vicino sul fondo = pillole
#else
    return -1;
#endif
  }
  void avvisa(Avviso a, int32_t f) override;
  void registra_presa(int32_t f, int32_t mg) override;
  void salva(const Giornale& g) override { nvs.putBytes("g", &g, sizeof g); }
} hw;
Logica L(hw);

// ---- voce, luci, suoni (tracce della scheda microSD: vedi LEGGIMI)
enum { T_DOSE = 1, T_METTI = 2, T_SVUOTA = 3, T_PRONTA = 4, T_PROBLEMA = 5, T_SALTATA = 6, T_PRESA = 7, T_ORA = 8, T_RICARICA = 9 };
void suona(int quanti, int hz) { for (int i = 0; i < quanti; i++) { tone(PIN_CICALINO, hz, 220); delay(380); } }   // toni bassi: si sentono meglio
void parla(int traccia) {
#if USA_VOCE
  voce.play(traccia);
#endif
}
void luci(bool v, bool g, bool r) { digitalWrite(PIN_LED_VERDE, v); digitalWrite(PIN_LED_GIALLO, g); digitalWrite(PIN_LED_ROSSO, r); }

String testo_fascia(int32_t f) {
  if (f < 0) return "";
  int giorno = f / DOSI_GIORNO, k = f % DOSI_GIORNO, mm = L.imp.orari[k];
  time_t t = (time_t)giorno * 86400 + 43200; struct tm d; gmtime_r(&t, &d);
  char s[64]; snprintf(s, sizeof s, "%04d-%02d-%02d %02d:%02d", d.tm_year + 1900, d.tm_mon + 1, d.tm_mday, mm / 60, mm % 60);
  return String(s);
}

void HwEsp::avvisa(Avviso a, int32_t f) {
  switch (a) {
    case AV_DOSE: luci(0, 1, 0); suona(3, 880); parla(T_DOSE); stato_app = "waiting"; ultimo_evento = "dose pronta"; break;
    case AV_METTI_BICCHIERE: parla(T_METTI); suona(1, 660); break;
    case AV_SVUOTA_BICCHIERE: parla(T_SVUOTA); luci(0, 1, 1); suona(2, 660); ultimo_evento = "bicchierino da svuotare"; break;
    case AV_PRESA: luci(1, 0, 0); parla(T_PRESA); stato_app = "idle"; esito_app = "all"; ultimo_evento = "dose presa"; break;
    case AV_ORA_INCERTA: luci(0, 0, 1); parla(T_ORA); ultimo_evento = "ora non sicura"; break;
    case AV_SALTATA: case AV_NON_PRESA:
      luci(0, 0, 1); parla(a == AV_SALTATA ? T_SALTATA : T_PROBLEMA); stato_app = "error"; esito_app = "untouched";
      if (n_saltate == 3) { saltate_app[0] = saltate_app[1]; saltate_app[1] = saltate_app[2]; n_saltate = 2; }
      saltate_app[n_saltate++] = testo_fascia(f); ultimo_evento = "dose saltata"; break;
    case AV_CARICO: luci(0, 0, 1); parla(T_PROBLEMA); stato_app = "misload"; ultimo_evento = "peso sbagliato"; break;
    case AV_RIMASTA: stato_app = "partial"; esito_app = "partial"; ultimo_evento = "qualcosa e' rimasto nella vaschetta"; break;
    case AV_RICARICA: parla(T_RICARICA); stato_app = "refill"; ultimo_evento = "da ricaricare"; break;
    default: luci(0, 0, 1); parla(T_PROBLEMA); stato_app = "error"; ultimo_evento = "bloccata"; break;
  }
  Serial.printf("[avviso %d] fascia %s: %s\n", (int)a, testo_fascia(f).c_str(), ultimo_evento.c_str());
#if USA_BLISTRA
  if (a != AV_METTI_BICCHIERE) manda_stato(L);
#endif
}

void HwEsp::registra_presa(int32_t f, int32_t mg) {
#if USA_BLISTRA
  String s = testo_fascia(f);
  int giorno = f / DOSI_GIORNO;
  farmaci_dose(L, (giorno + 3) % 7, f % DOSI_GIORNO, true, s.substring(0, 10).c_str(), s.substring(11).c_str());
#endif
  Serial.printf("Presa la dose %s (%ld mg)\n", testo_fascia(f).c_str(), (long)mg);
}

// pesi attesi dei 28 scomparti, da Blistra (0 = non noto: la S-pill controlla solo che sia caduto qualcosa)
void calcola_attesi() {
  for (int i = 0; i < RUOTE * SCOMPARTI; i++) {
    int32_t f = L.g.inizio, n = 0;
    while (true) { if (L.imp.orari[f % DOSI_GIORNO] >= 0) { if (n == i) break; n++; } f++; }
#if USA_BLISTRA
    L.imp.atteso_mg[i] = farmaci_dose(L, (f / DOSI_GIORNO + 3) % 7, f % DOSI_GIORNO, false, "", "");
#else
    L.imp.atteso_mg[i] = 0;
#endif
  }
  nvs.putBytes("attesi", L.imp.atteso_mg, sizeof L.imp.atteso_mg);
}

// ============================================================ display
void schermo() {
#if USA_OLED
  oled.clearBuffer();
  struct tm l; time_t t = time(nullptr); localtime_r(&t, &l);
  char h[8]; snprintf(h, sizeof h, "%02d:%02d", l.tm_hour, l.tm_min);
  oled.setFont(u8g2_font_logisoso28_tn); oled.drawStr(0, 32, hw.ora_sicura() ? h : "--:--");
  oled.setFont(u8g2_font_7x14_tf);
  const char* riga = in_ricarica ? "Ricarica: poi un tocco" :
                     L.g.fase == PRONTA ? "Premi il pulsante" : L.g.fase == VERSATA ? "Prendi il bicchiere" :
                     L.g.fase == BLOCCATA ? "Chiama chi ti aiuta" : L.g.fase == ERRORE_CARICO ? "Peso sbagliato" :
                     L.g.fase == Logica::NON_PRESA_PIENA ? "Dose non presa" : "A riposo";
  oled.drawStr(0, 56, riga);
  oled.sendBuffer();
#endif
}

// ============================================================ avvio
void wifi_su() {
  if (WiFi.status() == WL_CONNECTED) return;
  WiFi.begin(WIFI_NOME, WIFI_PASSWORD);
  for (int i = 0; i < 40 && WiFi.status() != WL_CONNECTED; i++) delay(250);
}

void setup() {
  Serial.begin(115200);
  for (int r = 0; r < 2; r++) { for (int i = 0; i < 4; i++) pinMode(PIN_M[r][i], OUTPUT); spegni(r); pinMode(PIN_MAN[r], INPUT); pinMode(PIN_ZERO[r], INPUT_PULLUP); }
  pinMode(PIN_HX_DT, INPUT); pinMode(PIN_HX_SCK, OUTPUT); digitalWrite(PIN_HX_SCK, LOW);
  pinMode(PIN_HALL, INPUT_PULLUP); pinMode(PIN_BICCH_IR, INPUT); pinMode(PIN_PULSANTE, INPUT_PULLUP);
  pinMode(PIN_LED_VERDE, OUTPUT); pinMode(PIN_LED_GIALLO, OUTPUT); pinMode(PIN_LED_ROSSO, OUTPUT); pinMode(PIN_CICALINO, OUTPUT);
  Wire.begin(PIN_SDA, PIN_SCL);
#if USA_OLED
  oled.begin();
#endif
#if USA_VOCE
  Serial1.begin(9600, SERIAL_8N1, -1, PIN_MP3_TX);
  voce.begin(Serial1, false, false); voce.volume(24);
#endif
  setenv("TZ", FUSO_ORARIO, 1); tzset();
#if USA_RTC
  if (rtc.begin() && !rtc.lostPower()) {                 // l'orologio con la pila sa l'ora anche dopo un blackout
    struct timeval tv = {(time_t)rtc.now().unixtime(), 0}; settimeofday(&tv, nullptr); rtc_ok = true;
  }
#endif
  nvs.begin("spill", false);
  scala = nvs.getFloat("scala", SCALA_INIZIALE); zero_cella = nvs.getLong("zero", 0);
  if (nvs.getBytesLength("g") == sizeof(Giornale)) nvs.getBytes("g", &L.g, sizeof(Giornale));
  if (nvs.getBytesLength("attesi") == sizeof L.imp.atteso_mg) nvs.getBytes("attesi", L.imp.atteso_mg, sizeof L.imp.atteso_mg);
  const char* o[4] = {ORA_DOSE_1, ORA_DOSE_2, ORA_DOSE_3, ORA_DOSE_4};
  for (int i = 0; i < 4; i++) { String s(o[i]); L.imp.orari[i] = s.length() == 5 ? s.substring(0, 2).toInt() * 60 + s.substring(3).toInt() : -1; }
  L.imp.finestra_min = FINESTRA_MIN;
  servo.attach(PIN_SERVO); servo.write(SERVO_RIPOSO); delay(400); servo.detach();
  wifi_su();
  if (WiFi.status() == WL_CONNECTED) configTzTime(FUSO_ORARIO, "pool.ntp.org", "time.google.com");
#if USA_BLISTRA
  leggi_impostazioni(L);
#endif
  L.avvio();                 // se la corrente era mancata a meta' giro, lo finisce (e solo quello)
  Serial.printf("S-pill v%s pronta. Ultima fascia %ld, ruote %d %d\n", VERSIONE, (long)L.g.ultima, L.g.pos[0], L.g.pos[1]);
}

// ============================================================ ciclo
unsigned long premuto_da = 0; bool era_premuto = false;
void comandi_seriali();

void loop() {
  // pulsante: breve, 5 s, 10 s
  bool p = digitalRead(PIN_PULSANTE) == LOW, breve = false, lungo = false;
  if (p && !era_premuto) premuto_da = millis();
  if (!p && era_premuto) {
    unsigned long d = millis() - premuto_da;
    if (d > 10000 && L.g.fase != PRONTA && L.g.fase != VERSATA) {
      in_ricarica = true; stato_app = "refill"; parla(T_RICARICA);
      float caduto = L.porta_a_zero();
      Serial.printf("Ruote a zero. Caduti %.0f mg (dovrebbe essere 0)\n", caduto);
    } else if (d > 5000) lungo = true;
    else if (d > 60) breve = true;
  }
  era_premuto = p;
  if (in_ricarica && breve) {                           // finita la ricarica
    in_ricarica = false;
#if USA_BLISTRA
    leggi_impostazioni(L);
#endif
    L.ricaricata(hw.adesso()); calcola_attesi(); stato_app = "idle"; ultimo_evento = "ricaricata";
    breve = false;
  }
  if (!in_ricarica) L.passo(breve, lungo);

  // ora: NTP quando c'e' rete, e l'RTC tenuto in pari
  static unsigned long ultimo_ntp = 0;
  if (WiFi.status() == WL_CONNECTED && (!ntp_ok || millis() - ultimo_ntp > 6UL * 3600UL * 1000UL)) {
    struct tm l;
    if (getLocalTime(&l, 2000)) {
      ntp_ok = true; ultimo_ntp = millis();
#if USA_RTC
      rtc.adjust(DateTime((uint32_t)time(nullptr))); rtc_ok = true;
#endif
    }
  }
  if (millis() - ultimo_battito > BATTITO_S * 1000UL) {      // "ci sono": l'app avvisa se smette di arrivare
    ultimo_battito = millis();
    wifi_su();
#if USA_BLISTRA
    manda_stato(L);
#endif
  }
  schermo();
  comandi_seriali();
  delay(50);
}

void comandi_seriali() {
  if (!Serial.available()) return;
  char c = Serial.read();
  if (c == 's') Serial.printf("braccio %d %d | tacca %d %d | bicchiere %d | peso %.1f mg | ora %s\n", braccio(0), braccio(1), tacca(0), tacca(1), hw.bicchiere(), peso(10), hw.ora_sicura() ? "sicura" : "NON sicura");
  else if (c == 't') { long s = 0; for (int i = 0; i < 16; i++) s += hx_grezzo() / 16; zero_cella = s; nvs.putLong("zero", zero_cella); Serial.println("Tara salvata"); }
  else if (c == 'c') { float g = Serial.parseFloat(); delay(1500); long s = 0; for (int i = 0; i < 16; i++) s += hx_grezzo() / 16;
                       scala = (s - zero_cella) / (g * 1000.0f); nvs.putFloat("scala", scala); Serial.printf("Scala %.3f conteggi/mg\n", scala); }
  else if (c == 'v') hw.versa();
  else if (c == 'g') { int r = Serial.parseInt(); Serial.println(giro(r, +1) ? "giro ok" : "GIRO NON RIUSCITO"); }
  else if (c == 'o') { int r = Serial.parseInt(); hw.oscilla(r); }
  else if (c == 'z') Serial.printf("Ruote a zero, caduti %.0f mg\n", L.porta_a_zero());
  else if (c == 'r') { L.ricaricata(hw.adesso()); calcola_attesi(); Serial.println("Ricaricata"); }
  else if (c == 'j') Serial.printf("inizio %ld ultima %ld corrente %ld fase %d pos %d %d mov %d saltate %ld errori %ld\n", (long)L.g.inizio, (long)L.g.ultima, (long)L.g.corrente, L.g.fase, L.g.pos[0], L.g.pos[1], L.g.mov_ruota, (long)L.g.saltate, (long)L.g.errori);
  else if (c == 'k') {
    int r = Serial.parseInt(); long n = 0;
    while (braccio(r)) mezzo_passo(r, 1);
    while (!braccio(r) && n < 10000) { mezzo_passo(r, 1); n++; }
    long fino = n;
    while (braccio(r) && n < 10000) { mezzo_passo(r, 1); n++; }
    spegni(r);
    Serial.printf("Mezzi passi per giro: %ld (il braccio copre il sensore per %ld)\n", n, n - fino);
  }
}
