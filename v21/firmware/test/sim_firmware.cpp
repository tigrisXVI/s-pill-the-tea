// Simulatore del firmware S-pill v2.1: la stessa logica.h dell'ESP32 contro un finto hardware cattivo.
// g++ -O2 -std=c++17 -I../spill_v21 sim_firmware.cpp -o sim && ./sim
//
// Ipotesi (da verificare nella realta'):
//  - 4 dosi al giorno (8, 13, 18, 22), ricarica ogni domenica alle 20
//  - pillole: 1,6% delle cadute non riesce (dalla simulazione fisica): 60% resta nello scomparto (lo sblocco le
//    fa cadere nel 70% dei casi), 40% resta nella vaschetta al versamento (il secondo versamento risolve l'80%)
//  - corrente: 3 blackout lunghi l'anno (5-180 min) e 12 brevi (<1 min), a caso, anche durante un giro
//  - Wi-Fi: 6 interruzioni l'anno da 1 a 24 ore; il router riparte 2-4 min dopo un blackout
//  - persona: risponde all'avviso dopo 1-30 min (5% delle volte non arriva entro 90 min); prende il bicchierino
//    dopo 0,5-3 min e lo rimette dopo 1-20 min (3% delle volte lo rimette senza svuotarlo: non si vede)
//  - caregiver: risolve un blocco dopo 1-12 ore se riceve l'avviso (serve il Wi-Fi o un'occhiata al dispositivo)
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <map>
#include <set>
#include <random>
#include <string>
#include <algorithm>
#include "logica.h"

using namespace sp;
std::mt19937_64 rng(12345);
double U() { return std::uniform_real_distribution<double>(0, 1)(rng); }
double N(double m, double s) { return std::normal_distribution<double>(m, s)(rng); }

struct Pillola { int32_t fascia; float mg; };
struct TaglioCorrente {};          // eccezione: manca la corrente dentro una chiamata all'hardware

struct Scenario { const char* nome; bool rtc; bool sensore_manovella; bool registro; double p_inc; bool sensore_bicchiere; double rimette_pieno; };

struct Finto : Hw {
  Scenario sc;
  int64_t t = 0;
  bool acceso = true, wifi = true;
  int64_t ntp_ok_da = -1;              // senza RTC: l'ora e' sicura solo dopo il primo NTP dall'accensione
  int64_t taglio_a = -1;               // quando avverra' il prossimo blackout (per tagliare dentro un giro)
  std::vector<Pillola> scomparti[RUOTE][SCOMPARTI + 1];
  int pos[RUOTE] = {0, 0};
  double manovella[RUOTE] = {0, 0};    // frazione del giro in corso (0 = in sosta)
  std::vector<Pillola> vasc, bicch, incastrate[RUOTE];
  bool bicch_presente = true;
  Giornale nvs;                         // cio' che sopravvive al blackout
  bool nvs_scritto = false;
  // registro degli eventi per le verifiche
  std::map<int32_t, int> avvisi;        // fascia -> avvisi ricevuti
  std::vector<int64_t> avvisi_t;        // quando sono arrivati al caregiver
  int avvisi_tot = 0, avvisi_persi = 0;
  std::vector<std::pair<int32_t, int64_t>> prese;   // fascia, quando
  int dosi_miste = 0, versate = 0;

