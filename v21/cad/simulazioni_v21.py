"""Simulazioni numeriche della S-pill v2.1 (tutto tranne le pillole in Bullet).
Uso: python3 simulazioni_v21.py  -> scrive ../sim/numeriche.json
Le ipotesi sono scritte accanto a ogni numero: dove un dato va misurato, c'e' scritto MISURARE."""
import math, json
import numpy as np
import spill_v21 as S
from geo import mesh_of

rng = np.random.default_rng(42)
R = {}

# =========================================================== 1. croce di Malta e motore
f_hs = 667.0                       # mezzi passi al secondo (firmware v2.0)
HS_REV = 4076.0                    # mezzi passi per giro (riduzione reale 63.68:1) - MISURARE sul proprio motore
T_rev = HS_REV / f_hs
w_c = 2 * math.pi / T_rev
betas = np.radians(np.linspace(-78, 78, 2001))
r, C = S.R_CRANK, S.C_GEN
th = np.arctan2(r * np.sin(betas), C - r * np.cos(betas))
ratio = np.gradient(th, betas)                 # d(theta)/d(beta)
w_x = ratio * w_c                              # velocita' angolare della croce
acc = np.gradient(w_x, betas) * w_c
# coppie (N*m) sulla ruota, caso peggiore
m_pills = 14 * 3.5e-3                          # 14 scomparti con 3.5 g di pillole
T_attr_anello = 0.6 * m_pills * 9.81 * 0.047   # pillole trascinate sull'anello, mu 0.6
T_sbil = 0.5 * m_pills * 9.81 * 0.035          # meta' carico da un lato a raggio 35
T_asse = 0.3 * (0.095 * 9.81) * 0.0015         # attrito sulla barretta d3
T_micro = 0.3 * 0.5 * 0.020                    # levetta del finecorsa 0.5 N sulla camma a r 20
m_wheel = (S.pezzi()["06a_ruota_sx"].local.volume() + S.pezzi()["18a_croce_malta_sx"].local.volume()) / 1000 * 1.24 * 0.9
I = 0.5 * (m_wheel / 1000) * 0.045 ** 2 + m_pills * 0.035 ** 2
T_inerz = I * np.max(np.abs(acc))
T_ruota = T_attr_anello + T_sbil + T_asse + T_micro + T_inerz
T_manovella = T_ruota * np.max(ratio)
# coppia del 28BYJ-48 (5 V, ULN2003, mezzo passo): ~34 mN*m a bassa velocita', cala con la frequenza - curva tipica
freqs = np.array([100, 200, 300, 400, 500, 600, 700, 800, 900, 1000])
T_mot = 0.034 * np.clip(1 - (freqs - 100) / 1100, 0.05, 1)       # N*m, curva prudente (MISURARE)
margine = T_mot / T_manovella
R["croce"] = dict(
    giro_manovella_s=round(T_rev, 2), ruota_in_moto_s=round(T_rev * 156 / 360, 2),
    velocita_croce_max_gradi_s=round(math.degrees(np.max(w_x)), 1),
    rapporto_max=round(float(np.max(ratio)), 3),
    coppia_ruota_mNm=dict(attrito_anello=round(T_attr_anello * 1e3, 1), sbilanciamento=round(T_sbil * 1e3, 1),
                          asse=round(T_asse * 1e3, 2), finecorsa=round(T_micro * 1e3, 1), inerzia=round(T_inerz * 1e3, 3),
                          totale=round(T_ruota * 1e3, 1)),
    coppia_manovella_mNm=round(T_manovella * 1e3, 2),
    margine_per_frequenza={int(f): round(float(m), 1) for f, m in zip(freqs, margine)},
    profilo=dict(beta=[round(math.degrees(b), 1) for b in betas[::40]], theta=[round(math.degrees(t), 3) for t in th[::40]],
                 omega=[round(math.degrees(w), 2) for w in w_x[::40]]),
)
# forza sul perno e pressione nella fessura
F_pin = T_ruota / (C - r) * 1000 / 1000      # N (braccio minimo C-r in m)
F_pin = T_ruota / ((C - r) / 1000)
p_slot = F_pin / (3.0 * 4.2) * 1.0           # N/mm2 su area 3 x 4.2
v_slide = w_c * r                            # mm/s
R["croce"].update(forza_perno_N=round(F_pin, 2), pressione_fessura_MPa=round(p_slot, 3), velocita_strisciamento_mm_s=round(v_slide, 1),
                  PV_MPa_m_s=round(p_slot * v_slide / 1000, 6), giri_anno=int(4 * 365 * 1.1))

