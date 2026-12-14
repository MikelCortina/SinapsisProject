# Cierra los agujeros de la cápsula (Capsula.fbx de Unity) para que no entre luz:
#  - suelda vértices duplicados (rendijas)
#  - une los aros interior/exterior de los ojos de buey (siguen siendo ventanas)
#  - tapa la boca abierta del túnel con una tapa con grosor
#  - corrige normales exteriores y separa materiales por pieza (Paredes, Suelo, Techo, Marcos, Fondo,
#    Monitor, Pantalla, Soporte, Cables, Poste, OjoDeBuey, Casco_Exterior). Suelo/Techo según Unity (allí va girada).
# Uso: blender -b --python Blender/cerrar_capsula.py -- <entrada.fbx> <salida.fbx> [salida.blend]
import bpy, bmesh, mathutils, sys
args = sys.argv[sys.argv.index("--") + 1:]
src, dst = args[0], args[1]
blend_out = args[2] if len(args) > 2 else None

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=src)
ob = [o for o in bpy.data.objects if o.type == 'MESH'][0]
me = ob.data
bm = bmesh.new(); bm.from_mesh(me)

def boundary_loops():
    edges = set(e for e in bm.edges if e.is_boundary)
    loops = []
    while edges:
        e = edges.pop(); comp = [e]; stack = [e]
        while stack:
            x = stack.pop()
            for v in x.verts:
                for n in v.link_edges:
                    if n in edges: edges.discard(n); comp.append(n); stack.append(n)
        loops.append(comp)
    return loops

def center(edges):
    vs = set(v for e in edges for v in e.verts)
    return sum((v.co for v in vs), mathutils.Vector()) / len(vs)

def report(tag):
    ls = boundary_loops()
    print("CERRAR", tag, "agujeros:", len(ls), [(len(l), tuple(round(c, 2) for c in center(l))) for l in ls])
    return ls

report("inicio")
# 1) soldar duplicados
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
loops = report("tras soldar")

bb_min = mathutils.Vector([min(v.co[i] for v in bm.verts) for i in range(3)])
bb_max = mathutils.Vector([max(v.co[i] for v in bm.verts) for i in range(3)])
mid = (bb_min + bb_max) / 2

# 2) ojos de buey: pares de aros en el mismo lado (|x| grande, y ~ 0)
portholes = []  # (eje, radio) de cada ojo de buey, para darles su material
keep_open = set()  # aristas de los aros de ojos de buey que no se tapan
side = [l for l in loops if abs(center(l).x - mid.x) > 0.3 * (bb_max.x - bb_min.x) and abs(center(l).y - mid.y) < 0.2]
for sgn in (1, -1):
    pair = [l for l in side if (center(l).x - mid.x) * sgn > 0]
    if len(pair) == 2 and len(pair[0]) == len(pair[1]):
        tube = bmesh.ops.bridge_loops(bm, edges=pair[0] + pair[1])["faces"]
        axis = (center(pair[0]) + center(pair[1])) / 2  # eje del ojo de buey (paralelo a X)
        rad = max(((v.co - axis) * mathutils.Vector((0, 1, 1))).length for e in pair[0] + pair[1] for v in e.verts)
        portholes.append((axis, rad))
        for tf in tube:  # el tubo se ve desde el hueco: normales hacia el eje
            tf.normal_update()
            to_axis = axis - tf.calc_center_median(); to_axis.x = 0
            if tf.normal.dot(to_axis) < 0: tf.normal_flip()
    elif pair:
        # el ojo de buey ya trae su tubo (varios aros: agujero de la pared + bocas del tubo): se deja abierto tal cual
        axis = sum((center(l) for l in pair), mathutils.Vector()) / len(pair)
        rad = max(((v.co - axis) * mathutils.Vector((0, 1, 1))).length for l in pair for e in l for v in e.verts)
        portholes.append((axis, rad))
        keep_open.update(e for l in pair for e in l)
        print("CERRAR ojo de buey abierto con", len(pair), "aros en x", round(axis.x, 2))
loops = report("tras ojos de buey")

