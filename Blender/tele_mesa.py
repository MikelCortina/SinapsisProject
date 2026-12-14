# Tele de tubo (CRT) sobre la mesa octogonal central, con patas cortas abiertas y la pantalla mirando a +Y
# (hacia el lado del volante). Solo toca objetos "Tele*". Ejecutable desde la pestaña Scripting o con blender -b.
#   Tele          carcasa + patas + mandos (raíz; muévela/escálala a mano si hace falta)
#   Tele_Pantalla cristal abombado, hijo de Tele, UV 0–1 para ponerle una textura/RenderTexture en Unity
import bpy, bmesh, math
from mathutils import Matrix, Vector

SHELL = bpy.data.objects["Plane.001"]
COL = SHELL.users_collection[0] if SHELL.users_collection else bpy.context.scene.collection

POS = (0.0, 0.02, 0.25)          # centro de la tele sobre la tapa de la mesa (z = tapa)
W, H, D = 0.130, 0.100, 0.065    # caja delantera: ancho, alto, fondo
TUBO = 0.055                     # lo que sobresale la trasera del tubo
PATAS = 0.024                    # alto de las patas
SX, SW, SH = 0.016, 0.084, 0.068   # pantalla: desplazamiento en X (visto de frente la izquierda es +X), ancho, alto

for o in [o for o in bpy.data.objects if o.name.startswith("Tele")]:
    bpy.data.objects.remove(o, do_unlink=True)

def mat(name, col, metal=0.0, rough=0.5, emit=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    b.inputs["Emission Color"].default_value = (*col, 1)
    b.inputs["Emission Strength"].default_value = emit
    m.diffuse_color = (*col, 1)
    return m

M_METAL = bpy.data.materials.get("Palanca_Metal") or mat("Palanca_Metal", (0.18, 0.17, 0.15), 0.8, 0.55)
M_CAJA = mat("Tele_Carcasa", (0.22, 0.13, 0.07), 0.0, 0.45)     # madera/baquelita marrón
M_FRENTE = mat("Tele_Frente", (0.045, 0.043, 0.040), 0.1, 0.5)
M_REJILLA = mat("Tele_Rejilla", (0.015, 0.014, 0.013), 0.0, 0.8)
M_PANT = mat("Tele_Pantalla", (0.035, 0.045, 0.040), 0.0, 0.08, 0.15)
MATS = [M_METAL, M_CAJA, M_FRENTE, M_REJILLA, M_PANT]
METAL, CAJA, FRENTE, REJILLA, PANT = range(len(MATS))

def tag(vs, mi):
    for f in {f for v in vs for f in v.link_faces}: f.material_index = mi
    return vs

def box(bm, c, s, mi):
    return tag(bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Translation(c) @ Matrix.Diagonal((*s, 1)))["verts"], mi)

def cyl(bm, a, b, r, mi, seg=16, r2=None):
    a, b = Vector(a), Vector(b)
    rot = Vector((0, 0, 1)).rotation_difference((b - a).normalized()).to_matrix().to_4x4()
    m = Matrix.Translation((a + b) / 2) @ rot
    return tag(bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2,
                                     depth=(b - a).length, matrix=m)["verts"], mi)

def make(name, loc, build, parent=None):
    me = bpy.data.meshes.new(name); bm = bmesh.new(); build(bm)
    bm.to_mesh(me); bm.free()
    for m in MATS: me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    COL.objects.link(o)
    if parent: o.parent = parent; o.matrix_parent_inverse = Matrix.Identity(4)
    o.location = loc
    return o

Z0 = PATAS              # base de la caja
ZC = Z0 + H / 2         # centro de la caja
YF = D / 2              # cara frontal

