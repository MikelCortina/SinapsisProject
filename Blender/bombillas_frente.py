# Cuatro bombillas pequeñas con jaula en el frente de la mesa, una debajo de cada Interruptor_N, saliendo de la pared.
#   Bombilla_N (casquillo y jaula)  >  Bombilla_N_Cristal (ampolla, material emisivo aparte; origen en su centro)
# Lee la posición actual de los interruptores. No corta la pared.
# Uso: blender -b Capsula.blend --factory-startup --python bombillas_frente.py -- [--save]
# Idempotente: borra Bombilla_* y las vuelve a crear (se pierden los retoques a mano en ellas).
import bpy, bmesh, sys, math
from mathutils import Vector as V, Matrix
from mathutils.bvhtree import BVHTree

BAJA = 0.0160           # cuánto queda el eje por debajo del centro del interruptor (m)
RJ, HILO = 3.9, 0.30    # mm: radio de la jaula y del alambre
ALAMBRES, TILE = 6, 0.4
if bpy.context.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
for o in list(bpy.data.objects):
    if o.name.startswith("Bombilla_"): bpy.data.objects.remove(o, do_unlink=True)
for m in list(bpy.data.meshes):
    if m.name.startswith("Bombilla_") and not m.users: bpy.data.meshes.remove(m)

def material(n, c, ru, emi=0):
    m = bpy.data.materials.get(n)
    if not m:
        m = bpy.data.materials.new(n); m.use_nodes = True; m.diffuse_color = (*c, 1); m.roughness = ru
        p = next(q for q in m.node_tree.nodes if q.type == "BSDF_PRINCIPLED")
        p.inputs["Base Color"].default_value = (*c, 1); p.inputs["Roughness"].default_value = ru
        if emi: p.inputs["Emission Color"].default_value = (*c, 1); p.inputs["Emission Strength"].default_value = emi
    return m
m_neg, m_luz = material("VPC_Negro", (0.012, 0.012, 0.014), .5), material("Bombilla_Luz", (1.0, 0.50, 0.14), .3, 6)

def serie(bm, an, cierra=False):
    an = [[bm.verts.new(p) for p in a] for a in an]; n = len(an[0])
    c = [bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i])) for a, b in zip(an, an[1:] + (an[:1] if cierra else [])) for i in range(n)]
    if not cierra: c += [bm.faces.new(an[0]), bm.faces.new(an[-1])]
    bmesh.ops.recalc_face_normals(bm, faces=c)
def torno(bm, perfil, n, cierra=False): serie(bm, [[V((r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n), z)) for k in range(n)] for r, z in perfil], cierra)
def aro(bm, r, z, h, n=24): torno(bm, [(r + h * math.cos(a), z + h * math.sin(a)) for a in (2 * math.pi * k / 6 for k in range(6))], n, True)
def malla(bm, nombre, mat, ang=40):
    bmesh.ops.scale(bm, vec=(0.001,) * 3, verts=bm.verts); bm.normal_update()
    for f in bm.faces: f.smooth = True
    for e in bm.edges: e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(0) < math.radians(ang)
    uv = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        i = max(range(3), key=lambda i: abs(f.normal[i])); a, b = [(1, 2), (0, 2), (0, 1)][i]
        for l in f.loops: l[uv].uv = (l.vert.co[a] / TILE, l.vert.co[b] / TILE)
    m = bpy.data.meshes.new(nombre); bm.to_mesh(m); bm.free(); m.materials.append(mat); return m

bm = bmesh.new()        # Z = hacia fuera de la pared
torno(bm, [(4.7, -.2), (4.7, .7), (4.3, 1.1), (3.5, 1.15), (3.2, 2.5), (2.2, 2.9), (1.75, 3.6)], 24)     # base y portalámparas
perfil = [(RJ - .5, .9), (RJ, 2.0), (RJ, 4.6), (RJ, 7.2)] + [(1.1 + (RJ - 1.1) * math.cos(a), 7.2 + 4.2 * math.sin(a)) for a in (math.pi / 2 * k / 5 for k in range(1, 6))]
for k in range(ALAMBRES):
    a = 2 * math.pi * (k + .5) / ALAMBRES; e, t = V((math.cos(a), math.sin(a), 0)), V((-math.sin(a), math.cos(a), 0)); pts = [e * r + V((0, 0, z)) for r, z in perfil]; an = []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized(); n = t.cross(d)
        an.append([p + (t * math.cos(2 * math.pi * j / 6) + n * math.sin(2 * math.pi * j / 6)) * HILO for j in range(6)])
    serie(bm, an)
