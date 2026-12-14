"""Simulazione fisica (Bullet) delle pillole nella S-pill v2.1: ruota sinistra con il profilo vero
della croce di Malta, anello col varco, coperchio, vaschetta pesata che si ribalta, bicchierino.
Unita': mm, g, s.

Uso: python3 sim_pillole_v21.py SEME [chiave=valore ...]
chiavi: exit (gradi), mu (attrito pillola-plastica), rest (rimbalzo), tilt (gradi), tavolo (gradi di
pendenza del tavolo), dosi, mix (tipi di pillola separati da +), tvasc (secondi del ribaltamento),
scuoti (0/1: piccola scossa della vaschetta), vel (fattore di velocita' del motore)
"""
import sys, math, json, time
import numpy as np
import pybullet as p
import spill_v21 as S

args = dict(a.split("=") for a in sys.argv[2:])
SEED = int(sys.argv[1]) if len(sys.argv) > 1 else 0
rng = np.random.default_rng(SEED)
EXIT = float(args.get("exit", S.EXIT_DEG))
MU = float(args.get("mu", rng.uniform(0.25, 0.6)))
REST = float(args.get("rest", rng.uniform(0.05, 0.35)))
TILT = float(args.get("tilt", S.TILT))
TAV = float(args.get("tavolo", rng.uniform(-3, 3)))
TAV2 = float(args.get("tavolo2", rng.uniform(-3, 3)))
NDOSI = int(args.get("dosi", 4))
MIX = args.get("mix", "tonda+augmentin+capsula+mini+minuscola").split("+")
TVASC = float(args.get("tvasc", 0.6))
SCUOTI = int(args.get("scuoti", 1))
VEL = float(args.get("vel", 1.0))
SBLOCCA = int(args.get("sblocca", 1))
DT = 1.0 / 1000

p.connect(p.DIRECT)
p.setPhysicsEngineParameter(fixedTimeStep=DT, numSolverIterations=80, enableConeFriction=1)
p.setTimeStep(DT)
# tavolo inclinato: inclino la gravita'
g = 9810.0
a1, a2 = math.radians(TAV), math.radians(TAV2)
p.setGravity(g * math.sin(a1), g * math.sin(a2), -g * math.cos(a1) * math.cos(a2))

XA, ZA = S.XA, S.ZA
ea = -90.0 + EXIT                    # angolo polare del centro del varco


def q_y(a_deg):
    """quaternione per rotazione attorno a +y"""
    return p.getQuaternionFromEuler([0, math.radians(a_deg), 0])


def polar_pt(phi, r):
    return (r * math.cos(math.radians(phi)), r * math.sin(math.radians(phi)))


def rot_quat_for_xz_angle(phi):
    # un box con l'asse x locale lungo la direzione polare phi nel piano x-z:
    # rotazione attorno a +y di -phi (perche' +y porta x verso -z)
    return q_y(-phi)


def compound(specs):
    """specs: lista di (tipo, dims, pos, orn). max 16."""
    assert len(specs) <= 16
    kinds, he, rad, ln, pos, orn = [], [], [], [], [], []
    for k, d, ps, o in specs:
        kinds.append(k); pos.append(ps); orn.append(o)
        if k == p.GEOM_BOX:
            he.append(d); rad.append(0); ln.append(0)
        else:
            he.append([0, 0, 0]); rad.append(d[0]); ln.append(d[1])
    return p.createCollisionShapeArray(kinds, radii=rad, halfExtents=he, lengths=ln,
                                       collisionFramePositions=pos, collisionFrameOrientations=orn)


CYL_Y = p.getQuaternionFromEuler([math.pi / 2, 0, 0])   # cilindro con asse lungo y

# ---------------------------------------------------------------- ruota (3 link che girano insieme)
Y0, Y1 = S.Y_WB1, S.Y_WF
ymid, yh = (Y0 + Y1) / 2, (Y1 - Y0) / 2
divs = []
for k in range(S.N):
    phi = ea + S.PASSO / 2 + k * S.PASSO
    rm = (S.R_INRING - 0.5 + S.R_WHEEL) / 2
    x, z = polar_pt(phi, rm)
    divs.append((p.GEOM_BOX, [(S.R_WHEEL - S.R_INRING + 0.5) / 2, yh, S.T_DIV / 2], [x, ymid, z], rot_quat_for_xz_angle(phi)))