# =========================================================== 2. tolleranze (Monte Carlo, 100000 stampe virtuali)
N = 100000
# FDM tipico: i fori escono piu' piccoli di ~0.1 mm (sd 0.06), gli esterni piu' grandi di ~0.05 (sd 0.05)
foro = lambda d: d - rng.normal(0.10, 0.06, N)
est = lambda d: d + rng.normal(0.05, 0.05, N)
rod = rng.normal(3.00, 0.005, N)
# foro della ruota sulla barretta
h_w = rng.normal(3.22, 0.02, N)          # foro stampato a 3.0 e ripassato con la punta da 3.2
gioco_w = h_w - rod
blocco_w = np.mean(gioco_w < 0.02)
# inclinazione della ruota: gioco / lunghezza d'appoggio (mozzo 13.6 + croce 6) -> spostamento del bordo a r 47
L_app = (S.Y_WF - S.Y_WB0) + (S.Y_CR1 - S.Y_PL_O - 0.5)
tilt = np.clip(gioco_w, 0, None) / L_app
sp_bordo = tilt * 47.0
# piu' errore di planarita' della ruota stampata (sd 0.1) e della piastra
sp_tot = sp_bordo + np.abs(rng.normal(0, 0.10, N)) + np.abs(rng.normal(0, 0.08, N))
tocca_coperchio = np.mean(sp_tot > S.G_LID)
sp_croce = sp_tot * 51.0 / 47.0
tocca_croce_anello = np.mean(sp_croce > (S.Y_RING0 - S.Y_CR1))
# doppia D della manovella sull'albero (5.0 / 3.0 nominali, albero reale 4.98 sd 0.01)
shaft_d = rng.normal(4.98, 0.01, N); shaft_f = rng.normal(3.00, 0.015, N)
dd = foro(S.SHAFT_D); df = foro(S.SHAFT_FLAT)
forzata = np.mean((dd < shaft_d) | (df < shaft_f))
gioco_ang = np.degrees(np.clip(df - shaft_f, 0, None) / 2.5)     # gioco angolare della manovella
# perno 4.2 nella fessura 4.7
pin = est(S.PIN_D); slot = foro(S.SLOT_W)
pin_blocca = np.mean(slot - pin < 0.05)
# disco di blocco: gioco nominale 0.4
g_lock = S.G_LOCK - rng.normal(0.10, 0.07, N) - rng.normal(0.05, 0.05, N)
lock_struscia = np.mean(g_lock < 0.0)
# divisori - anello (0.5 radiale): eccentricita' del foro piastra (sd 0.08) + gioco
ecc = np.abs(rng.normal(0, 0.08, N)) + np.clip(gioco_w, 0, None) / 2 + np.abs(rng.normal(0.05, 0.05, N))
div_tocca = np.mean(ecc > S.R_RING_I - S.R_WHEEL)
R["tolleranze"] = dict(
    ruota_bloccata_sulla_barretta=round(float(blocco_w), 3),
    spostamento_bordo_ruota_mm_p50_p99=[round(float(np.percentile(sp_tot, q)), 2) for q in (50, 99)],
    ruota_tocca_coperchio=round(float(tocca_coperchio), 4), croce_tocca_anello=round(float(tocca_croce_anello), 4),
    manovella_entra_forzata=round(float(forzata), 3), gioco_angolare_manovella_gradi_p50=round(float(np.percentile(gioco_ang, 50)), 2),
    perno_stretto_in_fessura=round(float(pin_blocca), 4), disco_blocco_struscia=round(float(lock_struscia), 4),
    divisori_toccano_anello=round(float(div_tocca), 4),
)

