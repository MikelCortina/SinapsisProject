# Panel del EEG sobre la tira de papel: marco + 3 raíles verticales con una aguja (plumilla) en cada uno.
# Se construye en el espacio de "Rollo_Papel" (hereda su posición, giro y escala). Alarga "Rollo_Tira" para que
# salga papel a la derecha del panel. Solo toca objetos "EEG_*" y la malla de Rollo_Tira.
# Ejes locales: X = derecha (avance del papel), Y = hacia fuera de la pared, Z = arriba. Papel en y = -0.035.
import bpy, bmesh
from mathutils import Vector, Matrix

H = 0.10                 # medio alto del papel (ANCHO_PAPEL / 2 en rollo_papel.py)
Y_PAPEL = -0.035
Y_PARED = -0.055
X0, X1 = 0.065, 0.265    # zona que cubre el panel
RAILES = [0.115, 0.165, 0.215]
LARGO_TIRA = 0.45        # papel total desde el eje del rollo
RECORRIDO = 0.085        # las agujas se mueven en Z local entre -RECORRIDO y +RECORRIDO

ref = bpy.data.objects["Rollo_Papel"]
for o in [o for o in bpy.data.objects if o.name.startswith("EEG_")]:
    bpy.data.objects.remove(o, do_unlink=True)

def mat(name, col, metal=0.0, rough=0.5):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough; m.diffuse_color = (*col, 1)
    return m
MATS = [bpy.data.materials.get("Palanca_Metal") or mat("Palanca_Metal", (0.18, 0.17, 0.15), 0.8, 0.55),
        bpy.data.materials.get("Papel") or mat("Papel", (0.86, 0.83, 0.74), 0.0, 0.85),
        mat("EEG_Cromado", (0.55, 0.55, 0.55), 1.0, 0.25),
        mat("EEG_Tinta", (0.03, 0.03, 0.05), 0.0, 0.4)]

def tag(res, mi):
    for f in {f for v in res["verts"] for f in v.link_faces}: f.material_index = mi
def box(bm, c, s, mi=0):
    tag(bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Translation(c) @ Matrix.Diagonal((*s, 1))), mi)
def cyl(bm, a, b, r, mi=0, seg=16, r2=None):
    a, b = Vector(a), Vector(b); d = b - a
    m = Matrix.Translation((a + b) / 2) @ Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix().to_4x4()
    tag(bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2,
                              depth=d.length, matrix=m), mi)

def make(name, build, loc=(0, 0, 0), smooth=False):
    me = bpy.data.meshes.new(name); bm = bmesh.new(); build(bm); bm.to_mesh(me); bm.free()
    for m in MATS: me.materials.append(m)
    for p in me.polygons: p.use_smooth = smooth
    o = bpy.data.objects.new(name, me)
    (ref.users_collection[0] if ref.users_collection else bpy.context.scene.collection).objects.link(o)
    o.parent = ref; o.matrix_parent_inverse = Matrix.Identity(4); o.location = loc
    return o

# --- marco: barras arriba/abajo ancladas a la pared y montantes laterales delante del papel
ZB = H + 0.014          # centro de las barras
YF0, YF1 = Y_PARED, -0.010
def marco(bm):
    for s in (-1, 1):
        box(bm, ((X0 + X1) / 2, (YF0 + YF1) / 2, s * ZB), (X1 - X0 + 0.016, YF1 - YF0, 0.022))   # barras
        for xs in (X0 + 0.012, X1 - 0.012):                                                     # tornillos
            cyl(bm, (xs, YF1, s * ZB), (xs, YF1 + 0.002, s * ZB), 0.0035, mi=2, seg=10)
    for x in (X0, X1):
        box(bm, (x, (Y_PAPEL + 0.003 + YF1) / 2, 0), (0.010, YF1 - Y_PAPEL - 0.003, 2 * ZB))     # montantes
    for x in RAILES:                                                                            # raíles
        cyl(bm, (x, -0.016, -ZB), (x, -0.016, ZB), 0.0028, mi=2)
make("EEG_Panel", marco)

# --- agujas: carro que abraza el raíl + brazo + plumilla que toca el papel. Origen en el raíl: animar Z local.
def aguja(bm):
    PX = 0.016                                                                   # la plumilla queda a la derecha del raíl
    box(bm, (0, 0, 0), (0.012, 0.012, 0.016))                                    # carro
    box(bm, (PX / 2 + 0.003, -0.004, 0), (PX, 0.004, 0.005))                     # brazo hacia la derecha
    cyl(bm, (PX, -0.006, 0), (PX, Y_PAPEL + 0.016 + 0.0045, 0), 0.0020, mi=2, seg=10)                  # portaplumas
    cyl(bm, (PX, Y_PAPEL + 0.016 + 0.0045, 0), (PX, Y_PAPEL + 0.016 + 0.0002, 0), 0.0020, mi=3, seg=10, r2=0.0003)  # punta
for i, x in enumerate(RAILES, 1):
    make(f"EEG_Aguja_{i}", aguja, loc=(x, -0.016, 0))

# --- tira más larga (misma malla, mismo objeto y transform)
tira = bpy.data.objects.get("Rollo_Tira")
if tira:
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in ((0, Y_PAPEL, -H), (LARGO_TIRA, Y_PAPEL, -H), (LARGO_TIRA, Y_PAPEL, H), (0, Y_PAPEL, H))]
    f = bm.faces.new(vs); f.material_index = 1
    uv = bm.loops.layers.uv.verify()
    for l, c in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))): l[uv].uv = c
    bmesh.ops.solidify(bm, geom=[f], thickness=0.0006)
    bm.to_mesh(tira.data); bm.free()
print("EEG OK", [o.name for o in bpy.data.objects if o.name.startswith("EEG_")])
