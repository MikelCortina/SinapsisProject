# Modela los números 1, 2, 3 en relieve bajo las 3 palancas pequeñas (de izquierda a derecha vistas de frente).
# Lee la posición actual de cada Palanca_N_Base, así que respeta lo que hayas movido. Solo toca objetos "Numero_*".
import bpy, math
from mathutils import Matrix, Euler

PANEL = bpy.data.objects["Cube"]
FRONT = -0.0095
ALTO = 0.016          # altura de las cifras
RELIEVE = 0.0015      # cuánto sobresalen
BAJO_HUECO = 0.035    # distancia del centro de la palanca al centro de la cifra
FUENTE = r"C:\Windows\Fonts\arialbd.ttf"

for o in [o for o in bpy.data.objects if o.name.startswith("Numero_")]:
    bpy.data.objects.remove(o, do_unlink=True)

m = bpy.data.materials.get("Panel_Pintura_Numeros") or bpy.data.materials.new("Panel_Pintura_Numeros")
m.use_nodes = True
b = m.node_tree.nodes.get("Principled BSDF")
b.inputs["Base Color"].default_value = (0.06, 0.055, 0.05, 1); b.inputs["Roughness"].default_value = 0.7
m.diffuse_color = (0.06, 0.055, 0.05, 1)

try:
    font = bpy.data.fonts.load(FUENTE, check_existing=True)
except Exception:
    font = None

bases = [o for o in bpy.data.objects if o.name.startswith("Palanca_") and o.name.endswith("_Base") and "Grande" not in o.name]
bases.sort(key=lambda o: -o.location.x)          # visto de frente la izquierda es +X
coll = PANEL.users_collection[0] if PANEL.users_collection else bpy.context.scene.collection
dg = bpy.context.evaluated_depsgraph_get()
for n, base in enumerate(bases, 1):
    cu = bpy.data.curves.new(f"tmp{n}", 'FONT')
    cu.body = str(n); cu.align_x = 'CENTER'; cu.align_y = 'CENTER'
    if font: cu.font = font
    cu.size = ALTO / 0.7          # el tamaño de fuente incluye márgenes; las cifras miden ~0.7
    cu.extrude = RELIEVE / 2
    tmp = bpy.data.objects.new("tmp", cu); coll.objects.link(tmp)
    dg.update()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp); bpy.data.curves.remove(cu)
    me.name = f"Numero_{n}"
    me.materials.clear(); me.materials.append(m)
    o = bpy.data.objects.new(f"Numero_{n}", me); coll.objects.link(o)
    o.parent = PANEL; o.matrix_parent_inverse = Matrix.Identity(4)
    # cara hacia -Z y lectura hacia -X (frente del panel): giro de 180° en Y
    o.rotation_euler = Euler((0, math.pi, 0))
    o.location = (base.location.x, base.location.y - BAJO_HUECO, FRONT - RELIEVE / 2)
print("NUMEROS OK", [(o.name, b.name) for o, b in zip([bpy.data.objects[f"Numero_{i}"] for i in range(1, len(bases) + 1)], bases)])