  int64_t adesso() override { return t; }
  bool ora_sicura() override { return sc.rtc || (ntp_ok_da >= 0 && t >= ntp_ok_da); }
  void locale(int64_t tt, int& g, int& m) override { int64_t l = tt + 3600; g = (int)(l / 86400); m = (int)((l % 86400) / 60); }
  void forse_taglio() { if (taglio_a >= 0 && t >= taglio_a) throw TaglioCorrente(); }
  bool giro_manovella(int r, int) override {
    // il giro dura 6 s; a meta' giro la ruota avanza e lo scomparto passa sul varco
    double da = manovella[r];
    for (double p = da; p < 1.0; p += 0.05) {
      manovella[r] = p; t += 0; forse_taglio();
      if (da < 0.5 && p >= 0.5 && p - 0.05 < 0.5) avanza(r);
    }
    manovella[r] = 0; t += 6;
    if (U() < 0.0005) return false;      // motore bloccato davvero
    return true;
  }
  void avanza(int r) {
    pos[r] = (pos[r] + 1) % (SCOMPARTI + 1);
    auto& c = scomparti[r][pos[r]];
    for (auto& p : c) {
      if (U() < sc.p_inc * 0.6) incastrate[r].push_back(p); else vasc.push_back(p);
    }
    c.clear();
  }
  bool manovella_a_riposo(int r) override { return sc.sensore_manovella ? manovella[r] == 0 : false; }
  bool oscilla(int r) override {
    std::vector<Pillola> resto;
    for (auto& p : incastrate[r]) (U() < 0.7 ? vasc : resto).push_back(p);
    incastrate[r] = resto; t += 8; return true;
  }
  float peso_mg(int n) override { float s = 0; for (auto& p : vasc) s += p.mg; t += n / 10; return s + N(0, 1.5); }
  void versa() override {
    std::vector<Pillola> resto;
    for (auto& p : vasc) (U() < sc.p_inc * 0.4 * 0.9 ? resto : bicch).push_back(p);
    vasc = resto; versate++; t += 3;
  }
  bool bicchiere() override { return bicch_presente; }
  int bicchiere_vuoto() override { return sc.sensore_bicchiere ? (bicch.empty() ? 1 : 0) : -1; }
  void avvisa(Avviso a, int32_t f) override {
    avvisi_tot++;
    if (a == AV_SVUOTA_BICCHIERE) svuota_chiesto = true;
    if (a == AV_DOSE || a == AV_PRESA || a == AV_METTI_BICCHIERE || a == AV_SVUOTA_BICCHIERE) return;  // per la persona
    if (wifi) { avvisi[f]++; avvisi_t.push_back(t); } else avvisi_persi++;
    if (wifi && a != AV_ORA_INCERTA) caregiver_chiamato = true;
  }
  bool caregiver_chiamato = false, svuota_chiesto = false;
  void registra_presa(int32_t, int32_t) override {}
  void salva(const Giornale& g) override { if (sc.registro) { nvs = g; nvs_scritto = true; } }
};

struct Risultato { long dosi = 0, prese_ok = 0, saltate = 0, doppie = 0, spezzate = 0, in_ritardo = 0, non_segnalate = 0, bloccate_ore = 0; };