# scomparto 0 pieno (approssimato con un blocco)
x, z = polar_pt(ea, 35.0)
divs.append((p.GEOM_BOX, [11.5, yh, 6.0], [x, ymid, z], rot_quat_for_xz_angle(ea)))
L0 = compound(divs)
ring_in = [(p.GEOM_CYLINDER, [S.R_WHEEL, 2.0], [0, (S.Y_WB0 + S.Y_WB1) / 2, 0], CYL_Y)]
for k in range(12):
    phi = k * 30
    x, z = polar_pt(phi, S.R_INRING - 0.8)
    ring_in.append((p.GEOM_BOX, [0.8, yh, 2 * math.pi * 22 / 24 + 0.3], [x, ymid, z], rot_quat_for_xz_angle(phi)))
L1 = compound(ring_in)
L2 = compound([(p.GEOM_CYLINDER, [S.R_CROSS, 3.0], [0, (S.Y_CR0 + S.Y_CR1) / 2, 0], CYL_Y)])
wheel = p.createMultiBody(baseMass=0, baseCollisionShapeIndex=-1, basePosition=[XA, 0, ZA],
                          linkMasses=[30, 30, 30], linkCollisionShapeIndices=[L0, L1, L2],
                          linkVisualShapeIndices=[-1] * 3, linkPositions=[[0, 0, 0]] * 3,
                          linkOrientations=[[0, 0, 0, 1]] * 3, linkInertialFramePositions=[[0, 0, 0]] * 3,
                          linkInertialFrameOrientations=[[0, 0, 0, 1]] * 3, linkParentIndices=[0] * 3,
                          linkJointTypes=[p.JOINT_REVOLUTE] * 3, linkJointAxis=[[0, 1, 0]] * 3)
for j in range(3):
    p.changeDynamics(wheel, j, lateralFriction=MU, restitution=REST, linearDamping=0, angularDamping=0)


def set_wheel(q_deg, w_dps=0.0):
    for j in range(3):
        p.setJointMotorControl2(wheel, j, p.POSITION_CONTROL, targetPosition=math.radians(q_deg),
                                targetVelocity=math.radians(w_dps), force=1e12, positionGain=1.0, velocityGain=1.0)


# ---------------------------------------------------------------- parti ferme: anello col varco, coperchio
static = []
nseg = 72
segs = []
for k in range(nseg):
    phi = k * 360 / nseg
    d = ((phi - ea + 180) % 360) - 180
    if abs(d) < S.VARCO / 2 + 360 / nseg / 2:
        continue
    x, z = polar_pt(phi, (S.R_RING_I + S.R_RING_O) / 2)
    yy0, yy1 = S.Y_RING0, S.Y_SK_O
    segs.append((p.GEOM_BOX, [(S.R_RING_O - S.R_RING_I) / 2, (yy1 - yy0) / 2, math.pi * 2 * 48.5 / nseg / 2 + 0.2],
                 [XA + x, (yy0 + yy1) / 2, ZA + z], rot_quat_for_xz_angle(phi)))
for i in range(0, len(segs), 16):
    static.append(p.createMultiBody(0, compound(segs[i:i + 16])))
lid = p.createMultiBody(0, compound([(p.GEOM_CYLINDER, [55.0, S.T_LID], [XA, S.Y_SK_O + S.T_LID / 2, ZA], CYL_Y)]))
static.append(lid)
# piano del piede (z = 12) e bicchierino
floor = p.createMultiBody(0, p.createCollisionShape(p.GEOM_BOX, halfExtents=[200, 200, 1]), basePosition=[0, 0, S.Z_BOT - 1])
static.append(floor)
cx0, cx1, cy = S.CUP_X0, S.CUP_X1, S.CUP_Y
ct, ch = S.CUP_T, S.CUP_H
zc_ = S.Z_BOT + ct + (ch - ct) / 2
cup = [(p.GEOM_BOX, [(cx1 - cx0) / 2, cy, ct / 2], [(cx0 + cx1) / 2, 0, S.Z_BOT + ct / 2], [0, 0, 0, 1]),
       (p.GEOM_BOX, [ct / 2, cy, (ch - ct) / 2], [cx0 + ct / 2, 0, zc_], [0, 0, 0, 1]),
       (p.GEOM_BOX, [ct / 2, cy, (ch - ct) / 2], [cx1 - ct / 2, 0, zc_], [0, 0, 0, 1]),
       (p.GEOM_BOX, [(cx1 - cx0) / 2, ct / 2, (ch - ct) / 2], [(cx0 + cx1) / 2, cy - ct / 2, zc_], [0, 0, 0, 1]),
       (p.GEOM_BOX, [(cx1 - cx0) / 2, ct / 2, (ch - ct) / 2], [(cx0 + cx1) / 2, -cy + ct / 2, zc_], [0, 0, 0, 1])]
