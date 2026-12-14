"""Cinematica servo -> coda della vaschetta (piano x-z)."""
import math, numpy as np
from shapely.geometry import LineString, Polygon, box
from shapely import affinity
import spill_v21 as S

def tail_poly(theta):
    rx, rz = S.ROD_T
    g = box(S.TAIL_X0, S.TRAY_Z0, S.TRAY_X0 + 1, S.TRAY_Z0 + S.TRAY_T)
    return affinity.rotate(g, -theta, origin=(rx, rz))

def horn_poly(alpha, L=S.HORN_L, w=6.0):
    sx, sz = S.SERVO_SHAFT
    g = box(sx - 3.5, sz - w / 2, sx + L + 2.5, sz + w / 2)   # braccio con punta arrotondata approssimata
    return affinity.rotate(g, alpha, origin=(sx, sz))

def need(theta):
    """minimo angolo del braccio che tocca la coda inclinata di theta"""
    t = tail_poly(theta)
    for a in np.arange(-30, 120, 0.25):
        if horn_poly(a).intersects(t):
            return a
    return None

if __name__ == "__main__":
    print("braccio a riposo tocca?", horn_poly(0).intersects(tail_poly(0)), " gioco a riposo:", round(horn_poly(0).distance(tail_poly(0)), 2), "mm")
    out = []
    for th in range(0, int(S.TILT) + 1, 5):
        a = need(th)
        out.append((th, a))
        print(f"vaschetta {th:2d} gradi -> braccio {a} gradi")
