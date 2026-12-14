# Rollo de papel del electroencefalógrafo: rollo vertical con eje y soportes + tira de papel desenrollada
# hacia la derecha pegada a la pared. Se coloca donde esté el CURSOR 3D (ponlo en la pared con Shift+clic derecho).
# Solo toca objetos "Rollo*". Ejecutable desde Scripting o con blender -b.
import bpy, bmesh, math
from mathutils import Vector, Matrix

ANCHO_PAPEL = 0.20     # alto de la tira (el rollo es vertical)
RADIO = 0.035          # radio del rollo de papel
LARGO_TIRA = 0.45      # cuánto papel desenrollado hacia la derecha
SEPARACION = 0.055     # distancia del eje del rollo a la pared
PARED = "Plane.001"

sc = bpy.context.scene
cur = sc.cursor.location.copy()
for o in [o for o in bpy.data.objects if o.name.startswith("Rollo")]:
    bpy.data.objects.remove(o, do_unlink=True)

# normal de la pared más cercana al cursor (apuntando hacia dentro de la cápsula, hacia quien mira)
wall = bpy.data.objects[PARED]
inv = wall.matrix_world.inverted()
ok, loc, nrm, fi = wall.closest_point_on_mesh(inv @ cur)
n = (wall.matrix_world.to_3x3().inverted().transposed() @ nrm).normalized()
p = wall.matrix_world @ loc
up = Vector((0, 0, 1))
n = (n - up * n.dot(up)).normalized()            # pared vertical: normal horizontal
c_in = wall.matrix_world @ (sum((Vector(b) for b in wall.bound_box), Vector()) / 8)
if n.dot(c_in - p) < 0: n = -n                    # que mire hacia el interior de la cápsula
right = (-n).cross(up).normalized()             # derecha vista de frente a la pared
print("ROLLO pared", tuple(round(x, 3) for x in p), "normal", tuple(round(x, 3) for x in n), "cara", fi)

def mat(name, col, metal=0.0, rough=0.5):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough; m.diffuse_color = (*col, 1)
    return m
MATS = [bpy.data.materials.get("Palanca_Metal") or mat("Palanca_Metal", (0.18, 0.17, 0.15), 0.8, 0.55),
        mat("Papel", (0.86, 0.83, 0.74), 0.0, 0.85)]

# Construimos en un marco local: X = derecha, Y = hacia fuera de la pared, Z = arriba; origen en la pared.
def tag(res, mi):
    for f in {f for v in res["verts"] for f in v.link_faces}: f.material_index = mi
def cyl(bm, a, b, r, mi, seg=24):
    a, b = Vector(a), Vector(b); d = b - a
    m = Matrix.Translation((a + b) / 2) @ Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix().to_4x4()
    tag(bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=d.length, matrix=m), mi)
def box(bm, c, s, mi):
    tag(bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Translation(c) @ Matrix.Diagonal((*s, 1))), mi)

H = ANCHO_PAPEL / 2
def rollo(bm):
    cyl(bm, (0, 0, -H), (0, 0, H), RADIO, 1, seg=32)                       # papel enrollado
    cyl(bm, (0, 0, -H - 0.004), (0, 0, -H + 0.004), RADIO * 0.45, 0)       # tapa del tubo abajo
    cyl(bm, (0, 0, H - 0.004), (0, 0, H + 0.004), RADIO * 0.45, 0)         # tapa del tubo arriba
    cyl(bm, (0, 0, -H - 0.030), (0, 0, H + 0.030), 0.006, 0, seg=16)       # eje que sobresale
def soportes(bm):
    for s in (-1, 1):
        z = s * (H + 0.016)
        box(bm, (0, -SEPARACION / 2, z), (0.022, SEPARACION + 0.012, 0.008), 0)   # brazo desde la pared
        cyl(bm, (0, 0, z - 0.006), (0, 0, z + 0.006), 0.011, 0, seg=16)            # buje
        box(bm, (0, -SEPARACION - 0.002, z), (0.05, 0.004, 0.04), 0)               # pletina atornillada
def tira(bm):
    y = -RADIO                       # tangente al lado de la pared del rollo
    x0, x1 = 0.0, LARGO_TIRA
    vs = [bm.verts.new(v) for v in ((x0, y, -H), (x1, y, -H), (x1, y, H), (x0, y, H))]
    f = bm.faces.new(vs); f.material_index = 1
    uv = bm.loops.layers.uv.verify()
    for l, c in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))): l[uv].uv = c   # UV 0..1 para la textura del EEG
    bmesh.ops.solidify(bm, geom=[f], thickness=0.0006)

# matriz del marco: columnas = right, n, up; origen = eje del rollo
centro = p + n * SEPARACION
M = Matrix((right, n, up)).transposed().to_4x4(); M.translation = centro
# en el marco: Y positivo = hacia dentro de la cápsula; la pared queda en y = -SEPARACION
def make(name, build):
    me = bpy.data.meshes.new(name); bm = bmesh.new(); build(bm); bm.to_mesh(me); bm.free()
    for m in MATS: me.materials.append(m)
    for poly in me.polygons: poly.use_smooth = (name == "Rollo_Papel")
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o)
    o.matrix_world = M
    return o
make("Rollo_Soportes", soportes)
make("Rollo_Papel", rollo)            # origen en el eje: girar en Z local para animar el rollo
make("Rollo_Tira", tira)
print("ROLLO OK en", tuple(round(x, 3) for x in centro))
