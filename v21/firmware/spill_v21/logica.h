// S-pill the tea v2.1 - logica delle dosi (si compila sia per l'ESP32 sia sul computer per il simulatore)
//
// Regole di sicurezza, in ordine di importanza:
//  1. Ogni fascia (giorno + orario) si prepara UNA volta sola: il registro e' scritto in memoria prima di muovere
//     il motore e dopo, quindi un riavvio a meta' non ripete la dose.
//  2. Se l'ora non e' sicura (niente orologio con pila e niente rete) non si prepara nulla e si avvisa.
//  3. Una dose saltata non viene mai data insieme alla successiva: la ruota si ferma e si chiama il caregiver.
//  4. Si versa nel bicchierino solo se il peso e' giusto, se il bicchierino c'e' ed e' stato svuotato dopo l'ultima dose.
//  5. Ogni cosa andata storta diventa un avviso (sul dispositivo e in Blistra): nessun avviso non vuol dire "tutto bene",
//     perche' l'app guarda anche l'ultima volta che il dispositivo si e' fatto sentire.
#pragma once
#include <stdint.h>
#include <math.h>
#include <string.h>

namespace sp {

const int RUOTE = 2, SCOMPARTI = 14, DOSI_GIORNO = 4;

// ------------------------------------------------------------------ cio' che il dispositivo ricorda (in memoria NVS)
enum Fase : uint8_t { NESSUNA = 0, IN_MOVIMENTO, PRONTA, VERSATA, PRESA, NON_PRESA, SALTATA, ERRORE_CARICO, BLOCCATA };
struct Giornale {
  uint32_t versione = 3;
  int32_t inizio = -1;          // fascia del primo scomparto caricato (A1); -1 = non caricata
  int32_t ultima = -1;          // ultima fascia gia' trattata (preparata, saltata o scartata): mai ripreparare <= ultima
  int32_t corrente = -1;        // fascia della dose in corso
  uint8_t fase = NESSUNA;
  int8_t pos[RUOTE] = {0, 0};   // scomparto sotto il varco per ogni ruota (0 = riposo)
  int8_t mov_ruota = -1;        // movimento iniziato e non finito: quale ruota
  int32_t peso_mg = 0;          // peso caduto nella vaschetta per la dose in corso
  int32_t tara_mg = 0;          // peso della vaschetta subito prima del giro in corso
  uint8_t bicchiere_vuoto = 1;  // il bicchierino e' stato tolto dopo l'ultimo versamento
  int32_t saltate = 0, errori = 0;
};

// ------------------------------------------------------------------ ingressi e uscite che la logica usa
enum Avviso : uint8_t { AV_DOSE = 1, AV_ORA_INCERTA, AV_SALTATA, AV_CARICO, AV_BLOCCO, AV_RICARICA, AV_NON_PRESA,
                        AV_METTI_BICCHIERE, AV_SVUOTA_BICCHIERE, AV_VASCHETTA_PIENA, AV_RIMASTA, AV_PRESA, AV_SPENTO };
struct Hw {
  // tempo: secondi dal 1/1/1970, ora locale gia' calcolata
  virtual int64_t adesso() = 0;
  virtual bool ora_sicura() = 0;
  virtual void locale(int64_t t, int& giorno_assoluto, int& minuti) = 0;   // giorno dal 1/1/1970 nel fuso, minuti dalla mezzanotte
  // meccanica
  virtual bool giro_manovella(int ruota, int verso) = 0;      // un giro: true se il sensore della manovella l'ha visto
  virtual bool manovella_a_riposo(int ruota) = 0;              // il sensore vede il braccio: la manovella e' in sosta
  virtual bool oscilla(int ruota) = 0;                         // indietro e avanti di qualche grado (sblocco)
  virtual float peso_mg(int campioni) = 0;                     // mediana
  virtual void versa() = 0;                                    // servo: versa nel bicchierino e torna sul fermo
  virtual bool bicchiere() = 0;                                // sensore di Hall: c'e' il bicchierino
  virtual int bicchiere_vuoto() { return -1; }                 // sensore ottico nel bicchierino: 1 vuoto, 0 pieno, -1 non montato
  // persone e memoria
  virtual void avvisa(Avviso a, int32_t fascia) = 0;           // suono, luce, voce e/o messaggio in Blistra
  virtual void registra_presa(int32_t fascia, int32_t mg) = 0; // registro di Blistra (by: "box")
  virtual void salva(const Giornale& g) = 0;
  virtual ~Hw() {}
};

struct Impostazioni {
  int orari[DOSI_GIORNO] = {8 * 60, 13 * 60, 18 * 60, 22 * 60};   // minuti; -1 = non usata
  int finestra_min = 90;                 // dopo l'orario c'e' tempo fino a qui per preparare e prendere
  int32_t atteso_mg[RUOTE * SCOMPARTI] = {0};   // peso atteso per scomparto (0 = non noto)
  float tolleranza_rel = 0.08f;          // circa 2 x il limite di Farmacopea per compresse sopra 80 mg
  float tolleranza_min_mg = 4.0f;        // rumore della pesata
  float vuoto_mg = 6.0f;                 // sotto questo la vaschetta e' vuota
  int dosi_attive() const { int n = 0; for (int i = 0; i < DOSI_GIORNO; i++) n += orari[i] >= 0; return n; }
};

// fascia = giorno * 4 + numero della dose
inline int32_t fascia_di(int giorno, int k) { return giorno * DOSI_GIORNO + k; }

class Logica {
 public:
  Hw& hw; Impostazioni imp; Giornale g;
  Logica(Hw& h) : hw(h) {}

