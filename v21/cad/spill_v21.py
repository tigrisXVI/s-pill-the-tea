"""S-pill the tea v2.1 - modello parametrico completo, tutto 2,5D.

Assi d'assieme: x in avanti (verso chi usa la S-pill), y a sinistra, z in alto.
Origine al centro del piede, sul tavolo. Misure in mm.

Novita' rispetto alla v2.0 (tappa T1 della chat del 7 dicembre):
- modello completo: piede, piastre, fiancate, ruote, croci, manovelle, coperchi,
  vaschetta pesata, forcella, blocchetto della cella con fermi di sovraccarico,
  bicchierino, pannelli, tetto, cappuccio del pulsante, pezzo di prova;
- vano elettronica dietro (ESP32, 2 ULN2003, HX711) chiuso dal pannello dietro;
- cella di carico nello spazio interno (14 mm), servo nella camera destra;
- zero della ruota con camma sulla croce e microinterruttore nella piastra;
- piastra d'acciaio sotto il bicchierino (stabilita' in avanti).
"""
import math
import numpy as np
import manifold3d as m3
from shapely.geometry import Polygon, MultiPolygon, Point, LineString
from shapely.ops import unary_union
from shapely import affinity
from geo import circ, rect, rrect, poly, arc_sector, clean, Part, teardrop_prism

# ============================================================== PARAMETRI
# --- strati lungo y (lato sinistro; il destro e' lo specchio in y)
IN = 7.0                    # meta' spazio interno (14 mm: ci passa la cella da 12)
T_PL = 4.0                  # piastra motore
Y_PL_I, Y_PL_O = IN, IN + T_PL          # 7, 11
Y_ARM0, Y_ARM1 = Y_PL_O + 0.5, Y_PL_O + 3.5   # braccio manovella 11.5..14.5
Y_LOCK1 = Y_ARM1 + 3.3                  # disco di blocco e perno fino a 17.8
Y_CR0, Y_CR1 = 15.0, 18.0               # croce di Malta
Y_CAM0 = 12.0                           # camma dello zero sotto la croce (12..15)
Y_WB0, Y_WB1 = Y_CR1, Y_CR1 + 2.0       # dorso della ruota 18..20
H_DIV = 11.6                            # profondita' scomparti
Y_WF = Y_WB1 + H_DIV                    # fronte ruota 31.6
G_LID = 1.0
Y_SK_O = Y_WF + G_LID                   # faccia esterna della pelle 32.4
T_SK = 2.5
Y_SK_I = Y_SK_O - T_SK                  # 29.9
Y_RING0 = Y_CR1 + 1.2                   # l'anello parte 1.2 sopra la croce
T_LID = 2.0
Y_LID1 = Y_SK_O + T_LID                 # 34.4

# --- ruota e croce (piano x-z)
XA, ZA = 0.0, 114.0                     # asse ruote (le due ruote sono coassiali)
N = 15
PASSO = 360.0 / N                       # 24 gradi
R_WHEEL = 47.0
R_RING_I, R_RING_O = 47.5, 49.5
R_HUB, R_INRING = 6.0, 23.0
T_DIV = 1.2
EXIT_DEG = 25.0                         # centro del varco, gradi davanti al punto piu' basso
VARCO = 22.2                            # ampiezza del varco (gradi)
ROD_D_PRESS, ROD_D_FREE = 2.8, 3.0          # foro pilota: si ripassa con la punta da 3.2 (ruota e croce)      # barretta DVD d3

C_GEN = 52.0                            # interasse croce-manovella
R_CRANK = C_GEN * math.sin(math.pi / N) # 10.81
PIN_D = 4.2
SLOT_W = 4.7
R_CROSS = math.sqrt(C_GEN ** 2 - R_CRANK ** 2) + 0.15   # 51.0
R_LOCK = 8.0
G_LOCK = 0.4
CRANK_ANG = {+1: 45.0, -1: 135.0}       # sinistra: in alto davanti; destra: in alto dietro

# --- motori 28BYJ-48
MOT_D, MOT_L = 28.0, 19.0
MOT_OFF = 8.0                           # albero a 8 mm dal centro del corpo
MOT_EAR = 35.0                          # interasse alette
SHAFT_FLAT, SHAFT_D = 3.15, 5.2               # tarare col pezzo di prova T0         # foro a doppia D della manovella

# --- profilo del corpo (piano x-z)
X_BACK, X_BAYF, X_FRONT = -72.0, -58.0, 58.0   # retro fiancate, inizio vano, fronte
Z_BOT, Z_TOP = 12.0, 168.0
X_NICHE, Z_NICHE = 5.0, 62.0            # nicchia del bicchierino: x > 5, z < 62

# --- vaschetta pesata e dintorni (v2.1b: perno avanti, coda zavorrata, aperta davanti)
ROD_T = (18.0, 50.5)                    # perno della vaschetta (x, z)
TRAY_Z0 = 49.0                          # fondo della vaschetta (sotto), in piano
TRAY_T = 1.6
TRAY_H = 6.0                            # bordo a 55 (dietro)
SIDE_H = 9.0                            # sponde laterali piu' alte davanti (da x = SIDE_X0)
SIDE_X0 = 14.0
TRAY_X0, TRAY_X1 = 8.0, 42.0
TRAY_WY = 34.0                          # meta' larghezza (interno 32.4: copre gli scomparti fino a 31.6)
LIP_H = 0.0                             # davanti aperto (le prove con bordino trattengono le pillole a 45 gradi)
REST_ANG = 10.0                         # a riposo il davanti sta su di 10 gradi (appoggiata sul fermo)
TILT = 45.0                             # versa a 45 gradi in avanti
TAIL_X0 = -6.0
BALLAST = (-5.0, 7.0, 5.2, 10.0)        # tasca della zavorra: x0, x1, meta' larghezza, profondita' (9 pezzi di barretta d3 x 12 = 6 g)
TAIL_W = 6.3                            # meta' larghezza della coda (dietro i bracci della forcella)
CELL_L, CELL_W, CELL_H = 47.0, 12.0, 6.0       # cella 100 g (MISURARE quella arrivata)
CELL_X0 = -38.0                                # estremo fisso
CELL_Z0 = 30.0
CELL_FIX = 16.0                                # lunghezza del tratto bloccato
CELL_HOLES_FIX = (CELL_X0 + 4.0, CELL_X0 + 12.0)
CELL_HOLES_FREE = (CELL_X0 + CELL_L - 12.0, CELL_X0 + CELL_L - 4.0)
STOP_GAP = 0.4                                 # fermi di sovraccarico

