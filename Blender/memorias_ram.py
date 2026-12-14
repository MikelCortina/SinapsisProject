# Ocho módulos de memoria (tipo SIMM de 8 chips) enchufados en conectores verticales, en la franja alta
# del hueco de la mesa, encima de los ventiladores. No corta ninguna pared: los conectores van apoyados.
# La tarjeta es un objeto hijo del conector (se puede sacar moviéndola en su Z local).
# Los chips miran siempre hacia el centro para que se vean desde delante.
# Uso: blender -b Capsula.blend --factory-startup --python memorias_ram.py -- [--save]
# Idempotente: borra RAM_* y los vuelve a crear (se pierden los retoques hechos a mano en ellos).
import bpy, bmesh, sys, math
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

N, X_EXT, Z_C = 8, 0.075, 0.1650    # cuántas, |x| de las de los extremos y altura del centro
LARGO, ALTO = 30.0, 7.5             # tarjeta (todo lo de abajo en mm)
GROSOR = 0.7
CON_L, CON_A, CON_H = 33.0, 5.2, 3.2    # conector: largo, ancho, alto
PARED = 0.7
FONDO = 2.2                         # altura a la que queda el canto de contactos
TILE = 0.4
COLORES = {"RAM_Placa": (0.01, 0.13, 0.07, 0, .45), "RAM_Plastico": (0.012, 0.012, 0.014, 0, .5),
           "RAM_Oro": (0.83, 0.56, 0.2, 1, .3), "RAM_Estano": (0.65, 0.65, 0.62, 1, .35),
           "RAM_Condensador": (0.75, 0.36, 0.04, 0, .5)}
PLACA, PLAST, ORO, ESTANO, COND = range(5)

if bpy.context.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
for o in list(bpy.data.objects):
    if o.name.startswith("RAM_"): bpy.data.objects.remove(o, do_unlink=True)
for m in list(bpy.data.meshes):
    if m.name.startswith("RAM_") and not m.users: bpy.data.meshes.remove(m)
mats = []
for n, (r, g, b, me, ru) in COLORES.items():
    m = bpy.data.materials.get(n)
    if not m:
        m = bpy.data.materials.new(n); m.use_nodes = True; m.diffuse_color = (r, g, b, 1); m.metallic = me; m.roughness = ru
        p = next(q for q in m.node_tree.nodes if q.type == "BSDF_PRINCIPLED")
        p.inputs["Base Color"].default_value = (r, g, b, 1); p.inputs["Metallic"].default_value = me; p.inputs["Roughness"].default_value = ru
    mats.append(m)

casco = bpy.data.objects["Plane.001"]; col = casco.users_collection[0]; M = casco.matrix_world
arbol = BVHTree.FromPolygons([M @ v.co for v in casco.data.vertices], [tuple(p.vertices) for p in casco.data.polygons])

def caja(bm, x, y, z, mat, quita="", bisel=0):
    """caja de x[0]..x[1] etc.; quita = caras que no se ven ('-x', '+z'...); bisel encoge la cara +x"""
    v = [bm.verts.new((x[i], y[j] + (bisel if i and not j else -bisel if i else 0), z[k] + (bisel if i and not k else -bisel if i else 0)))
         for i in (0, 1) for j in (0, 1) for k in (0, 1)]
    for n, c in (("-x", (0, 1, 3, 2)), ("+x", (4, 6, 7, 5)), ("-y", (0, 4, 5, 1)), ("+y", (2, 3, 7, 6)), ("-z", (0, 2, 6, 4)), ("+z", (1, 5, 7, 3))):
        if n not in quita.split(): bm.faces.new([v[i] for i in c]).material_index = mat

def malla(bm, nombre):
    bmesh.ops.scale(bm, vec=(0.001,) * 3, verts=bm.verts); bm.normal_update()
    uv = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        i = max(range(3), key=lambda i: abs(f.normal[i])); a, b = [(1, 2), (0, 2), (0, 1)][i]
        for l in f.loops: l[uv].uv = (l.vert.co[a] / TILE, l.vert.co[b] / TILE)
    m = bpy.data.meshes.new(nombre); bm.to_mesh(m); bm.free()
    for q in mats: m.materials.append(q)
    return m

