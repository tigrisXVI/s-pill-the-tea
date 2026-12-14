"""Controlli della S-pill v2.1. Uso: python3 controlli_v21.py [cartella_stl]
Se un controllo non passa si corregge il modello, non il controllo."""
import sys, os, math, json, itertools
import numpy as np
import trimesh
import manifold3d as m3
from shapely.geometry import Polygon
from shapely.ops import unary_union
from shapely import affinity
import spill_v21 as S
from geo import mesh_of

OUT = sys.argv[1] if len(sys.argv) > 1 else "../stl"
os.makedirs(OUT, exist_ok=True)
esito = []


def ok(nome, cond, info=""):
    esito.append((nome, bool(cond), info))
    print(("OK   " if cond else "NO   ") + nome + ("  " + info if info else ""), flush=True)


P = S.pezzi()
NP = S.nonprinted()

# ---------------------------------------------------------------- 1-3: mesh, piatto, sbalzi
def larghezza_ponte(comp):
    """larghezza del soffitto = 2 x raggio del cerchio piu' grande che ci sta dentro (in pianta)"""
    tris = [Polygon(t[:, :2]) for t in comp.triangles]
    g = unary_union([t.buffer(0.01) for t in tris if t.area > 1e-9])
    if g.is_empty:
        return 0.0
    lo, hi = 0.0, 60.0
    for _ in range(18):
        mid = (lo + hi) / 2
        if g.buffer(-mid).is_empty:
            hi = mid
        else:
            lo = mid
    return 2 * lo


stat = {}
for nome, p in P.items():
    t = p.print_mesh()
    t.export(os.path.join(OUT, nome + ".stl"))
    corpi = len(t.split(only_watertight=False))
    nv = len(t.vertices); nu = len(np.unique(t.vertices.round(4), axis=0))
    ok(f"{nome}: mesh chiusa, un corpo, zero punti doppi", t.is_watertight and t.is_volume and corpi == 1 and nv == nu,
       f"corpi={corpi} doppi={nv - nu}")
    e = t.extents
    ok(f"{nome}: entra nel piatto 220x220 (margine 10)", e[0] <= 210 and e[1] <= 210 and e[2] <= 210, f"{e[0]:.0f} x {e[1]:.0f} x {e[2]:.1f} mm")
    n = t.face_normals; c = t.triangles_center
    giu = np.where((n[:, 2] < -0.7072) & (c[:, 2] > 0.3))[0]
    worst = 0.0; zone = 0; dett = []
    if len(giu):
        sub = t.submesh([giu], append=True)
        for comp in sub.split(only_watertight=False):
            zone += 1
            corto = larghezza_ponte(comp)
            worst = max(worst, corto)
            if corto > 3:
                dett.append(f"{corto:.1f}@z{comp.bounds[0][2]:.1f}")
    ok(f"{nome}: niente sbalzi oltre 45 gradi (ponti <= 10 mm)", worst <= 10.0,
       f"soffitti={zone}, ponte piu' lungo={worst:.1f} mm {' '.join(dett[:4])}")
    stat[nome] = dict(vol_cm3=round(t.volume / 1000, 2), ext=[round(v, 1) for v in e], qty=1, mat=p.mat)

# ---------------------------------------------------------------- 4: interferenze nell'assieme (a riposo)
A = {k: p.assembly() for k, p in P.items() if k[:2] not in ("00", "23", "24")}
A.update(NP)
# accoppiamenti voluti (forzati o filettati): ammessi
voluti = {
    ("02a_piastra_motore_sx", "barretta_sx"), ("02b_piastra_motore_dx", "barretta_dx"),
    ("16_forcella", "barretta_vaschetta"), ("servo", "servo_alette"),
    ("18a_croce_malta_sx", "microinterruttore_sx"), ("18b_croce_malta_dx", "microinterruttore_dx"), ("19a_manovella_sx", "albero_sx"), ("19b_manovella_dx", "albero_dx"),
}
keys = list(A.keys())
bb = {k: A[k].bounding_box() for k in keys}


def bbo(a, b):
    a = bb[a]; b = bb[b]
    return all(a[i] < b[i + 3] and b[i] < a[i + 3] for i in range(3))


tot_bad = []
for a, b in itertools.combinations(keys, 2):
    if not bbo(a, b):
        continue
    v = (A[a] ^ A[b]).volume()
    if v > 1.0 and (a, b) not in voluti and (b, a) not in voluti:
        tot_bad.append((a, b, round(v, 1)))
ok("assieme: nessuna interferenza a riposo (> 1 mm3)", not tot_bad, "; ".join(f"{a} x {b}: {v}" for a, b, v in tot_bad[:12]))