  // ---- dove sta la dose di una fascia: le fasce attive dopo l'inizio, in fila: A1..A14, poi B1..B14
  int indice_di(int32_t f) const {
    if (g.inizio < 0 || f < g.inizio) return -1;
    int n = 0;
    for (int32_t x = g.inizio; x < f; x++) if (imp.orari[x % DOSI_GIORNO] >= 0) n++;
    return n;   // 0..27 se caricata
  }
  int64_t ora_di(int32_t f, int64_t t_rif) {   // istante dell'orario della fascia f
    int gg, mm; hw.locale(t_rif, gg, mm);
    int64_t mezzanotte = t_rif - (int64_t)mm * 60 - (t_rif % 60);
    return mezzanotte + (int64_t)(f / DOSI_GIORNO - gg) * 86400 + (int64_t)imp.orari[f % DOSI_GIORNO] * 60;
  }
  int32_t fascia_corrente(int64_t t) {         // ultima fascia attiva gia' iniziata
    int gg, mm; hw.locale(t, gg, mm);
    for (int d = 0; d < 2; d++)
      for (int k = DOSI_GIORNO - 1; k >= 0; k--) {
        int o = imp.orari[k];
        if (o < 0) continue;
        if (d == 0 && o > mm) continue;
        return fascia_di(gg - d, k);
      }
    return -1;
  }

  // ---- ricarica: il caregiver ha riempito gli scomparti a partire dalla prossima fascia
  void ricaricata(int64_t t) {
    int32_t f = fascia_corrente(t) + 1;
    while (imp.orari[f % DOSI_GIORNO] < 0) f++;
    g.inizio = f; g.ultima = f - 1; g.corrente = -1; g.fase = NESSUNA;
    g.pos[0] = g.pos[1] = 0; g.mov_ruota = -1;
    hw.salva(g);
  }

  // ---- all'accensione
  void avvio() {
    if (g.mov_ruota < 0) return;
    int r = g.mov_ruota;
    float w = hw.peso_mg(16);
    bool finito;
    if (!hw.manovella_a_riposo(r)) {
      // la corrente e' mancata mentre la manovella girava: si finisce QUEL giro (al massimo uno), cosi' cade solo
      // la dose che si stava preparando
      finito = hw.giro_manovella(r, +1);
      if (!finito) { g.pos[r]++; g.mov_ruota = -1; g.fase = BLOCCATA; g.errori++; hw.salva(g); hw.avvisa(AV_BLOCCO, g.corrente); return; }
      w = hw.peso_mg(16);
    } else if (w - g.tara_mg <= imp.vuoto_mg) {
      // manovella ferma e vaschetta vuota: il giro non era partito. Lo si fa adesso.
      if (!hw.giro_manovella(r, +1)) { g.pos[r]++; g.mov_ruota = -1; g.fase = BLOCCATA; g.errori++; hw.salva(g); hw.avvisa(AV_BLOCCO, g.corrente); return; }
      w = hw.peso_mg(16);
    }
    // altrimenti: manovella ferma e peso salito, il giro era finito
    g.pos[r]++; g.mov_ruota = -1;
    float d = w - g.tara_mg;
    g.peso_mg = (int32_t)lroundf(d);
    int i = indice_di(g.corrente);
    g.fase = (i >= 0 && i < RUOTE * SCOMPARTI && peso_giusto(d, imp.atteso_mg[i])) ? PRONTA : ERRORE_CARICO;
    hw.salva(g);
    hw.avvisa(g.fase == PRONTA ? AV_DOSE : AV_CARICO, g.corrente);
  }

  // ---- prima della ricarica: le ruote tornano allo scomparto 0 (cadono solo scomparti gia' vuoti) e si pesa
  //      la vaschetta: se cade qualcosa, era rimasto in una ruota.
  float porta_a_zero() {
    float t0 = hw.peso_mg(10);
    for (int r = 0; r < RUOTE; r++)
      while (g.pos[r] % (SCOMPARTI + 1) != 0) {
        g.mov_ruota = r; g.tara_mg = (int32_t)t0; hw.salva(g);
        hw.giro_manovella(r, +1);
        g.pos[r] = (g.pos[r] + 1) % (SCOMPARTI + 1); g.mov_ruota = -1; hw.salva(g);
      }
    return hw.peso_mg(10) - t0;
  }