CUP_R, CUP_H, CUP_T = 12.0, 20.0, 2.0          # CUP_R = raggio degli angoli
CUP_X0, CUP_X1, CUP_Y = 11.0, 59.0, 36.5        # bicchierino rettangolare arrotondato
CUP_X = (CUP_X0 + CUP_X1) / 2

# --- servo SG90 (camera destra)
SERVO_L, SERVO_W = 22.6, 12.2
SERVO_SHAFT = (-9.0, 42.5)                     # albero (x, z)
SERVO_SHAFT_FROM_END = 5.9
SERVO_EARS = 27.6
HORN_L = 24.0                                  # leva stampata (pezzo 24) avvitata sulla squadretta

# --- piede
FOOT_X0, FOOT_X1, FOOT_Y = -78.0, 70.0, 60.0
FOOT_H = 12.0
STEEL = (76.6, 104.6, 6.3)                     # piastra d'acciaio 76 x 104 x 6, girata
STEEL_X = 28.0                                 # centro in x (sotto il bicchierino)

# --- viteria
M3_PASS, M3_TAP, M2_TAP = 3.4, 2.7, 2.0
NUT_F, NUT_D = 5.8, 2.6

# ============================================================== utilita' geometriche
def P(ang_deg, r, cx=XA, cz=ZA):
    a = math.radians(ang_deg)
    return (cx + r * math.cos(a), cz + r * math.sin(a))


def exit_polar():
    """angolo polare (da +x, antiorario) del centro del varco"""
    return -90.0 + EXIT_DEG


def crank_c(side):
    return P(CRANK_ANG[side], C_GEN)


def motor_c(side):
    """centro del corpo motore: 8 mm dall'albero verso l'asse ruote"""
    cx, cz = crank_c(side)
    d = np.array([XA - cx, ZA - cz]); d /= np.linalg.norm(d)
    return (cx + MOT_OFF * d[0], cz + MOT_OFF * d[1])


def motor_ears(side):
    mx, mz = motor_c(side)
    cx, cz = crank_c(side)
    d = np.array([mx - cx, mz - cz]); d /= np.linalg.norm(d)
    e = np.array([-d[1], d[0]])
    return [(mx + s * MOT_EAR / 2 * e[0], mz + s * MOT_EAR / 2 * e[1]) for s in (-1, 1)]


def motor_shape(side):
    """sagoma del corpo motore nel piano x-z (cilindro + scatoletta dei fili verso l'asse)"""
    mx, mz = motor_c(side)
    cx, cz = crank_c(side)
    d = np.array([mx - cx, mz - cz]); d /= np.linalg.norm(d)
    e = np.array([-d[1], d[0]])
    body = circ(mx, mz, MOT_D / 2)
    # scatoletta: larga 17.5, sporge fino a 17 mm dal centro, dal lato opposto all'albero
    pts = []
    for s, t in [(-8.75, 0), (8.75, 0), (8.75, 17.0), (-8.75, 17.0)]:
        pts.append((mx + s * e[0] + t * d[0], mz + s * e[1] + t * d[1]))
    return unary_union([body, poly(pts)])


TCRT = (10.4, 6.0, 7.0)              # tasca del TCRT5000 (lungo, largo) e altezza del sensore
TCRT_R = 11.0                         # distanza dal centro della manovella


def tcrt_pos(side):
    cx, cz = crank_c(side)
    a = CRANK_ANG[side]               # direzione opposta all'asse: dove sta il braccio in sosta
    return (cx + TCRT_R * math.cos(math.radians(a)), cz + TCRT_R * math.sin(math.radians(a))), a


def tcrt_pocket(side):
    (x, z), a = tcrt_pos(side)
    g = rect(-TCRT[0] / 2, TCRT[0] / 2, -TCRT[1] / 2, TCRT[1] / 2)
    g = affinity.rotate(g, a + 90, origin=(0, 0))       # lato lungo perpendicolare al raggio
    return affinity.translate(g, x, z)


def hexagon(x, z, flats):
    r = flats / math.sqrt(3)
    return poly([(x + r * math.cos(math.radians(30 + 60 * k)), z + r * math.sin(math.radians(30 + 60 * k))) for k in range(6)])


def body_outline():
    """profilo laterale della S-pill (fiancate), con la nicchia del bicchierino"""
    b = rrect(X_BACK, X_FRONT, Z_BOT - 8, Z_TOP, 8.0)          # angoli alti arrotondati
    b = b.intersection(rect(X_BACK, X_FRONT, Z_BOT, Z_TOP))      # base dritta
    niche = rrect(X_NICHE, X_FRONT + 10, Z_BOT - 10, Z_NICHE, 3.0)
    return clean(b.difference(niche))


def plate_outline():
    return clean(body_outline().intersection(rect(X_BAYF, X_FRONT, Z_BOT, Z_TOP)))


# --- colonnine piastra-fiancata (dado in cima alla colonnina) e blocchi per viti orizzontali
COLS = [(-54, 30), (-54, 160), (-20, 18), (0, 18), (45, 72), (-54, 92)]
Y_SCR = 20.5                 # y delle viti dei pannelli, del tetto e del piede
COL_R = 4.6
# blocchi (x0, x1, z0, z1) con fori a goccia: ('z', x, z_da, z_a) o ('x', z, x_da, x_a)
BLOCKS = [
    ((-72, -61, 12, 28), [('z', -66.5, 12, 21), ('x', 24, -72, -63)]),        # dietro in basso
    ((-47, -37, 12, 22), [('z', -42, 12, 21)]),                               # piede
    ((-72, -62, 146, 168), [('x', 155, -72, -63), ('z', -67, 160, 168)]),     # dietro in alto
    ((50, 58, 62, 74), [('x', 68, 49, 58)]),                                  # davanti in basso
    ((51, 58, 158, 168), [('z', 54.5, 160, 168)]),                            # davanti in alto
]

# ============================================================== CROCE DI MALTA (2D)
def cross_shape(side):
    """croce nella posizione di riposo (riferimento d'assieme, piano x-z)"""
    ca = CRANK_ANG[side]
    g = circ(XA, ZA, R_CROSS, 240)
    cut = []
    for k in range(N):
        a = ca + PASSO / 2 + k * PASSO
        # fessura: dal bordo fino a C - r - 0.8, larga SLOT_W, fondo tondo
        r_end = C_GEN - R_CRANK - 0.8
        p0 = P(a, r_end); p1 = P(a, R_CROSS + 2)
        cut.append(LineString([p0, p1]).buffer(SLOT_W / 2, cap_style=1, resolution=12))
        # archi concavi del blocco, centrati dove sta la manovella in sosta
        cut.append(circ(*P(a + PASSO / 2, C_GEN), R_LOCK + G_LOCK, 120))
    g = g.difference(unary_union(cut))
    g = g.difference(circ(XA, ZA, ROD_D_FREE / 2, 24))
    # fori per i perni di filamento (1.75) verso la ruota: 90, 200, 330 gradi a raggio 30
    for a in PIN_ANGS:
        g = g.difference(circ(*P(a, 30.0), 0.95, 16))
    return clean(g)


