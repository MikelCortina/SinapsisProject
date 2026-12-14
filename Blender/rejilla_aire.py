# Salida de aire en el panel central del hueco de la mesa, debajo del ventilador grande: marco con lamas verticales
# inclinadas, fondo oscuro, un asa a cada lado y cuatro tornillos. No corta la pared: va apoyada.
#   Rejilla_Aire (marco, asas, tornillos)  >  Rejilla_Aire_Lamas (hijo)
# Uso: blender -b Capsula.blend --factory-startup --python rejilla_aire.py -- [--save]
# Idempotente: borra Rejilla_Aire* y la vuelve a crear (se pierden los retoques a mano en ella).
import bpy, bmesh, sys, math
from mathutils import Vector as V, Matrix
from mathutils.bvhtree import BVHTree

CENTRO_X, CENTRO_Z = 0.0, 0.029         # en la pared (m)
# medidas en mm; X = ancho, Y = alto, Z = hacia fuera
W, H, FONDO = 35.0, 17.0, 7.0           # medio ancho, medio alto y grueso del marco
w, h = 25.0, 12.6                       # medio hueco
LAMAS, PASO, CUERDA, GRUESO, ANG = 12, 4.1, 4.6, 0.95, math.radians(64)    # más ángulo = más abierta vista de frente
ASA_X, ASA_Y, ASA_Z, ASA_R = 30.0, 8.5, 13.0, 0.95
TILE = 0.4
MATS = {"VPC_Marco": ((0.30, 0.31, 0.32), .6), "VPC_Negro": ((0.012, 0.012, 0.014), .5), "VPC_Metal": ((0.62, 0.63, 0.65), .35)}
MARCO, NEGRO, METAL = range(3)

if bpy.context.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
for o in list(bpy.data.objects):
    if o.name.startswith("Rejilla_Aire"): bpy.data.objects.remove(o, do_unlink=True)
for m in list(bpy.data.meshes):
    if m.name.startswith("Rejilla_Aire") and not m.users: bpy.data.meshes.remove(m)
mats = []
for n, (c, ru) in MATS.items():
    m = bpy.data.materials.get(n)
    if not m:
        m = bpy.data.materials.new(n); m.use_nodes = True; m.diffuse_color = (*c, 1); m.roughness = ru
        p = next(q for q in m.node_tree.nodes if q.type == "BSDF_PRINCIPLED")
        p.inputs["Base Color"].default_value = (*c, 1); p.inputs["Roughness"].default_value = ru
    mats.append(m)

def serie(bm, anillos, mat, tapa0=True, tapa1=True, mat1=None):
    an = [[bm.verts.new(p) for p in a] for a in anillos]; n = len(an[0])
    c = [bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i])) for a, b in zip(an, an[1:]) for i in range(n)]
    if tapa0: c.append(bm.faces.new(an[0]))
    if tapa1: c.append(bm.faces.new(an[-1]))
    bmesh.ops.recalc_face_normals(bm, faces=c)
    for f in c: f.material_index = mat
    if mat1 is not None: c[-1].material_index = mat1
def rect(x, y, z): return [V((-x, -y, z)), V((x, -y, z)), V((x, y, z)), V((-x, y, z))]
def disco(c, r, z, n): return [V((c[0] + r * math.cos(2 * math.pi * k / n), c[1] + r * math.sin(2 * math.pi * k / n), z)) for k in range(n)]
def tubo(bm, pts, r, n, mat):
    an = []; u = V((1, 0, 0))           # las asas están en un plano X = constante
    for k, p in enumerate(pts):
        t = (pts[min(k + 1, len(pts) - 1)] - pts[max(k - 1, 0)]).normalized(); v = t.cross(u)
        an.append([p + (u * math.cos(2 * math.pi * i / n) + v * math.sin(2 * math.pi * i / n)) * r for i in range(n)])
    serie(bm, an, mat)
def malla(bm, nombre):
    bmesh.ops.scale(bm, vec=(0.001,) * 3, verts=bm.verts); bm.normal_update()
    for f in bm.faces: f.smooth = True
    for e in bm.edges: e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(0) < math.radians(35)
    uv = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        i = max(range(3), key=lambda i: abs(f.normal[i])); a, b = [(1, 2), (0, 2), (0, 1)][i]
        for l in f.loops: l[uv].uv = (l.vert.co[a] / TILE, l.vert.co[b] / TILE)
    m = bpy.data.meshes.new(nombre); bm.to_mesh(m); bm.free()
    for q in mats: m.materials.append(q)
    return m

bm = bmesh.new()
# marco en una sola pieza: lateral, bisel, frente, escalón hacia el hueco y fondo oscuro
serie(bm, [rect(W, H, -0.3), rect(W, H, FONDO - 0.6), rect(W - 0.6, H - 0.6, FONDO), rect(w + 1.0, h + 1.0, FONDO), rect(w + 1.0, h + 1.0, FONDO - 0.6),
           rect(w, h, FONDO - 0.6), rect(w, h, 0.6)], MARCO, mat1=NEGRO)