static.append(p.createMultiBody(0, compound(cup)))
# parete di fondo della nicchia (fiancate e piastre a x < 5) e piano sotto la testa (z 62)
static.append(p.createMultiBody(0, compound([(p.GEOM_BOX, [1.0, S.Y_SK_O, (S.Z_NICHE - S.Z_BOT) / 2], [S.X_NICHE - 1.0, 0, (S.Z_NICHE + S.Z_BOT) / 2], [0, 0, 0, 1])])))
for b in static:
    p.changeDynamics(b, -1, lateralFriction=MU, restitution=REST)

# ---------------------------------------------------------------- vaschetta (gira sul perno)
rx, rz = S.ROD_T
o = S.tray_outline()
pts = list(o.exterior.coords)[:-1]
zb, zt = S.TRAY_Z0 - rz, S.TRAY_Z0 + S.TRAY_T - rz
vert = [[x - rx, y, zz] for (x, y) in pts for zz in (zb, zt)]
floor_c = p.createCollisionShape(p.GEOM_MESH, vertices=vert)
h_w = (S.TRAY_H - S.TRAY_T)
zc = zt + h_w / 2
LIPH = float(args.get("lip", S.LIP_H))
walls = []
walls.append((p.GEOM_BOX, [S.TRAY_T / 2, S.TRAY_WY, h_w / 2], [S.TRAY_X0 + S.TRAY_T / 2 - rx, 0, zc], [0, 0, 0, 1]))
SH = float(args.get("sponde", S.SIDE_H))
X_SPLIT = S.SIDE_X0 if SH > S.TRAY_H else S.TRAY_X1
for s_ in (1, -1):
    # parte bassa dietro e parte alta davanti: due blocchi affiancati, non impilati (niente spigoli interni)
    walls.append((p.GEOM_BOX, [(X_SPLIT - S.TRAY_X0) / 2, S.TRAY_T / 2, h_w / 2],
                  [(X_SPLIT + S.TRAY_X0) / 2 - rx, s_ * (S.TRAY_WY - S.TRAY_T / 2), zc], [0, 0, 0, 1]))
    if X_SPLIT < S.TRAY_X1:
        hh = SH - S.TRAY_T
        walls.append((p.GEOM_BOX, [(S.TRAY_X1 - X_SPLIT) / 2, S.TRAY_T / 2, hh / 2],
                      [(S.TRAY_X1 + X_SPLIT) / 2 - rx, s_ * (S.TRAY_WY - S.TRAY_T / 2), zt + hh / 2], [0, 0, 0, 1]))
if LIPH > 0:
    walls.append((p.GEOM_BOX, [S.TRAY_T / 2, S.TRAY_WY, LIPH / 2], [S.TRAY_X1 - S.TRAY_T / 2 - rx, 0, zt + LIPH / 2], [0, 0, 0, 1]))
# bracci della forcella e recinto al centro (fermi rispetto alla vaschetta: li tratto come parte di essa)
walls.append((p.GEOM_BOX, [8.0, 4.0, h_w / 2 + 1.5], [0, 0, zc + 1.5], [0, 0, 0, 1]))
walls_c = compound(walls)
links = [floor_c, walls_c]
if LIPH > 0:
    X1 = S.TRAY_X1 - rx; W_ = S.TRAY_WY - S.TRAY_T
    RAMP = float(args.get("rampa", 20.0))
    rv = [[X1 - LIPH / math.tan(math.radians(RAMP)) - 0.6, yy, zt] for yy in (-W_, W_)] + [[X1, yy, zt] for yy in (-W_, W_)] + \
         [[X1, yy, zt + LIPH] for yy in (-W_, W_)] + [[X1 - 0.6, yy, zt + LIPH] for yy in (-W_, W_)]
    links.append(p.createCollisionShape(p.GEOM_MESH, vertices=rv))
