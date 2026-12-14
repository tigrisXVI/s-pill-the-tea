import json, numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
B, O, A, TXT, SOFT, GRID = "#257de0", "#f47230", "#00b894", "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "axes.edgecolor": SOFT, "axes.labelcolor": TXT,
                     "xtick.color": SOFT, "ytick.color": SOFT, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "figure.dpi": 150})
R = json.load(open("../sim/numeriche.json")); Z = np.load("../sim/serie.npz")
out = "../img/"

# 1 croce: posizione della ruota in una dose (tempo)
T = R["croce"]["giro_manovella_s"]
phi = np.linspace(0, 360, 721)
import spill_v21 as S
rho = np.array([-S.geneva_state(p, 1)[1] for p in phi])
fig, ax = plt.subplots(figsize=(6.4, 3.4))
ax.plot(phi / 360 * T, rho, color=B, lw=2)
ax.set_xlabel("tempo (s), una dose a 667 mezzi passi/s"); ax.set_ylabel("rotazione della ruota (gradi)")
ax.set_title("Croce di Malta: la ruota si muove solo per 2,65 s su 6,1", loc="left", fontsize=12, color=TXT)
ax.annotate("ferma e bloccata", (0.9, 1.5), color=SOFT); ax.annotate("ferma e bloccata", (4.6, 21), color=SOFT)
fig.tight_layout(); fig.savefig(out + "g1_croce.png"); plt.close(fig)

# 2 margine di coppia
fr = Z["freqs"]; mg = Z["margine"]
fig, ax = plt.subplots(figsize=(6.4, 3.4))
ax.plot(fr, mg, color=B, lw=2, marker="o", ms=5)
ax.axhline(1.5, color=O, lw=1.5, ls="--"); ax.text(110, 1.15, "minimo sicuro 1,5", color=O, ha="left")
ax.axvline(667, color=SOFT, lw=1, ls=":"); ax.text(675, 4.6, "firmware: 667", color=SOFT)
ax.set_xlabel("mezzi passi al secondo"); ax.set_ylabel("coppia del motore / coppia richiesta")
ax.set_title("Margine del 28BYJ-48: sopra 850 mezzi passi/s non basta piu'", loc="left", fontsize=12, color=TXT)
fig.tight_layout(); fig.savefig(out + "g2_margine.png"); plt.close(fig)

# 3 pesata: probabilita' di accorgersi di una pillola mancante
casi = R["pesata"]["casi"]
names, vals = [], []
for k, v in casi.items():
    if "prima" in v:
        names.append("3 x 500 mg + 12 mg\nnell'altra ruota"); vals.append(min(v["prima"]["vede_mancante"], v["seconda"]["vede_mancante"]) * 100)
    else:
        names.append(k.replace(" (stessa ruota)", "\nnella stessa ruota")); vals.append(v["vede_mancante"] * 100)
fig, ax = plt.subplots(figsize=(6.8, 3.9))
cols = [O if v < 95 else B for v in vals]
y = np.arange(len(names))[::-1]
ax.barh(y, vals, color=cols, height=0.62)
for yy, v in zip(y, vals):
    ax.text(v + 1, yy, f"{v:.0f}%", va="center", color=TXT, fontsize=10)
ax.set_yticks(y); ax.set_yticklabels(names, fontsize=9); ax.set_xlim(0, 112); ax.grid(axis="y", visible=False)
ax.set_xlabel("dosi in cui si accorge che manca la pillola piu' leggera (%)")
fig.suptitle("Pesata: la compressina va nell'altra ruota\nse la dose ha compresse grandi", x=0.02, ha="left", fontsize=12, color=TXT)
fig.tight_layout(); fig.savefig(out + "g3_pesata.png"); plt.close(fig)

# 4 temperatura
t = Z["t_term"] / 3600
fig, ax = plt.subplots(figsize=(6.4, 3.4))
ax.plot(t, Z["T_on"], color=O, lw=2); ax.plot(t, Z["T_off"], color=B, lw=2)
ax.axhline(55, color=SOFT, lw=1, ls="--"); ax.text(23.8, 56, "il PLA si ammorbidisce", color=SOFT, ha="right", fontsize=9)
ax.text(12, Z["T_on"].max() - 5, "bobine sempre accese", color=O); ax.text(12, 29, "bobine spente da fermo", color=B)
ax.set_xlabel("ore"); ax.set_ylabel("temperatura del motore (C)"); ax.set_ylim(20, 62)
ax.set_title("Motore: a bobine spente resta a temperatura ambiente", loc="left", fontsize=12, color=TXT)
fig.tight_layout(); fig.savefig(out + "g4_temperatura.png"); plt.close(fig)

# 5 tolleranze: spostamento del bordo
sp = Z["sp_tot"]
fig, ax = plt.subplots(figsize=(6.4, 3.4))
ax.hist(sp, bins=60, color=B, rwidth=0.9)
ax.axvline(S.G_LID, color=O, lw=2); ax.text(S.G_LID + 0.02, ax.get_ylim()[1] * 0.55, f"gioco col\ncoperchio\n{S.G_LID:.1f} mm", color=O, ha="left")
ax.set_xlabel("spostamento del bordo della ruota (mm), 100 000 stampe simulate"); ax.set_ylabel("stampe")
ax.set_title("Tolleranze: con il foro ripassato a 3,2 la ruota non tocca", loc="left", fontsize=12, color=TXT)
fig.tight_layout(); fig.savefig(out + "g5_tolleranze.png"); plt.close(fig)
print("ok")

# 6 pillole: dosi giuste per scenario (progetto finale)
Rp = json.load(open("../sim/riassunto_pillole.json"))
lab = {"G_base": "pillole miste", "G_piccole": "solo piccole (3 e 5 mm)", "G_grandi": "solo grandi (Augmentin, capsule)",
       "G_tavolo3": "tavolo inclinato di 3 gradi", "G_varco22": "varco a 22 gradi", "G_appiccicose": "pillole appiccicose (attrito 0,75)"}
ks = [k for k in lab if k in Rp]
vals = [Rp[k]["perc"] for k in ks]; ns = [Rp[k]["dosi"] for k in ks]
fig, ax = plt.subplots(figsize=(6.8, 3.6))
y = np.arange(len(ks))[::-1]
ax.barh(y, vals, color=[B if v >= 90 else O for v in vals], height=0.6)
for yy, v, n, k in zip(y, vals, ns, ks):
    ax.text(v + 1, yy, f"{v:.0f}%  ({Rp[k]['giuste']}/{n})", va="center", color=TXT, fontsize=10)
ax.set_yticks(y); ax.set_yticklabels([lab[k] for k in ks], fontsize=9.5); ax.set_xlim(0, 135); ax.set_xticks([0, 20, 40, 60, 80, 100]); ax.grid(axis="y", visible=False)
ax.set_xlabel("dosi arrivate giuste nel bicchierino (%)")
fig.suptitle("Simulazione fisica: 96% di dosi giuste, e ogni errore\nla bilancia lo vede", x=0.02, ha="left", fontsize=12, color=TXT)
fig.tight_layout(); fig.savefig(out + "g6_pillole.png"); plt.close(fig)
print("ok6")