PIN_ANGS = (90.0, 200.0, 330.0)
CAM_R0, CAM_R1 = 18.0, 22.0
CAM_NOTCH_ANG, CAM_NOTCH_W = 90.0, 8.0   # tacca dello zero in alto (sotto il microinterruttore)


def cam_shape():
    ring = circ(XA, ZA, CAM_R1, 160).difference(circ(XA, ZA, CAM_R0, 160))
    notch = arc_sector(XA, ZA, 0, CAM_R1 + 2, CAM_NOTCH_ANG - CAM_NOTCH_W / 2, CAM_NOTCH_ANG + CAM_NOTCH_W / 2)
    return clean(ring.difference(notch))


def geneva_angle(beta_deg):
    """th(beta) = atan2(r sin b, C - r cos b); beta e' l'angolo del perno attorno alla manovella
    misurato dalla congiungente manovella->asse. None se il perno e' fuori dalla fessura."""
    b = math.radians(beta_deg)
    if abs(beta_deg) > 90 - 180 / N + 1e-9:
        return None
    return math.degrees(math.atan2(R_CRANK * math.sin(b), C_GEN - R_CRANK * math.cos(b)))


def geneva_state(phi, sgn):
    """phi: rotazione della manovella (gradi) a partire dalla sosta (perno opposto all'asse).
    sgn=+1 antiorario nel piano x-z, -1 orario. Ritorna (beta, rotazione della croce in gradi)."""
    beta = ((180.0 + sgn * phi + 180.0) % 360.0) - 180.0
    th = geneva_angle(beta)
    lim = 90 - 180 / N
    if sgn > 0:
        if th is not None:
            return beta, -th - PASSO / 2
        return beta, (0.0 if phi < 180 else -PASSO)
    else:
        if th is not None:
            return beta, PASSO / 2 - th
        return beta, (0.0 if phi < 180 else PASSO)


def crank_lock_shape(side, rel_clear=0.5):
    """disco di blocco con lo scarico, calcolato spazzando la croce nel riferimento della manovella
    (perno opposto all'asse), nei due versi di rotazione"""
    cx, cz = crank_c(side)
    ca = CRANK_ANG[side]
    b2a = ca + 180.0
    disc = circ(cx, cz, R_LOCK, 120)
    cr = cross_shape(side)
    near = circ(cx, cz, R_LOCK + 3)
    swept = []
    for sgn in (1, -1):
        for phi in np.arange(0.0, 360.0, 1.0):
            beta, rho = geneva_state(phi, sgn)
            if abs(beta) > 90 - 180 / N + 2:
                continue
            cr_rot = affinity.rotate(cr, rho, origin=(XA, ZA))
            rel = affinity.rotate(cr_rot, -sgn * phi, origin=(cx, cz))
            swept.append(rel.intersection(near))
    sw = unary_union(swept).buffer(rel_clear)
    lock = disc.difference(sw)
    if isinstance(lock, MultiPolygon):
        lock = max(lock.geoms, key=lambda q: q.area)
    return clean(lock), (cx, cz), b2a


# ============================================================== PEZZI
def side_name(s):
    return "sx" if s > 0 else "dx"


def p_plate(side):
    cx, cz = crank_c(side)
    g = plate_outline()
    holes = [circ(XA, ZA, ROD_D_PRESS / 2, 24),                # asse ruota (a pressione)
             circ(cx, cz, 5.2, 40)]                            # mozzo dell'albero
    holes.append(motor_shape(-side).buffer(0.8))               # passa il corpo dell'altro motore
    for ex, ez in motor_ears(side):
        holes.append(circ(ex, ez, M3_PASS / 2, 24))
    for (x, z) in COLS:
        holes.append(circ(x, z, M3_PASS / 2, 24))
    # microinterruttore dello zero (tasca passante)
    holes.append(rect(-6.6, 6.6, ZA + 20 - 3.1, ZA + 20 + 3.1))
    # sensore ottico della manovella (TCRT5000 nudo, 10.2 x 5.8): vede passare il braccio una volta per giro
    holes.append(tcrt_pocket(side))
    # finestra per l'OLED davanti (scheda 27 x 27) e intaglio del pulsante sul tetto
    holes.append(rect(52.0, X_FRONT + 5, 84, 116))
    holes.append(rrect(-9.0, 9.0, 140.0, Z_TOP + 5, 2.0))
    # passaggi fili
    for (x, z) in [(-40, 40), (-40, 130), (20, 80)]:
        holes.append(circ(x, z, 4.0, 32))
    if side < 0:
        # intaglio per il servo, aperto verso la nicchia
        sx = SERVO_SHAFT[0] + SERVO_SHAFT_FROM_END - SERVO_L / 2   # centro della cassa
        holes.append(rect(sx - SERVO_L / 2 - 0.2, sx + SERVO_L / 2 + 0.2, SERVO_SHAFT[1] - SERVO_W / 2 - 0.4,
                          SERVO_SHAFT[1] + SERVO_W / 2 + 0.4))
    g = clean(g.difference(unary_union(holes)))
    if side < 0:
        sx = SERVO_SHAFT[0] + SERVO_SHAFT_FROM_END - SERVO_L / 2
        for s in (-1, 1):
            g = g.difference(circ(sx + s * SERVO_EARS / 2, SERVO_SHAFT[1], M2_TAP / 2, 16))
    turret = circ(XA, ZA, 5.0, 48).difference(circ(XA, ZA, ROD_D_PRESS / 2, 24))
    off = side * Y_PL_O
    layers = [(0, T_PL, g), (T_PL, T_PL + 5.0, turret)]
    return Part(f"02{'a' if side > 0 else 'b'}", f"piastra_motore_{side_name(side)}", 'xz', -side, off, layers,
                note="stampare con la faccia esterna (verso la ruota) sul piatto")


def corridor():
    """corridoio di caduta delle pillole: dal varco fino alla nicchia (piano x-z)"""
    ea = exit_polar()
    sec = arc_sector(XA, ZA, R_RING_I - 0.5, 75.0, ea - VARCO / 2, ea + VARCO / 2)
    xs = [XA + R_RING_I * math.cos(math.radians(ea + d)) for d in (-VARCO / 2, VARCO / 2)]
    strip = rect(min(xs), max(xs), Z_NICHE - 6.0, ZA - 30.0)
    return clean(unary_union([sec, strip]).intersection(rect(-100, 100, 0, ZA - 20.0)))