nl = len(links)
tray = p.createMultiBody(baseMass=0, baseCollisionShapeIndex=-1, basePosition=[rx, 0, rz],
                         linkMasses=[8] * nl, linkCollisionShapeIndices=links, linkVisualShapeIndices=[-1] * nl,
                         linkPositions=[[0, 0, 0]] * nl, linkOrientations=[[0, 0, 0, 1]] * nl,
                         linkInertialFramePositions=[[0, 0, 0]] * nl, linkInertialFrameOrientations=[[0, 0, 0, 1]] * nl,
                         linkParentIndices=[0] * nl, linkJointTypes=[p.JOINT_REVOLUTE] * nl, linkJointAxis=[[0, 1, 0]] * nl)
for j in range(nl):
    p.changeDynamics(tray, j, lateralFriction=MU, restitution=REST)


def set_tray(a_deg, w=0.0):
    for j in range(nl):
        p.setJointMotorControl2(tray, j, p.POSITION_CONTROL, targetPosition=math.radians(a_deg),
                                targetVelocity=math.radians(w), force=1e12, positionGain=1.0, velocityGain=1.0)


# ---------------------------------------------------------------- pillole
RHO = 1.2e-3   # g/mm3


def make_pill(kind):
    if kind == "tonda":       # 8 x 3.5
        c = p.createCollisionShape(p.GEOM_CYLINDER, radius=4.0, height=3.5); vol = math.pi * 16 * 3.5; size = 8.0
    elif kind == "mini":      # 5 x 2.5
        c = p.createCollisionShape(p.GEOM_CYLINDER, radius=2.5, height=2.5); vol = math.pi * 6.25 * 2.5; size = 5.0
    elif kind == "minuscola":  # 3 mm
        c = p.createCollisionShape(p.GEOM_CYLINDER, radius=1.5, height=2.2); vol = math.pi * 2.25 * 2.2; size = 3.0
    elif kind == "capsula":   # 18 x 6.5
        c = p.createCollisionShape(p.GEOM_CAPSULE, radius=3.25, height=18 - 6.5); vol = math.pi * 3.25 ** 2 * 11.5 + 4 / 3 * math.pi * 3.25 ** 3; size = 18.0
    elif kind == "augmentin":  # 21 x 10 x 7.5, ovale con smusso
        vv = []
        for t in np.linspace(0, 2 * math.pi, 24, endpoint=False):
            for zz, sc in ((-3.75, 0.82), (-2.2, 1.0), (2.2, 1.0), (3.75, 0.82)):
                x = (10.5 - 5) * math.copysign(1, math.cos(t)) + 5 * math.cos(t)
                y = 5 * math.sin(t)
                vv.append([x * sc, y * sc, zz])
        c = p.createCollisionShape(p.GEOM_MESH, vertices=vv); vol = 21 * 10 * 7.5 * 0.75; size = 21.0
    else:
        raise ValueError(kind)
    return c, vol * RHO, size


pills = {}   # id -> (scomparto, tipo)
THICK = dict(tonda=3.5, mini=2.5, minuscola=2.2, capsula=6.5, augmentin=7.5)