# ---------------------------------------------------------------- 5: ruote e croci che girano
def rot_y_about(man, ang_deg, cx, cz):
    """rotazione nel piano x-z attorno all'asse parallelo a y passante per (cx, cz)"""
    a = math.radians(ang_deg)
    c, s = math.cos(a), math.sin(a)
    # x' = cx + c(x-cx) - s(z-cz); z' = cz + s(x-cx) + c(z-cz)
    M = np.array([[c, 0, -s, cx - c * cx + s * cz], [0, 1, 0, 0], [s, 0, c, cz - s * cx - c * cz]], float)
    return man.transform(M)


for side, sn in ((1, "sx"), (-1, "dx")):
    sl = "a" if side > 0 else "b"
    rot = A[f"06{sl}_ruota_{sn}"] + A[f"18{sl}_croce_malta_{sn}"]
    fermi = [f"04{sl}_fiancata_{sn}", f"02{sl}_piastra_motore_{sn}", f"07{sl}_coperchio_oblo_{sn}",
             f"microinterruttore_{sn}", "14_vaschetta_pesata", f"motore_{'dx' if side > 0 else 'sx'}"]
    worst = 0.0
    for ang in np.arange(0, 360, 3):
        r = rot_y_about(rot, ang, S.XA, S.ZA)
        for f in fermi:
            v = (r ^ A[f]).volume()
            if f.startswith("micro"):
                continue
            worst = max(worst, v)
    ok(f"ruota+croce {sn}: giro completo senza toccare anello, piastra, coperchio, vaschetta", worst < 0.5, f"peggiore {worst:.2f} mm3")
    # gioco minimo radiale e assiale dichiarato
mg = []
ok("giochi ruota: croce-anello 1.2, punta divisori-anello 0.5, fronte-coperchio 1.0",
   S.Y_RING0 - S.Y_CR1 >= 1.2 - 1e-6 and S.R_RING_I - S.R_WHEEL >= 0.5 - 1e-6 and S.G_LID >= 1.0 - 1e-6)

# ---------------------------------------------------------------- 6: croce di Malta (cinematica 2D sul piano della croce)
gen_rep = {}
for side, sn in ((1, "sx"), (-1, "dx")):
    cr0 = S.cross_shape(side)
    lock, (cx, cz), b2a = S.crank_lock_shape(side)
    pin0 = S.P(b2a + 180.0, S.R_CRANK, cx, cz)
    top0 = unary_union([lock, S.circ(*pin0, S.PIN_D / 2, 32)])
    best = None
    res = {}
    for sgn in (1, -1):
        worst = 0.0; traj = []
        for phi in np.arange(0, 360.0001, 0.5):
            beta, rho = S.geneva_state(phi, sgn)
            top = affinity.rotate(top0, sgn * phi, origin=(cx, cz))
            cr = affinity.rotate(cr0, rho, origin=(S.XA, S.ZA))
            worst = max(worst, top.intersection(cr).area)
            traj.append((phi, rho))
        res[sgn] = worst
        if best is None or worst > best[0]:
            best = (worst, sgn, traj)
    worst, sgn, traj = best
    ang = np.array(traj)
    moto = np.sum(np.abs(np.diff(ang[:, 1])) > 1e-6)
    gen_rep[sn] = dict(verso_manovella=sgn, area_sovrapposta_mm2=round(worst, 3), gradi_in_moto=int(moto),
                       avanzamento=round(ang[-1, 1] - ang[0, 1], 2))
    ok(f"croce di Malta {sn}: perno e disco di blocco non toccano la croce in un giro", worst < 0.05,
       f"sovrapposizione max {worst:.3f} mm2, avanza {ang[-1,1]-ang[0,1]:.1f} gradi, in moto per {moto} gradi su 360")

# ---------------------------------------------------------------- 7: vaschetta che si ribalta
tray = A["14_vaschetta_pesata"]
fissi = ["16_forcella", "17_bicchierino", "02a_piastra_motore_sx", "02b_piastra_motore_dx", "04a_fiancata_sx",
         "04b_fiancata_dx", "15_blocchetto_cella", "01_piede", "servo", "servo_alette", "cella",
         "06a_ruota_sx", "06b_ruota_dx", "18a_croce_malta_sx", "18b_croce_malta_dx", "07a_coperchio_oblo_sx", "07b_coperchio_oblo_dx", "11_pannello_davanti"]
worst = {}
for ang in list(np.arange(S.REST_ANG, -S.TILT - 0.1, -1.5)) + [-S.TILT]:
    r = rot_y_about(tray, ang, *S.ROD_T)
    for f in fissi:
        v = (r ^ A[f]).volume()
        if v > worst.get(f, (0, 0))[0]:
            worst[f] = (v, ang)
