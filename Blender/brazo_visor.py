# Brazo telescópico del visor, escondido del todo en la pared derecha del pasillo. Sustituye a la caja de visor_lateral.py.
#   Abre un nicho en la pared (Plane.001, con su carcasa por fuera del casco) y crea la colección Detalles > 16_Visor_Lateral:
#     Visor_Caja      marco de la trampilla, tomas de los dos cables y sus tubos        Visor_Carcasa   bulto por fuera del casco
#     Visor_Brazo_1, _2, _3   tramos (en Unity salen hacia -X)     Visor_Brazo_3 > Visor_Tapa (a ras de la pared), Visor_Puerta_A y _B
#     (compuertas de abajo, con el origen en la bisagra) y Visor_Cable (origen arriba; en Unity se estira en vertical)
#   Las gafas (gafas_visor.py -> Visor.fbx) van dentro de Visor_Brazo_3: VisorMenu las cuelga del extremo de abajo de Visor_Cable.
# Uso: blender -b Capsula.blend --factory-startup --python brazo_visor.py -- [--save]     (se puede repetir)
import bpy, bmesh, sys, os, math
from mathutils import Vector as V, Matrix
from mathutils.bvhtree import BVHTree
if bpy.context.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
_d = os.path.dirname(os.path.abspath(__file__)); _s = open(os.path.join(_d, "detalles_lore.py"), encoding="utf-8").read(); _t = open(os.path.join(_d, "teclado_ia.py"), encoding="utf-8").read()
D = bpy.data.objects; casco = D["Plane.001"]; ESC = bpy.context.scene.collection; TILE, MM = 0.4, 0.001
exec(_s[_s.index("# ---------- materiales"):_s.index("# ---------- dónde está cada pared")]); exec(_t[_t.index("def borra(o)"):_t.index("hechos = []")])

YC, ZC = 1.135, .518                                         # centro de la trampilla en la pared
K = (.3373 - .3125) / (.5662 - .2787)                        # inclinación de la pared (hacia dentro al subir)
XW = .3125 + (.5662 - ZC) * K
HW, HH, FONDO = 46, 42, 80                                   # hueco y profundidad (mm)
LARGO = 76                                                   # de cada tramo
ZG = -32                                                     # dónde van las gafas dentro del último tramo (mm desde la pared)
M = Matrix.Translation((XW, YC, ZC)) @ Matrix(((0, 0, -1), (-1, 0, 0), (0, 1, 0))).to_4x4()      # X hacia la cabina, Y arriba, Z hacia el pasillo
def inclina(p):                                              # lo que va pegado a la pared sigue su inclinación
    for v in p.bm.verts: v.co.z += v.co.y * K

