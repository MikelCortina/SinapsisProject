# Cuchilla tipo guillotina a la derecha del panel del EEG: el jugador tira del mango hacia abajo y la hoja
# se cierra sobre la línea de corte (vertical) cortando el papel. Construida en el espacio de "Rollo_Papel".
# Solo toca objetos "EEG_Cuchilla*".
# Ejes locales: X = derecha, Y = hacia fuera de la pared, Z = arriba. Papel en y = -0.035, pared en y = -0.055.
# EEG_Cuchilla: origen en el pivote; rotación X = 0 -> cerrada (cortando), ABIERTA grados -> levantada.
import bpy, bmesh, math
from mathutils import Vector, Matrix

H = 0.10                 # medio alto del papel
Y_PAPEL, Y_PARED = -0.035, -0.055
XC = 0.300               # línea de corte
PIV = Vector((XC, -0.026, H + 0.022))   # pivote arriba
LARGO = 2 * H + 0.040    # largo de la hoja (de pivote hacia abajo)
ABIERTA = 65             # ángulo inicial (grados)

ref = bpy.data.objects["Rollo_Papel"]
_prev = bpy.data.objects.get("EEG_Cuchilla")
if _prev: ABIERTA = math.degrees(_prev.rotation_euler.x)   # respeta el ángulo que ya tenga
for o in [o for o in bpy.data.objects if o.name.startswith("EEG_Cuchilla")]:
    bpy.data.objects.remove(o, do_unlink=True)

def mat(name, col, metal=0.0, rough=0.5):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough; m.diffuse_color = (*col, 1)
    return m
MATS = [bpy.data.materials.get("Palanca_Metal") or mat("Palanca_Metal", (0.18, 0.17, 0.15), 0.8, 0.55),
        bpy.data.materials.get("EEG_Cromado") or mat("EEG_Cromado", (0.55, 0.55, 0.55), 1.0, 0.25),
        mat("Cuchilla_Negro", (0.025, 0.025, 0.028), 0.2, 0.45)]

def tag(res, mi):
    for f in {f for v in res["verts"] for f in v.link_faces}: f.material_index = mi
def box(bm, c, s, mi=0, rot=None):
    m = Matrix.Translation(c) @ (rot or Matrix.Identity(4)) @ Matrix.Diagonal((*s, 1))
    tag(bmesh.ops.create_cube(bm, size=1, matrix=m), mi)
def cyl(bm, a, b, r, mi=0, seg=16):
    a, b = Vector(a), Vector(b); d = b - a
    m = Matrix.Translation((a + b) / 2) @ Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix().to_4x4()
    tag(bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=d.length, matrix=m), mi)
def sph(bm, c, r, mi=2):
    tag(bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=r, matrix=Matrix.Translation(c)), mi)

def make(name, build, loc=(0, 0, 0), parent=ref):
    me = bpy.data.meshes.new(name); bm = bmesh.new(); build(bm); bm.to_mesh(me); bm.free()
    for m in MATS: me.materials.append(m)
    for p in me.polygons: p.use_smooth = False
    o = bpy.data.objects.new(name, me)
    (ref.users_collection[0] if ref.users_collection else bpy.context.scene.collection).objects.link(o)
    o.parent = parent; o.matrix_parent_inverse = Matrix.Identity(4); o.location = loc
    return o

# --- parte fija: soporte del pivote unido a la barra de arriba del panel del EEG, y tope abajo
X_PANEL = 0.265 + 0.008  # borde derecho de la barra superior de EEG_Panel (X1 + 0.008)
ZB = H + 0.014           # centro de esa barra
def base(bm):
    box(bm, (XC, (Y_PARED + PIV.y + 0.006) / 2, PIV.z), (0.030, PIV.y + 0.006 - Y_PARED, 0.020), 0)  # soporte pivote
    xa, xb = X_PANEL - 0.010, XC - 0.012
    box(bm, ((xa + xb) / 2, (Y_PARED - 0.010) / 2, ZB + 0.002), (xb - xa, -0.010 - Y_PARED, 0.020), 0)  # unión con el panel
    for xs in (xa + 0.005, ):
        cyl(bm, (xs, -0.010, ZB + 0.002), (xs, -0.008, ZB + 0.002), 0.0030, 1, seg=10)       # tornillo de la unión
    cyl(bm, (XC - 0.017, PIV.y, PIV.z), (XC + 0.017, PIV.y, PIV.z), 0.0045, 1)                # perno
    cyl(bm, (XC + 0.017, PIV.y, PIV.z), (XC + 0.021, PIV.y, PIV.z), 0.0075, 1, seg=6)        # tuerca
    box(bm, (XC, (Y_PARED - 0.012) / 2, -H - 0.022), (0.026, -0.012 - Y_PARED, 0.012), 0)     # tope inferior
base_o = make("EEG_Cuchilla_Base", base)

# --- parte móvil (origen en el pivote): hoja cromada + lomo negro + mango negro con dedos
def hoja(bm):
    cyl(bm, (-0.012, 0, 0), (0.012, 0, 0), 0.008, 2)                                        # buje
    # hoja: placa en el plano YZ, filo hacia la pared
    box(bm, (0.0035, -0.004, -LARGO / 2), (0.0025, 0.012, LARGO), 1)
    # lomo negro (más grueso, en el lado de fuera)
    box(bm, (0.0035, 0.0045, -LARGO / 2 + 0.004), (0.008, 0.009, LARGO - 0.008), 2)
    # mango: sale del extremo inclinado hacia fuera, con abultamientos para los dedos
    ang = math.radians(28)
    rot = Matrix.Rotation(-ang, 4, 'X')                           # inclina el mango hacia +Y
    d = Vector((0, math.sin(ang), -math.cos(ang)))
    p0 = Vector((0.0035, 0.004, -LARGO + 0.01))
    L = 0.075
    box(bm, p0 + d * (L / 2), (0.016, 0.020, L), 2, rot)
    for k in range(3):                                            # dedos (por la cara de arriba / fuera)
        sph(bm, p0 + d * (0.018 + k * 0.019) + Vector((0, 0.011, 0)).lerp(Vector((0, 0.0105, 0.0)), 0), 0.0065)
    sph(bm, p0 + d * L, 0.012)                                    # remate del mango
make("EEG_Cuchilla", hoja, loc=PIV, parent=base_o).rotation_euler = (math.radians(ABIERTA), 0, 0)
print("CUCHILLA OK")
