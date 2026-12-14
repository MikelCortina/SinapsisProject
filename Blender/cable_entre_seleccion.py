# cable_entre_seleccion.py
# Tira un cable colgante (simulado: peso + rigidez + colisiones) entre los DOS
# conectores seleccionados. No toca ningún otro cable.
# El conector se toma como un cilindro cuyo eje es su Z local: el cable sale de
# su base (la cara pegada a la superficie) en la dirección +Z local.
#
# Uso: selecciona los 2 conectores (modo objeto) -> Scripting -> Run Script
#      o:  blender -b Capsula.blend --python cable_entre_seleccion.py -- --save
#      (en -b usa la selección guardada en el archivo)

import bpy, bmesh, sys
from mathutils import Vector
from mathutils.bvhtree import BVHTree

RADIO = 0.0028
HOLGURA = 1.08
N = 70
STUB = 0.02

scn = bpy.context.scene
dg = bpy.context.evaluated_depsgraph_get()
sel = [o for o in scn.objects if o.select_get() and o.type == 'MESH']
if len(sel) != 2:
    raise RuntimeError("Selecciona exactamente 2 conectores (hay %d)" % len(sel))

def extremo(o):
    M = o.matrix_world
    eje = (M.to_3x3() @ Vector((0, 0, 1)))
    zs = [v.co.z for v in o.data.vertices]
    base_local = Vector((0, 0, min(zs)))          # cara de la base del conector
    return M @ base_local, eje.normalized(), (max(zs) - min(zs)) * eje.length

(A, nA, la), (B, nB, lb) = extremo(sel[0]), extremo(sel[1])

trees = []
for o in scn.objects:
    if o.type != 'MESH' or not o.visible_get() or o in sel:
        continue
    ev = o.evaluated_get(dg); me = ev.to_mesh()
    bm = bmesh.new(); bm.from_mesh(me); bm.transform(o.matrix_world)
    trees.append(BVHTree.FromBMesh(bm)); bm.free(); ev.to_mesh_clear()

def empujar(p):
    for t in trees:
        loc, nor, _, _ = t.find_nearest(p, RADIO * 2.2)
        if loc is not None:
            d = (p - loc).dot(nor)
            if d < RADIO * 2.0:
                p += nor * (RADIO * 2.0 - d)
    return p

A2 = A + nA * (la + STUB * 0.5); B2 = B + nB * (lb + STUB * 0.5)
L = (B2 - A2).length * HOLGURA; seg = L / (N - 1)
P = [A2.lerp(B2, i / (N - 1)) for i in range(N)]
for i in range(N):
    t = i / (N - 1); P[i].z -= 0.06 * 4 * t * (1 - t)
for i in range(1, N - 1): P[i] = empujar(P[i])
prev = [p.copy() for p in P]; g = Vector((0, 0, -0.00004))
for it in range(1500):
    for i in range(1, N - 1):
        v = (P[i] - prev[i]) * 0.97; prev[i] = P[i].copy(); P[i] += v + g
    for _ in range(12):
        for i in range(N - 1):
            d = P[i + 1] - P[i]; l = d.length or 1e-9
            c = d * ((l - seg) / l * 0.5)
            if i > 0: P[i] += c
            if i + 1 < N - 1: P[i + 1] -= c
        for i in range(1, N - 1):
            P[i] += ((P[i - 1] + P[i + 1]) * 0.5 - P[i]) * 0.08
        P[0] = A2.copy(); P[-1] = B2.copy()
    if it % 3 == 0:
        for i in range(1, N - 1): P[i] = empujar(P[i])

camino = [A + nA * la * 0.5] + P + [B + nB * lb * 0.5]   # el cable entra dentro de cada conector

n = 1
while bpy.data.objects.get("Cable_Extra_%d" % n): n += 1
nombre = "Cable_Extra_%d" % n
cu = bpy.data.curves.new(nombre, 'CURVE')
cu.dimensions = '3D'; cu.bevel_depth = RADIO; cu.bevel_resolution = 3
cu.resolution_u = 6; cu.use_fill_caps = True
s = cu.splines.new('BEZIER')
idx = [0, 1] + list(range(4, len(camino) - 3, 3)) + [len(camino) - 2, len(camino) - 1]
s.bezier_points.add(len(idx) - 1)
for bp, k in zip(s.bezier_points, idx):
    bp.co = camino[k]; bp.handle_left_type = bp.handle_right_type = 'AUTO'
ob = bpy.data.objects.new(nombre, cu)
sel[0].users_collection[0].objects.link(ob)
# material como los otros cables, si lo tienen
ref = next((o for o in scn.objects if o.name.startswith("Cable_") and o.type == 'MESH'
            and o.data.materials and not o.name.startswith("Cable_Conector")), None)
if ref:
    cu.materials.append(ref.data.materials[0])

minimo = min(min(t.find_nearest(q)[3] for t in trees) for q in camino[2:-2])
cortes = sum(1 for a_, b_ in zip(camino[1:-1], camino[2:-1]) for t in trees
             if t.ray_cast(a_, (b_ - a_).normalized(), (b_ - a_).length)[0] is not None)
print("CABLE %s entre %s y %s  dist_min=%.4f  atraviesa=%d" % (nombre, sel[0].name, sel[1].name, minimo, cortes))

if "--save" in sys.argv:
    bpy.ops.wm.save_mainfile(); print("GUARDADO")
