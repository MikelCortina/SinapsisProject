# Cables en arco hacia fuera (salen del frente de la clavija y vuelven) entre los conectores de las memorias (RAM_Conector_*): por cada par de vecinos, uno por arriba
# y otro por abajo, con una clavija en cada extremo del conector. Lee la posición actual de los conectores.
# Uso: blender -b Capsula.blend --factory-startup --python cables_ram.py -- [--save]
# Idempotente: solo borra y rehace RAM_Cable_* y RAM_Clavija_*. Si se relanza memorias_ram.py, relanzar después este.
import bpy, bmesh, sys, math
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

R = 0.0006                          # radio del cable
ARCO = (0.0080, 0.0073, 0.0085, 0.0076, 0.0082, 0.0072, 0.0079)     # cuánto sale cada uno hacia fuera (varía un poco)
CAIDA = 0.0016                      # lo que cae por su peso en el centro
CON_L = 0.033                       # largo del conector (memorias_ram.py)
EJE_Y, EJE_Z, EJE_X, SALE = 0.0014, 0.0017, 0.00105, 0.0041     # eje por encima del conector, centro de la clavija, separación de las dos salidas, fin de la boquilla
TRAMOS, LADOS, TILE = 24, 10, 0.4

if bpy.context.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
PRE = ("RAM_Cable_", "RAM_Clavija_")
for o in list(bpy.data.objects):
    if o.name.startswith(PRE): bpy.data.objects.remove(o, do_unlink=True)
for m in list(bpy.data.meshes):
    if m.name.startswith(PRE) and not m.users: bpy.data.meshes.remove(m)
cons = sorted((o for o in bpy.data.objects if o.name.startswith("RAM_Conector_")), key=lambda o: o.matrix_world.translation.x)
if len(cons) < 2: raise SystemExit("ERROR: no hay conectores RAM_Conector_*")
col = cons[0].users_collection[0]
def material(n, c):
    m = bpy.data.materials.get(n)
    if not m:
        m = bpy.data.materials.new(n); m.use_nodes = True; m.diffuse_color = (*c, 1); m.roughness = .5
        p = next(q for q in m.node_tree.nodes if q.type == "BSDF_PRINCIPLED")
        p.inputs["Base Color"].default_value = (*c, 1); p.inputs["Roughness"].default_value = .5
    return m
m_cab, m_cla = material("RAM_Cable", (0.02, 0.02, 0.022)), material("RAM_Plastico", (0.012, 0.012, 0.014))

def tubo(bm, pts, radios, n):
    """tubo cerrado por los extremos a lo largo de una línea de puntos"""
    u = None; an = []
    for k, p in enumerate(pts):
        t = (pts[min(k + 1, len(pts) - 1)] - pts[max(k - 1, 0)]).normalized()
        u = ((u or (Vector((0, 1, 0)) if abs(t.y) < .8 else Vector((1, 0, 0)))) - t * t.dot(u or (Vector((0, 1, 0)) if abs(t.y) < .8 else Vector((1, 0, 0))))).normalized()
        v = t.cross(u)
        an.append([bm.verts.new(p + (u * math.cos(2 * math.pi * i / n) + v * math.sin(2 * math.pi * i / n)) * radios[k]) for i in range(n)])
    for a, b in zip(an, an[1:]):
        for i in range(n): bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bm.faces.new(an[0]); bm.faces.new(an[-1])

def malla(bm, nombre, mat):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces: f.smooth = True
    for e in bm.edges: e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(0) < math.radians(40)
    uv = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        i = max(range(3), key=lambda i: abs(f.normal[i])); a, b = [(1, 2), (0, 2), (0, 1)][i]
        for l in f.loops: l[uv].uv = (l.vert.co[a] / TILE, l.vert.co[b] / TILE)
    m = bpy.data.meshes.new(nombre); bm.to_mesh(m); bm.free(); m.materials.append(mat); return m

