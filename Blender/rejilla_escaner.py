# Rejilla de aire debajo del escáner (frente +Y de la mesa): RejillaEscaner > RejillaEscaner_Lamas.
# Parte de Rejilla_Aire (la del otro lado, que no se toca): la alarga con más lamas sin deformar asas ni tornillos y la escala.
# Uso: blender -b Capsula.blend --factory-startup --python rejilla_escaner.py -- [--save]
# Re-ejecutable: se coloca según dónde esté el escáner y solo borra/rehace RejillaEscaner*.
import bpy, bmesh, sys, math
from mathutils import Vector as V, Matrix
from mathutils.bvhtree import BVHTree

YF, ESCALA, MAS_LAMAS, HUECO = 0.3377, 1.45, 6, 0.0100      # plano del frente, tamaño, lamas de más, separación con el escáner (m)
if bpy.context.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
D = bpy.data.objects
for o in list(D):
    if o.name.startswith("RejillaEscaner"): D.remove(o, do_unlink=True)
for m in list(bpy.data.meshes):
    if m.name.startswith("RejillaEscaner") and not m.users: bpy.data.meshes.remove(m)
reja, lamas, esc, casco = D["Rejilla_Aire"], D["Rejilla_Aire_Lamas"], D["Escaner"], D["Plane.001"]; col = casco.users_collection[0]

# lamas: cada una es una isla; el paso sale de sus centros
bm = bmesh.new(); bm.from_mesh(lamas.data); vistos, islas = set(), []
for v in bm.verts:
    if v in vistos: continue
    pila, isla = [v], []; vistos.add(v)
    while pila:
        a = pila.pop(); isla.append(a)
        for e in a.link_edges:
            b = e.other_vert(a)
            if b not in vistos: vistos.add(b); pila.append(b)
    islas.append(isla)
cx = lambda i: sum(v.co.x for v in i) / len(i)
islas.sort(key=cx); n = len(islas); paso = (cx(islas[-1]) - cx(islas[0])) / (n - 1)
if n < 6 or any(abs(cx(b) - cx(a) - paso) > paso * .05 for a, b in zip(islas, islas[1:])): raise SystemExit("ERROR: las lamas no son regulares (%d)" % n)
extra = MAS_LAMAS * paso / 2
modelo = islas[-1]; caras = list({f for v in modelo for f in v.link_faces}); nuevas = []
for k in range(1, MAS_LAMAS + 1):
    r = bmesh.ops.duplicate(bm, geom=modelo + list({e for v in modelo for e in v.link_edges}) + caras); bmesh.ops.translate(bm, vec=(paso * k, 0, 0), verts=[g for g in r["geom"] if isinstance(g, bmesh.types.BMVert)])
bmesh.ops.translate(bm, vec=(-extra, 0, 0), verts=bm.verts); ml = bpy.data.meshes.new("RejillaEscaner_Lamas"); bm.to_mesh(ml); bm.free()
# marco: se separan las dos mitades; en medio solo hay tramos rectos
mr = reja.data.copy(); mr.name = "RejillaEscaner"
if min(abs(v.co.x) for v in mr.vertices) < .015: raise SystemExit("ERROR: el marco tiene piezas en el centro")
for v in mr.vertices: v.co.x += math.copysign(extra, v.co.x)
for a, b in ((mr, reja.data), (ml, lamas.data)):
    if not a.materials:
        for m in b.materials: a.materials.append(m)

alto = max(v.co.y for v in mr.vertices) * ESCALA; bajo = min((esc.matrix_world @ v.co).z for v in esc.data.vertices)
o = D.new("RejillaEscaner", mr); col.objects.link(o); l = D.new("RejillaEscaner_Lamas", ml); col.objects.link(l); l.parent = o; l.matrix_local = reja.matrix_world.inverted() @ lamas.matrix_world
o.matrix_world = Matrix.Translation((esc.matrix_world.translation.x, YF, bajo - HUECO - alto)) @ Matrix(((-1, 0, 0), (0, 0, 1), (0, 1, 0))).to_4x4() @ Matrix.Scale(ESCALA, 4)
bpy.context.view_layer.update()
ps = [q.matrix_world @ v.co for q in (o, l) for v in q.data.vertices]
print("RE %d -> %d lamas, paso %.2f mm; x %.3f..%.3f y %.4f..%.4f z %.3f..%.3f; escaner desde z %.3f" % (n, n + MAS_LAMAS, paso * 1000, *(f(p[i] for p in ps) for i in range(3) for f in (min, max)), bajo))
if "--save" in sys.argv:
    bpy.ops.wm.save_mainfile(); print("GUARDADO")
