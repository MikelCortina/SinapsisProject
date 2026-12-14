# Escáner de encefalogramas en el frente de la mesa del lado +Y (debajo del monitor), inspirado en los escáneres de mano de los 80-90.
#   Escaner (carcasa) > Escaner_Rodillo (gira en su X local), Escaner_Luz (tira de lectura), Escaner_Etiqueta, Escaner_Cable, Escaner_Conector
# La ranura del rodillo mide 112 mm: cabe la tira de papel del EEG (108 mm). No corta la mesa.
# Uso: blender -b Capsula.blend --factory-startup --python escaner_eeg.py -- [--save]
# Re-ejecutable: borra y rehace todo lo que empiece por "Escaner" (se pierden los retoques a mano en ello).
import bpy, bmesh, sys, math
from mathutils import Vector as V, Matrix
from mathutils.bvhtree import BVHTree

YF, CX, CZ = 0.3377, 0.0, 0.1750            # plano del frente, centro del cabezal (m)
D = 20.0                                    # grueso (mm). Piezas en mm: X a la derecha del que mira, Y arriba, Z hacia fuera
RAN, VEN = (56.0, 4.5, 13.0), (63.0, -13.5, 2.0)      # ranura del rodillo y ventana: medio ancho, y abajo, y arriba
TITULO, LINEAS = "NeuraScan", ("MODEL NO: NS-4000", "SERIAL NO: 0451987", "EEG INPUT UNIT")
TILE = 0.4
MATS = {"Escaner_Plastico": ((0.66, 0.61, 0.50), .55), "VPC_Negro": ((0.012, 0.012, 0.014), .5), "Escaner_Etiqueta": ((0.78, 0.75, 0.67), .6), "Escaner_Luz": ((1.0, 0.62, 0.25), .4), "Escaner_Cable": ((0.36, 0.34, 0.28), .6), "VPC_Metal": ((0.62, 0.63, 0.65), .35)}
PLA, NEG, ETI, LUZ, CAB, MET = range(6)

if bpy.context.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
OB = bpy.data.objects
for o in list(OB):
    if o.name.startswith("Escaner"): OB.remove(o, do_unlink=True)
for m in list(bpy.data.meshes):
    if m.name.startswith("Escaner") and not m.users: bpy.data.meshes.remove(m)
casco = OB["Plane.001"]; col = casco.users_collection[0]; mats = []
for n, (c, ru) in MATS.items():
    m = bpy.data.materials.get(n)
    if not m:
        m = bpy.data.materials.new(n); m.use_nodes = True; m.diffuse_color = (*c, 1); m.roughness = ru
        p = next(q for q in m.node_tree.nodes if q.type == "BSDF_PRINCIPLED"); p.inputs["Base Color"].default_value = (*c, 1); p.inputs["Roughness"].default_value = ru
        if n == "Escaner_Luz": p.inputs["Emission Color"].default_value = (*c, 1); p.inputs["Emission Strength"].default_value = 3
    mats.append(m)

def une(bm, a, b, mt): 
    r = []
    for i in range(len(a)): f = bm.faces.new((a[i], a[(i + 1) % len(a)], b[(i + 1) % len(a)], b[i])); f.material_index = mt; r.append(f)
    return r
def lazo(bm, ps): return [bm.verts.new(p) for p in ps]
def serie(bm, anillos, mt, t0=True, t1=True):
    an = [lazo(bm, a) for a in anillos]; c = [f for a, b in zip(an, an[1:]) for f in une(bm, a, b, mt)]
    for s, a in ((t0, an[0]), (t1, an[-1])):
        if s: f = bm.faces.new(a); f.material_index = mt; c.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=c)
def R(x0, x1, y0, y1, z): return [V((x0, y0, z)), V((x1, y0, z)), V((x1, y1, z)), V((x0, y1, z))]
def bloque(bm, x0, x1, y0, y1, z0, z1, mt, b=.3): serie(bm, [R(x0, x1, y0, y1, z0), R(x0, x1, y0, y1, z1 - b), R(x0 + b, x1 - b, y0 + b, y1 - b, z1)], mt)
def circ(x, y, r, z, n): return [V((x + r * math.cos(2 * math.pi * k / n), y + r * math.sin(2 * math.pi * k / n), z)) for k in range(n)]
def redondea(esq, n=5):                     # esquinas (x, y, radio), en sentido antihorario -> contorno
    r = []
    for i, (x, y, rad) in enumerate(esq):
        p = V((x, y)); a = (V(esq[i - 1][:2]) - p).normalized(); b = (V(esq[(i + 1) % len(esq)][:2]) - p).normalized()
        med = a.angle(b) / 2; c = p + (a + b).normalized() * rad / math.sin(med); ta, tb = p + a * rad / math.tan(med) - c, p + b * rad / math.tan(med) - c
        g = ta.angle_signed(tb)
        for k in range(n + 1): r.append(c + Matrix.Rotation(-g * k / n, 2) @ ta)
    return r