clav = {}
def clavija(s, lados):
    """s = extremo del conector (+1/-1 en su Y local); lados = hacia qué X locales salen cables"""
    if (s, lados) not in clav:
        bm = bmesh.new()
        r = bmesh.ops.create_cube(bm, size=1)
        bmesh.ops.scale(bm, vec=(0.0040, 0.0030, 0.0026), verts=r["verts"])
        bmesh.ops.translate(bm, vec=(0, s * (CON_L / 2 + 0.0013), EJE_Z), verts=r["verts"])
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.0003, segments=1, affect="EDGES")
        for q in lados:
            pts = [Vector((q * EJE_X, s * (CON_L / 2 + EJE_Y), z)) for z in (0.0027, 0.0034, 0.00341, SALE)]
            tubo(bm, pts, (0.00095, 0.00095, 0.00085, 0.00075), LADOS)
        clav[s, lados] = malla(bm, "RAM_Clavija_%s%d" % ("a" if s > 0 else "b", len(lados)), m_cla)
    return clav[s, lados]

hechos = []
for cara, w in (("Sup", 1), ("Inf", -1)):
    eje = []
    for k, c in enumerate(cons):
        Mc = c.matrix_world; s = w if (Mc.to_3x3() @ Vector((0, 1, 0))).z > 0 else -w
        qx = 1 if (Mc.to_3x3() @ Vector((1, 0, 0))).x > 0 else -1
        lados = tuple(sorted(([-qx] if k else []) + ([qx] if k < len(cons) - 1 else [])))
        o = bpy.data.objects.new("RAM_Clavija_%s_%d" % (cara, k + 1), clavija(s, lados)); col.objects.link(o); o.parent = c
        eje.append({d: Mc @ Vector((qx * d * EJE_X, s * (CON_L / 2 + EJE_Y), SALE - 0.0004)) for d in (-1, 1)})
        eje[-1]["n"] = (Mc.to_3x3() @ Vector((0, 0, 1))).normalized()
    for k in range(len(cons) - 1):
        a, b, n = eje[k][1], eje[k + 1][-1], eje[k]["n"]; cen = (a + b) / 2
        h = ARCO[(k + (3 if w < 0 else 0)) % len(ARCO)] / 0.75; sesgo = 0.08 * math.sin(2.4 * k + w)
        p1, p2 = a + n * h * (1 + sesgo), b + n * h * (1 - sesgo)      # Bézier: sale y entra perpendicular a la pared
        pts = []
        for i in range(TRAMOS + 1):
            t = i / TRAMOS; u = 1 - t
            pts.append(a * u ** 3 + p1 * 3 * u * u * t + p2 * 3 * u * t * t + b * t ** 3
                       - Vector((0, 0, CAIDA * math.sin(math.pi * t) ** 2)) - cen)
        bm = bmesh.new(); tubo(bm, pts, [R] * len(pts), LADOS)
        o = bpy.data.objects.new("RAM_Cable_%s_%d" % (cara, k + 1), malla(bm, "RAM_Cable_%s_%d" % (cara, k + 1), m_cab))
        col.objects.link(o); o.matrix_world = Matrix.Translation(cen); hechos.append(o)
bpy.context.view_layer.update()

# comprobación: distancia de cada cable (sin los extremos, que entran en la boquilla) a todo lo demás
def arbol(o): return BVHTree.FromPolygons([o.matrix_world @ v.co for v in o.data.vertices], [tuple(p.vertices) for p in o.data.polygons])
arb = [(o.name, arbol(o)) for o in bpy.data.objects if o.type == "MESH" and len(o.data.polygons) and not o.name.startswith(PRE)]
for o in hechos:
    vs = [o.matrix_world @ v.co for v in o.data.vertices][LADOS * 2:-LADOS * 2]
    t0 = arbol(o); choca = [n for n, t in arb if t0.overlap(t)]
    d, n = min((min(t.find_nearest(p)[3] for p in vs), n) for n, t in arb)
    print("CABLE %s  lo mas cercano: %s a %.2f mm  cruces: %s" % (o.name, n, d * 1000, choca or "ninguno"))
print("CABLE triangulos:", sum(len(p.vertices) - 2 for o in bpy.data.objects if o.name.startswith(PRE) for p in o.data.polygons))
if "--save" in sys.argv:
    bpy.ops.wm.save_mainfile(); print("GUARDADO")