# ====================================================================== nicho en la pared
me = casco.data; Mc = casco.matrix_world; Mi = Mc.inverted()
if not casco.get("nicho_visor"):
    bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table(); n0 = sum(e.is_boundary for e in bm.edges)
    h = BVHTree.FromBMesh(bm).ray_cast(Mi @ V((.2, YC, ZC)), (Mi.to_3x3() @ V((1, 0, 0))).normalized()); f = bm.faces[h[2]]
    assert len(f.verts) == 4 and abs((Mc @ h[0]).x - XW) < .0015, (len(f.verts), Mc @ h[0])
    uv = bm.loops.layers.uv.active; mi, suave_, nm = f.material_index, f.smooth, f.normal.copy(); ext = [l.vert for l in f.loops]
    yz = [((Mc @ l.vert.co).y, (Mc @ l.vert.co).z) for l in f.loops]; uvs = [l[uv].uv.copy() for l in f.loops]
    A = Matrix([(y, z, 1) for y, z in yz[:3]]).inverted(); cu, cv = [A @ V([q[i] for q in uvs[:3]]) for i in range(2)]
    plano = lambda w: (cu.dot(V((w.y, w.z, 1))), cv.dot(V((w.y, w.z, 1))))                        # la textura de la pared no cambia
    esq = [M @ (V((x * HW / 2, y * HH / 2, y * HH / 2 * K)) * MM) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    # cada esquina de la cara con la esquina del hueco del mismo cuadrante
    cuad = lambda y, z, o: (y > o[0], z > o[1]); par = {cuad(e.y, e.z, (YC, ZC)): e for e in esq}; ys = sorted(yz, key=lambda q: q[1]); ab, ar = ys[:2], ys[2:]
    def empareja(q): fila = ab if q in ab else ar; return par[(q[0] == max(r[0] for r in fila), fila is ar)]
    int_w = [empareja(q) for q in yz]; assert len({tuple(w) for w in int_w}) == 4
    bmesh.ops.delete(bm, geom=[f], context="FACES_ONLY"); boca = [bm.verts.new(Mi @ w) for w in int_w]; fondo = [bm.verts.new(Mi @ V((XW + FONDO * MM, w.y, w.z))) for w in int_w]; nuevas = []
    for i in range(4):
        j = (i + 1) % 4; a = bm.faces.new((ext[i], ext[j], boca[j], boca[i])); a.normal_update()
        for l in a.loops: l[uv].uv = plano(Mc @ l.vert.co)
        b = bm.faces.new((boca[i], boca[j], fondo[j], fondo[i])); nuevas += [a, b]
    nuevas.append(bm.faces.new(fondo)); cn = Mi @ V((XW + FONDO * MM / 2, YC, ZC))
    for k, g in enumerate(nuevas):
        g.material_index = mi; g.smooth = False; g.normal_update(); pared = k < 8 and k % 2 == 0
        if (g.normal.dot(nm) < 0) if pared else (g.normal.dot(cn - g.calc_center_median()) < 0): g.normal_flip()
        if not pared:
            n = Mc.to_3x3() @ g.normal; e = max(range(3), key=lambda i: abs(n[i])); p, q = [(1, 2), (0, 2), (0, 1)][e]
            for l in g.loops: w = Mc @ l.vert.co; l[uv].uv = (w[p] / TILE, w[q] / TILE)
    print("BV nicho: aristas abiertas", n0, "->", sum(e.is_boundary for e in bm.edges)); bm.to_mesh(me); bm.free(); me.update(); casco["nicho_visor"] = 1
else: print("BV el nicho ya estaba")

# ====================================================================== piezas
raiz = bpy.data.collections["Detalles"]; COL = bpy.data.collections.get("16_Visor_Lateral") or bpy.data.collections.new("16_Visor_Lateral")
if COL.name not in raiz.children: raiz.children.link(COL)
for o in list(COL.objects): borra(o)

p = Pieza("Visor_Caja"); A_, B_ = 62, 56                                                        # marco
for x, y, w, h in ((0, (B_ + HH) / 4, A_, (B_ - HH) / 2), (0, -(B_ + HH) / 4, A_, (B_ - HH) / 2), (-(A_ + HW) / 4, 0, (A_ - HW) / 2, HH), ((A_ + HW) / 4, 0, (A_ - HW) / 2, HH)): p.caja(x, y, -1, w, h, 4, PIN, 1)
for x in (-1, 1):
    for y in (-1, 0, 1): p.remache(x * (A_ / 2 - 4), y * (B_ / 2 - 3.6), 3, MET, 1.5)
inclina(p); YT = (.450 - ZC) / MM                                                               # tomas de los cables: los conectores no se mueven
for s in (-1, 1):
    p.caja(s * 94.8, YT, -8, 20, 26, 33, PIN, 1.5); p.caja(s * 94.8, YT, 24.6, 13, 19, .9, MAR, .4)
    for y in (-1, 1): p.remache(s * 94.8, YT + y * 7.5, 25.4, MET, 1.1)
    zt = lambda y: 4 + y * K
    p.tubo([(s * 94.8, YT + 12, zt(YT + 12)), (s * 94.8, 0, zt(0)), (s * (A_ / 2 - 1), 0, zt(0) - 1.5)], 2.6, MET, 10, 12); p.tubo([(s * 94.8, YT + 12, zt(YT)), (s * 94.8, YT + 17, zt(YT + 5))], 3.8, MAR, 10); p.tubo([(s * (A_ / 2 - .5), 0, zt(0) - 1.2), (s * (A_ / 2 + 5), 0, zt(0) - .8)], 3.8, MAR, 10)
    for x, y, g in ((94.8, -30, 0), (62, 0, 90)):                                               # abrazaderas
        p.caja(s * x, y, zt(y) - 4.4, *((11, 4) if not g else (4, 11)), 1.6, MET, .3); p.tubo([(s * x - (0 if not g else 2), y - (2 if not g else 0), zt(y)), (s * x + (0 if not g else 2), y + (2 if not g else 0), zt(y))], 3.3, MET, 10)
p.crea(M)
p = Pieza("Visor_Carcasa"); rec = lambda w, h, z, c: [V(q + (z,)) for q in ((w / 2, -h / 2 + c), (w / 2, h / 2 - c), (w / 2 - c, h / 2), (-w / 2 + c, h / 2), (-w / 2, h / 2 - c), (-w / 2, -h / 2 + c), (-w / 2 + c, -h / 2), (w / 2 - c, -h / 2))]
p.serie([rec(70, 64, -31, 4), rec(70, 64, -36, 4), rec(60, 54, -39, 4), rec(60, 54, -81, 4), rec(50, 44, -87, 4)], PIN); p.crea(M)

def tramo(n, w, h, z1, labio, m):
    q = Pieza(n); q.caja(0, 0, -LARGO, w, h, LARGO + z1, m, .8); q.caja(0, 0, z1 - labio, w + 1.8, h + 1.8, labio, MAR, .6); q.caja(0, 0, z1, w - 2.5, h - 2.5, .25, NEG)
    for s in (-1, 1):
        for y in (-1, 1): q.caja(s * w / 2, y * h * .33, -LARGO + 3, 1.2, 2.6, LARGO + z1 - labio - 4, MAR)                                # guías
        for k in range(6): q.tubo([(s * (w / 2 - .4), 0, -LARGO + 12 + k * 10), (s * (w / 2 + .35), 0, -LARGO + 12 + k * 10)], 2.7, NEG, 12)     # aligeramientos
    return q
tramo("Visor_Brazo_1", 42.5, 38.5, -4.8, 6, MAR).crea(M); tramo("Visor_Brazo_2", 37.8, 33.8, -4.5, 5, MET).crea(M)
q = Pieza("Visor_Brazo_3"); L = LARGO - 4; P0, P1 = -59, -5.5                                   # último tramo: hueco, abierto por abajo entre P0 y P1
q.caja(0, 13.75, -LARGO, 33, 1.5, L, MET)
for s in (-1, 1):
    q.caja(s * 15.75, -.75, -LARGO, 1.5, 27.5, L, MET); q.caja(s * 16.5, 9.6, -LARGO + 2, 1, 2.4, L - 3, MAR); q.caja(s * 16.5, -9.6, -LARGO + 2, 1, 2.4, L - 3, MAR)
    q.tubo([(s * 15, -13.75, P0 - 1), (s * 15, -13.75, P1 + 1)], 1.1, MAR, 8)                     # eje de la bisagra
    for k in range(3): q.tubo([(s * 16.2, 0, -66 + k * 26), (s * 17, 0, -66 + k * 26)], 3.1, MAR, 12)
q.caja(0, -.75, -LARGO, 30, 27.5, LARGO + P0, MET); q.caja(0, -.75, P1, 30, 27.5, 1.5, MET); q.caja(0, 12.6, P0, 30, .8, P1 - P0, NEG)      # fondo con el motor, testero y techo
for z in (-14, 0, 14): q.caja(0, 11.9, ZG + z - 3.2, 8, .9, 6.4, MAR, .2)                         # guías por las que bajan los cables
b3 = q.crea(M)
t = Pieza("Visor_Tapa"); t.caja(0, 0, -4, HW - 1, HH - 1, 5, PIN, 1); t.caja(0, 5.5, .6, 33, 13, 1.1, MAR, .4); t.texto("VISOR", 0, 5.5, 1.7, 7.5, PAP, 27)
t.caja(0, -10.5, .6, 24, 9, .9, MAR, .3); t.caja(0, -10.5, 1.2, 20, 5.5, .5, NEG)
for a in (-5, 0, 5): t.raya((a - 2, -12.2), (a, -8.8), 1.1, 1.6, 2.1, PAP); t.raya((a, -8.8), (a + 2, -12.2), 1.1, 1.6, 2.1, PAP)
for x in (-1, 1):
    for y in (-1, 1): t.remache(x * 19.2, y * 17.2, 1, MET, 1.3)
inclina(t); t.crea(padre=b3)
for s, n in ((1, "Visor_Puerta_A"), (-1, "Visor_Puerta_B")):
    d = Pieza(n); lz = P1 - P0 - .8; z0 = -lz / 2; d.caja(-s * 7.4, 0, z0, 14.6, 1.5, lz, MAR); d.caja(-s * 7.4, -.9, z0 + 4, 9, .6, lz - 8, MET); d.caja(-s * 7.4, .95, z0 + 3, 10, .5, lz - 6, NEG)
    for z in (-18, 18): d.tubo([(0, 0, z - 4), (0, 0, z + 4)], 1.5, MET, 8)
    d.crea(padre=b3, pos=(s * 15, -13.75, (P0 + P1) / 2))
LC, L0 = 100, 1.0                                                                             # malla de 100 mm; recogido mide 1 mm
c = Pieza("Visor_Cable")
for z in (-14, 14): c.tubo([(0, 0, z), (0, -LC, z)], .55, MET, 6)
R, r, N, seg = 2.5, .55, 13, 12
c.tubo([(R * min(1, i / 6, (N * seg - i) / 6) * math.cos(2 * math.pi * i / seg), -r - (LC - 2 * r) * i / (N * seg), R * min(1, i / 6, (N * seg - i) / 6) * math.sin(2 * math.pi * i / seg)) for i in range(N * seg + 1)], r, NEG, 6)
for v in c.bm.verts: v.co.y = max(-LC, min(0, v.co.y))
c = c.crea(padre=b3, pos=(0, 11.9, ZG)); c.scale = (1, L0 / LC, 1); bpy.context.view_layer.update()

# ====================================================================== comprobaciones
T = {o.name: BVHTree.FromPolygons([o.matrix_world @ v.co for v in o.data.vertices], [tuple(q.vertices) for q in o.data.polygons]) for o in D if o.type == "MESH" and o.data.polygons}
for o in COL.objects:
    vs = [o.matrix_world @ v.co for v in o.data.vertices]; print("BV", o.name, [tuple(round(f(v[i] for v in vs), 4) for i in range(3)) for f in (min, max)], "toca:", [k for k, t in T.items() if k != o.name and T[o.name].overlap(t)])
print("BV triangulos:", sum(len(f.vertices) - 2 for o in COL.objects for f in o.data.polygons))
if "--save" in sys.argv: bpy.ops.wm.save_mainfile(); print("GUARDADO")
