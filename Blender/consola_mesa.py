# Consola con pantalla inclinada INTEGRADA en Plane.001 (mesa octogonal central), estilo panel de nave:
# se corta la huella en la tapa de la mesa, se extruye una cuña (delante baja, detrás alta), la cara inclinada
# lleva un marco (Monitor) y la pantalla va HUNDIDA dentro, abombada como un tubo CRT (Pantalla, UV 0–1).
# Uso:  blender -b Capsula.blend --python consola_mesa.py -- --save
# Si el cursor 3D está sobre la tapa de la mesa se usa como centro (y la pantalla mira hacia fuera, radial).
# No es re-ejecutable sobre sí mismo (aborta si Plane.001 ya tiene la propiedad "consola_mesa"): revertir con backup.
import bpy, bmesh, math, sys
from mathutils import Vector

CENTRO = (-0.02, -0.27)     # XY mundo del centro de la huella (si el cursor no está sobre la mesa)
FRENTE = (0.0, -1.0)        # hacia dónde mira la pantalla (XY mundo)
W, D = 0.133, 0.08          # huella: ancho (a lo largo de la pantalla) y fondo  (v2: 2/3 de la v1)
# v2: la pantalla va HUNDIDA en la tapa: alturas negativas = por debajo de la tapa (el pedestal es hueco hasta z≈-0.06)
H_DELANTE, H_DETRAS = -0.050, -0.004
MARCO = 0.007               # ancho del marco alrededor de la pantalla (en el fondo del hueco)
HUNDIDO, TALUD = 0.005, 0.002   # profundidad del rebaje de la pantalla y estrechamiento de sus paredes
CORTES = 10                 # subdivisiones de la pantalla
ABOMBADO = 0.0055           # cuánto sale el centro del cristal
TILE = 0.4
# v1 (consola en cuña sobre la mesa) aplicada: se restaura la malla de Plane.001 de este backup antes de rehacerla
BACKUP = r"C:\Users\mkmik\Documents\Capsula_backup_antes_consola.blend"
VERTS_V1 = 2654

SHELL = bpy.data.objects["Plane.001"]
if SHELL.get("consola_mesa") == 1 and len(SHELL.data.vertices) == VERTS_V1:
    antes = set(bpy.data.materials) | set(bpy.data.images) | set(bpy.data.textures)
    with bpy.data.libraries.load(BACKUP, link=False) as (src, dst):
        dst.meshes = [SHELL.data.name]
    cargada = dst.meshes[0]
    assert [m.name.split(".")[0] for m in cargada.materials if m] == [m.name.split(".")[0] for m in SHELL.data.materials if m]
    b2 = bmesh.new(); b2.from_mesh(cargada); b2.to_mesh(SHELL.data); b2.free()   # copia solo la geometría
    bpy.data.meshes.remove(cargada)
    for col in (bpy.data.materials, bpy.data.images, bpy.data.textures):     # lo que haya arrastrado el append
        for d in [d for d in col if d not in antes and d.users == 0]: col.remove(d)
    del SHELL["consola_mesa"]
    print("CONSOLA: restaurada la malla de Plane.001 sin la v1", len(SHELL.data.vertices), "vértices")
if SHELL.get("consola_mesa"):
    raise SystemExit("Plane.001 ya tiene la consola: revierte desde el backup antes de repetir")
me = SHELL.data
T = SHELL.matrix_world.translation.copy()
MI = {m.name: i for i, m in enumerate(me.materials) if m}
M_MONITOR, M_PANT = MI["Monitor"], MI["Pantalla"]

bm = bmesh.new(); bm.from_mesh(me)
bm.faces.ensure_lookup_table()
uv = bm.loops.layers.uv.active or bm.loops.layers.uv.new("UVMap")
open_antes = sum(e.is_boundary for e in bm.edges)
nm_antes = sum(not e.is_manifold and not e.is_boundary for e in bm.edges)

