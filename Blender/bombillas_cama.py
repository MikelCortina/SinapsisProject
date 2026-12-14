# Seis bombillas con jaula en la pared inclinada de debajo de la cama, una bajo cada enchufe de cajones_cama.py.
# Son las mismas de la mesa (comparten malla con Bombilla_1): BombillaCama_1..6 > BombillaCama_N_Cristal.
# Uso: blender -b Capsula.blend --factory-startup --python bombillas_cama.py -- [--save]
# Re-ejecutable: solo borra/rehace BombillaCama_*.
import bpy, sys
from mathutils import Vector as V, Matrix
from mathutils.bvhtree import BVHTree

ESCALA = 1.45            # tamaño respecto a las de la mesa
Y_LAT, X_ENC, S = -0.8282, (0.1475, 0.1850, 0.2225), 0.1157       # plano de la pared, las x de los enchufes, altura sobre la pared
U, NOR = V((0, -0.0718, 0.1358)).normalized(), V((0, 0.1358, 0.0718)).normalized()
if bpy.context.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
D = bpy.data.objects
for o in list(D):
    if o.name.startswith("BombillaCama_"): D.remove(o, do_unlink=True)
base, cri, casco = D.get("Bombilla_1"), D.get("Bombilla_1_Cristal"), D["Plane.001"]
if not base or not cri: raise SystemExit("ERROR: faltan las bombillas de la mesa (bombillas_frente.py)")
col = casco.users_collection[0]; esc = base.matrix_world.to_scale().x * ESCALA
def arb(o): return BVHTree.FromPolygons([o.matrix_world @ v.co for v in o.data.vertices], [tuple(q.vertices) for q in o.data.polygons])
tc = arb(casco); R = Matrix((V((-1, 0, 0)), U, NOR)).transposed().to_4x4(); mios = []      # Z local hacia la sala, Y por la pared arriba
radio = max(v.co.to_2d().length for v in base.data.vertices) * esc
for n, x in enumerate([s * x for s in (-1, 1) for x in (X_ENC[::-1] if s < 0 else X_ENC)], 1):
    p = V((x, Y_LAT, 0)) + U * S
    for a, b in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):              # la base tiene que apoyar entera en pared lisa
        q = p + V((1, 0, 0)) * a * radio + U * b * radio; h = tc.ray_cast(q + NOR * .004, -NOR, .02)
        if h[0] is None or abs(h[3] - .004) > .0002: raise SystemExit("ERROR: la bombilla %d no apoya en pared lisa" % n)
    o = D.new("BombillaCama_%d" % n, base.data); col.objects.link(o); o.matrix_world = Matrix.Translation(p) @ R @ Matrix.Scale(esc, 4)
    c = D.new("BombillaCama_%d_Cristal" % n, cri.data); col.objects.link(c); c.parent = o; c.matrix_local = cri.matrix_local.copy(); mios += [o, c]
bpy.context.view_layer.update()
otros = [(o.name, arb(o)) for o in D if o.type == "MESH" and o not in mios and o != casco and o.data.polygons]
for o in mios[::2]:
    ps = [o.matrix_world @ v.co for v in o.data.vertices]
    d, n = min((min((t.find_nearest(p, .05)[3] or 9) for p in ps), n) for n, t in otros)
    print("BC %s en %s, sale %.1f mm, radio %.1f mm, lo mas cercano %s a %.1f mm" % (o.name, tuple(round(c, 3) for c in o.matrix_world.translation), max((p - o.matrix_world.translation).dot(NOR) for p in ps) * 1000, radio * 1000, n, d * 1000))
if "--save" in sys.argv:
    bpy.ops.wm.save_mainfile(); print("GUARDADO")
