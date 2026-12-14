# Pone en el .blend de la cápsula los mismos materiales por pieza que tiene en Unity (Paredes, Suelo, Techo, Marcos,
# Fondo, Monitor, Pantalla, Soporte, Poste, OjoDeBuey, Casco_Exterior, Cables), con las texturas T_Capsula_* del proyecto,
# y las UVs de Blender/uv_capsula.py. Así en Blender se ve igual que en el juego.
# La clasificación de caras es la del procesado (Blender/procesar_capsula.py): se procesa una copia en otro Blender
# en segundo plano y se copian sus materiales cara a cara. El .blend abierto no se toca más que en materiales y UVs.
# Uso:
#   - Con el .blend abierto: pestaña Scripting > Open > Blender/materiales_capsula.py > Run Script (y guardar).
#   - Sin abrirlo:  blender -b Capsula.blend --python Blender/materiales_capsula.py -- --guardar
import bpy, mathutils, os, sys, json, subprocess, tempfile

PROYECTO = "C:/Users/mkmik/SinapsisProject"
HERE = os.path.join(PROYECTO, "Blender")
TEX = os.path.join(PROYECTO, "Assets", "Sinapsis", "Textures", "Capsula")
EXPORT = dict(use_selection=True, apply_unit_scale=True, axis_forward='Z', axis_up='Y',
              mesh_smooth_type='FACE', add_leaf_bones=False, bake_anim=False, object_types={'MESH'})
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def caras_mundo(ob):
    mw = ob.matrix_world
    return [(mw @ p.center) for p in ob.data.polygons]


# ------------------------------------------------------------------ modo auxiliar: volcar caras del FBX procesado
if args[:1] == ["--volcar"]:
    src, out = args[1], args[2]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=src)
    data = []
    for o in bpy.data.objects:
        if o.type != 'MESH': continue
        names = [s.material.name if s.material else "" for s in o.material_slots]
        for c, p in zip(caras_mundo(o), o.data.polygons):
            data.append([c.x, c.y, c.z, names[p.material_index] if p.material_index < len(names) else ""])
    json.dump(data, open(out, "w"))
    raise SystemExit(0)

# ------------------------------------------------------------------ modo normal: en el .blend
from mathutils.kdtree import KDTree
sys.path.insert(0, HERE)
import uv_capsula

PIEZAS = ["Paredes", "Suelo", "Techo", "Marcos", "Fondo", "Monitor", "Pantalla", "Soporte", "Poste", "OjoDeBuey", "Casco_Exterior", "Cables"]
obs = [o for o in bpy.context.scene.objects if o.type == 'MESH']
tmp = tempfile.mkdtemp()
raw, proc, dump = (os.path.join(tmp, n) for n in ("bruta.fbx", "procesada.fbx", "caras.json"))

# 1) exportar la cápsula tal cual y procesarla en otro Blender
prev_sel = [o for o in bpy.context.view_layer.objects if o.select_get()]
prev_act = bpy.context.view_layer.objects.active
for o in bpy.context.view_layer.objects: o.select_set(o in obs)
bpy.context.view_layer.objects.active = obs[0]
bpy.ops.export_scene.fbx(filepath=raw, **EXPORT)
for o in bpy.context.view_layer.objects: o.select_set(o in prev_sel)
bpy.context.view_layer.objects.active = prev_act
blender = bpy.app.binary_path
for cmd in ([blender, "-b", "--factory-startup", "--python", os.path.join(HERE, "procesar_capsula.py"), "--", raw, proc],
            [blender, "-b", "--factory-startup", "--python", os.path.join(HERE, "materiales_capsula.py"), "--", "--volcar", proc, dump]):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0 or not os.path.exists(cmd[-1]):
        print(r.stdout[-3000:], r.stderr[-3000:])
        raise RuntimeError("MATERIALES: falló " + os.path.basename(cmd[4]))
ref = json.load(open(dump))
kd = KDTree(len(ref)); [kd.insert(mathutils.Vector(r[:3]), i) for i, r in enumerate(ref)]; kd.balance()

# 2) materiales con las texturas del proyecto (como en Unity: damero sin filtrar, color de la textura)
def material(nombre):
    m = bpy.data.materials.get(nombre) or bpy.data.materials.new(nombre)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None) or nt.nodes.new("ShaderNodeBsdfPrincipled")
    png = os.path.join(TEX, "T_Capsula_" + nombre + ".png")
    if os.path.exists(png):
        tx = next((n for n in nt.nodes if n.type == 'TEX_IMAGE'), None) or nt.nodes.new("ShaderNodeTexImage")
        tx.image = bpy.data.images.load(png, check_existing=True)
        tx.interpolation = 'Closest'
        tx.location = (bsdf.location.x - 300, bsdf.location.y)
        nt.links.new(tx.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.9
    return m
mats = {n: material(n) for n in PIEZAS}

# 3) cada cara toma el material de la cara procesada que tiene en el mismo sitio. El procesado puede haber
#    girado la cápsula 180° sobre Y: se prueba de las dos maneras y se queda la que encaja.
flip = mathutils.Matrix.Rotation(3.141592653589793, 4, 'Y')
centros = {o: caras_mundo(o) for o in obs}
def encaje(M):
    d = [kd.find(M @ c)[2] for o in obs for c in centros[o]]
    return sum(1 for x in d if x < 0.002) / max(len(d), 1)
e0, e1 = encaje(mathutils.Matrix()), encaje(flip)
M = flip if e1 > e0 else mathutils.Matrix()
from collections import Counter
cnt = Counter()
for o in obs:
    me = o.data
    me.materials.clear()
    for n in PIEZAS: me.materials.append(mats[n])
    for p, c in zip(me.polygons, centros[o]):
        nombre = ref[kd.find(M @ c)[1]][3]
        p.material_index = PIEZAS.index(nombre) if nombre in PIEZAS else 0
        cnt[nombre] += 1
    me.update()
    uv_capsula.aplicar(o)
    if o != max(obs, key=lambda x: len(x.data.polygons)) and o.name.startswith("Plane") and len(me.polygons) < 200:
        o.name = "Volante"  # el objeto pequeño aparte es el volante
print("MATERIALES encaje", round(max(e0, e1), 3), "caras por material", dict(cnt))
if "--guardar" in args and bpy.data.filepath:
    bpy.ops.wm.save_mainfile()
    print("MATERIALES guardado", bpy.data.filepath)