# --- tapa de la mesa: la cara horizontal grande hacia arriba en z_mundo ~0.25 cerca del origen
cand = [f for f in bm.faces if f.normal.z > 0.999 and abs(f.calc_center_median().z + T.z - 0.25) < 0.01
        and (f.calc_center_median() + T).xy.length < 0.2 and f.calc_area() > 0.2]
assert len(cand) == 1, f"no encuentro la tapa de la mesa ({len(cand)})"
tapa = cand[0]; ZL = tapa.verts[0].co.z; MAT_MESA = tapa.material_index

cur = bpy.context.scene.cursor.location
if abs(cur.z - (ZL + T.z)) < 0.03 and abs(cur.x) < 0.25 and abs(cur.y) < 0.28:
    CENTRO = (cur.x, cur.y)
    r = Vector((cur.x, cur.y - 0.05))
    if r.length > 0.03: FRENTE = tuple(r.normalized())
    print("CONSOLA: centro en el cursor 3D", CENTRO, "mirando", FRENTE)

F = Vector(FRENTE).normalized()             # adelante (mundo XY)
R = Vector((-F.y, F.x))                     # derecha vista de frente
C = Vector(CENTRO) - T.xy                   # centro en coords locales
def local_fr(co):                           # (derecha, adelante) relativos al centro
    d = co.xy - C
    return d.dot(R), d.dot(F)

# --- comprobar que la huella cabe en la tapa
poly = [v.co.xy.copy() for v in tapa.verts]
def dentro(p):
    s = 0
    for a, b in zip(poly, poly[1:] + poly[:1]):
        s += (b - a).cross(p - a) > 0
    return s in (0, len(poly))
esq = [C + R * sr * W / 2 + F * sf * D / 2 for sr in (-1, 1) for sf in (-1, 1)]
assert all(dentro(p) for p in esq), "la huella se sale de la tapa: mueve CENTRO o reduce W/D"

# --- cortar la huella en la tapa (4 planos verticales, solo sobre las caras de la tapa)
def caras_tapa():
    return [f for f in bm.faces if f.normal.z > 0.999 and all(abs(v.co.z - ZL) < 1e-5 for v in f.verts)
            and (f.calc_center_median().xy + T.xy).length < 0.45]
for n3, off in ((R, W / 2), (-R, W / 2), (F, D / 2), (-F, D / 2)):
    fs = caras_tapa()
    geom = fs + list({e for f in fs for e in f.edges}) + list({v for f in fs for v in f.verts})
    co = C + n3 * off
    bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-6, plane_co=(co.x, co.y, ZL), plane_no=(n3.x, n3.y, 0))
EPS = 1e-4
huella = [f for f in caras_tapa() if all(abs(local_fr(v.co)[0]) <= W / 2 + EPS and abs(local_fr(v.co)[1]) <= D / 2 + EPS
                                         for v in f.verts)]
assert huella, "no se ha creado la huella"
if len(huella) > 1:
    huella = bmesh.ops.dissolve_faces(bm, faces=huella)["region"]
base = huella[0]

# --- extruir el hueco hacia abajo (v1: cuña hacia arriba)
ext = bmesh.ops.extrude_face_region(bm, geom=[base])
bmesh.ops.delete(bm, geom=[base], context="FACES_ONLY")   # el op de bmesh deja la cara original debajo
nv = [g for g in ext["geom"] if isinstance(g, bmesh.types.BMVert)]
for v in nv:
    f = local_fr(v.co)[1] / D + 0.5           # 0 detrás .. 1 delante
    v.co.z = ZL + H_DETRAS + (H_DELANTE - H_DETRAS) * f
nuevas = [g for g in ext["geom"] if isinstance(g, bmesh.types.BMFace)]
bm.normal_update()
top = next(f for f in nuevas if f.normal.z > 0.3)
for f in bm.faces:
    if any(v in nv for v in f.verts): f.material_index = M_MONITOR   # paredes del hueco
cuerpo = {f for f in bm.faces if any(v in nv for v in f.verts)}