def p_side(side):
    """fiancata: pelle + anello + pareti + colonnine + blocchi"""
    out = body_outline()
    pivot = P(135.0, 52.5)
    mag = P(-20.0, 51.5)
    skin = out.difference(circ(XA, ZA, R_RING_I, 240))
    skin = skin.difference(circ(*pivot, M3_TAP / 2, 20))
    # parete perimetrale (2 mm), aperta dietro (vano elettronica chiuso dal pannello)
    wall = out.difference(out.buffer(-2.0, join_style=2))
    wall = wall.difference(rect(X_BACK - 1, X_BACK + 2.01, Z_BOT + 2, Z_TOP - 2))
    # anello con varco
    ring = circ(XA, ZA, R_RING_O, 240).difference(circ(XA, ZA, R_RING_I, 240))
    ea = exit_polar()
    ring = ring.difference(arc_sector(XA, ZA, 0, R_RING_O + 3, ea - VARCO / 2, ea + VARCO / 2))
    # colonnine con dado in cima (lato piastra)
    cols = unary_union([circ(x, z, COL_R, 40) for (x, z) in COLS])
    col_holes = unary_union([circ(x, z, M3_PASS / 2, 20) for (x, z) in COLS])
    nuts = unary_union([hexagon(x, z, NUT_F) for (x, z) in COLS])
    blocks = unary_union([rect(*b[0][:2], *b[0][2:]) for b in BLOCKS]).intersection(out)
    piv_col = circ(*pivot, 4.0, 32).difference(circ(*pivot, M3_TAP / 2, 20))
    # finestra per l'OLED: le pareti si abbassano vicino alla piastra (vedi strati)
    oled_cut = rect(52.0, X_FRONT + 5, 84, 116)
    h_all = Y_SK_I - Y_PL_O                  # 18.9
    h_ring = Y_SK_I - Y_RING0                # 11.6
    w0 = T_SK
    full = unary_union([wall, cols, blocks]).difference(col_holes)
    cor = corridor()
    skin = skin.difference(cor)
    upper = unary_union([full, ring, piv_col]).difference(cor)  # vicino alla pelle
    # strati: pelle; parte alta (anello+colonnina coperchio); parte bassa (senza anello)
    w_r = w0 + h_ring
    w_oled = Y_SK_O - (IN + T_PL + 4.0)      # sotto y=15 niente parete davanti all'OLED
    lay = [(0, T_SK, skin),
           (w0, w_r, upper),
           (w_r, w_oled, full),
           (w_oled, w0 + h_all - NUT_D, full.difference(oled_cut)),
           (w0 + h_all - NUT_D, w0 + h_all, full.difference(oled_cut).difference(nuts))]
    off = side * Y_SK_O

    def subs(part):
        out_s = []
        # tasca della calamita sulla faccia esterna (lato piatto): ponte di 6.3 mm
        mx, mz = mag
        uu = mx * part.mu[0]; vv = mz * part.mu[1]
        out_s.append(m3.Manifold.cylinder(2.0, 3.15, 3.15, 32).translate([uu, vv, 0]))
        # fori a goccia nei blocchi
        for b in BLOCKS:
            for h in b[1]:
                if h[0] == 'z':     # foro lungo z d'assieme = lungo v locale
                    _, x, z0, z1 = h
                    out_s.append(teardrop_prism(x * part.mu[0], Y_SK_O - Y_SCR, M3_TAP / 2, 'v', z0 - 0.01, z1, 0))
                else:               # foro lungo x d'assieme = lungo u locale (u = mu0 * x)
                    _, z, x0, x1 = h
                    a0, a1 = sorted([x0 * part.mu[0], x1 * part.mu[0]])
                    out_s.append(teardrop_prism(z, Y_SK_O - Y_SCR, M3_TAP / 2, 'u', a0 - 0.01, a1 + 0.01, 0))
        return out_s

    return Part(f"04{'a' if side > 0 else 'b'}", f"fiancata_{side_name(side)}", 'xz', -side, off, lay,
                extra_sub=subs, note="pelle sul piatto, tutto il resto cresce in verticale")


def p_wheel(side):
    ea = exit_polar()
    disc = circ(XA, ZA, R_WHEEL, 240).difference(circ(XA, ZA, ROD_D_FREE / 2, 24))
    for a in PIN_ANGS:
        disc = disc.difference(circ(*P(a, 30.0), 0.95, 16))
    divs = []
    for k in range(N):
        a = ea + PASSO / 2 + k * PASSO
        divs.append(LineString([P(a, R_INRING - 0.5), P(a, R_WHEEL)]).buffer(T_DIV / 2, cap_style=2))
    inner = circ(XA, ZA, R_INRING, 160).difference(circ(XA, ZA, R_INRING - 1.6, 160))
    hub = circ(XA, ZA, R_HUB, 48).difference(circ(XA, ZA, ROD_D_FREE / 2, 24))
    closed = arc_sector(XA, ZA, R_INRING - 0.5, R_WHEEL, ea - PASSO / 2, ea + PASSO / 2)   # scomparto 0 pieno
    top = unary_union(divs + [inner, hub, closed]).intersection(circ(XA, ZA, R_WHEEL, 240))
    top = top.difference(circ(XA, ZA, ROD_D_FREE / 2, 24))
    off = side * Y_WB0
    lay = [(0, Y_WB1 - Y_WB0, disc), (Y_WB1 - Y_WB0, Y_WF - Y_WB0, top)]
    return Part(f"06{'a' if side > 0 else 'b'}", f"ruota_{side_name(side)}", 'xz', side, off, lay, mat="PETG o PLA",
                note="dorso sul piatto; lo scomparto pieno e' lo 0 (riposo)")


def p_cross(side):
    cr = cross_shape(side)
    hub = circ(XA, ZA, 4.5, 40).difference(circ(XA, ZA, ROD_D_FREE / 2, 24))
    cam = unary_union([cam_shape(), hub])
    off = side * Y_CR1     # faccia verso la ruota sul piatto; camma e mozzo crescono verso la piastra
    y_hub = Y_PL_O + 0.5
    lay = [(0, Y_CR1 - Y_CR0, cr), (Y_CR1 - Y_CR0, Y_CR1 - Y_CAM0, cam), (Y_CR1 - Y_CAM0, Y_CR1 - y_hub, hub)]
    return Part(f"18{'a' if side > 0 else 'b'}", f"croce_malta_{side_name(side)}", 'xz', -side, off, lay, mat="PETG",
                note="faccia verso la ruota sul piatto, camma dello zero in alto")