def spawn_in(comp, kinds):
    phi_c = ea + comp * S.PASSO        # scomparto k sta a monte del varco
    placed = []
    for i, kind in enumerate(kinds):
        c, m, size = make_pill(kind)
        for tries in range(60):
            r = rng.uniform(S.R_INRING + 1 + min(size, 10) / 2, S.R_WHEEL - min(size, 10) / 2 - 0.5)
            dphi = rng.uniform(-S.PASSO / 2 + 4, S.PASSO / 2 - 4)
            th = THICK[kind]
            y = rng.uniform(S.Y_WB1 + th / 2 + 0.4, S.Y_WF - th / 2 - 0.4)
            x, z = polar_pt(phi_c + dphi, r)
            pos = [XA + x, y, ZA + z]
            if all(np.linalg.norm(np.array(pos) - np.array(q)) > max(size, 8) * 0.75 for q in placed):
                break
        base = p.getQuaternionFromEuler([0, math.pi / 2, 0]) if kind == "capsula" else p.getQuaternionFromEuler([-math.pi / 2, 0, 0])
        orn = p.multiplyTransforms([0, 0, 0], q_y(rng.uniform(0, 360)), [0, 0, 0], base)[1]
        b = p.createMultiBody(m, c, basePosition=pos, baseOrientation=orn)
        p.changeDynamics(b, -1, lateralFriction=MU, restitution=REST, rollingFriction=0.002, spinningFriction=0.002,
                         ccdSweptSphereRadius=0.8)
        pills[b] = (comp, kind)
        placed.append(pos)


def step(n):
    for _ in range(n):
        p.stepSimulation()


def geneva_progress(t_frac):
    """posizione della croce (0..24 gradi) quando la manovella ha fatto t_frac del tratto in presa"""
    beta = -78.0 + 156.0 * t_frac
    b = math.radians(beta)
    th = math.degrees(math.atan2(S.R_CRANK * math.sin(b), S.C_GEN - S.R_CRANK * math.cos(b)))
    return th + 12.0


T_REV = 4076 / 667.0 / VEL          # un giro di manovella
T_MOVE = T_REV * 156 / 360


def in_tray(pos, ang_deg=None):
    ang_deg = TREST if ang_deg is None else ang_deg
    # nel riferimento della vaschetta
    a = math.radians(ang_deg)
    dx, dz = pos[0] - rx, pos[2] - rz
    lx = dx * math.cos(a) - dz * math.sin(a) + rx
    lz = dx * math.sin(a) + dz * math.cos(a) + rz
    from shapely.geometry import Point
    return o.buffer(0.5).contains(Point(lx, pos[1])) and S.TRAY_Z0 - 1 < lz < S.TRAY_Z0 + S.TRAY_H + 6


def in_cup(pos):
    return S.CUP_X0 < pos[0] < S.CUP_X1 and abs(pos[1]) < S.CUP_Y and S.Z_BOT < pos[2] < S.Z_BOT + S.CUP_H + 2


def in_wheel(pos):
    r = math.hypot(pos[0] - XA, pos[2] - ZA)
    return r < S.R_RING_I + 1 and S.Y_WB1 - 1 < pos[1] < S.Y_WF + 1


# ---------------------------------------------------------------- carico e prova
TREST = -float(args.get("riposo", S.REST_ANG))
set_wheel(0); set_tray(TREST)
q = 0.0
load = {}
AREA = dict(augmentin=190, capsula=117, tonda=50, mini=20, minuscola=7)
for comp in range(1, NDOSI + 3):
    while True:
        n = int(rng.integers(1, 4))
        kinds = list(rng.choice(MIX, n))
        # regola di carico: al massimo una compressa grande e l'85% della superficie dello scomparto
        if kinds.count("augmentin") <= 1 and sum(AREA[k] for k in kinds) <= 249:
            break
    load[comp] = kinds
    spawn_in(comp, kinds)
step(600)