# 3) resto de agujeros: rellenar. Los grandes (boca del túnel) con tapa gruesa.
size_y = bb_max.y - bb_min.y
for l in loops:
    if not all(e.is_valid and e.is_boundary for e in l):
        continue
    if any(e in keep_open for e in l):
        continue  # ventana: abierta
    res = bmesh.ops.holes_fill(bm, edges=l, sides=0)
    faces = res["faces"]
    if not faces:
        continue
    vs = set(v for f in faces for v in f.verts)
    ext = max((v.co - w.co).length for v in vs for w in vs)
    if ext < 0.15:
        continue  # rendija pequeña: con la cara basta
    # tapa grande: triangular y darle grosor hacia dentro de la cápsula
    tri = bmesh.ops.triangulate(bm, faces=faces)["faces"]
    c = sum((f.calc_center_median() for f in tri), mathutils.Vector()) / len(tri)
    inward = (mid - c); inward.z = 0; inward.x = 0
    inward = inward.normalized() * 0.04
    for t in tri:  # cara exterior de la tapa: hacia fuera
        if t.normal.dot(inward) > 0: t.normal_flip()
    ex = bmesh.ops.extrude_face_region(bm, geom=tri, use_keep_orig=True)
    newv = [g for g in ex["geom"] if isinstance(g, bmesh.types.BMVert)]
    newf = [g for g in ex["geom"] if isinstance(g, bmesh.types.BMFace)]
    bmesh.ops.translate(bm, verts=newv, vec=inward)
    slab_c = c + inward / 2
    for nf in newf:  # caras nuevas (interior + laterales): hacia fuera de la tapa
        nf.normal_update()
        if nf.normal.dot(nf.calc_center_median() - slab_c) < 0: nf.normal_flip()
    print("CERRAR tapa en", tuple(round(x, 2) for x in c), "tamaño", round(ext, 2))

# rendijas en T (cadenas abiertas de 2 aristas): cerrar con un triángulo
for l in boundary_loops():
    if len(l) == 2:
        vs = list(set(v for e in l for v in e.verts))
        if len(vs) == 3:
            nb = [f for e in l for f in e.link_faces]
            nf = bm.faces.new(vs)
            nf.normal_update()
            ref = sum((f.normal for f in nb), mathutils.Vector())
            if nf.normal.dot(ref) < 0: nf.normal_flip()
report("tras tapar")

# 4) normales: las caras que se ven desde dentro se dejan como están; las exteriores que miran
#    hacia dentro se giran (en Unity una cara de espaldas a la luz no hace sombra).
#    Las paredes de una sola cara reciben una cara exterior para que bloqueen la luz.
import math
from mathutils.bvhtree import BVHTree
bm.faces.ensure_lookup_table()
def make_bvh():
    return BVHTree.FromBMesh(bm)
bvh = make_bvh()
N = 6000; dirs = []
for i in range(N):
    z = 1 - 2 * (i + .5) / N; r = math.sqrt(1 - z * z); t = i * math.pi * (3 - math.sqrt(5))
    dirs.append(mathutils.Vector((r * math.cos(t), r * math.sin(t), z)))
h = bb_max.z - bb_min.z; L = bb_max.y - bb_min.y
pts = [mathutils.Vector((mid.x + dx, mid.y + fy * L, bb_min.z + fz * h)) for fy in (-0.44, -0.4, -0.37, -0.32, -0.27, -0.2, -0.15, -0.07, 0, 0.07, 0.15, 0.2, 0.27, 0.32, 0.37, 0.41) for dx in (-0.2, -0.1, 0, 0.1, 0.2) for fz in (0.45, 0.55, 0.63, 0.7)]
visible = set()
for p in pts:
    for d in dirs:
        hit = bvh.ray_cast(p, d)
        if hit[0] is not None: visible.add(hit[2])
def escapes(o, d):
    return bvh.ray_cast(o + d * 1e-4, d)[0] is None
def in_props_zone(c):  # monitor, soporte, cables y poste del extremo de la consola: no tocar sus normales
    return (c.y > bb_min.y + 0.835 * (bb_max.y - bb_min.y) and c.y < bb_min.y + 0.975 * (bb_max.y - bb_min.y)
            and abs(c.x - mid.x) <= 0.065 * (bb_max.x - bb_min.x))
flipped = 0; single = []
for f in list(bm.faces):
    c = f.calc_center_median(); n = f.normal.copy()
    if in_props_zone(c):
        continue
    if f.index in visible:
        if escapes(c, -n): single.append(f)
    elif not escapes(c, n) and escapes(c, -n):
        f.normal_flip(); flipped += 1
REFORZAR = False  # las paredes de una sola cara se resuelven en Unity con sombras "Two Sided"
for f in (single if REFORZAR else []):
    vs = [bm.verts.new(v.co - f.normal * 0.004) for v in reversed(f.verts)]
    nf = bm.faces.new(vs); nf.normal_update()
print("CERRAR caras exteriores giradas", flipped, "caras de una sola capa", len(single), "visibles", len(visible))
report("final")

