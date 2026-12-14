# Prepara para Unity la cápsula exportada tal cual desde Blender (sin materiales):
#   1) aplica la escala de los objetos
#   2) cierra huecos, corrige normales y pone UVs (Blender/cerrar_capsula.py) en la carcasa
#   3) materiales por pieza: copiados de la versión de referencia ya clasificada (la de antes del 65 %),
#      deshaciendo el escalado de la carcasa y el desplazamiento de los objetos de la consola
#   4) el volante (el objeto pequeño aparte) se llama "Volante", material Soporte, conserva el pivote (y giro) que trae de Blender,
#      hijo de la carcasa
# Uso:
#   blender -b --python Blender/procesar_capsula.py -- <entrada.fbx> <salida.fbx> [referencia.fbx]
# referencia por defecto: Blender/Capsula_antes_volante.fbx
import bpy, bmesh, mathutils, sys, os, subprocess, tempfile
from mathutils.bvhtree import BVHTree

args = sys.argv[sys.argv.index("--") + 1:]
src, dst = args[0], args[1]
here = os.path.dirname(os.path.abspath(__file__))
ref = args[2] if len(args) > 2 else os.path.join(here, "Capsula_antes_volante.fbx")
tmp = tempfile.mkdtemp()
shell_raw = os.path.join(tmp, "carcasa.fbx")
shell_closed = os.path.join(tmp, "carcasa_cerrada.fbx")
EXPORT = dict(use_selection=True, apply_unit_scale=True, axis_forward='Z', axis_up='Y',  # mismos ejes que el FBX original
              mesh_smooth_type='FACE', add_leaf_bones=False, bake_anim=False, object_types={'MESH'})
PROPS = {"Monitor", "Pantalla", "Soporte", "Cables", "Poste"}

PIVOTES = {}  # transformación original de cada objeto importado (pivote y giro que trae de Blender)