def p_crank(side):
    lock, (cx, cz), b2a = crank_lock_shape(side)
    # perno: sul lato della manovella che entra nella fessura; in sosta il perno sta dal lato opposto all'asse
    pin_c = P(b2a + 180.0, R_CRANK, cx, cz)
    arm = unary_union([circ(cx, cz, 6.5, 48),
                       LineString([(cx, cz), pin_c]).buffer(4.5, cap_style=1, resolution=16)])
    ddhole = circ(cx, cz, SHAFT_D / 2, 32)
    # doppia D: piatti a +-1.55 perpendicolari a una direzione qualunque (qui verticale)
    ddhole = ddhole.intersection(rect(cx - SHAFT_FLAT / 2, cx + SHAFT_FLAT / 2, cz - 5, cz + 5))
    arm = arm.difference(ddhole)
    top = unary_union([lock, circ(cx, cz, 6.5, 48), circ(*pin_c, PIN_D / 2, 32)]).difference(ddhole)
    off = side * Y_ARM0
    lay = [(0, Y_ARM1 - Y_ARM0, arm), (Y_ARM1 - Y_ARM0, Y_LOCK1 - Y_ARM0, top)]
    return Part(f"19{'a' if side > 0 else 'b'}", f"manovella_{side_name(side)}", 'xz', side, off, lay, mat="PETG",
                note="braccio sul piatto; perno e disco di blocco sopra")


def p_lid(side):
    d = circ(XA, ZA, 55.0, 240)
    tab = rrect(52, 61, ZA + 4, ZA + 16, 3)
    g = unary_union([d, tab])
    pivot = P(135.0, 52.5)
    g = g.difference(circ(*pivot, M3_PASS / 2, 24))
    mag = P(-20.0, 51.5)
    off = side * Y_LID1
    lay = [(0, T_LID - 1.0, g), (T_LID - 1.0, T_LID, g.difference(circ(*mag, 3.15, 32)))]
    return Part(f"07{'a' if side > 0 else 'b'}", f"coperchio_oblo_{side_name(side)}", 'xz', -side, off, lay,
                mat="PETG trasparente se c'e'", note="gira sulla vite M3 in alto dietro, si chiude con la calamita")


def p_foot():
    g = rrect(FOOT_X0, FOOT_X1, -FOOT_Y, FOOT_Y, 10)
    steel = rect(STEEL_X - STEEL[0] / 2, STEEL_X + STEEL[0] / 2, -STEEL[1] / 2, STEEL[1] / 2)
    holes = []
    # viti dal basso: blocchi delle fiancate e blocchetto della cella
    ys = [side * Y_SCR for side in (1, -1)]
    for b in BLOCKS:
        for h in b[1]:
            if h[0] == 'z' and h[2] == 12:
                for y in ys:
                    holes.append((h[1], y))
    for x in BLOCK15_FOOT_SCREWS:
        holes.append((x, 0.0))
    pocket_feet = [(FOOT_X0 + 8, s * (FOOT_Y - 7)) for s in (1, -1)] + [(FOOT_X1 - 8, s * (FOOT_Y - 7)) for s in (1, -1)]
    top = g
    # segno del bicchierino sul piano (scanalatura larga 2, profonda 0.6)
    groove = rrect(CUP_X0 - 3, CUP_X1 + 3, -CUP_Y - 3, CUP_Y + 3, CUP_R + 3).difference(
        rrect(CUP_X0 - 1, CUP_X1 + 1, -CUP_Y - 1, CUP_Y + 1, CUP_R + 1))
    holes_g = unary_union([circ(x, y, M3_PASS / 2, 20) for x, y in holes])
    cbore = unary_union([circ(x, y, 3.3, 24) for x, y in holes])
    feet = unary_union([circ(x, y, 5.2, 32) for x, y in pocket_feet])
    # stampato capovolto: w=0 e' la faccia di sopra (z=12)
    hall = unary_union([rect(CUP_X0 + 10 - 2.3, CUP_X0 + 10 + 2.3, -1.8, 1.8),           # A3144 / 49E sdraiato
                        rect(X_NICHE - 12, CUP_X0 + 8, -1.5, 1.5)])                            # canalino dei fili fino al corpo
    lay = [(0, 0.6, top.difference(groove).difference(holes_g).difference(hall)),
           (0.6, 1.8, top.difference(holes_g).difference(hall)),
           (1.8, FOOT_H - STEEL[2], top.difference(holes_g)),
           (FOOT_H - STEEL[2], FOOT_H - 3.0, top.difference(steel).difference(holes_g)),
           (FOOT_H - 3.0, FOOT_H - 1.0, top.difference(steel).difference(cbore)),
           (FOOT_H - 1.0, FOOT_H, top.difference(steel).difference(cbore).difference(feet))]
    return Part("01", "piede", 'xy', -1, FOOT_H, lay, note="si stampa capovolto; la piastra d'acciaio entra da sotto")


BLOCK15_FOOT_SCREWS = (-46.0, -28.0)


def p_block15():
    """blocchetto della cella: base sul piede, appoggio dell'estremo fisso, fermi di sovraccarico.
    Stampato sdraiato: profilo nel piano x-z, spesso 12 mm in y."""
    x_free0 = CELL_X0 + CELL_L - 16.0
    base = rect(-50, 2, Z_BOT, Z_BOT + 4)
    supp = rect(-48, CELL_X0 + CELL_FIX, Z_BOT, CELL_Z0)
    col = rect(-50, -44, Z_BOT, 43.5)
    arm = rect(-50, -1.0, 39.5, 43.5)
    low_stop = rect(-6, -1.5, Z_BOT, CELL_Z0 - STOP_GAP)
    g = clean(unary_union([base, supp, col, arm, low_stop]))
    g2 = clean(unary_union([base, supp, low_stop]))
    off = 6.0
    # il braccio del fermo alto sta solo da y=+0.5 a +6: dall'altra parte passa la leva del servo
    lay = [(0, 5.5, g), (5.5, 12.0, g2)]

    def subs(part):
        s = []
        # viti della cella (verticali in assieme = lungo v locale), autofilettanti
        for x in CELL_HOLES_FIX:
            s.append(teardrop_prism(x * part.mu[0], 6.0, M3_TAP / 2, 'v', CELL_Z0 - 10, CELL_Z0 + 0.01, 0))
        # viti dal piede
        for x in BLOCK15_FOOT_SCREWS:
            s.append(teardrop_prism(x * part.mu[0], 6.0, M3_TAP / 2, 'v', Z_BOT - 0.01, Z_BOT + 9, 0))
        # fermo alto regolabile: vite M3 che scende fino a 0.4 dalla forcella
        s.append(teardrop_prism(-3.0 * part.mu[0], 2.75, M3_TAP / 2, 'v', 39.4, 43.51, 0))
        return s

    return Part("15", "blocchetto_cella", 'xz', -1, off, lay, extra_sub=subs,
                note="stampato sdraiato (fianco sul piatto); fermo basso fisso a 0.4, fermo alto con vite M3")


