"""Esporta i pezzi per il visore 3D (coordinate three.js: X = x, Y = z, Z = -y)."""
import json, base64, math
import numpy as np
import spill_v21 as S
from geo import mesh_of

COL = {"01": "#6f7c86", "02": "#c9d3da", "04": "#e9eef1", "06": "#f4b740", "18": "#2f8fd8", "19": "#e2702d",
       "07": "#bfe3f2", "14": "#0e9f7a", "15": "#8a96a0", "16": "#e2702d", "17": "#203040", "11": "#e9eef1",
       "12": "#e9eef1", "13": "#e9eef1", "23": "#e2702d"}
GRP = {"01": "piede", "02": "struttura", "04": "guscio", "06": "ruota", "18": "croce", "19": "manovella", "07": "guscio",
       "14": "vaschetta", "15": "cella", "16": "cella", "17": "bicchierino", "11": "guscio", "12": "guscio", "13": "guscio"}
NOMI = {"01": "Piede", "02": "Piastra motore", "04": "Fiancata", "06": "Ruota 14 scomparti", "18": "Croce di Malta",
        "19": "Manovella", "07": "Coperchio dell'oblo'", "14": "Vaschetta pesata", "15": "Blocchetto della cella",
        "16": "Forcella", "17": "Bicchierino", "11": "Pannello davanti", "12": "Pannello dietro", "13": "Tetto"}


def pack(t):
    v = t.vertices.astype(np.float32)
    v3 = np.stack([v[:, 0], v[:, 2], -v[:, 1]], 1).astype(np.float32)
    f = t.faces.astype(np.uint32)
    return base64.b64encode(v3.tobytes()).decode(), base64.b64encode(f.tobytes()).decode()


P = S.pezzi()
out = []
for k, p in P.items():
    c = k[:2]
    if c in ("00", "23", "24"):
        continue
    t = mesh_of(p.assembly())
    v, f = pack(t)
    side = 1 if k.endswith("_sx") else (-1 if k.endswith("_dx") else 0)
    out.append(dict(id=k, nome=NOMI.get(c, k) + (" sinistra" if side > 0 else " destra" if side < 0 else ""),
                    col=COL.get(c, "#cccccc"), grp=GRP.get(c, "altro"), side=side, v=v, f=f))
NP = S.nonprinted()
NPC = {"motore": "#d9b44a", "albero": "#999999", "barretta": "#aaaaaa", "micro": "#222222", "cella": "#c0c7cc",
       "servo": "#2a5bd7", "ESP32": "#1b6e3c", "ULN": "#1b6e3c", "HX711": "#1b6e3c", "OLED": "#111111",
       "pulsante": "#e2702d", "piastra_acciaio": "#5b6168"}
for k, m in NP.items():
    t = mesh_of(m)
    v, f = pack(t)
    col = next((c for kk, c in NPC.items() if k.startswith(kk)), "#888888")
    side = 1 if k.endswith("_sx") else (-1 if k.endswith("_dx") else 0)
    grp = "elettronica"
    if k.startswith("barretta_s") or k.startswith("barretta_d"):
        grp = "asse"
    if k.startswith("albero"):
        grp = "albero"
    out.append(dict(id=k, nome=k.replace("_", " "), col=col, grp=grp, side=side, v=v, f=f))
meta = dict(ZA=S.ZA, XA=S.XA, crank={str(s): list(S.crank_c(s)) for s in (1, -1)}, rod=list(S.ROD_T),
            rest=S.REST_ANG, tilt=S.TILT, R=S.R_CRANK, C=S.C_GEN, N=S.N, exit=S.EXIT_DEG)
open("../img/visore_dati.js", "w").write("window.SPILL=" + json.dumps(dict(meta=meta, parts=out)) + ";")
import os
print(os.path.getsize("../img/visore_dati.js") / 1e6, "MB")