def tele(bm):
    # caja delantera
    box(bm, (0, 0, ZC), (W, D, H), CAJA)
    # trasera del tubo: tronco de pirámide que se estrecha hacia atrás
    vs = box(bm, (0, -D / 2 - TUBO / 2, ZC + 0.004), (W * 0.82, TUBO, H * 0.82), CAJA)
    for v in vs:
        if v.co.y < -D / 2 - TUBO / 2:
            v.co.x *= 0.55; v.co.z = ZC + 0.004 + (v.co.z - ZC - 0.004) * 0.55
    # rejilla de ventilación en la trasera
    for k in range(5):
        box(bm, (0, -D / 2 - TUBO + 0.0004, ZC + 0.004 - 0.012 + k * 0.006), (W * 0.30, 0.0012, 0.0022), REJILLA)
    # frente oscuro (placa) alrededor de la pantalla
    box(bm, (0, YF + 0.0008, ZC), (W - 0.008, 0.0016, H - 0.008), FRENTE)
    # marco abombado alrededor de la pantalla
    MB = 0.006
    for sz in (-1, 1):
        box(bm, (SX, YF + 0.0030, ZC + sz * (SH / 2 + MB / 2)), (SW + 2 * MB, 0.0030, MB), CAJA)
    for sx in (-1, 1):
        box(bm, (SX + sx * (SW / 2 + MB / 2), YF + 0.0030, ZC), (MB, 0.0030, SH), CAJA)
    # panel de mandos a la derecha (visto de frente, -X): dos ruedas y altavoz de rendijas
    PX = ((SX - SW / 2 - MB) + (-W / 2 + 0.004)) / 2
    for i, z in enumerate((ZC + 0.028, ZC + 0.008)):
        cyl(bm, (PX, YF + 0.0016, z), (PX, YF + 0.0075, z), 0.0068 if i == 0 else 0.0055, METAL, seg=20)
        box(bm, (PX, YF + 0.0076, z + 0.003), (0.0012, 0.0006, 0.004), FRENTE)            # rayita del mando
    for k in range(6):
        box(bm, (PX, YF + 0.0018, ZC - 0.012 - k * 0.0045), (0.015, 0.0010, 0.0018), REJILLA)
    # chapita bajo la pantalla y botón de encendido
    box(bm, (SX, YF + 0.0018, Z0 + 0.0055), (0.020, 0.0010, 0.0035), METAL)
    box(bm, (PX, YF + 0.0025, Z0 + 0.0060), (0.008, 0.0035, 0.0045), METAL)
    # patas: cuatro, cortas y abiertas hacia fuera
    for sx in (-1, 1):
        for sy in (-1, 1):
            top = (sx * (W / 2 - 0.016), sy * (D / 2 - 0.012), Z0 + 0.001)
            bot = (sx * (W / 2 - 0.004), sy * (D / 2 - 0.002), 0.0015)
            cyl(bm, bot, top, 0.0020, METAL, seg=10, r2=0.0032)
            cyl(bm, (bot[0], bot[1], 0.0), (bot[0], bot[1], 0.0016), 0.0030, METAL, seg=10)   # contera

def pantalla(bm):
    # rejilla abombada: el centro sobresale como un tubo de verdad; esquinas redondeadas
    NU, NV, BULGE, RC = 16, 12, 0.0045, 0.010
    uv = bm.loops.layers.uv.new("UVMap")
    grid = []
    for j in range(NV + 1):
        row = []
        for i in range(NU + 1):
            u, v = i / NU, j / NV
            x, z = (u - 0.5) * SW, (v - 0.5) * SH
            # esquinas redondeadas: se recogen hacia dentro
            ex, ez = abs(x) - (SW / 2 - RC), abs(z) - (SH / 2 - RC)
            if ex > 0 and ez > 0:
                d = math.hypot(ex, ez)
                if d > RC:
                    k = RC / d
                    x = math.copysign(SW / 2 - RC + ex * k, x); z = math.copysign(SH / 2 - RC + ez * k, z)
            y = BULGE * (1 - (2 * u - 1) ** 2 * 0.85) * (1 - (2 * v - 1) ** 2 * 0.85)
            row.append((bm.verts.new((-x, y, z)), (u, v)))   # -x: vista de frente, U crece a la derecha
        grid.append(row)
    for j in range(NV):
        for i in range(NU):
            q = [grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]]
            f = bm.faces.new([p[0] for p in q])
            f.smooth = True; f.material_index = PANT
            for l, p in zip(f.loops, q): l[uv].uv = p[1]
    bm.normal_update()
    bm.faces.ensure_lookup_table()
    if bm.faces[0].normal.y < 0: bmesh.ops.reverse_faces(bm, faces=list(bm.faces))

t = make("Tele", POS, tele)
p = make("Tele_Pantalla", (SX, YF + 0.0020, ZC), pantalla, parent=t)
print("TELE OK", [o.name for o in bpy.data.objects if o.name.startswith("Tele")])