FORK_ARM_Y0, FORK_ARM_Y1 = 5.2, 6.6
FORK_Z0 = CELL_Z0 + CELL_H          # 36
ARM_X = (ROD_T[0] - 4.0, ROD_T[0] + 4.0)
POST = (3.0, 7.0, 0.5, 4.5)         # fermo di riposo della coda: x0, x1, y0, y1


def rot_xz(pt, ang, c=None):
    """ruota (x, z) di ang gradi (antiorario, cioe' davanti in su) attorno a c"""
    c = c or ROD_T
    a = math.radians(ang)
    dx, dz = pt[0] - c[0], pt[1] - c[1]
    return (c[0] + dx * math.cos(a) - dz * math.sin(a), c[1] + dx * math.sin(a) + dz * math.cos(a))


def post_top():
    """quota del fermo: tocca la coda quando la vaschetta e' a +REST_ANG (davanti su)"""
    zs = [rot_xz((x, TRAY_Z0), REST_ANG)[1] for x in (POST[0], POST[1])]
    return min(zs)


def p_fork():
    base = unary_union([rect(-4.0, 9.0, -6.0, 6.0)] +
                       [rect(8.0, ARM_X[1], s * FORK_ARM_Y0, s * FORK_ARM_Y1) for s in (1, -1)] +
                       [rect(8.0, 10.0, -FORK_ARM_Y1, FORK_ARM_Y1)])
    holes = unary_union([circ(x, 0, M3_PASS / 2, 20) for x in CELL_HOLES_FREE])
    base = base.difference(holes)
    arms = unary_union([rect(ARM_X[0], ARM_X[1], s * FORK_ARM_Y0, s * FORK_ARM_Y1) for s in (1, -1)])
    post = rect(POST[0], POST[1], POST[2], POST[3])
    rz = ROD_T[1]
    pt = post_top() - 0.02
    lay = [(0, 2.0, base), (2.0, pt - FORK_Z0, unary_union([arms, post])), (pt - FORK_Z0, rz + 3.0 - FORK_Z0, arms)]

    def subs(part):
        rx = ROD_T[0]
        return [teardrop_prism(rx, rz - FORK_Z0, 1.45, 'v', -FORK_ARM_Y1 - 0.1, FORK_ARM_Y1 + 0.1, 0)]

    return Part("16", "forcella", 'xy', 1, FORK_Z0, lay, extra_sub=subs,
                note="base sul piatto; bracci del perno e fermo di riposo della coda")


EAR_Y0, EAR_Y1 = 3.4, 4.9
SLOT = (ROD_T[0] - 7.5, ROD_T[0] + 7.5)   # finestra nel fondo per i bracci della forcella (x)
FENCE_Y = (FORK_ARM_Y1 + 0.35, FORK_ARM_Y1 + 1.95)


def tray_outline():
    return rect(TRAY_X0, TRAY_X1, -TRAY_WY, TRAY_WY)


def p_tray():
    o = tray_outline()
    inner = rect(TRAY_X0 + TRAY_T, TRAY_X1 + 5, -TRAY_WY + TRAY_T, TRAY_WY - TRAY_T)
    slot = unary_union([rect(SLOT[0], SLOT[1], s * (EAR_Y1 + 0.05), s * (FENCE_Y[0] - 0.05)) for s in (1, -1)])
    fence = unary_union([rect(SLOT[0] - 1.6, SLOT[1] + 1.6, s * FENCE_Y[0], s * FENCE_Y[1]) for s in (1, -1)]
                        + [rect(SLOT[1], SLOT[1] + 1.6, s * EAR_Y1, s * FENCE_Y[1]) for s in (1, -1)]
                        + [rect(SLOT[0] - 1.6, SLOT[0], s * EAR_Y1, s * FENCE_Y[1]) for s in (1, -1)])
    ears = unary_union([rect(ROD_T[0] - 5.0, ROD_T[0] + 5.0, s * EAR_Y0, s * EAR_Y1) for s in (1, -1)])
    tail = rect(TAIL_X0, TRAY_X0 + 0.5, -TAIL_W, TAIL_W)
    bx0, bx1, bw, bd = BALLAST
    pocket = rect(bx0, bx1, -bw, bw)
    floor = unary_union([o, tail]).difference(slot)
    walls = o.difference(inner)
    hi = unary_union([walls, ears, fence]).difference(slot)
    tail_h = bd + 1.2
    ear_top = ROD_T[1] + 3.0 - TRAY_Z0
    ramp = []
    nst = 5
    for i in range(nst):
        h0 = TRAY_T + LIP_H * i / nst; h1 = TRAY_T + LIP_H * (i + 1) / nst
        wdt = LIP_H * (nst - i) / nst + 0.6           # piu' largo in basso: rampa a 45 gradi verso l'interno
        ramp.append((h0, h1, rect(TRAY_X1 - wdt, TRAY_X1, -TRAY_WY + TRAY_T - 0.01, TRAY_WY - TRAY_T + 0.01)))
    lay = [(0, TRAY_T, floor)]
    for h0, h1, rg in ramp:
        lay.append((h0, h1, unary_union([hi, tail.difference(pocket), rg])))
    sides_hi = unary_union([rect(SIDE_X0, TRAY_X1, s * (TRAY_WY - TRAY_T), s * TRAY_WY) for s in (1, -1)])
    lay += [(TRAY_T + LIP_H, TRAY_H, unary_union([hi, tail.difference(pocket)])),
            (TRAY_H, SIDE_H, sides_hi),
           (TRAY_H, tail_h, unary_union([ears, tail.difference(pocket)])),
           (tail_h, ear_top, ears)]
    lay = [(a, b, g) for a, b, g in lay if b > a]
    # la tasca parte da 1.2 sopra il fondo
    lay[0] = (0, TRAY_T, floor)

    def subs(part):
        rx, rz = ROD_T
        return [teardrop_prism(rx, rz - TRAY_Z0, 1.65, 'v', -EAR_Y1 - 0.1, EAR_Y1 + 0.1, 0)]

    return Part("14", "vaschetta_pesata", 'xy', 1, TRAY_Z0, lay, extra_sub=subs, mat="PETG o PLA",
                note="fondo sul piatto; zavorra di circa 6 g nella coda (pezzi di barretta DVD)")


