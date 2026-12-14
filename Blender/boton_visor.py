# Dos cosas del visor, junto a la trampilla de brazo_visor.py:
#   1) Cable_Soporte (de la caja del techo a la toma derecha) colgando por su peso: catenaria, y junto a cada clavija la rigidez del cable la redondea.
#   2) Caja con el botón rojo debajo de la trampilla, unida por tubos a las dos tomas. Colección Detalles > 17_Visor_Boton:
#      Visor_Boton_Caja (caja, aro, protector y tubos) y Visor_Boton (la seta roja, suelta: para pulsarla se hunde en su eje local Z, unos 4 mm).
# Uso: blender -b Capsula.blend --factory-startup --python boton_visor.py -- [--save]     (se puede repetir)
import bpy, bmesh, sys, os, math
from mathutils import Vector as V, Matrix
from mathutils.bvhtree import BVHTree
if bpy.context.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
_d = os.path.dirname(os.path.abspath(__file__)); _s = open(os.path.join(_d, "detalles_lore.py"), encoding="utf-8").read(); _t = open(os.path.join(_d, "teclado_ia.py"), encoding="utf-8").read()
D = bpy.data.objects; casco = D["Plane.001"]; ESC = bpy.context.scene.collection; TILE, MM = 0.4, 0.001
exec(_s[_s.index("# ---------- materiales"):_s.index("# ---------- dónde está cada pared")]); exec(_t[_t.index("def borra(o)"):_t.index("hechos = []")])
bpy.context.view_layer.update()
BAJO = .420                # altura del punto más bajo del cable (la toma está a .450)
RIGIDO = .024              # longitud (m) en la que la rigidez del cable se nota junto a las clavijas
YB = -120                  # altura del centro de la caja del botón respecto a la trampilla (mm)

# ====================================================================== cable
def extremo(n):            # punta de la clavija por la que entra el cable, y hacia dónde sale
    o = D[n]; M = o.matrix_world; z = max(v.co.z for v in o.data.vertices); return M @ V((0, 0, z - .004)), (M.to_3x3() @ V((0, 0, 1))).normalized()
(A, ta), (B, tb) = extremo("Cable_Conector_Caja_Soporte"), extremo("Cable_Conector_Soporte"); N = 600
def curva(L, a, s0, fi):
    ds = L / N; p = A.copy(); out = [p.copy()]
    for i in range(N):
        s = (i + .5) * ds; t = V((a * math.cos(fi), a * math.sin(fi), s - s0)).normalized(); k0, k1 = math.exp(-(s / RIGIDO) ** 1.5), math.exp(-((L - s) / RIGIDO) ** 1.5)
        p = p + (t * (1 - k0) * (1 - k1) + ta * k0 - tb * k1).normalized() * ds; out.append(p)
    return out
def cuelga(L):             # Newton: que la curva de largo L acabe justo en la otra clavija
    d = B - A; x = [.5, L * .8, math.atan2(d.y, d.x)]
    for _ in range(60):
        e = curva(L, *x)[-1] - B
        if e.length < 1e-7: break
        J = Matrix.Identity(3)
        for j, h in enumerate((1e-5, 1e-5, 1e-5)):
            y = list(x); y[j] += h; c = (curva(L, *y)[-1] - B - e) / h
            for i in range(3): J[i][j] = c[i]
        dx = J.inverted() @ -e; f = min(1, .1 / max(abs(q) for q in dx)); x = [max(q + g * f, .02) if i == 0 else q + g * f for i, (q, g) in enumerate(zip(x, dx))]
    assert e.length < 1e-5, ("no converge", L, e.length); return curva(L, *x), x
lo, hi = (B - A).length * 1.02, (B - A).length * 1.35
for _ in range(22):
    L = (lo + hi) / 2; ps, x = cuelga(L)
    if min(p.z for p in ps) > BAJO: lo = L
    else: hi = L
o = D["Cable_Soporte"]; col = o.users_collection[0]; mats = list(o.data.materials); borra(o); r = .0028; o, P = cable("Cable_Soporte", ps, r, 190, col)
for m in mats: o.data.materials.append(m)
low = min(P, key=lambda p: p.z); print("BT cable largo", round(L, 3), "recta", round((B - A).length, 3), "punto bajo", tuple(round(q, 3) for q in low), "pasos", [tuple(round(q, 3) for q in P[i]) for i in range(0, 190, 21)])

