"""Strumenti geometrici comuni per la S-pill v2.1.

Ogni pezzo e' 2,5D: una pila di strati, ognuno un solo profilo 2D estruso.
I pezzi si costruiscono nel loro sistema di stampa (u, v, w) con w verso l'alto
e la faccia d'appoggio a w = 0, poi si portano nell'assieme con una rotazione
propria (mai uno specchio).
"""
import math
import numpy as np
import manifold3d as m3
import trimesh
from shapely.geometry import Polygon, MultiPolygon, Point, box
from shapely.ops import unary_union
from shapely import affinity

SEG = 96  # segmenti per i cerchi grandi


# ---------------------------------------------------------------- 2D (shapely)
def circ(x, y, r, n=None):
    n = n or max(24, min(160, int(2 * math.pi * r / 0.6)))
    return Point(x, y).buffer(r, resolution=max(6, n // 4))


def rect(x0, x1, y0, y1):
    return box(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))


def rrect(x0, x1, y0, y1, r):
    b = rect(x0, x1, y0, y1)
    if r <= 0:
        return b
    return b.buffer(-r, join_style=1).buffer(r, resolution=12)


def poly(pts):
    return Polygon(pts)


def arc_sector(cx, cy, r0, r1, a0, a1, n=60):
    """Settore d'anello tra i raggi r0, r1 e gli angoli a0..a1 (gradi)."""
    a = np.radians(np.linspace(a0, a1, n))
    outer = [(cx + r1 * math.cos(t), cy + r1 * math.sin(t)) for t in a]
    inner = [(cx + r0 * math.cos(t), cy + r0 * math.sin(t)) for t in a[::-1]] if r0 > 0 else [(cx, cy)]
    return Polygon(outer + inner)


def clean(g):
    g = g.buffer(0)
    if g.is_empty:
        return g
    # elimina vertici quasi coincidenti
    return g.simplify(0.01, preserve_topology=True).buffer(0)


def to_cs(g):
    """shapely (Multi)Polygon -> CrossSection (pari/dispari)."""
    g = clean(g)
    polys = list(g.geoms) if isinstance(g, MultiPolygon) else [g]
    cont = []
    from shapely.geometry.polygon import orient
    for p in polys:
        if p.is_empty:
            continue
        p = orient(p, 1.0)
        cont.append(np.array(p.exterior.coords)[:-1])
        for h in p.interiors:
            cont.append(np.array(h.coords)[:-1])
    return m3.CrossSection(cont)


# ---------------------------------------------------------------- 2.5D
def stack(layers):
    """layers: lista di (w0, w1, shapely_geom) gia' nel piano (u, v) di stampa."""
    parts = []
    for w0, w1, g in layers:
        if g is None or g.is_empty or w1 - w0 <= 1e-6:
            continue
        parts.append(m3.Manifold.extrude(to_cs(g), w1 - w0).translate([0, 0, w0]))
    out = parts[0]
    for p in parts[1:]:
        out = out + p
    return out


def teardrop_prism(cu, cw, r, u_or_v, a0, a1, other):
    """Foro orizzontale a goccia (punta verso +w).
    u_or_v = 'u' -> asse del foro lungo u (da a0 ad a1), centro in (v=other? no) ...
    Per semplicita': asse lungo 'u' -> profilo nel piano (v, w) centrato in (cu=v, cw=w)."""
    # profilo a goccia nel piano (s, w): cerchio + triangolo a 45 gradi verso l'alto
    tip = r * math.sqrt(2)
    g = unary_union([circ(cu, cw, r, 40),
                     poly([(cu - r * math.sqrt(0.5), cw + r * math.sqrt(0.5)),
                           (cu + r * math.sqrt(0.5), cw + r * math.sqrt(0.5)),
                           (cu, cw + tip)])])
    m = m3.Manifold.extrude(to_cs(g), a1 - a0)  # lungo z locale
    if u_or_v == 'u':
        # profilo (s, w) -> s = v, w = w, estrusione lungo u
        # extrude: (x=s, y=w, z=len) -> vogliamo (u=len, v=s, w=w)
        M = [[0, 0, 1, a0], [1, 0, 0, 0], [0, 1, 0, 0]]
    else:
        # asse lungo v: (x=s->u, y=w->w, z=len->v)
        M = [[1, 0, 0, 0], [0, 0, 1, a0], [0, 1, 0, 0]]
    return m.transform(np.array(M, float))


# ---------------------------------------------------------------- frame di stampa -> assieme
def frame(plane, dir_, off):
    """Rotazione propria (3x3) e traslazione che portano (u, v, w) di stampa nell'assieme.
    plane: 'xz' (profilo nel piano x-z, estruso lungo y), 'xy' (estruso lungo z), 'yz' (estruso lungo x).
    dir_: +1 se w va nel verso positivo dell'asse di estrusione, -1 se va nel negativo.
    off: coordinata della faccia d'appoggio lungo l'asse di estrusione.
    Ritorna (R, t, mu) dove mu = come trasformare il profilo dato in coordinate d'assieme
    nel piano (u, v): mu = (su, sv), u = su * a, v = sv * b con (a, b) = coordinate d'assieme del piano."""
    if plane == 'xz':
        if dir_ < 0:   # x = u, y = off - w, z = v
            R = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]]); mu = (1, 1)
        else:          # x = -u, y = off + w, z = v
            R = np.array([[-1, 0, 0], [0, 0, 1], [0, 1, 0]]); mu = (-1, 1)
        t = np.array([0, off, 0])
    elif plane == 'xy':
        if dir_ > 0:   # x = u, y = v, z = off + w
            R = np.eye(3, dtype=int); mu = (1, 1)
        else:          # x = u, y = -v, z = off - w
            R = np.array([[1, 0, 0], [0, -1, 0], [0, 0, -1]]); mu = (1, -1)
        t = np.array([0, 0, off])
    elif plane == 'yz':
        if dir_ > 0:   # x = off + w, y = u, z = v
            R = np.array([[0, 0, 1], [1, 0, 0], [0, 1, 0]]); mu = (1, 1)
        else:          # x = off - w, y = -u, z = v
            R = np.array([[0, 0, -1], [-1, 0, 0], [0, 1, 0]]); mu = (-1, 1)
        t = np.array([off, 0, 0])
    assert round(np.linalg.det(R)) == 1
    return R, t, mu