report = []
t0 = time.time()
for d in range(1, NDOSI + 1):
    # movimento: la manovella entra in presa, la croce porta lo scomparto d al varco
    n = int(T_MOVE / DT)
    for i in range(n):
        f = (i + 1) / n
        qq = (d - 1) * S.PASSO + geneva_progress(f)
        set_wheel(qq)
        p.stepSimulation()
    step(800)                   # la ruota e' in sosta: le pillole si assestano nella vaschetta
    sblocchi = 0
    if SBLOCCA:
        for tent in range(2):
            ps_ = {b: p.getBasePositionAndOrientation(b)[0] for b in pills}
            if not [b for b in pills if pills[b][0] == d and in_wheel(ps_[b])]:
                break
            # il firmware vede che il peso non e' salito: manovella indietro e avanti, la ruota oscilla di ~5 gradi
            sblocchi += 1
            base = d * S.PASSO
            for amp in (5.0, 5.0):
                n2 = int(1.2 / DT)
                for i in range(n2):
                    f = math.sin(math.pi * (i + 1) / n2)
                    set_wheel(base - amp * f); p.stepSimulation()
            step(600)
    ids = list(pills.keys())
    pos = {b: p.getBasePositionAndOrientation(b)[0] for b in ids}
    vas = [b for b in ids if in_tray(pos[b])]
    fuori_ruota = [b for b in ids if not in_wheel(pos[b]) and not in_tray(pos[b]) and not in_cup(pos[b])]
    giuste = [b for b in vas if pills[b][0] == d]
    sbagliate = [b for b in vas if pills[b][0] != d]
    rimaste = [b for b in ids if pills[b][0] == d and in_wheel(pos[b])]
    perse_prima = [b for b in ids if not in_tray(pos[b]) and not in_wheel(pos[b]) and not in_cup(pos[b])]
    # ribaltamento
    n = int(TVASC / DT)
    for i in range(n):
        set_tray(TREST + (TILT - TREST) * (i + 1) / n); p.stepSimulation()
    step(500)
    if SCUOTI:
        for k in range(2):
            for i in range(80):
                set_tray(TILT - 8 * math.sin(math.pi * (i + 1) / 80)); p.stepSimulation()
            step(150)
    step(400)
    pos2 = {b: p.getBasePositionAndOrientation(b)[0] for b in ids}
    nel_bicch = [b for b in ids if in_cup(pos2[b])]
    ancora_vasc = [b for b in ids if in_tray(pos2[b], TILT)]
    n = int(0.4 / DT)
    for i in range(n):
        set_tray(TILT + (TREST - TILT) * (i + 1) / n); p.stepSimulation()
    step(300)
    attese = [b for b in ids if pills[b][0] == d]
    cup_ok = [b for b in nel_bicch if pills[b][0] == d]
    cup_bad = [b for b in nel_bicch if pills[b][0] != d]
    rec = dict(dose=d, sblocchi=sblocchi, attese=len(attese), cadute_fuori_vaschetta=len(fuori_ruota), in_vaschetta_giuste=len(giuste), in_vaschetta_sbagliate=len(sbagliate),
               rimaste_in_ruota=len(rimaste), nel_bicchierino_giuste=len(cup_ok), nel_bicchierino_sbagliate=len(cup_bad),
               rimaste_in_vaschetta=len(ancora_vasc),
               perse=len([b for b in ids if not in_tray(pos2[b], TILT) and not in_wheel(pos2[b]) and not in_cup(pos2[b])]),
               tipi=[pills[b][1] for b in attese],
               dove_fuori=[[pills[b][1]] + [round(v, 1) for v in pos[b]] for b in fuori_ruota],
               dove_vaschetta=[[pills[b][1]] + [round(v, 1) for v in pos2[b]] for b in ancora_vasc],
               dove_perse=[[pills[b][1]] + [round(v, 1) for v in pos2[b]] for b in ids if not in_tray(pos2[b], TILT) and not in_wheel(pos2[b]) and not in_cup(pos2[b])],
               tipi_rimasti=[pills[b][1] for b in rimaste])
    rec["errore_numerico"] = len([b for b in attese if b in pos2 and (abs(pos2[b][0]) > 300 or pos2[b][2] < 0)])
    rec["dose_giusta"] = (rec["nel_bicchierino_giuste"] == rec["attese"] and rec["nel_bicchierino_sbagliate"] == 0)
    report.append(rec)
    # l'utente svuota il bicchierino
    for b in nel_bicch:
        p.removeBody(b); pills.pop(b)
    # chi e' perso fuori viene tolto e contato
    for b in list(pills):
        ps = p.getBasePositionAndOrientation(b)[0]
        if not in_tray(ps) and not in_wheel(ps):
            p.removeBody(b); pills.pop(b)

out = dict(seed=SEED, exit=EXIT, mu=round(MU, 3), rest=round(REST, 3), tilt=TILT, tavolo=[round(TAV, 2), round(TAV2, 2)],
           scuoti=SCUOTI, vel=VEL, carico={k: list(map(str, v)) for k, v in load.items()}, dosi=report,
           secondi=round(time.time() - t0, 1))
print(json.dumps(out))