aro(bm, RJ, 4.6, .34); aro(bm, RJ, 7.4, .34)
torno(bm, [(1.5, 11.0), (1.5, 11.5), (1.1, 11.8)], 16)
m_jaula = malla(bm, "Bombilla_Jaula", m_neg)
bm = bmesh.new(); CZ = 6.6     # ampolla en forma de pera
torno(bm, [(r, z - CZ) for r, z in ((1.35, 3.2), (1.4, 4.0), (1.75, 4.9), (2.3, 5.9), (2.65, 6.9), (2.7, 7.6), (2.45, 8.5), (1.9, 9.25), (1.1, 9.75), (.4, 9.93))], 20)
m_cris = malla(bm, "Bombilla_Cristal", m_luz, 60)

ints = sorted((o for o in bpy.data.objects if o.name.startswith("Interruptor_") and not o.parent), key=lambda o: o.matrix_world.translation.x)
if len(ints) != 4: raise SystemExit("ERROR: esperaba 4 interruptores y hay %d" % len(ints))
casco = bpy.data.objects["Plane.001"]; col = casco.users_collection[0]; M = casco.matrix_world
arbol = BVHTree.FromPolygons([M @ v.co for v in casco.data.vertices], [tuple(q.vertices) for q in casco.data.polygons])
for k, i in enumerate(ints):
    p = i.matrix_world.translation; h, n, _, _ = arbol.ray_cast(V((p.x, -0.45, p.z - BAJA)), V((0, 1, 0)))
    if h is None or abs(h.y - p.y) > .001: raise SystemExit("ERROR: no encuentro la pared debajo de " + i.name)
    for j in range(16):     # la base tiene que apoyar entera en plano
        a = 2 * math.pi * j / 16; q = arbol.ray_cast(V((h.x + .0047 * math.cos(a), -0.45, h.z + .0047 * math.sin(a))), V((0, 1, 0)))[0]
        if q is None or abs(q.y - h.y) > .0003: raise SystemExit("ERROR: la bombilla %d pisa una ranura o un borde" % (k + 1))
    b = bpy.data.objects.new("Bombilla_%d" % (k + 1), m_jaula); col.objects.link(b)
    b.matrix_world = Matrix.Translation(h) @ Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0))).to_4x4()
    c = bpy.data.objects.new("Bombilla_%d_Cristal" % (k + 1), m_cris); col.objects.link(c); c.parent = b; c.location = (0, 0, CZ / 1000)
bpy.context.view_layer.update()
def arb(o): return BVHTree.FromPolygons([o.matrix_world @ v.co for v in o.data.vertices], [tuple(q.vertices) for q in o.data.polygons])
otros = [(o.name, arb(o), [o.matrix_world @ v.co for v in o.data.vertices]) for o in bpy.data.objects if o.type == "MESH" and len(o.data.polygons) and o != casco and not o.name.startswith("Bombilla_")]
print("BF triangulos por bombilla:", sum(len(q.vertices) - 2 for m in (m_jaula, m_cris) for q in m.polygons))
for k in range(1, 5):
    b = bpy.data.objects["Bombilla_%d" % k]; t = arb(b); c = arb(bpy.data.objects["Bombilla_%d_Cristal" % k])
    d, n = min((min(min(tt.find_nearest(b.matrix_world @ v.co)[3] for v in b.data.vertices), min(t.find_nearest(p)[3] for p in ps)), n) for n, tt, ps in otros)
    print("BF Bombilla_%d en (%.3f, %.3f): lo mas cercano %s a %.1f mm" % (k, b.location.x, b.location.z, n, d * 1000))
if "--save" in sys.argv:
    bpy.ops.wm.save_mainfile(); print("GUARDADO")