# =========================================================== 3. pesata (cella 100 g + HX711), Monte Carlo
EXC = 4.3           # V eccitazione
SENS = 0.6e-3       # V/V a fondo scala (TAL221: 0.6 +- 0.15 mV/V) - MISURARE
FS_g = 100.0
nV_per_mg = EXC * SENS / (FS_g * 1000) * 1e9        # ~26 nV/mg
noise_mg = 50.0 / nV_per_mg                        # 50 nV rms a 10 SPS -> mg
PILLOLE = {   # nome: (massa nominale mg, sd relativa reale tra compresse, limite Ph.Eur. %)
    "micro 12 mg": (12, 0.03, 10.0), "piccola 90 mg": (90, 0.02, 7.5), "media 250 mg": (250, 0.015, 7.5),
    "grande 500 mg": (500, 0.012, 5.0), "Augmentin 1100 mg": (1100, 0.01, 5.0), "capsula 400 mg": (400, 0.02, 7.5),
}


def misura(true_mg, n_tare=10, n_meas=16, vib_mg=1.0, drift_mg=0.5):
    """una pesata differenziale: tara (mediana) -> caduta -> misura (mediana)"""
    tare = np.median(rng.normal(0, noise_mg, n_tare))
    meas = np.median(rng.normal(true_mg, noise_mg, n_meas))
    return meas - tare + rng.normal(0, vib_mg) + rng.normal(0, drift_mg)


def scenario(dose, n=20000, rel_bias=0.0, caregiver_cal=True):
    """dose: lista di nomi. Classifica: 'giusta' se il peso sta nella finestra; rileva la mancanza della piu' leggera."""
    noms = [PILLOLE[k][0] for k in dose]
    sds = [PILLOLE[k][1] for k in dose]
    # massa attesa: misurata dal caregiver pesando 10 compresse (errore sd/sqrt(10)) oppure nominale
    exp = sum(m * (1 + (rng.normal(0, s / math.sqrt(10)) if caregiver_cal else 0.03)) for m, s in zip(noms, sds))
    sigma_dose = math.sqrt(sum((m * s) ** 2 for m, s in zip(noms, sds)) + (1.25 * noise_mg) ** 2 * (1 / 16 + 1 / 10) + 1 + 0.25)
    win = max(3 * sigma_dose, 2.5)
    ok = miss = extra = 0
    light = min(noms)
    for _ in range(n):
        true = sum(m * (1 + rng.normal(0, s)) for m, s in zip(noms, sds))
        w = misura(true * (1 + rel_bias))
        ok += abs(w - exp) <= win
        w2 = misura((true - light * (1 + rng.normal(0, 0.03))) * (1 + rel_bias))
        miss += abs(w2 - exp) > win
        w3 = misura((true + light) * (1 + rel_bias))
        extra += abs(w3 - exp) > win
    return dict(finestra_mg=round(win, 1), accetta_giusta=round(ok / n, 4), vede_mancante=round(miss / n, 4), vede_in_piu=round(extra / n, 4))


casi = {
    "1 x 12 mg": ["micro 12 mg"],
    "1 x 90 mg": ["piccola 90 mg"],
    "90 + 12 mg": ["piccola 90 mg", "micro 12 mg"],
    "3 x 500 mg": ["grande 500 mg"] * 3,
    "3 x 500 + 12 mg (stessa ruota)": ["grande 500 mg"] * 3 + ["micro 12 mg"],
    "Augmentin + 90 mg": ["Augmentin 1100 mg", "piccola 90 mg"],
    "2 Augmentin + 250 + 90 + 12 mg": ["Augmentin 1100 mg"] * 2 + ["media 250 mg", "piccola 90 mg", "micro 12 mg"],
}
R["pesata"] = dict(nV_per_mg=round(nV_per_mg, 1), rumore_campione_mg=round(noise_mg, 2),
                   casi={k: scenario(v) for k, v in casi.items()})