# ---------- conector: X = ancho, Y = largo (vertical en la pared), Z = hacia fuera ----------
bm = bmesh.new()
a, l, i = CON_A / 2, CON_L / 2, CON_A / 2 - PARED
caja(bm, (-a, a), (-l, l), (-0.3, 0.9), PLAST, "-z")
caja(bm, (-a, -i), (-l, l), (0.9, CON_H), PLAST, "-z")
caja(bm, (i, a), (-l, -2.2), (0.9, CON_H), PLAST, "-z")         # la muesca de posición, en el lado de los chips
caja(bm, (i, a), (2.2, l), (0.9, CON_H), PLAST, "-z")
caja(bm, (i, a), (-2.2, 2.2), (0.9, 1.7), PLAST, "-z")
for s in (-1, 1):
    y = sorted((s * l, s * (l - PARED))); caja(bm, (-i, i), y, (0.9, CON_H), PLAST, "-z")
    y = sorted((s * (LARGO / 2 + 0.05), s * (LARGO / 2 + 0.85)))
    caja(bm, (-0.8, 0.8), y, (0.9, 7.2), ESTANO, "-z")          # pestañas que sujetan la tarjeta
    y = sorted((s * (LARGO / 2 - 0.9), s * (LARGO / 2 + 0.85)))
    caja(bm, (-0.8, -GROSOR / 2 - 0.02), y, (5.6, 6.5), ESTANO)
caja(bm, (-0.75, 0.75), (-LARGO / 2, LARGO / 2), (0.9, 2.6), PLAST, "-z")   # ranura donde entra la tarjeta
for s in (-1, 1):
    for k in range(18):
        y = (k - 8.5) * 1.68; x = s * 1.32
        caja(bm, (x - 0.2, x + 0.2), (y - 0.2, y + 0.2), (0.9, 2.9), ORO, "-z")
m_con = malla(bm, "RAM_Conector")

# ---------- tarjeta: medidas sacadas de la foto (píxeles) ----------
Y = lambda px: (px - 489) * LARGO / 714
Z = lambda py: FONDO + (py - 527) * ALTO / 158
g = GROSOR / 2
bm = bmesh.new()
def circ(cy, cz, r, n, a0=0, a1=2 * math.pi, fin=False):
    return [(cy + r * math.cos(a0 + (a1 - a0) * k / n), cz + r * math.sin(a0 + (a1 - a0) * k / n)) for k in range(n + (1 if fin else 0))]
borde = [(Y(132), Z(527))] + circ(Y(491), Z(527), 0.55, 8, math.pi, 0, True) + [(Y(828), Z(527)), (Y(828), Z(567)), (Y(846), Z(567)), (Y(846), Z(685)), (Y(132), Z(685))]
lazos = [borde, circ(Y(152), Z(592), 0.42, 12), circ(Y(823), Z(592), 0.42, 12)]
ar = []
for lz in lazos:
    vs = [bm.verts.new((-g, y, z)) for y, z in lz]
    ar += [bm.edges.new((vs[k], vs[(k + 1) % len(vs)])) for k in range(len(vs))]
bmesh.ops.triangle_fill(bm, edges=ar, use_beauty=True)
ext = bmesh.ops.extrude_face_region(bm, geom=list(bm.faces), use_keep_orig=True)
bmesh.ops.translate(bm, vec=(GROSOR, 0, 0), verts=[v for v in ext["geom"] if isinstance(v, bmesh.types.BMVert)])
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
assert all(len(e.link_faces) == 2 for e in bm.edges), "placa abierta"
for x0, x1, n in ((170, 474, 18), (508, 803, 18)):              # contactos, por las dos caras
    p = (x1 - x0) / n
    for k in range(n):
        y = (Y(x0 + p * (k + .16)), Y(x0 + p * (k + .84)))
        caja(bm, (g, g + 0.06), y, (Z(529), Z(549)), ORO, "-x")
        caja(bm, (-g - 0.06, -g), y, (Z(529), Z(549)), ORO, "+x")
