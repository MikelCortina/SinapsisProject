# Las gafas (visor VHS) salen de una caja en la pared derecha del pasillo, en un brazo telescópico, y ya no cuelgan del techo.
#   Quita el soporte del techo (caras "Poste" de Plane.001) y cierra el hueco. Solo la primera vez.
#   Colección Detalles > 16_Visor_Lateral: Visor_Caja, Visor_Brazo_1 (fijo), Visor_Brazo_2 y _3 (se deslizan hacia -X) > Visor_Enganche.
#     En Unity, VisorMenu cuelga el visor del centro de la cara de abajo de Visor_Enganche y VisorVHS saca el brazo al ponérselo.
#   Cable_Soporte (de la consola) entra por la punta de la caja que da a la cabina; Cable_Extra_1 (monitor) sale por la otra.
# Uso: blender -b Capsula.blend --factory-startup --python visor_lateral.py -- [--save]
import bpy, bmesh, sys, os, math
from mathutils import Vector as V, Matrix
from mathutils.bvhtree import BVHTree
if bpy.context.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
_d = os.path.dirname(os.path.abspath(__file__)); _s = open(os.path.join(_d, "detalles_lore.py"), encoding="utf-8").read(); _t = open(os.path.join(_d, "teclado_ia.py"), encoding="utf-8").read()
D = bpy.data.objects; casco = D["Plane.001"]; ESC = bpy.context.scene.collection; TILE, MM = 0.4, 0.001
exec(_s[_s.index("# ---------- materiales"):_s.index("# ---------- dónde está cada pared")]); exec(_t[_t.index("def borra(o)"):_t.index("hechos = []")])
YC, ZC = 1.135, .450                                        # centro de la caja en la pared
XW = .3125 + (.5662 - ZC) * (.3373 - .3125) / (.5662 - .2787)      # la pared, a esa altura
W, H, F = 210, 80, 46; AY = 10                              # caja; AY = altura del brazo respecto al centro
PUNTA, XE = 168, 140                                         # hasta dónde llega el brazo y dónde cuelga el visor (mm desde la pared)

# ====================================================================== soporte del techo, fuera
me = casco.data; Mc = casco.matrix_world; k = [m.name for m in me.materials].index("Poste"); bm = bmesh.new(); bm.from_mesh(me)
F0 = [f for f in bm.faces if f.material_index == k and all(abs((Mc @ v.co).x) < .06 and 1.09 < (Mc @ v.co).y < 1.26 and (Mc @ v.co).z > .5 for v in f.verts)]
if F0:
    s = set(F0); borde = [e for e in {e for f in F0 for e in f.edges} if any(f not in s for f in e.link_faces)]; vec = [f for e in borde for f in e.link_faces if f not in s]
    techo = max({f.material_index for f in vec}, key=[f.material_index for f in vec].count); bmesh.ops.delete(bm, geom=F0, context="FACES_KEEP_BOUNDARY" if False else "FACES")
    borde = [e for e in borde if e.is_valid]; r = bmesh.ops.contextual_create(bm, geom=borde); nf = r["faces"]; print("VL soporte fuera:", len(F0), "caras; borde", len(borde), "-> tapa", [len(f.verts) for f in nf]); uv = bm.loops.layers.uv.active
    for f in nf:
        f.material_index = techo; f.normal_update()
        if (Mc.to_3x3() @ f.normal).z > 0: f.normal_flip()
        for l in f.loops:
            o = next((q for q in l.vert.link_loops if q.face not in nf and q.face.is_valid), None)
            if o: l[uv].uv = o[uv].uv
    sueltos = [v for v in bm.verts if not v.link_faces and abs((Mc @ v.co).x) < .06 and 1.09 < (Mc @ v.co).y < 1.26 and (Mc @ v.co).z > .5]; bmesh.ops.delete(bm, geom=sueltos, context="VERTS")
    bm.to_mesh(me); me.update()
else: print("VL el soporte del techo ya no estaba")
bm.free()