def p_cup():
    g = rrect(CUP_X0, CUP_X1, -CUP_Y, CUP_Y, CUP_R)
    ring = g.difference(rrect(CUP_X0 + CUP_T, CUP_X1 - CUP_T, -CUP_Y + CUP_T, CUP_Y - CUP_T, CUP_R - CUP_T))
    grip = rrect(CUP_X1 - 1, CUP_X1 + 8, -10, 10, 3).difference(g)
    grip = unary_union([grip, rrect(CUP_X1 - 4, CUP_X1 + 8, -10, 10, 3)]).difference(
        rrect(CUP_X0 + CUP_T, CUP_X1 - CUP_T, -CUP_Y + CUP_T, CUP_Y - CUP_T, CUP_R - CUP_T))
    mag = circ(CUP_X0 + 10.0, 0, 3.15, 32)          # calamita 6 x 2 vicino al bordo dietro, sopra il sensore Hall
    lay = [(0, 2.0, unary_union([g, grip]).difference(mag)), (2.0, CUP_T + 1.0, unary_union([g, grip])),
           (CUP_T + 1.0, 6, unary_union([ring, grip, rrect(CUP_X0 + 5, CUP_X0 + 15, -5, 5, 2)])), (6, CUP_H, ring)]
    return Part("17", "bicchierino", 'xy', 1, Z_BOT, lay,
                note="vaschetta-bicchiere 68 x 48 x 20 con presa davanti; colore scuro se le pillole sono chiare")


def p_lever():
    """leva del servo: si avvita sulla squadretta a un braccio dell'SG90 (2 viti M2 nei fori della squadretta)"""
    L = HORN_L
    g = unary_union([circ(0, 0, 4.5, 40), rect(0, L, -3.0, 3.0), circ(L, 0, 3.0, 32)])
    g = g.difference(circ(0, 0, 2.6, 24))                      # passa la vite centrale del servo
    for x in (7.0, 10.0):
        g = g.difference(circ(x, 0, 0.9, 16))
    lay = [(0, 1.5, g)]
    return Part("24", "leva_servo", 'xy', 1, -120.0, lay, note="piatta; si avvita sopra la squadretta originale")


def p_front():
    """pannello davanti: x 58..62, y +-32.4, z 62..168"""
    W = Y_SK_O
    g = rect(-W, W, Z_NICHE, Z_TOP)
    oled = rect(-13.0, 13.0, 92.5, 107.5)
    leds = unary_union([circ(y, 76.0, 1.55, 20) for y in (-4.0, 0.0, 4.0)])
    screws = unary_union([circ(s * Y_SCR, 68.0, M3_PASS / 2, 20) for s in (1, -1)])
    g = g.difference(unary_union([oled, leds, screws]))
    tab = unary_union([rect(s * 24 - 6, s * 24 + 6, Z_TOP - 0.01, Z_TOP + 2.0) for s in (1, -1)])
    lay = [(0, 4.0, unary_union([g, tab]))]
    return Part("11", "pannello_davanti", 'yz', -1, X_FRONT + 4.0, lay, note="faccia esterna sul piatto")


def p_back():
    W = Y_SK_O
    g = rect(-W, W, Z_BOT, Z_TOP)
    usb = rrect(-4.6, 4.6, 153.4, 156.6, 1.5)          # presa USB-C da pannello (misurarla)
    vents = unary_union([rrect(y - 1.2, y + 1.2, 120, 150, 1.1) for y in np.arange(-16, 17, 6)])
    screws = unary_union([circ(s * Y_SCR, z, M3_PASS / 2, 20) for s in (1, -1) for z in (24.0, 155.0)])
    ties = unary_union([rect(y - 2, y + 2, z - 0.9, z + 0.9) for y in (-24, -8, 8, 24) for z in (62, 100, 125)])
    SPK = (0.0, 30.0)                                      # altoparlante 20 mm del DFPlayer, centro (y, z)
    grill = unary_union([circ(SPK[0] + dx, SPK[1] + dz, 1.1, 16) for dx in np.arange(-6, 6.1, 3.0) for dz in np.arange(-6, 6.1, 3.0)
                         if dx * dx + dz * dz <= 6.5 ** 2])
    g = g.difference(unary_union([usb, vents, screws, ties, grill]))
    tab = unary_union([rect(s * 24 - 6, s * 24 + 6, Z_TOP - 0.01, Z_TOP + 2.0) for s in (1, -1)])
    ring = circ(SPK[0], SPK[1], 11.0, 64).difference(circ(SPK[0], SPK[1], 10.2, 64))
    lay = [(0, 4.0, unary_union([g, tab])), (4.0, 7.0, ring)]
    return Part("12", "pannello_dietro", 'yz', 1, X_BACK - 4.0, lay, note="faccia esterna sul piatto; fascette per le schede")


def p_roof():
    g = rrect(X_BACK - 4.0, X_FRONT + 4.0, -Y_SK_O, Y_SK_O, 8.0)
    btn = circ(0, 0, 8.1, 48)
    screws = []
    for b in BLOCKS:
        for h in b[1]:
            if h[0] == 'z' and h[3] == 168:
                for s in (1, -1):
                    screws.append(circ(h[1], s * Y_SCR, M3_PASS / 2, 20))
    slots = unary_union([rect(x - 2.2, x + 2.2, s * 24 - 6.2, s * 24 + 6.2) for x in (X_FRONT + 2.0, X_BACK - 2.0) for s in (1, -1)])
    top = g.difference(unary_union(screws + [btn]))
    lay = [(0, 1.5, top), (1.5, 4.0, top.difference(slots))]
    return Part("13", "tetto", 'xy', -1, Z_TOP + 4.0, lay, note="faccia di sopra sul piatto")


def p_btn_cap():
    d = circ(0, 0, 20.0, 96)
    sock = circ(0, 0, 9.2, 48)
    lay = [(0, 3.0, d), (3.0, 6.0, sock.difference(circ(0, 0, 8.1, 48)))]
    return Part("23", "cappuccio_pulsante", 'xy', -1, Z_TOP + 4.0 + 7.5, lay,
                note="cappuccio largo 40 mm da incastrare sul pulsante da 16 mm (misurare la testa)")