for cx in (202, 285, 369, 452, 535, 616, 698, 779):
    caja(bm, (g + 0.12, g + 0.80), (Y(cx - 24), Y(cx + 24)), (Z(561), Z(664)), PLAST, "-x", 0.10)
    for s in (-1, 1):
        for k in range(8):                                      # patillas
            z = Z(561) + (k + .5) * (Z(664) - Z(561)) / 8
            caja(bm, (g, g + 0.36), sorted((Y(cx + s * 23), Y(cx + s * 33))), (z - 0.13, z + 0.13), ESTANO, "-x " + ("+y" if s < 0 else "-y"))
for cx, cy in [(x, 677) for x in (202, 274, 356, 437, 517, 611, 686, 764)] + [(272, 554), (491, 555)]:     # cerámicos
    for x0, x1, mt, h in ((-14, -8, ESTANO, .40), (-8, 8, COND, .36), (8, 14, ESTANO, .40)):
        caja(bm, (g, g + h), (Y(cx + x0), Y(cx + x1)), (Z(cy - 6), Z(cy + 6)), mt, "-x")
for cx in (145, 832):                                           # tántalos amarillos
    caja(bm, (g, g + 0.75), (Y(cx - 11), Y(cx + 11)), (Z(619), Z(661)), COND, "-x", 0.06)
m_tar = malla(bm, "RAM_Tarjeta")

hechos = []
for k in range(N):
    x = -X_EXT + 2 * X_EXT * k / (N - 1); org = Vector((x, -0.5, Z_C)); d = Vector((0, 1, 0))
    h, n, _, _ = arbol.ray_cast(org, d)
    if h is None: raise SystemExit("ERROR: no encuentro la pared")
    if n.dot(d) > 0: n = -n
    ez = n.normalized(); ey = (Vector((0, 0, 1)) - ez * ez.z).normalized()
    if x > 0: ey = -ey                                          # las de la derecha, giradas: chips hacia el centro
    ex = ey.cross(ez)
    for sx in (-1, 0, 1):                                       # la pared tiene que ser plana bajo el conector
        for sy in (-1, -.5, 0, .5, 1):
            p = h + ex * sx * CON_A / 2000 + ey * sy * CON_L / 2000; q = arbol.ray_cast(p + ez * 0.015, -ez)[0]
            if q is None or abs((q - p).dot(ez)) > 0.0003: raise SystemExit("ERROR: el conector %d no apoya en plano" % (k + 1))
    c = bpy.data.objects.new("RAM_Conector_%d" % (k + 1), m_con); col.objects.link(c)
    c.matrix_world = Matrix.Translation(h) @ Matrix((ex, ey, ez)).transposed().to_4x4()
    t = bpy.data.objects.new("RAM_Tarjeta_%d" % (k + 1), m_tar); col.objects.link(t); t.parent = c
    hechos.append((c, h))
bpy.context.view_layer.update()
tri = lambda m: sum(len(p.vertices) - 2 for p in m.polygons)
print("RAM triangulos: conector %d + tarjeta %d, x%d" % (tri(m_con), tri(m_tar), N))
dg = bpy.context.evaluated_depsgraph_get(); arb = []
for o in bpy.data.objects:
    if o == casco or o.name.startswith("RAM_") or o.type not in ("MESH", "CURVE"): continue
    if min((o.matrix_world @ Vector(b) - Vector((0, -0.31, Z_C))).length for b in o.bound_box) > 1: continue
    e = o.evaluated_get(dg); me = e.to_mesh()
    if me and len(me.polygons): arb.append((o.name, BVHTree.FromPolygons([o.matrix_world @ v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons])))
    e.to_mesh_clear()
for c, h in hechos:
    ps = [c.matrix_world @ v.co for m in (m_con, m_tar) for v in m.vertices]
    d, n = min((min(t.find_nearest(p)[3] for p in ps[::4]), n) for n, t in arb)
    print("RAM %s (%.3f,%.3f,%.3f)  lo mas cercano: %s a %.1f mm" % (c.name, *h, n, d * 1000))
if "--save" in sys.argv:
    bpy.ops.wm.save_mainfile(); print("GUARDADO")