def import_fbx(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    obs = [o for o in bpy.data.objects if o not in before and o.type == 'MESH']
    for o in obs:  # escala y posición dentro de la malla
        PIVOTES[o.name] = o.matrix_world.copy()
        o.data.transform(o.matrix_world)
        o.parent = None
        o.matrix_world = mathutils.Matrix()
    return obs

def select_only(obs):
    for o in bpy.context.view_layer.objects: o.select_set(o in obs)
    bpy.context.view_layer.objects.active = obs[0]

# ---------------------------------------------------------------- 1) separar carcasa y volante
bpy.ops.wm.read_factory_settings(use_empty=True)
# Orientación automática: el modelo puede llegar tal cual está en Blender (de pie) o ya girado 180° sobre su eje
# largo (Y). Se compara con la referencia en las dos posturas (normalizando la caja) y se deja en la de la referencia.
from mathutils.kdtree import KDTree
_r = import_fbx(ref)
_rs = max(_r, key=lambda o: len(o.data.polygons))
_rp = [v.co.copy() for v in _rs.data.vertices]
for o in _r: bpy.data.objects.remove(o)
_kd = KDTree(len(_rp)); [_kd.insert(p, i) for i, p in enumerate(_rp)]; _kd.balance()
_rmn = [min(p[i] for p in _rp) for i in range(3)]; _rmx = [max(p[i] for p in _rp) for i in range(3)]
# La cápsula trae la carcasa (Plane.001), el volante (Volante) y props (palancas, tele, cables, luces, EEG...).
# Carcasa y volante se procesan; los props se dejan tal cual (nombre, materiales, UVs, jerarquía) y solo giran con ella.
_before = set(bpy.data.objects)
bpy.ops.import_scene.fbx(filepath=src)
_all = [o for o in bpy.data.objects if o not in _before]
_meshes = [o for o in _all if o.type == 'MESH']
shell = next((o for o in _meshes if o.name == "Plane.001"), None) or max(_meshes, key=lambda o: len(o.data.polygons))
obs = [shell] + [o for o in _meshes if o is not shell and o.name.split(".")[0] == "Volante"]
props = [o for o in _all if o not in obs]
for o in props:  # que los props no cuelguen de la carcasa/volante (se les va a aplicar la transformación)
    if o.parent in obs:
        mw = o.matrix_world.copy(); o.parent = None; o.matrix_world = mw
for o in obs:
    if o.data.users > 1: o.data = o.data.copy()
    PIVOTES[o.name] = o.matrix_world.copy()
    o.data.transform(o.matrix_world)
    o.parent = None
    o.matrix_world = mathutils.Matrix()
def _score(R):
    ps = [R @ v.co for v in shell.data.vertices]
    mn = [min(p[i] for p in ps) for i in range(3)]; mx = [max(p[i] for p in ps) for i in range(3)]
    tol = 0.01 * (_rmx[1] - _rmn[1])
    hits = 0
    for p in ps[::3]:
        q = mathutils.Vector([_rmn[i] + (p[i] - mn[i]) * (_rmx[i] - _rmn[i]) / max(mx[i] - mn[i], 1e-9) for i in range(3)])
        hits += _kd.find(q)[2] < tol
    return hits / len(ps[::3])
_flip = mathutils.Matrix.Rotation(3.141592653589793, 4, 'Y')
s0, s1 = _score(mathutils.Matrix()), _score(_flip)
print("PROCESAR orientación: tal cual", round(s0, 2), "girada", round(s1, 2))
if max(s0, s1) < 0.6 and abs(s1 - s0) < 0.15:
    # El modelo se parece poco a la referencia (se ha cambiado mucho): se supone que llega de pie, como se modela
    # en Blender, y se gira (la referencia está boca abajo).
    s1 = s0 + 1
    print("PROCESAR orientación dudosa: se toma de pie en Blender -> girada")
if s1 > s0:
    for o in obs:
        o.data.transform(_flip); o.data.update()
        PIVOTES[o.name] = _flip @ PIVOTES[o.name]  # el pivote gira con la malla
    for o in props:
        if o.parent not in props: o.matrix_world = _flip @ o.matrix_world
    print("PROCESAR girada 180° sobre Y")
props_fbx = os.path.join(tmp, "props.fbx")
if props:
    select_only(props)
    bpy.ops.export_scene.fbx(filepath=props_fbx, **dict(EXPORT, object_types={'MESH', 'EMPTY'}))
print("PROCESAR props (se conservan tal cual):", len(props), [o.name for o in props])
others = [o for o in obs if o != shell]
wheel_ws = [[v.co.copy() for v in o.data.vertices] for o in others]
wheel_faces = [[list(p.vertices) for p in o.data.polygons] for o in others]
wheel_piv = [PIVOTES[o.name] for o in others]  # el volante conserva el pivote que tiene en Blender
select_only([shell])
bpy.ops.export_scene.fbx(filepath=shell_raw, **EXPORT)
print("PROCESAR carcasa", len(shell.data.polygons), "caras; volante:", [o.name for o in others])

# ---------------------------------------------------------------- 2) cerrar huecos + UVs
r = subprocess.run([bpy.app.binary_path, "-b", "--python", os.path.join(here, "cerrar_capsula.py"), "--", shell_raw, shell_closed],
                   capture_output=True, text=True)
print("\n".join(l for l in r.stdout.splitlines() if l.startswith("CERRAR")))
if not os.path.exists(shell_closed):
    print(r.stdout[-3000:], r.stderr[-3000:]); raise SystemExit("PROCESAR: falló cerrar_capsula.py")

# ---------------------------------------------------------------- 3) materiales desde la referencia
bpy.ops.wm.read_factory_settings(use_empty=True)
ref_obs = import_fbx(ref)
ref_ob = max(ref_obs, key=lambda o: len(o.data.polygons))
rbm = bmesh.new()
for o in ref_obs:  # carcasa + (si lo tiene) volante de la referencia
    rbm.from_mesh(o.data)
rbm.faces.ensure_lookup_table()
# from_mesh de varios objetos reindexa materiales: guardamos el nombre por cara
ref_face_mat = []
for o in ref_obs:
    names = [s.material.name if s.material else "" for s in o.material_slots]
    ref_face_mat += [names[p.material_index] if p.material_index < len(names) else "" for p in o.data.polygons]
ref_bvh = BVHTree.FromBMesh(rbm)
# Que los nombres de la referencia (objetos, mallas, materiales) no choquen con los de la cápsula nueva
for o in ref_obs:
    o.name = "REF_" + o.name; o.data.name = "REF_" + o.data.name
for m in list(bpy.data.materials): m.name = "REF_" + m.name
rmn = mathutils.Vector([min(v.co[i] for v in rbm.verts) for i in range(3)])
rmx = mathutils.Vector([max(v.co[i] for v in rbm.verts) for i in range(3)])

new = import_fbx(shell_closed)[0]
me = new.data
bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
nmn = mathutils.Vector([min(v.co[i] for v in bm.verts) for i in range(3)])
nmx = mathutils.Vector([max(v.co[i] for v in bm.verts) for i in range(3)])
# Escalado de la carcasa: nuevo = c + s * (viejo - c)
sv = mathutils.Vector([(nmx[i] - nmn[i]) / (rmx[i] - rmn[i]) for i in range(3)])
c = mathutils.Vector([(nmn[i] - sv[i] * rmn[i]) / (1 - sv[i]) if abs(1 - sv[i]) > 1e-3 else 0.0 for i in range(3)])
s = (sv.x + sv.y + sv.z) / 3
def unscale(p): return mathutils.Vector([c[i] + (p[i] - c[i]) / sv[i] for i in range(3)])
# Objetos de la consola: mismo tamaño que en la referencia, pero cada uno desplazado a su sitio.
# Para cada pieza se prueba como desplazamiento cada vértice nuevo menos un vértice de la pieza de
# referencia, y se cuenta cuántos vértices de la pieza caen sobre vértices nuevos: el mejor gana.
from mathutils.kdtree import KDTree
kd = KDTree(len(bm.verts))
for v in bm.verts: kd.insert(v.co, v.index)
kd.balance()
GROUPS = {"Monitor": {"Monitor", "Pantalla"}, "Poste": {"Poste"}, "Soporte": {"Soporte"}, "Cables": {"Cables"}}
deltas = []  # (grupo, desplazamiento)
for g, mats in GROUPS.items():
    gv = list({v.index: v.co.copy() for f in rbm.faces if ref_face_mat[f.index] in mats for v in f.verts}.values())
    if not gv: continue
    sample = gv[::max(1, len(gv) // 40)]
    best_d, best_h = None, -1
    for r0 in sample[:6]:
        for v in bm.verts:
            if abs(v.co.x - r0.x) > 0.005: continue
            d = v.co - r0
            h = sum(1 for mv in sample if kd.find(mv + d)[2] < 0.002)
            if h > best_h: best_h, best_d = h, d
    ok = best_h >= 0.5 * len(sample)
    print("PROCESAR pieza", g, "desplazamiento", tuple(round(x, 3) for x in best_d) if best_d else None,
          "coincidencias", best_h, "/", len(sample), "OK" if ok else "no encontrada")
    if ok: deltas.append((mats, best_d))

def ref_material(p_ref):
    loc, n, idx, dist = ref_bvh.find_nearest(p_ref)
    if idx is None: return None, 1e9
    return ref_face_mat[idx], dist

cnt = {}
names = ["Paredes", "Suelo", "Techo", "Marcos", "Fondo", "Monitor", "Pantalla", "Soporte", "Poste", "OjoDeBuey", "Casco_Exterior", "Cables"]
mat_index = {nm: i for i, nm in enumerate(s_.name for s_ in new.material_slots)} if new.material_slots else {}
for nm in names:
    if nm not in mat_index:
        new.data.materials.append(bpy.data.materials.get(nm) or bpy.data.materials.new(nm))
        mat_index[nm] = len(new.data.materials) - 1
for f in bm.faces:
    p = f.calc_center_median()
    m_shell, d_shell = ref_material(unscale(p))
    d_shell *= s
    m = m_shell
    best_prop = None
    for mats, d in deltas:
        mp, dp = ref_material(p - d)
        if mp in mats and dp < 0.004 and dp <= d_shell + 0.002 and (best_prop is None or dp < best_prop[1]):
            best_prop = (mp, dp)
    if best_prop: m = best_prop[0]
    elif m_shell in PROPS:  # la carcasa escalada no tiene consola: lo más parecido que no lo sea
        m = "Fondo" if p.y > nmn.y + 0.94 * (nmx.y - nmn.y) else "Marcos"
    # Caras de la cara exterior: siempre casco (las clasifica bien cerrar_capsula.py)
    cur = me.materials[f.material_index].name if f.material_index < len(me.materials) else ""
    if cur == "Casco_Exterior": m = "Casco_Exterior"
    if m not in mat_index: m = cur or "Paredes"
    f.material_index = mat_index[m]
    cnt[m] = cnt.get(m, 0) + 1
# Soporte del volante (el eje que lo une al fondo): lo que queda entre el volante y la pared del fondo.
# Se rehízo con el volante, así que no está en la referencia: se reconoce por su sitio.
for verts in wheel_ws:
    wmn = mathutils.Vector([min(v[i] for v in verts) for i in range(3)])
    wmx = mathutils.Vector([max(v[i] for v in verts) for i in range(3)])
    for f in bm.faces:
        p = f.calc_center_median()
        cur = me.materials[f.material_index].name
        if cur in ("Monitor", "Pantalla", "Poste", "Casco_Exterior", "OjoDeBuey"): continue
        if f.calc_area() > 0.002 or f.normal.y < -0.9: continue  # paneles de la pared del fondo
        if wmn.x - 0.005 <= p.x <= wmx.x + 0.005 and wmn.y - 0.005 <= p.y <= nmx.y and wmn.z - 0.01 <= p.z <= wmx.z + 0.06:
            cnt[cur] -= 1; cnt["Soporte"] = cnt.get("Soporte", 0) + 1
            f.material_index = mat_index["Soporte"]
bm.to_mesh(me); bm.free(); me.update()
print("PROCESAR materiales", cnt)

# ---------------------------------------------------------------- 4) volante
parts = [new]
for verts, faces, piv in zip(wheel_ws, wheel_faces, wheel_piv):
    wm = bpy.data.meshes.new("Volante")
    wm.from_pydata(verts, [], faces)
    wm.transform(piv.inverted())  # vértices relativos a su pivote original
    wm.update()
    w = bpy.data.objects.new("Volante", wm)
    w.matrix_world = piv
    bpy.context.scene.collection.objects.link(w)
    wm.materials.append(bpy.data.materials.get("Soporte") or bpy.data.materials.new("Soporte"))
    sys.path.insert(0, here)
    import uv_capsula
    uv_capsula.aplicar(w)
    for p in wm.polygons: p.use_smooth = False
    mw = w.matrix_world.copy(); w.parent = new; w.matrix_world = mw
    parts.append(w)
    print("PROCESAR volante", len(wm.polygons), "caras, centro", tuple(round(x, 3) for x in w.location))

# ---------------------------------------------------------------- 5) props, tal cual, hijos de la carcasa
if props:
    _before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=props_fbx)
    pobs = [o for o in bpy.data.objects if o not in _before]
    import re
    for o in pobs:
        if o.type != 'MESH': continue
        for sl in o.material_slots:  # "Soporte.001" -> "Soporte" (Unity cambia por nombre los de la cápsula)
            mt = re.match(r"^(.*)\.\d{3}$", sl.material.name) if sl.material else None
            if mt and mt.group(1) in names: sl.material = bpy.data.materials[mt.group(1)]
        if o.name.startswith("Cable_") and "Conector" not in o.name and not o.data.materials:
            o.data.materials.append(bpy.data.materials["Cables"])
    for o in pobs:
        if o.parent is None:
            mw = o.matrix_world.copy(); o.parent = new; o.matrix_world = mw
    parts += pobs
    print("PROCESAR props", len(pobs))

# Los materiales del paso 3 salen de una versión antigua del modelo y mezclan piezas: se vuelven a repartir por geometría
sys.path.insert(0, here)
import clasificar_carcasa
clasificar_carcasa.aplicar(new)
clasificar_carcasa.pantallas(parts)

new.name = "Plane.001"; new.data.name = "Plane.001"  # mismo nombre que antes: Unity conserva referencias
# Marca de "ya procesado" para Unity (CapsulaImportPostprocessor): un vacío hijo de la carcasa. Los materiales
# no sirven de marca, porque el .blend también los tiene (Blender/materiales_capsula.py).
mark = bpy.data.objects.new("CapsulaProcesada", None)
bpy.context.scene.collection.objects.link(mark)
mark.parent = new
select_only(parts + [mark])
bpy.context.view_layer.objects.active = new
bpy.ops.export_scene.fbx(filepath=dst, **dict(EXPORT, object_types={'MESH', 'EMPTY'}))
print("PROCESAR exportado", dst)