# ====================================================================== caja y brazo (mm; X derecha mirando la pared, Y arriba, Z hacia el pasillo)
raiz = bpy.data.collections["Detalles"]; COL = bpy.data.collections.get("16_Visor_Lateral") or bpy.data.collections.new("16_Visor_Lateral")
if COL.name not in raiz.children: raiz.children.link(COL)
for o in list(COL.objects): borra(o)
M = Matrix.Translation((XW, YC, ZC)) @ Matrix(((0, 0, -1), (-1, 0, 0), (0, 1, 0))).to_4x4()
p = Pieza("Visor_Caja"); p.caja(0, 0, -4, W + 14, H + 12, 9, MAR, 2); p.caja(0, 0, 4, W, H, 30, PIN, 1)         # placa de pared y cuerpo
a = 13
for x, y, w, h in ((0, H / 2 - a / 2, W, a), (0, -H / 2 + a / 2, W, a), (-W / 2 + a / 2, 0, a, H - 2 * a + 2), (W / 2 - a / 2, 0, a, H - 2 * a + 2)): p.caja(x, y, 32, w, h, F - 32, PIN, 2)   # marco
for x in (-1, 1):
    for y in (-1, 1): p.remache(x * (W / 2 + 3.2), y * (H / 2 + 2.2), 5, MET, 1.8); p.torno([(3, F - .4), (3, F + .8), (2.2, F + 1.4)], MET, x * (W / 2 - 6.5), y * (H / 2 - 6.5), 8)
p.caja(0, AY, 33, 50, 41, 3, MAR, 1); p.caja(0, AY, 35.6, 41, 36, .7, NEG)                                       # boca del brazo
for x in (-22, 22):
    for y in (-1, 1): p.remache(x, AY + y * 17.5, 35.8, MET, 1.3)
p.caja(50, 2, 33, 19, 36, 2.6, MAR, .8); p.caja(50, 2, 35.2, 12, 29, .6, NEG)                                     # ventanilla con los pilotos
for y, m in ((11, ROJ), (2, LUZ), (-7, MAR)): p.torno([(3.2, 35.6), (3.2, 37), (2, 38)], m, 50, y, 14)
p.caja(-58, 14, 33.6, 44, 13, 1.1, NEG, .3); p.texto("VISOR", -58, 14, 34.6, 7, PAP, 38)
for i in range(4): p.caja(-58, -2 - i * 5.5, 33.6, 40, 2.2, .7, NEG)                                             # rejilla
caja = p.crea(M)
def tramo(n, w, h, z0, z1, m, labio):
    q = Pieza(n); q.caja(0, 0, z0, w, h, z1 - z0, m, .8); q.caja(0, 0, z1 - labio, w + 2.4, h + 2.4, labio, MAR, .6) if labio else None; return q
def en(o, M): o.matrix_world = M; return o
Ma = M @ Matrix.Translation((0, AY * MM, 0))
b1 = tramo("Visor_Brazo_1", 34, 29, 6, 112, MAR, 7); b1.remache(0, 0, 0, MET, .1) if False else None
for z in (60, 80): 
    for s in (-1, 1): b1.tubo([(s * 16.6, 0, z), (s * 18, 0, z)], 2.2, MET, 8)
b1.crea(Ma)
b2 = tramo("Visor_Brazo_2", 27, 22.5, 9, 134, MET, 5); b2.crea(Ma)
b3 = tramo("Visor_Brazo_3", 20.5, 16.5, 12, PUNTA - 4, MET, 0)
b3.caja(0, -4.5, PUNTA - 12, 26, 31, 12, MAR, 1.5)                                                               # cabezal
for s in (-1, 1): b3.tubo([(s * 12.6, 0, PUNTA - 6), (s * 14.6, 0, PUNTA - 6)], 3, MET, 10)
b3 = b3.crea(Ma)
e = Pieza("Visor_Enganche"); e.caja(0, -20, 0, 28, 5.5, 56, MAR, .8)                                             # placa de la que cuelga, pasa por debajo de los otros tramos
for s in (-1, 1): e.tubo([(s * 8, -22, 14), (s * 8, -24, 14)], 2, MET, 8); e.tubo([(s * 8, -22, 42), (s * 8, -24, 42)], 2, MET, 8)
e.crea(padre=b3, pos=(0, 0, XE - 28)); bpy.context.view_layer.update()