for s in (-1, 1):
    x = s * ASA_X; r = 2.2; pts = [V((x, -ASA_Y, FONDO - 0.3))]         # asa
    for c, a0 in ((V((x, -ASA_Y + r, ASA_Z - r)), math.pi), (V((x, ASA_Y - r, ASA_Z - r)), math.pi / 2)):
        for k in range(7):
            a = a0 - math.pi / 2 * k / 6; pts.append(c + V((0, r * math.cos(a), r * math.sin(a))))
    tubo(bm, pts + [V((x, ASA_Y, FONDO - 0.3))], ASA_R, 12, METAL)
    for y in (-ASA_Y, ASA_Y): serie(bm, [disco((x, y), 1.7, FONDO - 0.2, 16), disco((x, y), 1.7, FONDO + 0.5, 16), disco((x, y), 1.4, FONDO + 0.8, 16)], METAL)
    for t in (-1, 1):                                                   # tornillos con ranura
        c = (s * 32.0, t * 14.0); serie(bm, [disco(c, 1.25, FONDO - 0.2, 14), disco(c, 1.25, FONDO + 0.3, 14), disco(c, 0.95, FONDO + 0.55, 14)], METAL)
        a = 0.6 * s * t; d, e = V((math.cos(a), math.sin(a), 0)) * .85, V((-math.sin(a), math.cos(a), 0)) * .14; cc = V((*c, 0))
        serie(bm, [[cc + p + V((0, 0, z)) for p in (-d - e, d - e, d + e, -d + e)] for z in (FONDO + .4, FONDO + .58)], NEGRO)
m_marco = malla(bm, "Rejilla_Aire")

bm = bmesh.new()
d, g = V((math.cos(ANG), 0, math.sin(ANG))) * CUERDA / 2, V((-math.sin(ANG), 0, math.cos(ANG))) * GRUESO / 2
for k in range(LAMAS):
    c = V(((k - (LAMAS - 1) / 2) * PASO, 0, 3.75)); b = d * 0.94       # canto delantero y trasero rematados
    per = [-d, -b - g, b - g, d, b + g, -b + g]
    serie(bm, [[c + p + V((0, y, 0)) for p in per] for y in (-h - .3, h + .3)], MARCO)
m_lam = malla(bm, "Rejilla_Aire_Lamas")

casco = bpy.data.objects["Plane.001"]; col = casco.users_collection[0]; M = casco.matrix_world
arbol = BVHTree.FromPolygons([M @ v.co for v in casco.data.vertices], [tuple(q.vertices) for q in casco.data.polygons])
di = V((0, 1, 0)); hit, n, _, _ = arbol.ray_cast(V((CENTRO_X, -0.5, CENTRO_Z)), di)
if hit is None: raise SystemExit("ERROR: no encuentro la pared")
if n.dot(di) > 0: n = -n
ez = n.normalized(); ey = (V((0, 0, 1)) - ez * ez.z).normalized(); ex = ey.cross(ez)
for i in range(-5, 6):
    for j in range(-4, 5):
        q0 = hit + ex * i * W / 5000 + ey * j * H / 4000; q = arbol.ray_cast(q0 + ez * 0.02, -ez)[0]
        if q is None or abs((q - q0).dot(ez)) > 0.0003: raise SystemExit("ERROR: la rejilla no cabe en la zona plana del panel")
marco = bpy.data.objects.new("Rejilla_Aire", m_marco); lam = bpy.data.objects.new("Rejilla_Aire_Lamas", m_lam)
col.objects.link(marco); col.objects.link(lam); lam.parent = marco
marco.matrix_world = Matrix.Translation(hit) @ Matrix((ex, ey, ez)).transposed().to_4x4()
bpy.context.view_layer.update()

def arb(o): return BVHTree.FromPolygons([o.matrix_world @ v.co for v in o.data.vertices], [tuple(q.vertices) for q in o.data.polygons])
print("RA triangulos:", sum(len(q.vertices) - 2 for m in (m_marco, m_lam) for q in m.polygons))
tm = arb(marco); res = []
for o in bpy.data.objects:
    if o.type != "MESH" or not len(o.data.polygons) or o == casco or o.name.startswith("Rejilla_Aire"): continue
    t = arb(o); res.append((min(min(t.find_nearest(marco.matrix_world @ v.co)[3] for v in m_marco.vertices), min(tm.find_nearest(o.matrix_world @ v.co)[3] for v in o.data.vertices)), o.name, len(t.overlap(tm))))
print("RA lo mas cercano:", ["%s a %.1f mm (cruces %d)" % (n, x * 1000, c) for x, n, c in sorted(res)[:4]])
if "--save" in sys.argv:
    bpy.ops.wm.save_mainfile(); print("GUARDADO")