def encoge(ps, d):
    r = []
    for i, p in enumerate(ps):
        a, b = (p - ps[i - 1]).normalized(), (ps[(i + 1) % len(ps)] - p).normalized(); n = V((-a.y - b.y, a.x + b.x)).normalized(); r.append(p + n * d / max(.5, n.dot(V((-a.y, a.x)))))
    return r
def a3(ps, z): return [V((p.x, p.y, z)) for p in ps]
def malla(bm, nombre, suave=32):
    bmesh.ops.scale(bm, vec=(.001,) * 3, verts=bm.verts); bm.normal_update()
    for f in bm.faces: f.smooth = True
    for e in bm.edges: e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(0) < math.radians(suave)
    uv = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        i = max(range(3), key=lambda i: abs(f.normal[i])); a, b = [(1, 2), (0, 2), (0, 1)][i]
        for l in f.loops: l[uv].uv = (l.vert.co[a] / TILE, l.vert.co[b] / TILE)
    m = bpy.data.meshes.new(nombre); bm.to_mesh(m); bm.free()
    for q in mats: m.materials.append(q)
    return m
def objeto(nombre, me, padre=None, loc=(0, 0, 0)):
    o = OB.new(nombre, me); col.objects.link(o)
    if padre: o.parent = padre; o.location = V(loc) / 1000
    return o

# ---------- carcasa
bm = bmesh.new()
der = [(77, -17, 5), (77, 5, 7), (65, 17, 6), (31, 17, 4), (29, 49, 6)]
cont = redondea(der + [(-x, y, r) for x, y, r in der[::-1]])
L = [lazo(bm, a3(encoge(cont, d), z)) for d, z in ((0, -.3), (0, D - 2.2), (.35, D - 1.1), (1.0, D - .35), (2.0, D))]
caras = [f for a, b in zip(L, L[1:]) for f in une(bm, a, b, PLA)]; f = bm.faces.new(L[0]); caras.append(f)
lz = [L[-1]]
def hueco(anillos, mts):                    # anillos desde la cara hacia dentro
    an = [lazo(bm, a) for a in anillos]
    for a, b, m in zip(an, an[1:], mts): caras.extend(une(bm, a, b, m))
    f = bm.faces.new(an[-1]); f.material_index = mts[-1]; caras.append(f); lz.append(an[0])
w, y0, y1 = RAN; hueco([R(-w - .5, w + .5, y0 - .5, y1 + .5, D), R(-w, w, y0, y1, D - .5), R(-w, w, y0, y1, D - 15)], (PLA, NEG))
w, y0, y1 = VEN
def octo(g, z, c=5.0): return [V(p) for p in ((-w + g + c, y0 + g, z), (w - g - c, y0 + g, z), (w - g, y0 + g + c, z), (w - g, y1 - g - c, z), (w - g - c, y1 - g, z), (-w + g + c, y1 - g, z), (-w + g, y1 - g - c, z), (-w + g, y0 + g + c, z))]
hueco([octo(0, D), octo(.5, D - .6), octo(1.5, D - .6), octo(1.7, D - 1.2), octo(1.7, D - 6)], (PLA, PLA, PLA, NEG))
for s in (-1, 1):
    hueco([circ(s * 69.5, 3.0, r, z, 18) for r, z in ((2.9, D), (2.5, D - .4), (2.5, D - 7))], (PLA, NEG))          # tornillos
    hueco([R(s * 61 - q, s * 61 + q, 8.5 - q, 8.5 + q, z) for q, z in ((1.6, D), (1.4, D - .2), (1.4, D - 5))], (PLA, NEG))   # encajes cuadrados
ar = [bm.edges.get((l[i], l[(i + 1) % len(l)])) for l in lz for i in range(len(l))]
for g in bmesh.ops.triangle_fill(bm, edges=ar, use_beauty=True)["geom"]:
    if isinstance(g, bmesh.types.BMFace): g.material_index = PLA; caras.append(g)