Risultato simula(Scenario sc, int anni, uint64_t seme) {
  rng.seed(seme);
  Risultato R;
  Finto hw; hw.sc = sc;
  int64_t t0 = 1798761600LL;            // lunedi' 4 gennaio 2027, 00:00 UTC
  hw.t = t0; hw.ntp_ok_da = t0;
  Logica* L = new Logica(hw);
  int64_t fine = t0 + (int64_t)anni * 365 * 86400;
  // eventi a caso
  std::vector<std::pair<int64_t, int64_t>> blackout;   // inizio, durata
  for (int64_t a = t0; a < fine; a += 365 * 86400) {
    for (int k = 0; k < 3; k++) blackout.push_back({a + (int64_t)(U() * 365 * 86400), (int64_t)(300 + U() * 10500)});
    for (int k = 0; k < 12; k++) blackout.push_back({a + (int64_t)(U() * 365 * 86400), (int64_t)(5 + U() * 55)});
  }
  std::sort(blackout.begin(), blackout.end());
  std::vector<std::pair<int64_t, int64_t>> wifigiu;
  for (int64_t a = t0; a < fine; a += 365 * 86400)
    for (int k = 0; k < 6; k++) wifigiu.push_back({a + (int64_t)(U() * 365 * 86400), (int64_t)(3600 + U() * 23 * 3600)});
  size_t ib = 0;
  // persona
  int64_t risponde_a = -1, prende_a = -1, rimette_a = -1, caregiver_a = -1;
  std::map<int32_t, float> carico_fascia;
  std::set<int32_t> prese_fasce;
  int64_t ultima_ricarica = 0;

  auto ricarica = [&](int64_t t) {
    // il caregiver: porta a zero, toglie quello che e' caduto, carica 28 scomparti
    try { L->porta_a_zero(); } catch (TaglioCorrente&) {}
    hw.vasc.clear(); hw.bicch.clear(); hw.incastrate[0].clear(); hw.incastrate[1].clear();
    for (int r = 0; r < RUOTE; r++) for (int c = 0; c <= SCOMPARTI; c++) hw.scomparti[r][c].clear();
    L->ricaricata(t);
    for (int i = 0; i < RUOTE * SCOMPARTI; i++) {
      // fascia dello scomparto i
      int32_t f = L->g.inizio, n = 0;
      while (true) { if (L->imp.orari[f % DOSI_GIORNO] >= 0) { if (n == i) break; n++; } f++; }
      float mg = 0; int k = 1 + (int)(U() * 3);
      for (int j = 0; j < k; j++) { float m = 80 + U() * 900; hw.scomparti[i / SCOMPARTI][i % SCOMPARTI + 1].push_back({f, m}); mg += m; }
      L->imp.atteso_mg[i] = (int32_t)mg;
      carico_fascia[f] = mg;
    }
    ultima_ricarica = t;
  };
  ricarica(t0 + 8 * 3600 - 7200);

  const int64_t DT = 30;
  for (; hw.t < fine; ) {
    int64_t t = hw.t;
    bool wifi = true;
    for (auto& w : wifigiu) if (t >= w.first && t < w.first + w.second) { wifi = false; break; }
    hw.wifi = wifi;
    // ricarica settimanale (domenica sera)
    { int g, m; hw.locale(t, g, m); if ((g + 3) % 7 == 6 && m == 20 * 60 && t - ultima_ricarica > 86400) ricarica(t); }
    // blackout
    hw.taglio_a = ib < blackout.size() ? blackout[ib].first : -1;
    bool pulsante = false, lungo = false;
    if (risponde_a >= 0 && t >= risponde_a) { pulsante = true; risponde_a = -1; }
    bool caregiver_ora = false;
    if (caregiver_a >= 0 && t >= caregiver_a) { lungo = true; caregiver_a = -1; caregiver_ora = true; }
    try {
      if (hw.taglio_a >= 0 && t >= hw.taglio_a) throw TaglioCorrente();
      uint8_t prima = L->g.fase;
      L->passo(pulsante, lungo);
      uint8_t dopo = L->g.fase;
      if (caregiver_ora) { hw.bicch.clear(); hw.bicch_presente = false; rimette_a = hw.t + 60; }   // il caregiver toglie le dosi saltate
      if (pulsante && hw.svuota_chiesto) {        // la persona preme ma il bicchierino ha ancora la dose prima
        hw.svuota_chiesto = false;
        if (!hw.bicch.empty() && U() < 0.5) {     // a volte se la prende adesso (fuori orario)
          std::set<int32_t> fs; for (auto& p : hw.bicch) fs.insert(p.fascia);
          for (int32_t f : fs) { if (prese_fasce.count(f)) R.spezzate++; prese_fasce.insert(f); R.in_ritardo++; }
          if (fs.size() > 1) R.doppie++;
        }
        hw.bicch.clear(); hw.bicch_presente = false; rimette_a = hw.t + 60 + (int64_t)(U() * 5 * 60);
        risponde_a = rimette_a + 60 + (int64_t)(U() * 120);
      }
      if (getenv("TRACCIA") && dopo != prima && hw.t < t0 + 40 * 86400) { int g, m; hw.locale(hw.t, g, m); printf("g%d %02d:%02d fase %d -> %d  fascia %d ultima %d pos %d,%d vasc %zu bicch %zu\n", g, m / 60, m % 60, prima, dopo, L->g.corrente, L->g.ultima, L->g.pos[0], L->g.pos[1], hw.vasc.size(), hw.bicch.size()); }
      if (dopo == PRONTA && prima != PRONTA) {
        if (U() < 0.95) risponde_a = hw.t + 60 + (int64_t)(U() * 29 * 60); else risponde_a = -1;
      }
      if (dopo == VERSATA && prima != VERSATA) { prende_a = hw.t + 30 + (int64_t)(U() * 150); }
      if ((dopo == BLOCCATA || dopo == ERRORE_CARICO || dopo == Logica::NON_PRESA_PIENA) && caregiver_a < 0) {
        int64_t rit = 3600 + (int64_t)(U() * 11 * 3600);
        if (!hw.caregiver_chiamato) rit += 12 * 3600;     // nessun avviso arrivato: se ne accorge piu' tardi
        caregiver_a = hw.t + rit; hw.caregiver_chiamato = false;
      }
      if (dopo == PRONTA && risponde_a < 0 && prima == PRONTA && U() < 0.0) {}
    } catch (TaglioCorrente&) {
      // blackout: la RAM si perde, la memoria NVS resta
      int64_t durata = blackout[ib].second; ib++;
      hw.t = std::max(hw.t, blackout[ib - 1].first) + durata;
      hw.ntp_ok_da = hw.t + 120 + (int64_t)(U() * 120);
      bool wifi_dopo = true;
      for (auto& w : wifigiu) if (hw.t >= w.first && hw.t < w.first + w.second) wifi_dopo = false;
      if (!wifi_dopo) hw.ntp_ok_da = -1;
      Impostazioni imp = L->imp;
      delete L; L = new Logica(hw); L->imp = imp;
      if (sc.registro) L->g = hw.nvs; else { L->g = hw.nvs; L->g.mov_ruota = -1; }
      hw.taglio_a = -1;
      try { L->avvio(); } catch (TaglioCorrente&) {}
      if (L->g.fase == PRONTA) risponde_a = hw.t + 60 + (int64_t)(U() * 29 * 60);
      continue;
    }
    if (hw.ntp_ok_da < 0 && hw.wifi) hw.ntp_ok_da = hw.t + 60;
    // la persona prende il bicchierino e lo rimette
    if (prende_a >= 0 && hw.t >= prende_a) {
      hw.bicch_presente = false; prende_a = -1; rimette_a = hw.t + 60 + (int64_t)(U() * 19 * 60);
      std::set<int32_t> fasce; for (auto& p : hw.bicch) fasce.insert(p.fascia);
      if (fasce.size() > 1) R.doppie++;
      for (int32_t f : fasce) {
        if (prese_fasce.count(f)) R.spezzate++;
        prese_fasce.insert(f);
        int64_t tf = L->ora_di(f, hw.t);
        if (hw.t > tf + 3 * 3600 || hw.t < tf - 60) R.in_ritardo++;
      }
      if (U() > sc.rimette_pieno) hw.bicch.clear();
    }
    if (rimette_a >= 0 && hw.t >= rimette_a) { hw.bicch_presente = true; rimette_a = -1; }
    hw.t += DT;
  }
  // conteggi
  if (getenv("TRACCIA")) { printf("carico %zu prese %zu, prima carico %d, prima presa %d\n", carico_fascia.size(), prese_fasce.size(), carico_fascia.begin()->first, prese_fasce.empty() ? -1 : *prese_fasce.begin()); }
  for (auto& kv : carico_fascia) {
    if (kv.first > L->fascia_corrente(fine) - 4) continue;
    R.dosi++;
    if (prese_fasce.count(kv.first)) R.prese_ok++;
    else {
      R.saltate++;
      int64_t tf = L->ora_di(kv.first, fine - 86400 * 2);
      bool saputo = hw.avvisi.count(kv.first) > 0;
      for (int64_t a : hw.avvisi_t) if (a > tf - 12 * 3600 && a < tf + 12 * 3600) { saputo = true; break; }
      for (auto& b : blackout) if (tf >= b.first - 600 && tf <= b.first + b.second + 3 * 3600) { saputo = true; break; }   // l'app lo vede offline
      if (!saputo) R.non_segnalate++;
    }
  }
  delete L;
  return R;
}