def to_local2d(g, mu):
    return affinity.scale(g, xfact=mu[0], yfact=mu[1], origin=(0, 0))


class Part:
    """Un pezzo da stampare."""

    def __init__(self, code, name, plane, dir_, off, layers, qty=1, extra_sub=None, mat="PLA",
                 note="", moving=None):
        self.code, self.name, self.qty, self.mat, self.note = code, name, qty, mat, note
        self.plane, self.dir, self.off = plane, dir_, off
        self.R, self.t, self.mu = frame(plane, dir_, off)
        loc = [(w0, w1, to_local2d(g, self.mu)) for (w0, w1, g) in layers]
        self.local = stack(loc)
        if extra_sub:
            for s in extra_sub(self):
                self.local = self.local - s
        self.moving = moving

    # coordinate d'assieme di un punto locale e viceversa
    def M34(self):
        return [list(self.R[i]) + [float(self.t[i])] for i in range(3)]

    def assembly(self):
        return self.local.transform(np.array(self.M34(), float))

    def print_mesh(self):
        mm = self.local.to_mesh()
        t = trimesh.Trimesh(np.array(mm.vert_properties)[:, :3], np.array(mm.tri_verts), process=False)
        b = t.bounds
        t.apply_translation([-(b[0][0] + b[1][0]) / 2, -(b[0][1] + b[1][1]) / 2, -b[0][2]])
        return t

    def local_axis_point(self, p_ass):
        """punto d'assieme -> (u, v, w) locale"""
        return self.R.T @ (np.array(p_ass, float) - self.t)


def mesh_of(man):
    mm = man.to_mesh()
    return trimesh.Trimesh(np.array(mm.vert_properties)[:, :3], np.array(mm.tri_verts), process=False)