# ====================================================================== caja del botón
raiz = bpy.data.collections["Detalles"]; COL = bpy.data.collections.get("17_Visor_Boton") or bpy.data.collections.new("17_Visor_Boton")
if COL.name not in raiz.children: raiz.children.link(COL)
for q in list(COL.objects): borra(q)
YC, ZC = 1.135, .518; K = (.3373 - .3125) / (.5662 - .2787); XW = .3125 + (.5662 - ZC) * K
Mw = Matrix.Translation((XW, YC, ZC)) @ Matrix(((0, 0, -1), (-1, 0, 0), (0, 1, 0))).to_4x4()
Mb = Mw @ Matrix.Translation((0, YB * MM, YB * K * MM)) @ Matrix.Rotation(math.atan(K), 4, "X")      # apoyada en la pared inclinada
W, H = 70, 44; p = Pieza("Visor_Boton_Caja")
p.caja(0, 0, -2, W + 8, H + 8, 4.5, MAR, 1); p.caja(0, 0, 0, W, H, 17, PIN, 2); p.caja(0, 0, 16.8, W - 8, H - 8, 1.2, MAR, .5)
for a in (-1, 1):
    for b in (-1, 1): p.remache(a * (W / 2 - 7), b * (H / 2 - 7), 18, MET, 1.5)
p.torno([(16.5, 17.5), (16.5, 18.8), (15.8, 19.4), (14.2, 19.4)], NEG, n=32); p.torno([(13.4, 18), (13.4, 22), (12.6, 22.8), (9, 22.8)], MET, n=32)           # aro
for a in (-1, 1): p.tubo([(a * 20, -14, 17.5), (a * 20, -14, 31), (a * 20, 14, 31), (a * 20, 14, 17.5)], 1.5, MET, 10, 6)                                      # protector: evita golpes
for s in (-1, 1):
    alto = -79 - YB; p.tubo([(s * 94.8, alto, 4), (s * 94.8, 0, 4), (s * (W / 2 - 1), 0, 4.5)], 2.6, MET, 10, 12)
    p.tubo([(s * 94.8, alto - 1, 4), (s * 94.8, alto - 6, 4)], 3.8, MAR, 10); p.tubo([(s * (W / 2 - .5), 0, 4.4), (s * (W / 2 + 5), 0, 4.4)], 3.8, MAR, 10)
    p.caja(s * 62, 0, -.6, 4, 11, 1.6, MET, .3); p.tubo([(s * 60, 0, 4.2), (s * 64, 0, 4.2)], 3.3, MET, 10)
p.crea(Mb)
b = Pieza("Visor_Boton"); b.torno([(8.4, -3), (8.4, 3.5), (11.6, 4.2), (12.2, 5), (12.2, 7), (11.5, 8.4), (9.4, 9.6), (6.2, 10.5), (2.6, 11), (.4, 11.1)], ROJ, n=32); b.crea(Mb @ Matrix.Translation((0, 0, 21.5 * MM)))

# ====================================================================== comprobaciones
bpy.context.view_layer.update(); T = {q.name: BVHTree.FromPolygons([q.matrix_world @ v.co for v in q.data.vertices], [tuple(f.vertices) for f in q.data.polygons]) for q in D if q.type == "MESH" and q.data.polygons}
for q in list(COL.objects) + [o]:
    vs = [q.matrix_world @ v.co for v in q.data.vertices]; print("BT", q.name, [tuple(round(f(v[i] for v in vs), 3) for i in range(3)) for f in (min, max)], "toca:", [k for k, t in T.items() if k != q.name and T[q.name].overlap(t)])
c = {}
for k, t in T.items():
    if k != o.name:
        for i, q in enumerate(P[8:-8]):
            h = t.find_nearest(q, .04)
            if h[0] is not None: c[k] = min(c.get(k, 99), round((h[3] - r) * 1000, 1))
print("BT cerca del cable (mm):", sorted((v, k) for k, v in c.items())[:6])
if "--save" in sys.argv: bpy.ops.wm.save_mainfile(); print("GUARDADO")