# 5) materiales por pieza. Islas = caras unidas por aristas suaves (<30°).
#    Coordenadas de este modelo en Blender (en Unity la cápsula va girada 180°: el suelo de aquí es el techo de allí).
bm.faces.ensure_lookup_table()
bm.normal_update()
island_of = {}; islands = []
for f in bm.faces:
    if f.index in island_of: continue
    idx = len(islands); comp = [f]; island_of[f.index] = idx; st = [f]
    while st:
        x = st.pop()
        for e in x.edges:
            if len(e.link_faces) != 2 or e.calc_face_angle(0) > math.radians(30): continue
            for g in e.link_faces:
                if g.index not in island_of:
                    island_of[g.index] = idx; comp.append(g); st.append(g)
    vs = set(v for g in comp for v in g.verts)
    mn = mathutils.Vector([min(v.co[i] for v in vs) for i in range(3)])
    mx = mathutils.Vector([max(v.co[i] for v in vs) for i in range(3)])
    n0 = comp[0].normal
    planar = all(g.normal.dot(n0) > math.cos(math.radians(15)) for g in comp)
    area = sum(g.calc_area() for g in comp)
    islands.append((mn, mx, planar, area, len(comp)))

# límites relativos a la caja del modelo (largo en Y, alto en Z)
def ry(t): return bb_min.y + t * (bb_max.y - bb_min.y)
def rz(t): return bb_min.z + t * (bb_max.z - bb_min.z)
W = bb_max.x - bb_min.x
NAMES = ["Paredes", "Suelo", "Techo", "Marcos", "Fondo", "Monitor", "Pantalla", "Soporte", "Poste", "OjoDeBuey", "Casco_Exterior", "Cables"]
def classify(f):
    mn, mx, planar, area, nfaces = islands[island_of[f.index]]
    c = f.calc_center_median(); n = f.normal
    if mn.y > ry(0.835) and max(abs(mn.x - mid.x), abs(mx.x - mid.x)) <= 0.065 * W:   # objetos del extremo de la consola
        if mx.y < ry(0.885): return "Poste"
        if mx.z <= rz(0.61) and mn.y >= ry(0.91):
            if n.y < -0.9 and abs(c.x - mid.x) < 0.034 * W and rz(0.48) < c.z < rz(0.58): return "Pantalla"
            return "Monitor"
        if nfaces >= 40 and max(mx - mn) < 0.04 * W: return "Cables"  # tubos curvos del soporte al monitor
        return "Soporte"
    if f.index not in visible: return "Casco_Exterior"
    for ax, rad in portholes:
        d = c - ax; d.x = 0
        big_panel = planar and area >= 0.012 * W * W
        near = all((((v.co - ax) * mathutils.Vector((0, 1, 1))).length < rad * 2.0) for v in f.verts)
        if near and d.length < rad * 1.5 and abs(c.x - mid.x) > 0.3 * W and not big_panel: return "OjoDeBuey"
    if c.y > ry(0.94): return "Fondo"
    if not planar or area < 0.012 * W * W: return "Marcos"  # rejilla y tiras de los bordes de los paneles
    if n.z < -0.95: return "Suelo"
    if n.z > 0.95: return "Techo"
    return "Paredes"

me.materials.clear()
for nm in NAMES:
    me.materials.append(bpy.data.materials.get(nm) or bpy.data.materials.new(nm))
from collections import Counter
cnt = Counter()
for f in bm.faces:
    k = classify(f); f.material_index = NAMES.index(k); cnt[k] += 1
print("CERRAR materiales", dict(cnt))
print("CERRAR no-manifold", sum(1 for e in bm.edges if not e.is_manifold), "caras", len(bm.faces))
bm.to_mesh(me); bm.free(); me.update()

for o in bpy.context.view_layer.objects: o.select_set(o == ob)
bpy.context.view_layer.objects.active = ob
# 6) UVs: proyección en cubo con tamaño fijo, para que el damero tenga el mismo tamaño en todas las caras.
#    TILE = unidades del modelo por repetición de la textura (el modelo va x5 en Unity: 0.4 -> 2 m = 8 cuadros de 25 cm)
#    Ahora: cada cara proyectada sobre su propio plano (Blender/uv_capsula.py), sin estirar en las caras inclinadas.
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import uv_capsula
uv_capsula.aplicar(ob)
if blend_out:
    bpy.ops.wm.save_as_mainfile(filepath=blend_out, copy=True)
bpy.ops.export_scene.fbx(filepath=dst, use_selection=True, apply_unit_scale=True, axis_forward='Z', axis_up='Y',  # mismos ejes que el FBX original
                         mesh_smooth_type='FACE', add_leaf_bones=False, bake_anim=False, object_types={'MESH'})
print("CERRAR exportado", dst)
