# Añade un contador digital (7 segmentos) al panel "Cube", en el hueco libre junto a la palanca grande.
# Solo toca objetos "Contador*": no mueve las palancas. Ejecutable desde la pestaña Scripting o con blender -b.
# Panel en espacio local: cara frontal mira a -Z, arriba es +Y; visto de frente, la izquierda es +X.
import bpy, bmesh
from mathutils import Matrix

PANEL = bpy.data.objects["Cube"]
FRONT = -0.0095
CX, CY = -0.092, -0.004      # centro del contador (local del panel)
VALOR = "0427"               # dígitos que se muestran
W, H, D = 0.066, 0.034, 0.008  # carcasa: ancho, alto, fondo

for o in [o for o in bpy.data.objects if o.name.startswith("Contador")]:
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
MATS = [bpy.data.materials.get("Palanca_Metal") or mat("Palanca_Metal", (0.18, 0.17, 0.15), 0.8, 0.55),
        mat("Contador_Pantalla", (0.012, 0.010, 0.008), 0.0, 0.15),
        mat("Contador_Apagado", (0.09, 0.025, 0.01), 0.0, 0.4, 0.3),
        mat("Contador_Digito", (1.0, 0.22, 0.03), 0.0, 0.4, 6.0)]

def box(bm, c, s, mi):
    r = bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Translation(c) @ Matrix.Diagonal((*s, 1)))
    for f in {f for v in r["verts"] for f in v.link_faces}: f.material_index = mi

def make(name, build):
    me = bpy.data.meshes.new(name); bm = bmesh.new(); build(bm); bm.to_mesh(me); bm.free()
    for m in MATS: me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    (PANEL.users_collection[0] if PANEL.users_collection else bpy.context.scene.collection).objects.link(o)
    o.parent = PANEL; o.matrix_parent_inverse = Matrix.Identity(4)
    o.location = (CX, CY, FRONT)
    return o

# 7 segmentos: (u, v, horizontal) en unidades de un dígito de 1 x 2 (u a la derecha, v arriba, desde el centro)
SEG = {"a": (0, 1, 1), "b": (0.5, 0.5, 0), "c": (0.5, -0.5, 0), "d": (0, -1, 1),
       "e": (-0.5, -0.5, 0), "f": (-0.5, 0.5, 0), "g": (0, 0, 1)}
NUM = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd",
       "6": "afgedc", "7": "abc", "8": "abcdefg", "9": "abcdfg", " ": ""}
DW, DH, T = 0.0050, 0.0070, 0.0011   # medio alto de dígito = DH, ancho de dígito = 2*DW... (escala)
PASO = 0.0135
SCR_Z = -D + 0.0015                   # superficie de la pantalla (hacia fuera es -Z)

def segmentos(bm, lit):
    n = len(VALOR)
    for k, ch in enumerate(VALOR):
        u0 = (k - (n - 1) / 2) * PASO
        on = NUM.get(ch, "")
        for s, (u, v, hor) in SEG.items():
            if (s in on) != lit: continue
            uu, vv = u0 + u * 2 * DW * 0.5 * 2, v * DH
            size = (2 * DW * 0.8, T, 0.0004) if hor else (T, DH * 0.85, 0.0004)
            box(bm, (-uu, vv, SCR_Z - 0.0003), size, 3 if lit else 2)   # x = -u: visto de frente

def carcasa(bm):
    box(bm, (0, 0, -D / 2), (W, H, D), 0)                               # caja
    box(bm, (0, 0, -D - 0.0002), (W - 0.010, H - 0.012, 0.0006), 1)     # pantalla negra (cristal)
    for su in (-1, 1):
        for sv in (-1, 1):
            box(bm, (su * (W / 2 - 0.0035), sv * (H / 2 - 0.0035), -D - 0.0004), (0.0025, 0.0025, 0.0008), 0)  # tornillos
    segmentos(bm, False)                                                 # segmentos apagados (fantasma)

# el bloque de pantalla y segmentos va por delante de la caja
SCR_Z = -D - 0.0006
make("Contador", carcasa)
make("Contador_Digitos", lambda bm: segmentos(bm, True))
print("CONTADOR OK", VALOR)