# stessa dose ma la 12 mg nell'altra ruota (seconda pesata)
R["pesata"]["casi"]["3 x 500 mg | 12 mg nell'altra ruota"] = dict(prima=scenario(["grande 500 mg"] * 3), seconda=scenario(["micro 12 mg"]))
# assestamento: cella+vaschetta come massa-molla smorzata, cella con freccia a fondo scala 0.15-0.35 mm (MISURARE)
m_mov = 0.0053 + 0.006 + 0.0011 + 0.002      # vaschetta + zavorra + forcella + pillole (kg)
ass = {}
for fr in (0.15, 0.25, 0.35):
    k = (FS_g / 1000 * 9.81) / (fr / 1000)
    wn = math.sqrt(k / m_mov); zeta = 0.02
    t_settle = math.log(1 / (0.5 / 5000)) / (zeta * wn)     # da 5 g di urto a 0.5 mg
    ass[f"freccia {fr} mm"] = dict(f_Hz=round(wn / 2 / math.pi, 1), assestamento_s=round(t_settle, 2))
R["pesata"]["assestamento"] = ass

# =========================================================== 4. masse, baricentro, stabilita'
P = S.pezzi()
fill = {"01": 0.55, "02": 0.6, "04": 0.75, "06": 0.9, "18": 0.95, "19": 1.0, "07": 1.0, "14": 0.9, "15": 0.6, "16": 1.0,
        "17": 0.9, "11": 0.6, "12": 0.6, "13": 0.6}
masses = []
for k, p in P.items():
    if k[:2] in ("00", "23", "24"):
        continue
    t = mesh_of(p.assembly())
    m = t.volume / 1000 * 1.24 * fill.get(k[:2], 0.7)
    masses.append((k, m, t.center_mass))
hw = [("piastra acciaio", 7.85 * 7.6 * 10.4 * 0.6, (S.STEEL_X, 0, 3)),
      ("motore sx", 33, (*S.motor_c(1)[:1], -2.5, S.motor_c(1)[1])), ("motore dx", 33, (S.motor_c(-1)[0], 2.5, S.motor_c(-1)[1])),
      ("ESP32", 10, (-65, -15, 60)), ("ULN2003 x2", 20, (-65, 0, 118)), ("HX711", 3, (-65, 12, 47)),
      ("servo", 9, (-14, -18, 42.5)), ("cella", 12, (-14, 0, 33)), ("OLED", 3, (56, 0, 100)), ("pulsante", 10, (0, 0, 155)),
      ("viti e dadi", 45, (-5, 0, 90)), ("barrette e zavorra", 8, (5, 0, 60)), ("cavi", 15, (-50, 0, 80))]
for nme, m, c in hw:
    masses.append((nme, m, np.array([c[0], c[1], c[2]], float)))
M = sum(m for _, m, _ in masses)
cg = sum(m * np.array(c) for _, m, c in masses) / M
feet_x = (S.FOOT_X0 + 8, S.FOOT_X1 - 8); feet_y = S.FOOT_Y - 7
tip = dict(avanti=math.degrees(math.atan2(feet_x[1] - cg[0], cg[2])), indietro=math.degrees(math.atan2(cg[0] - feet_x[0], cg[2])),
           lato=math.degrees(math.atan2(feet_y - abs(cg[1]), cg[2])))
W = M / 1000 * 9.81
F_top = dict(avanti=W * (feet_x[1] - cg[0]) / S.Z_TOP, indietro=W * (cg[0] - feet_x[0]) / S.Z_TOP, lato=W * (feet_y - abs(cg[1])) / S.Z_TOP)
# senza piastra d'acciaio
M2 = M - hw[0][1]
cg2 = (cg * M - hw[0][1] * np.array(hw[0][2])) / M2
tip2 = dict(avanti=math.degrees(math.atan2(feet_x[1] - cg2[0], cg2[2])), indietro=math.degrees(math.atan2(cg2[0] - feet_x[0], cg2[2])),
            lato=math.degrees(math.atan2(feet_y - abs(cg2[1]), cg2[2])))