  // ---- chiamata spesso dal loop (anche ogni secondo)
  void passo(bool pulsante, bool pulsante_lungo) {
    int64_t t = hw.adesso();
    if (!hw.ora_sicura()) { if (pulsante) hw.avvisa(AV_ORA_INCERTA, -1); avviso_raro(AV_ORA_INCERTA, t); return; }
    bool b = hw.bicchiere();
    if (!b) g_bicchiere_tolto = true;
    if (b && g_bicchiere_tolto && !g.bicchiere_vuoto) {
      int v = hw.bicchiere_vuoto();
      if (v != 0) { g.bicchiere_vuoto = 1; hw.salva(g); }            // tolto e rimesso: vuoto (o lo dice il sensore)
      else g_bicchiere_tolto = false;                                  // rimesso con le pillole dentro: resta "da svuotare"
    }

    switch (g.fase) {
      case PRONTA: pronta(t, pulsante); return;
      case VERSATA: versata(t, b); return;
      case BLOCCATA: case ERRORE_CARICO: case NON_PRESA_PIENA:
        if (pulsante_lungo) sblocca_dal_caregiver(t);
        else avviso_raro(g.fase == ERRORE_CARICO ? AV_CARICO : AV_BLOCCO, t);
        return;
      default: break;
    }
    if (g.inizio < 0) { avviso_raro(AV_RICARICA, t); return; }
    int32_t fc = fascia_corrente(t);
    // fasce passate senza essere preparate: saltate (mai date in ritardo insieme alla successiva)
    for (int32_t f = g.ultima + 1; f <= fc; f++) {
      if (imp.orari[f % DOSI_GIORNO] < 0) { g.ultima = f; continue; }
      int64_t tf = ora_di(f, t);
      if (t > tf + (int64_t)imp.finestra_min * 60) {
        g.ultima = f; g.saltate++;
        int i = indice_di(f);
        if (i >= 0 && i < RUOTE * SCOMPARTI) { g.fase = BLOCCATA; g.corrente = f; }   // lo scomparto e' ancora pieno
        hw.salva(g); hw.avvisa(AV_SALTATA, f);
        if (g.fase == BLOCCATA) return;
        continue;
      }
      prepara(f, t);
      return;
    }
  }

  // stato "vaschetta occupata da una dose non presa"
  static const uint8_t NON_PRESA_PIENA = 20;

  bool g_bicchiere_tolto = false;
  int64_t ultimo_avviso_raro = 0;
  void avviso_raro(Avviso a, int64_t t) { if (t - ultimo_avviso_raro > 600) { ultimo_avviso_raro = t; hw.avvisa(a, g.corrente); } }

  bool peso_giusto(float d, int32_t atteso) const {
    if (atteso <= 0) return d > imp.vuoto_mg;                         // peso non noto: basta che sia caduto qualcosa
    float tol = fmaxf(imp.tolleranza_min_mg, imp.tolleranza_rel * atteso);
    return fabsf(d - atteso) <= tol;
  }

 private:
  void prepara(int32_t f, int64_t t) {
    int i = indice_di(f);
    if (i < 0 || i >= RUOTE * SCOMPARTI) {                            // finiti gli scomparti caricati
      g.ultima = f; hw.salva(g); hw.avvisa(AV_RICARICA, f); return;
    }
    int r = i / SCOMPARTI, c = i % SCOMPARTI + 1;
    if (g.pos[r] != c - 1) {                                          // ci sono scomparti pieni prima: non si passa
      g.ultima = f; g.corrente = f; g.fase = BLOCCATA; hw.salva(g); hw.avvisa(AV_BLOCCO, f); return;
    }
    float vasc = hw.peso_mg(10);
    if (vasc > imp.vuoto_mg && g.fase != NESSUNA && g.fase != PRESA && g.fase != SALTATA) {
      // la vaschetta non e' vuota (dose precedente non versata): non si aggiunge altro
      g.ultima = f; g.corrente = f; g.fase = BLOCCATA; hw.salva(g); hw.avvisa(AV_VASCHETTA_PIENA, f); return;
    }
    float tara = vasc;
    // 1. registro PRIMA di muovere
    g.ultima = f; g.corrente = f; g.fase = IN_MOVIMENTO; g.mov_ruota = r; g.tara_mg = (int32_t)lroundf(tara); hw.salva(g);
    bool ok = hw.giro_manovella(r, +1);
    g.pos[r] = c; g.mov_ruota = -1;
    if (!ok) { g.fase = BLOCCATA; g.errori++; hw.salva(g); hw.avvisa(AV_BLOCCO, f); return; }
    float d = hw.peso_mg(16) - tara;
    int32_t atteso = imp.atteso_mg[i];
    for (int k = 0; k < 2 && !peso_giusto(d, atteso) && (atteso <= 0 ? d <= imp.vuoto_mg : d < atteso); k++) {
      hw.oscilla(r);                                                   // qualcosa e' rimasto nello scomparto
      d = hw.peso_mg(16) - tara;
    }
    g.peso_mg = (int32_t)lroundf(d);
    if (!peso_giusto(d, atteso)) { g.fase = ERRORE_CARICO; g.errori++; hw.salva(g); hw.avvisa(AV_CARICO, f); return; }
    g.fase = PRONTA; hw.salva(g);
    hw.avvisa(AV_DOSE, f);
  }