bmesh.ops.recalc_face_normals(bm, faces=caras); assert all(len(e.link_faces) == 2 for e in bm.edges), "carcasa abierta"
bloque(bm, -56, 56, 14.2, 16.6, D - .5, D + 1.0, PLA, .5)                                     # nervio junto a la ranura
for s in (-1, 1):                                                                             # topes del mango
    bloque(bm, s * 19 - 5, s * 19 + 5, 40.2, 45.2, D - .5, D + 1.4, PLA, .6); bloque(bm, s * 19 - 3, s * 19 + 3, 41.5, 43.9, D, D + 1.6, PLA, .2)
for s in (-1, 1): serie(bm, [circ(s * 69.5, 3.0, r, z, 12) for r, z in ((2.1, D - 7.2), (2.1, D - 5.2), (1.7, D - 4.8))], MET)     # cabezas de tornillo
zc = 9.0; nr = 20                                                                              # pasacables acanalado, hacia arriba
def aro(y, r): return [V((r * math.cos(2 * math.pi * k / nr), y, zc + r * math.sin(2 * math.pi * k / nr))) for k in range(nr)]
pas = [aro(47, 4.6), aro(50, 4.6)]
for k in range(5): y = 50 + k * 2.2; r = 4.5 - k * .12; pas += [aro(y + .2, r - .9), aro(y + .7, r - .9), aro(y + .9, r), aro(y + 2.1, r)]
serie(bm, pas, PLA)
esc = objeto("Escaner", malla(bm, "Escaner"))
esc.matrix_world = Matrix.Translation((CX, YF, CZ)) @ Matrix(((-1, 0, 0), (0, 0, 1), (0, 1, 0))).to_4x4()

# ---------- rodillo (origen en su eje)
bm = bmesh.new(); n = 24; pr = [(-55.8, 1.2), (-54, 1.2), (-54, 2.6), (-53.6, 3.0)]
for k in range(7): x = -53.6 + k * 15.314; pr += [(x + .1, 3.0), (x + 14.4, 3.0), (x + 14.6, 2.6), (x + 15.1, 2.6)] if k < 6 else [(x + .1, 3.0), (x + 15.2, 3.0)]
pr += [(54, 2.6), (54, 1.2), (55.8, 1.2)]
serie(bm, [[V((x, r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n))) for k in range(n)] for x, r in pr], NEG)
objeto("Escaner_Rodillo", malla(bm, "Escaner_Rodillo"), esc, (0, (RAN[1] + RAN[2]) / 2 + .6, D - 3.9))

# ---------- tira de lectura: barra negra arriba y 44 segmentos de luz abajo
bm = bmesh.new(); m = 44; x0 = -58.0; p = 116 / m
for k in range(m): bloque(bm, x0 + k * p + .12, x0 + (k + 1) * p - .12, -2.6, 2.6, -.4, 1.0 if k % 11 else 1.25, LUZ, .15)
objeto("Escaner_Luz", malla(bm, "Escaner_Luz"), esc, (0, -8.4, D - 5.8))
bm = bmesh.new(); bloque(bm, -60, 60, -4.6, -.2, D - 6.2, D - 2.4, NEG, .5)
bloque(bm, -60, 60, -12.0, -11.3, D - 6.2, D - 3.4, MET, .15); objeto("Escaner_Barra", malla(bm, "Escaner_Barra"), esc)