# --- marco y hueco
r1 = bmesh.ops.inset_individual(bm, faces=[top], thickness=MARCO, depth=0.0)
for f in r1["faces"]: f.material_index = M_MONITOR
r2 = bmesh.ops.inset_individual(bm, faces=[top], thickness=TALUD, depth=-HUNDIDO)
for f in r2["faces"]: f.material_index = M_MONITOR
bm.normal_update()
N = top.normal.copy()
cx = top.calc_center_median()
# ejes de la pantalla: U a la derecha (R), V subiendo por la inclinación
U3 = Vector((R.x, R.y, 0)); V3 = N.cross(U3).normalized()
if V3.z < 0: V3 = -V3
hu = max(abs((v.co - cx).dot(U3)) for v in top.verts)
hv = max(abs((v.co - cx).dot(V3)) for v in top.verts)
sub = bmesh.ops.subdivide_edges(bm, edges=list(top.edges), cuts=CORTES, use_grid_fill=True)
pant = [f for f in bm.faces if all(abs((v.co - cx).dot(N)) < 1e-6 and abs((v.co - cx).dot(U3)) <= hu + 1e-6
                                   and abs((v.co - cx).dot(V3)) <= hv + 1e-6 for v in f.verts)]
pv = {v for f in pant for v in f.verts}
for v in pv:
    s, t = (v.co - cx).dot(U3) / hu, (v.co - cx).dot(V3) / hv
    v.co += N * ABOMBADO * max(0.0, 1 - s * s) * max(0.0, 1 - t * t)
for f in pant:
    f.material_index = M_PANT; f.smooth = True
    for l in f.loops:
        s, t = (l.vert.co - cx).dot(U3) / hu, (l.vert.co - cx).dot(V3) / hv
        l[uv].uv = ((s + 1) / 2, (t + 1) / 2)
bm.normal_update()

# --- UV planares (TILE) en el resto de caras nuevas
nuevas_todas = cuerpo | set(r1["faces"]) | set(r2["faces"])
for f in nuevas_todas:
    if f in pant: continue
    n = f.normal
    a = max(range(3), key=lambda i: abs(n[i]))
    i, j = [(1, 2), (0, 2), (0, 1)][a]
    for l in f.loops:
        l[uv].uv = (l.vert.co[i] / TILE, l.vert.co[j] / TILE)
# las caras de la tapa recortadas conservan su UV planar
for f in caras_tapa():
    for l in f.loops: l[uv].uv = (l.vert.co.x / TILE, l.vert.co.y / TILE)

open_despues = sum(e.is_boundary for e in bm.edges)
nonman = sum(not e.is_manifold and not e.is_boundary for e in bm.edges)
print(f"CONSOLA: aristas abiertas {open_antes} -> {open_despues}, no-manifold {nonman}, pantalla {len(pant)} caras, "
      f"{2 * hu:.3f} x {2 * hv:.3f} m, inclinación {math.degrees(math.acos(N.z)):.1f} grados")
assert open_despues == open_antes, "se han abierto agujeros en Plane.001"
assert nonman == nm_antes, "la consola ha creado aristas no-manifold"
bm.to_mesh(me); bm.free(); me.update()
SHELL["consola_mesa"] = 1

# --- cables que atraviesan la consola (para avisar)
dg = bpy.context.evaluated_depsgraph_get()
for o in bpy.data.objects:
    if o.type == 'MESH' and o.name.startswith("Cable"):
        ev = o.evaluated_get(dg); mw = o.matrix_world
        n_in = 0
        for v in ev.data.vertices:
            w = mw @ v.co; l = w - T
            fr = local_fr(l)
            if abs(fr[0]) < W / 2 and abs(fr[1]) < D / 2 and ZL + min(H_DELANTE, H_DETRAS) - 0.01 < l.z < ZL + max(0.0, H_DETRAS):
                n_in += 1
        if n_in: print("CONSOLA: atraviesa", o.name, n_in, "vértices")

if "--save" in sys.argv:
    bpy.ops.wm.save_mainfile()
    print("CONSOLA: guardado")