  void pronta(int64_t t, bool pulsante) {
    int64_t tf = ora_di(g.corrente, t);
    if (t > tf + (int64_t)imp.finestra_min * 60) {                    // nessuno ha premuto: la dose resta nella vaschetta
      g.fase = NON_PRESA_PIENA; g.saltate++; hw.salva(g); hw.avvisa(AV_NON_PRESA, g.corrente); return;
    }
    if (!pulsante) { avviso_raro(AV_DOSE, t); return; }
    if (!hw.bicchiere()) { hw.avvisa(AV_METTI_BICCHIERE, g.corrente); return; }
    if (!g.bicchiere_vuoto) { hw.avvisa(AV_SVUOTA_BICCHIERE, g.corrente); return; }
    float prima = hw.peso_mg(10);
    for (int k = 0; k < 3; k++) {
      hw.versa();
      if (hw.peso_mg(10) <= prima - g.peso_mg + imp.vuoto_mg) break;
    }
    bool rimasto = hw.peso_mg(10) > prima - g.peso_mg + imp.vuoto_mg;
    g.fase = VERSATA; g.bicchiere_vuoto = 0; g_bicchiere_tolto = false; hw.salva(g);
    if (rimasto) hw.avvisa(AV_RIMASTA, g.corrente);
  }

  void versata(int64_t t, bool b) {
    if (!b) {                                                          // il bicchierino e' stato preso
      g.fase = PRESA; hw.salva(g);
      hw.registra_presa(g.corrente, g.peso_mg);
      hw.avvisa(AV_PRESA, g.corrente);
      return;
    }
    int64_t tf = ora_di(g.corrente, t);
    if (t > tf + (int64_t)imp.finestra_min * 60 * 2) { avviso_raro(AV_NON_PRESA, t); }
  }

  // pressione lunga (5 s) del caregiver: risolve TUTTI i blocchi in una volta. Gli scomparti delle dosi saltate cadono
  // nella vaschetta e da li' nel bicchierino, con l'avviso "da controllare, non prendere": il caregiver li toglie.
  // La dose dell'orario in corso, se e' ancora in tempo, si prepara normalmente subito dopo.
  void sblocca_dal_caregiver(int64_t t) {
    int32_t fc = fascia_corrente(t);
    bool fc_in_tempo = fc >= 0 && imp.orari[fc % DOSI_GIORNO] >= 0 && t <= ora_di(fc, t) + (int64_t)imp.finestra_min * 60;
    int32_t ultima_da_scartare = fc_in_tempo ? fc - 1 : fc;
    int fino = indice_di(ultima_da_scartare + 1);            // primo scomparto da NON far cadere
    if (fino < 0) fino = 0;
    if (fino > RUOTE * SCOMPARTI) fino = RUOTE * SCOMPARTI;
    for (int r = 0; r < RUOTE; r++) {
      int obiettivo = fino >= (r + 1) * SCOMPARTI ? SCOMPARTI : (fino > r * SCOMPARTI ? fino - r * SCOMPARTI : 0);
      while (g.pos[r] < obiettivo) {
        g.mov_ruota = r; g.tara_mg = (int32_t)lroundf(hw.peso_mg(10)); hw.salva(g);
        bool ok = hw.giro_manovella(r, +1);
        g.pos[r]++; g.mov_ruota = -1; hw.salva(g);
        if (!ok) { hw.avvisa(AV_BLOCCO, fc); return; }
      }
    }
    if (hw.peso_mg(10) > imp.vuoto_mg) { hw.versa(); if (hw.peso_mg(10) > imp.vuoto_mg) hw.versa(); }
    if (ultima_da_scartare > g.ultima) { g.saltate += 0; g.ultima = ultima_da_scartare; }
    g.fase = SALTATA; g.bicchiere_vuoto = 0; g_bicchiere_tolto = false; hw.salva(g);
    hw.avvisa(AV_SVUOTA_BICCHIERE, g.corrente);
  }
};

}  // namespace sp
