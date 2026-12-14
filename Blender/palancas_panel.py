# Añade 3 palancas deslizantes (ranuras) y 1 palanca grande (hexágono) al panel "Cube".
# Se puede ejecutar en la pestaña Scripting con el .blend abierto, o con blender -b.
# Coordenadas en espacio local del panel: la cara frontal mira a -Z, "arriba" es +Y.
import bpy, bmesh, math
from mathutils import Matrix, Vector

PANEL = bpy.data.objects["Cube"]
for o in [o for o in bpy.data.objects if o.name.startswith("Palanca")]:
    bpy.data.objects.remove(o, do_unlink=True)

def mat(name, col, metal, rough):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    m.diffuse_color = (*col, 1)
    return m
M_METAL = mat("Palanca_Metal", (0.18, 0.17, 0.15), 0.8, 0.55)
M_POMO = mat("Palanca_Pomo", (0.75, 0.62, 0.32), 0.0, 0.6)

def align_z(d):
    return Vector((0, 0, 1)).rotation_difference(Vector(d).normalized()).to_matrix().to_4x4()

def box(bm, c, s, mi=0):
    r = bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Translation(c) @ Matrix.Diagonal((*s, 1)))
    for f in {f for v in r["verts"] for f in v.link_faces}: f.material_index = mi

def cyl(bm, a, b, r, mi=0, seg=12, r2=None):
    a, b = Vector(a), Vector(b)
    m = Matrix.Translation((a + b) / 2) @ align_z(b - a)
    res = bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2,
                                depth=(b - a).length, matrix=m)
    for f in {f for v in res["verts"] for f in v.link_faces}: f.material_index = mi

def sphere(bm, c, r, sq=1.0, mi=1):
    res = bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=r,
                                    matrix=Matrix.Translation(c) @ Matrix.Diagonal((1, 1, sq, 1)))
    for f in {f for v in res["verts"] for f in v.link_faces}: f.material_index = mi

def make(name, origin, build, parent=PANEL):
    me = bpy.data.meshes.new(name); bm = bmesh.new(); build(bm); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = False
    me.materials.append(M_METAL); me.materials.append(M_POMO)
    if "Base" in name and "Grande" not in name: me.materials.append(M_HUECO)
    o = bpy.data.objects.new(name, me)
    (PANEL.users_collection[0] if PANEL.users_collection else bpy.context.scene.collection).objects.link(o)
    o.parent = parent; o.matrix_parent_inverse = Matrix.Identity(4)
    o.location = origin
    return o

FRONT = -0.0095   # superficie del fondo del panel (las ranuras bajan hasta -0.014 hacia +Z)

# --- 3 palancas basculantes que salen de un hueco negro en su ranura; la palanca gira en X:
#     +45° = arriba del todo, -45° = abajo del todo (el pomo recorre toda la ranura).
SMALL_L = 0.060      # largo del vástago
PIV = 0.0          # eje a ras del panel, dentro del hueco
M_HUECO = mat("Palanca_Hueco", (0.01, 0.01, 0.01), 0.0, 1.0)
def base_pequena_de(x):
    # Hueco rectangular propio (no depende de la malla del panel): marco metálico + fondo negro.
    HW, HL, RIM, H = 0.0075, 0.016, 0.0030, 0.0035   # medio ancho, medio largo del hueco, ancho y alto del marco
    def build(bm):
        z = -H / 2
        box(bm, (0, HL + RIM / 2, z), (2 * (HW + RIM), RIM, H))          # marco arriba
        box(bm, (0, -HL - RIM / 2, z), (2 * (HW + RIM), RIM, H))         # marco abajo
        for sx in (-1, 1):
            box(bm, (sx * (HW + RIM / 2), 0, z), (RIM, 2 * HL, H))      # marcos laterales
        box(bm, (0, 0, -0.0003), (2 * HW, 2 * HL, 0.0006), mi=2)        # fondo negro del hueco
    return build
def palanca_pequena(bm):
    cyl(bm, (0, 0, 0.0020), (0, 0, -SMALL_L), 0.0026)            # vástago (arranca dentro del agujero)
    cyl(bm, (0, 0, -SMALL_L + 0.006), (0, 0, -SMALL_L - 0.002), 0.0038, mi=1)  # cuello
    sphere(bm, (0, 0, -SMALL_L - 0.006), 0.0095, sq=0.85)       # pomo
SLOTS = [(-0.0276, 20), (0.0276, 20), (0.0827, 20)]   # x de cada ranura, inclinación inicial (grados)
for i, (x, ang) in enumerate(SLOTS, 1):
    b = make(f"Palanca_{i}_Base", (x, 0, FRONT), base_pequena_de(x))
    p = make(f"Palanca_{i}", (0, 0, PIV), palanca_pequena, parent=b)
    p.rotation_euler = (math.radians(ang), 0, 0)

# --- palanca grande en el hexágono: base fija + mango que gira sobre el eje X del panel
HX = -0.0827
PIV_Z = -0.019   # altura del eje respecto al panel (hacia fuera es -Z)
def base_grande(bm):
    box(bm, (0, 0, -0.0015), (0.034, 0.100, 0.0030))           # placa base
    box(bm, (0, 0, -0.0035), (0.026, 0.084, 0.0012))           # resalte
    for sx in (-1, 1):
        x = sx * 0.0115
        box(bm, (x, 0, -0.0095), (0.0040, 0.026, 0.0130))      # orejetas
        cyl(bm, (x - sx * 0.0005, 0, PIV_Z - FRONT), (x + sx * 0.0035, 0, PIV_Z - FRONT), 0.0048)  # tapas del eje
    cyl(bm, (-0.0135, 0, PIV_Z - FRONT), (0.0135, 0, PIV_Z - FRONT), 0.0022)   # eje
    for sy in (-1, 1):                                          # tornillos
        for sx in (-1, 1):
            cyl(bm, (sx * 0.013, sy * 0.043, -0.003), (sx * 0.013, sy * 0.043, -0.0045), 0.0022, seg=8)
base = make("PalancaGrande_Base", (HX, 0, FRONT), base_grande)

def mango(bm):
    L = 0.075
    cyl(bm, (-0.0085, 0, 0), (0.0085, 0, 0), 0.0040)            # buje en el eje
    for sx in (-1, 1):                                          # dos brazos
        box(bm, (sx * 0.0055, 0, -L / 2), (0.0030, 0.0055, L))
    cyl(bm, (-0.0055, 0, -L * 0.55), (0.0055, 0, -L * 0.55), 0.0018)          # travesaño
    cyl(bm, (-0.017, 0, -L), (0.017, 0, -L), 0.0060, mi=1, seg=14)            # empuñadura
    for sx in (-1, 1):
        sphere(bm, (sx * 0.018, 0, -L), 0.0062, sq=0.7, mi=1)                 # remates
grande = make("PalancaGrande", (0, 0, PIV_Z - FRONT), mango, parent=base)
grande.rotation_euler = (math.radians(35), 0, 0)   # inclinada hacia arriba; animar rotation X (+35° arriba .. -35° abajo)
print("PALANCAS OK", [o.name for o in bpy.data.objects if o.name.startswith("Palanca")])