R["stabilita"] = dict(massa_totale_g=round(M), baricentro_mm=[round(float(v), 1) for v in cg],
                      angolo_ribaltamento_gradi={k: round(v, 1) for k, v in tip.items()},
                      forza_orizzontale_sul_tetto_per_ribaltarla_N={k: round(v, 2) for k, v in F_top.items()},
                      senza_piastra_acciaio=dict(massa_g=round(M2), angoli={k: round(v, 1) for k, v in tip2.items()}),
                      masse_principali={k: round(m) for k, m, _ in sorted(masses, key=lambda q: -q[1])[:12]})
# filamento
fil = sum(m for k, m, _ in masses if k[:2].isdigit()) + sum(
    p.local.volume() / 1000 * 1.24 for k, p in P.items() if k[:2] in ("00", "23", "24"))
R["stabilita"]["filamento_g"] = round(fil)

# =========================================================== 5. cella: sovraccarichi
FSN = FS_g / 1000 * 9.81
cases = {"dito che preme sul davanti della vaschetta (10 N)": 10.0 * (S.TRAY_X1 - S.ROD_T[0]) / max(1, S.ROD_T[0] - S.POST[1]),
         "dito sul perno (10 N)": 10.0,
         "servo bloccato (SG90 1.8 kg*cm, leva 24 mm)": 0.177 / 0.024,
         "bicchierino urtato contro la vaschetta (5 N)": 5.0}
ov = {}
for k, F in cases.items():
    ov[k] = dict(forza_N=round(F, 1), volte_il_fondo_scala=round(F / FSN, 1), protetta_dal_fermo="si se il fermo tocca prima di 1.5 x fondo scala")
gap_ok = {f"freccia a fondo scala {fr} mm": dict(fermo_scatta_a_x_fondo_scala=round(S.STOP_GAP / fr, 2),
                                                 sicuro=S.STOP_GAP / fr <= 1.5) for fr in (0.15, 0.2, 0.25, 0.3, 0.35)}
R["cella"] = dict(fondo_scala_N=round(FSN, 2), sovraccarichi=ov, gioco_fermi_mm=S.STOP_GAP, verifica_gioco=gap_ok)

# =========================================================== 6. temperatura del motore (modello a un nodo)
P_on = 2 * (4.0 ** 2) / 50.0           # due fasi accese, 4 V dopo il ULN2003, 50 ohm
Rth = 45.0                             # K/W motore -> aria interna (stima da 40 K di sovratemperatura ammessa)
tau = 600.0                            # s
def temp_profile(always_on, hours=24, dt=10.0, T_amb=25.0):
    t = np.arange(0, hours * 3600, dt); T = np.zeros_like(t) + T_amb
    for i in range(1, len(t)):
        hh = (t[i] / 3600) % 24
        moving = any(abs(hh - h0) < 6.5 / 3600 * 3 for h0 in (8, 13, 18, 22))
        P_ = P_on if (always_on or moving) else 0.0
        T[i] = T[i - 1] + dt / tau * (T_amb + P_ * Rth - T[i - 1])
    return t, T
t1, T1 = temp_profile(True); t2, T2 = temp_profile(False)
R["termica"] = dict(potenza_motore_acceso_W=round(P_on, 2), temperatura_max_sempre_acceso_C=round(float(T1.max()), 1),
                    temperatura_max_solo_in_moto_C=round(float(T2.max()), 1), PLA_si_ammorbidisce_C=55,
                    nota="la croce tiene ferma la ruota: le bobine si possono spegnere sempre a motore fermo")