bad = {f: w for f, w in worst.items() if w[0] > 0.5}
ok(f"vaschetta: da +{S.REST_ANG:.0f} (riposo) a -{S.TILT:.0f} gradi senza urti", not bad,
   "; ".join(f"{f}: {v:.1f} mm3 a {a:.0f} gradi" for f, (v, a) in bad.items()))
fx, fz = S.rot_xz((S.TRAY_X1, S.TRAY_Z0 + S.TRAY_T), -S.TILT)
in_cup = (S.CUP_X0 + S.CUP_T + 1) < fx < (S.CUP_X1 - S.CUP_T - 1) and fz > S.Z_BOT + S.CUP_T + 1.0
ok(f"vaschetta a {S.TILT:.0f} gradi: il bordo da cui escono le pillole sta sopra il bicchierino", in_cup,
   f"bordo a x={fx:.1f}, z={fz:.1f}")
ok("bicchierino largo quanto la vaschetta", S.CUP_Y - S.CUP_T >= S.TRAY_WY + 0.5, f"{2*(S.CUP_Y-S.CUP_T):.0f} contro {2*S.TRAY_WY:.0f} mm")
tm = mesh_of(tray)
m_tray = tm.volume / 1000 * 1.24 * 0.85
cxm = tm.center_mass[0]
bx0, bx1, bw, bd = S.BALLAST
m_ball = 6.0
mom = m_tray * (cxm - S.ROD_T[0]) + m_ball * ((bx0 + bx1) / 2 - S.ROD_T[0]) + 3.5 * (24.0 - S.ROD_T[0])
ok("vaschetta zavorrata: con 3.5 g di pillole davanti resta appoggiata sul fermo", mom < -15,
   f"momento {mom:.0f} g*mm (vaschetta {m_tray:.1f} g con baricentro a x={cxm:.1f}, zavorra {m_ball} g)")
# vaschetta a 12 mm sotto il bordo delle ruote all'uscita
ea = math.radians(S.exit_polar())
z_exit = S.ZA + S.R_WHEEL * math.sin(ea)
zr = S.rot_xz((S.TRAY_X0, S.TRAY_Z0 + S.TRAY_H), S.REST_ANG)[1]
ok("vaschetta almeno 12 mm sotto il bordo delle ruote all'uscita", z_exit - zr >= 12.0, f"{z_exit - zr:.1f} mm")
# varco sopra la vaschetta (x)
xs = [S.XA + S.R_WHEEL * math.cos(math.radians(S.exit_polar() + d)) for d in (-S.VARCO / 2, S.VARCO / 2)]
ok("il varco cade tutto sopra la parte larga della vaschetta", min(xs) > S.TRAY_X0 + S.TRAY_T + 1 and max(xs) < S.TRAY_X1 - 10, f"varco da x={min(xs):.1f} a {max(xs):.1f}")

# corridoio di caduta libero: dal varco alla vaschetta, per tutta la profondita' degli scomparti
ea = S.exit_polar()
cor2d = S.arc_sector(S.XA, S.ZA, S.R_WHEEL - 1, S.R_RING_O + 3, ea - S.VARCO / 2 + 1.5, ea + S.VARCO / 2 - 1.5)
xs = [S.XA + S.R_WHEEL * math.cos(math.radians(ea + d)) for d in (-S.VARCO / 2 + 1.5, S.VARCO / 2 - 1.5)]
cor2d = unary_union([cor2d, S.rect(min(xs), max(xs), S.TRAY_Z0 + S.TRAY_H + 0.5, S.ZA - S.R_RING_O)])
for side, sn in ((1, "sx"), (-1, "dx")):
    y0, y1 = sorted([side * (S.Y_WB1 + 0.2), side * (S.Y_WF - 0.2)])
    corr = S.xz_extrude(cor2d, y0, y1)
    hit = [(k, round((corr ^ A[k]).volume(), 1)) for k in A if not k.startswith("06") and (corr ^ A[k]).volume() > 0.5]
    ok(f"percorso pillole {sn}: dal varco alla vaschetta non c'e' niente in mezzo", not hit, str(hit))

# ---------------------------------------------------------------- 8: motori
v = (NP["motore_sx"] ^ NP["motore_dx"]).volume()
ok("motori: i due corpi non si toccano", v < 0.01, f"{v:.2f} mm3")

json.dump(dict(esito=[(a, b, c) for a, b, c in esito], pezzi=stat, croce=gen_rep), open(os.path.join(OUT, "controlli.json"), "w"), indent=1)
print("\nTOTALE:", sum(1 for e in esito if e[1]), "OK su", len(esito))