# ====================================================================== cables
r = .0028; xp = XW - .021; zp = ZC
c1, c2 = D["Cable_Conector_Soporte"], D["Cable_Conector_Soporte.001"]; base = min(v.co.z for v in c1.data.vertices); punta = max(v.co.z for v in c1.data.vertices)
def clavija(o, y, s):       # s = -1: sale hacia la cabina; +1: hacia el fondo
    q = o.matrix_world.copy(); d = (q.to_3x3() @ V((0, 0, 1))); assert d.y * s > .9, (o.name, d)
    o.matrix_world = Matrix.Translation(V((xp, y - d.y * base, zp))) @ q.to_3x3().to_4x4(); bpy.context.view_layer.update(); return o.matrix_world @ V((0, 0, punta - .003))
B = clavija(c1, YC - W / 2000 + .0004, -1); A = clavija(c2, YC + W / 2000 - .0004, 1)
o = D["Cable_Soporte"]; w = [o.matrix_world @ v.co for v in o.data.vertices]; P = [sum(w[i:i + 10], V()) / 10 for i in range(0, len(w), 10)]; ini = min(P, key=lambda q: q.y); P = sorted(P, key=lambda q: q.y); t0 = (P[3] - ini).normalized(); col = o.users_collection[0]; mats = list(o.data.materials); borra(o); print("VL cable desde", tuple(round(x, 3) for x in ini), "dir", tuple(round(x, 2) for x in t0))
m = V((.150, .700, .500)); t = V((.36, .60, -.065)).normalized(); hechos = []
ps = bez(ini, ini + t0 * .22, m - t * .20, m, 120) + bez(m, m + t * .13, B + V((-.002, -.10, -.004)), B, 120)[1:]; o, P = cable("Cable_Soporte", ps, r, 190, col); hechos.append((o, P, {c1.name, "Cable_Conector_Caja_Soporte"}))
tv = D["Cube.003"]; fin = D["Cable_Conector_Soporte.002"]; pf = max(v.co.z for v in fin.data.vertices); E = fin.matrix_world @ V((0, 0, pf - .004)); col = D["Cable_Extra_1"].users_collection[0]; borra(D["Cable_Extra_1"])
ps = suave([A, A + V((0, .018, -.0006)), V((.2985, 1.330, .412)), V((.284, 1.400, .364)), V((.258, 1.466, .322)), V((.222, 1.508, .302)), E + V((.018, .0145, -.0005)), E + V((.004, .0085, 0)), E])
o, P = cable("Cable_Extra_1", ps, r, 150, col); hechos.append((o, P, {c2.name, fin.name}))

# ---------- comprobaciones
bpy.context.view_layer.update(); T = {o.name: BVHTree.FromPolygons([o.matrix_world @ v.co for v in o.data.vertices], [tuple(q.vertices) for q in o.data.polygons]) for o in D if o.type == "MESH" and o.data.polygons}
for n in [o.name for o in COL.objects] + [c1.name, c2.name]:
    vs = [D[n].matrix_world @ v.co for v in D[n].data.vertices]; print("VL", n, [tuple(round(f(v[i] for v in vs), 3) for i in range(3)) for f in (min, max)], "toca:", [k for k, t in T.items() if k != n and T[n].overlap(t)])
for o, P, ex in hechos:
    c = {}
    for k, t in T.items():
        if k == o.name or k in ex: continue
        for i, q in enumerate(P):
            h = t.find_nearest(q, .03)
            if h[0] is not None: c[k] = min(c.get(k, (99, 0)), (round((h[3] - r) * 1000, 1), i))
    print("VL", o.name, "cerca:", sorted((v, k) for k, v in c.items())[:6], "toca:", [k for k, t in T.items() if k != o.name and k not in ex and T[o.name].overlap(t)])
print("VL triangulos:", sum(len(f.vertices) - 2 for o in COL.objects for f in o.data.polygons))
if "--save" in sys.argv: bpy.ops.wm.save_mainfile(); print("GUARDADO")