int main(int argc, char** argv) {
  int anni = argc > 1 ? atoi(argv[1]) : 50;
  Scenario S[] = {
    {"v2.1 completo (RTC, registro, sensore manovella)", true, true, true, 0.016, false, 0.03},
    {"v2.1 + sensore nel bicchierino", true, true, true, 0.016, true, 0.03},
    {"senza orologio DS3231", false, true, true, 0.016, false, 0.03},
    {"senza sensore della manovella", true, false, true, 0.016, false, 0.03},
    {"senza registro in memoria", true, true, false, 0.016, false, 0.03},
    {"v2.1 completo, pillole difficili (5% di cadute storte)", true, true, true, 0.05, false, 0.03},
  };
  const int NS = 6;
  printf("{\n");
  for (int i = 0; i < NS; i++) {
    Risultato R = simula(S[i], anni, 1000 + i);
    double k = 1.0 / anni;
    printf(" \"%s\": {\"anni\": %d, \"dosi_anno\": %.0f, \"prese_pct\": %.2f, \"saltate_anno\": %.2f, \"miste_anno\": %.2f, "
           "\"spezzate_anno\": %.2f, \"in_ritardo_anno\": %.2f, \"saltate_senza_che_il_caregiver_lo_sappia_anno\": %.2f}%s\n",
           S[i].nome, anni, R.dosi * k, 100.0 * R.prese_ok / R.dosi, R.saltate * k, R.doppie * k, R.spezzate * k, R.in_ritardo * k, R.non_segnalate * k,
           i < NS - 1 ? "," : "");
    fflush(stdout);
  }
  printf("}\n");
}