# ---------- etiqueta con texto en relieve
bm = bmesh.new(); pl = redondea([(-26, 19.6, 1.2), (26, 19.6, 1.2), (26, 38.2, 1.2), (-26, 38.2, 1.2)], 3)
serie(bm, [a3(pl, D - .1), a3(pl, D + .2), a3(encoge(pl, .1), D + .28)], ETI)
def texto(t, tam, x, y, grueso=.07):
    cu = bpy.data.curves.new("tmp", "FONT"); cu.body = t; cu.size = tam; cu.extrude = grueso; cu.align_x = "LEFT"; cu.align_y = "CENTER"; cu.resolution_u = 2; cu.space_character = 1.08
    to = OB.new("tmp", cu); col.objects.link(to); bpy.context.view_layer.update(); mt = bpy.data.meshes.new_from_object(to.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    mt.transform(Matrix.Translation((x, y, D + .3))); fi = len(bm.faces); bm.from_mesh(mt); bm.faces.ensure_lookup_table()
    for f in bm.faces[fi:]: f.material_index = NEG
    an = max(v.co.x for v in mt.vertices); OB.remove(to); bpy.data.curves.remove(cu); bpy.data.meshes.remove(mt); return an
xt = texto(TITULO, 6.6, -23.6, 34.0); fin = [texto(t, 2.7, -23.6, y) for t, y in zip(LINEAS, (28.6, 25.4, 22.2))]
bx0, bx1, by0, by1 = 12.2, 24.0, 22.0, 29.2                                                   # recuadro con un trazo de EEG
for a in ((bx0, bx1, by0, by0 + .35), (bx0, bx1, by1 - .35, by1), (bx0, bx0 + .35, by0, by1), (bx1 - .35, bx1, by0, by1)): bloque(bm, *a, D + .2, D + .37, NEG, .02)
tr = [(0, 0), (.16, 0), (.22, .5), (.28, -.3), (.34, 0), (.46, 0), (.52, 2.2), (.6, -2.1), (.67, .6), (.72, 0), (1, 0)]; tr = [V((bx0 + .9 + t * (bx1 - bx0 - 1.8), (by0 + by1) / 2 + h)) for t, h in tr]
for a, b in zip(tr, tr[1:]):
    q = (b - a).normalized(); q = V((-q.y, q.x)) * .17; serie(bm, [[V((p.x, p.y, z)) for p in (a - q, b - q, b + q, a + q)] for z in (D + .2, D + .37)], NEG)
objeto("Escaner_Etiqueta", malla(bm, "Escaner_Etiqueta", 20), esc)

# ---------- cable: sale del pasacables, hace un arco y entra en la mesa por una clavija como las demás
src = OB["Cable_Conector_Caja_Tele_1"]; FIN, KC = V((60, 37, 0)), .7
co = OB.new("Escaner_Conector", src.data.copy()); co.data.name = "Escaner_Conector"; col.objects.link(co); co.parent = esc; co.data.materials.clear(); co.data.materials.append(mats[PLA])
co.matrix_local = Matrix.Translation((FIN + V((0, 0, 8 * KC - .2))) / 1000) @ Matrix.Scale(KC, 4)
q = [V((0, 59, zc)), V((0, 80, zc + 2)), FIN + V((2, 14, 50)), FIN + V((0, 0, 9.5))]; N, r, n = 48, 2.8, 12
pt = [q[0] * (1 - t) ** 3 + q[1] * 3 * t * (1 - t) ** 2 + q[2] * 3 * t * t * (1 - t) + q[3] * t ** 3 for t in (i / N for i in range(N + 1))]
bm = bmesh.new(); an = []; u = V((1, 0, 0))
for i, p in enumerate(pt):
    t = ((q[1] - q[0]) if i == 0 else (q[3] - q[2]) if i == N else pt[i + 1] - pt[i - 1]).normalized(); u = (u - t * u.dot(t)).normalized(); w = t.cross(u)
    an.append([p + (u * math.cos(2 * math.pi * k / n) + w * math.sin(2 * math.pi * k / n)) * r for k in range(n)])
serie(bm, an, CAB); objeto("Escaner_Cable", malla(bm, "Escaner_Cable", 60), esc)
bpy.context.view_layer.update()

# ---------- comprobaciones
def arb(o): return BVHTree.FromPolygons([o.matrix_world @ v.co for v in o.data.vertices], [tuple(q.vertices) for q in o.data.polygons])
mios = [o for o in OB if o.name.startswith("Escaner")]; todos = [o.matrix_world @ v.co for o in mios for v in o.data.vertices]
print("ES triangulos:", {o.name: sum(len(q.vertices) - 2 for q in o.data.polygons) for o in mios})
print("ES x %.3f..%.3f  y %.3f..%.3f  z %.3f..%.3f" % tuple(f(p[i] for p in todos) for i in range(3) for f in (min, max)), " titulo hasta %.1f, lineas hasta %.1f mm" % (xt, max(fin)))
ce = sorted((min((t.find_nearest(p, .1)[3] or 9) for p in todos[::7]), n) for n, t in ((o.name, arb(o)) for o in OB if o.type == "MESH" and o not in mios and o != casco and o.data.polygons))[:2]
print("ES lo mas cercano:", [(n, round(d * 1000)) for d, n in ce], "mm")
if "--save" in sys.argv:
    bpy.ops.wm.save_mainfile(); print("GUARDADO")