# =========================================================== 7. un anno di funzionamento (Monte Carlo)
def anno(firmware, n_anni=4000):
    """eventi per anno con 4 dosi al giorno. Ipotesi (da verificare): 3 blackout lunghi/anno (durata 5-180 min),
    12 brevi (<1 min), router che riparte in 2-4 min, 6 giorni di Wi-Fi giu' all'anno (1-24 h),
    p(incastro non risolto) dalla simulazione delle pillole, l'utente risponde all'allarme entro 30 min nel 90% dei casi."""
    res = dict(dosi=0, doppie=0, saltate=0, fuori_orario=0, guasti_non_segnalati=0)
    p_inc = 0.016                     # dosi non riuscite nella simulazione delle pillole (2 su 127), viste dal peso
    for _ in range(n_anni):
        res["dosi"] += 4 * 365
        # blackout
        nb = rng.poisson(3) + rng.poisson(12)
        for k in range(nb):
            dur = rng.uniform(5, 180) if k < 3 else rng.uniform(0.1, 1)
            during_dispense = rng.random() < (6.0 * 4 / 86400) * 1.0 + dur * 60 * 4 / 86400 * 0   # cade proprio durante un'erogazione
            covers_dose = rng.random() < min(1, dur / 360)                                    # copre un orario di dose
            wifi_ok_after = rng.random() > 0.05
            if firmware == "v2.0":
                if during_dispense and rng.random() < 0.5:
                    res["doppie"] += 1                    # riparte e rieroga: non sa che l'aveva gia' fatto
                if covers_dose:
                    if not wifi_ok_after or rng.random() < 0.3:
                        res["saltate"] += 1               # senza RTC non sa che ore sono finche' non c'e' NTP
                        res["guasti_non_segnalati"] += 1  # l'app non sa che il dispositivo e' spento
                    else:
                        res["fuori_orario"] += 1
            else:
                if during_dispense:
                    pass                                   # registro in NVS: riprende e controlla col peso
                if covers_dose:
                    res["fuori_orario"] += 1               # eroga al ritorno della corrente con l'ora dell'RTC, avvisa
        # Wi-Fi giu': con v2.0 nessun avviso; con v2.1 avviso "offline" dopo 15 min dal heartbeat
        nw = rng.poisson(6)
        for _ in range(nw):
            if firmware == "v2.0":
                res["guasti_non_segnalati"] += 1 if rng.random() < 0.5 else 0
        # incastri
        ninc = rng.binomial(4 * 365, p_inc)
        if firmware == "v2.0":
            res["saltate"] += ninc
            res["guasti_non_segnalati"] += ninc
        else:
            res["saltate"] += rng.binomial(ninc, 0.3)     # il peso non sale -> sblocco; resta il 30%, ma con avviso
    return {k: (v if k == "dosi" else round(v / n_anni, 2)) for k, v in res.items()}
R["anno"] = {"firmware v2.0 (senza RTC, senza registro)": anno("v2.0"),
             "firmware v2.1 (RTC DS3231, registro NVS, heartbeat, sblocco)": anno("v2.1")}

# =========================================================== 8. piano di stampa
flow = 9.0    # mm3/s effettivi (Adventurer 5M, PLA, strato 0.2, con spostamenti) - stima prudente
stampa = {}
for k, p in P.items():
    v = p.local.volume()
    t = mesh_of(p.local)
    h = t.extents[2]
    f = fill.get(k[:2], 0.9)
    tm = (v * f) / flow + h / 0.2 * 6          # + ~6 s per strato di spostamenti
    stampa[k] = dict(grammi=round(v / 1000 * 1.24 * f, 1), minuti=round(tm / 60), materiale=p.mat)
R["stampa"] = dict(pezzi=stampa, totale_grammi=round(sum(s["grammi"] for s in stampa.values()) + sum(
    s["grammi"] for k, s in stampa.items() if k.endswith(("_sx",)) and False)),
    totale_ore=round(sum(s["minuti"] for s in stampa.values()) / 60, 1))

json.dump(R, open("../sim/numeriche.json", "w"), indent=1, ensure_ascii=False)
np.savez("../sim/serie.npz", beta=np.degrees(betas), theta=np.degrees(th), omega=np.degrees(w_x), acc=np.degrees(acc),
         t_term=t1, T_on=T1, T_off=T2, sp_tot=sp_tot, freqs=freqs, margine=margine)
for k, v in R.items():
    if k in ("croce",):
        v = {kk: vv for kk, vv in v.items() if kk != "profilo"}
    print(k, json.dumps(v, ensure_ascii=False)[:1500])