def p_test():
    """T0: piastrina di prova dei giochi"""
    g = rect(0, 70, 0, 40)
    feats = [circ(6, 6, M3_PASS / 2), circ(14, 6, M3_TAP / 2), circ(22, 6, M2_TAP / 2),
             hexagon(32, 6, NUT_F), rect(40, 44.4, 2, 12), rect(48, 52.2, 2, 12)]
    for i, (dd, ff) in enumerate([(5.05, 3.0), (5.15, 3.1), (5.25, 3.2)]):
        cx = 8 + 12 * i
        feats.append(circ(cx, 22, dd / 2, 40).intersection(rect(cx - ff / 2, cx + ff / 2, 15, 30)))
    feats += [LineString([(44, 22), (64, 22)]).buffer(SLOT_W / 2)]
    base = g.difference(unary_union(feats[:4] + feats[6:]))
    base2 = base.difference(unary_union(feats[4:6]))
    wall = rect(4, 66, 33, 34.2)
    pin = circ(56, 32, PIN_D / 2, 32)
    lay = [(0, 2.6, base), (2.6, 4.0, base2), (4.0, 14.0, unary_union([wall, rect(60, 68, 2, 12)])),
           (4.0, 8.0, pin)]

    def subs(part):
        return [teardrop_prism(7.0, 9.0, 1.45, 'u', 59.9, 68.1, 0)]

    return Part("00", "prova_giochi_T0", 'xy', 1, -100.0, lay, extra_sub=subs,
                note="30 minuti: viti, dado, asola, tre doppie D, divisore 1.2, perno 4.2 nella fessura 4.7, goccia 2.9")


def pezzi():
    d = {}
    for p in [p_foot(), p_plate(1), p_plate(-1), p_side(1), p_side(-1), p_wheel(1), p_wheel(-1),
              p_cross(1), p_cross(-1), p_crank(1), p_crank(-1), p_lid(1), p_lid(-1),
              p_tray(), p_block15(), p_fork(), p_cup(), p_front(), p_back(), p_roof(), p_btn_cap(), p_lever(), p_test()]:
        d[p.code + "_" + p.name] = p
    return d


# ============================================================== volumi non stampati (per i controlli)
def box3(x0, x1, y0, y1, z0, z1):
    return m3.Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])


def xz_extrude(g, y0, y1):
    """profilo nel piano x-z estruso da y0 a y1 (coordinate d'assieme)"""
    from geo import to_cs
    m = m3.Manifold.extrude(to_cs(g), y1 - y0)
    # (x, z_loc, len) -> (x, y, z): x=x, y=y0+len, z=z_loc
    return m.transform(np.array([[1, 0, 0, 0], [0, 0, 1, y0], [0, 1, 0, 0]], float))


def nonprinted():
    v = {}
    for s in (1, -1):
        # corpo motore: dalla faccia interna della piastra verso l'altro lato
        y0 = s * Y_PL_I
        y1 = y0 - s * MOT_L
        v[f"motore_{side_name(s)}"] = xz_extrude(motor_shape(s), min(y0, y1), max(y0, y1))
        cx, cz = crank_c(s)
        ys = sorted([s * Y_PL_I, s * (Y_PL_I + 10.0)])
        v[f"albero_{side_name(s)}"] = xz_extrude(circ(cx, cz, 2.5, 24), ys[0] + 0.01, ys[1])
        yr = sorted([s * 2.5, s * 30.5])
        v[f"barretta_{side_name(s)}"] = xz_extrude(circ(XA, ZA, 1.5, 24), *yr)
        yt = sorted([s * (Y_PL_O - TCRT[2] + 0.5), s * (Y_PL_O + 0.0)])
        v[f"TCRT_manovella_{side_name(s)}"] = xz_extrude(tcrt_pocket(s).buffer(-0.2), *yt)
        yw = sorted([s * 5.0, s * (Y_PL_O + 1.5)])
        v[f"microinterruttore_{side_name(s)}"] = xz_extrude(rect(-6.4, 6.4, ZA + 20 - 2.9, ZA + 20 + 2.9), *yw)
    # cella di carico
    v["cella"] = box3(CELL_X0, CELL_X0 + CELL_L, -CELL_W / 2, CELL_W / 2, CELL_Z0, CELL_Z0 + CELL_H)
    # servo: cassa nella camera destra, alette sulla faccia esterna della piastra destra
    sx = SERVO_SHAFT[0] + SERVO_SHAFT_FROM_END - SERVO_L / 2
    v["servo"] = box3(sx - SERVO_L / 2, sx + SERVO_L / 2, -Y_PL_O - 18.4, -Y_PL_O + 4.3,
                      SERVO_SHAFT[1] - SERVO_W / 2, SERVO_SHAFT[1] + SERVO_W / 2)
    v["servo_alette"] = box3(sx - SERVO_EARS / 2 - 2.3, sx + SERVO_EARS / 2 + 2.3, -Y_PL_O - 2.5, -Y_PL_O,
                             SERVO_SHAFT[1] - SERVO_W / 2, SERVO_SHAFT[1] + SERVO_W / 2)
    v["barretta_vaschetta"] = xz_extrude(circ(*ROD_T, 1.5, 24), -6.5, 6.5)
    # schede nel vano dietro (x -72..-58)
    # vano dietro (x -72..-58): colonna A a destra, colonna B a sinistra (vista da dietro)
    v["ESP32"] = box3(-71.5, -59.5, -29.0, -3.5, 81.0, 145.5)
    v["DS3231"] = box3(-71.5, -61.0, -27.0, -5.0, 42.0, 80.0)
    v["ULN2003_dx"] = box3(-71.5, -59.5, -2.5, 29.5, 107.0, 142.0)
    v["HX711"] = box3(-71.5, -61.0, 8.5, 29.5, 72.0, 106.0)
    v["DFPlayer"] = box3(-71.5, -60.0, 8.5, 29.5, 50.0, 71.0)
    v["altoparlante"] = xz_extrude(circ(0, 0, 10.0, 48), 0, 1).transform(np.array([[0, 0, 1, -72.0], [1, 0, 0, 0], [0, 1, 0, 30.0]], float)) if False else box3(-72.0 + 3.0, -67.0, -10.0, 10.0, 20.0, 40.0)
    v["presa_USB_C"] = box3(-72.0, -60.0, -5.0, 5.0, 152.0, 158.0)
    # driver sinistro nella camera bassa della fiancata sinistra (componenti verso la piastra)
    v["ULN2003_sx"] = box3(-46.0, -14.0, 17.5, 29.5, 23.0, 58.0)
    v["OLED"] = box3(54.0, X_FRONT, -13.5, 13.5, 86.5, 113.5)
    v["pulsante_16mm"] = m3.Manifold.cylinder(28.0, 8.0, 8.0, 48).translate([0, 0, Z_TOP - 28.0])
    v["piastra_acciaio"] = box3(STEEL_X - 38, STEEL_X + 38, -52, 52, 0.0, 6.0)
    return v


if __name__ == "__main__":
    import time
    t = time.time()
    P_ = pezzi()
    for k, p in P_.items():
        print(f"{k:32s} {p.local.volume() / 1000:7.1f} cm3  {p.local.status()}")
    print("tempo", round(time.time() - t, 1), "s")
