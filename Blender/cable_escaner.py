# Cable del escáner: del pasacables al lateral del monitor (Cube.001), apoyándose en la mesa. Sustituye al que entraba en la mesa.
#   Escaner_Cable (hijo de Escaner) y Escaner_Conector (hijo de Cube.001).
# Uso: blender -b Capsula.blend --factory-startup --python cable_escaner.py -- [--save]
# Re-ejecutable: sale de dónde estén el escáner y el monitor. Si se rehace escaner_eeg.py hay que volver a pasarlo.
import bpy, bmesh, sys, math
from mathutils import Vector as V, Matrix
from mathutils.bvhtree import BVHTree

R, N, LADOS, Z_MESA, CANTO, KC = 0.0028, 150, 12, 0.2500, 0.3377, 0.7
if bpy.context.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
D = bpy.data.objects; esc, mon, casco = D["Escaner"], D["Cube.001"], D["Plane.001"]; col = casco.users_collection[0]
viejo = D.get("Escaner_Cable"); mat = viejo.data.materials[viejo.data.polygons[0].material_index] if viejo and viejo.data.materials else bpy.data.materials.get("Escaner_Cable")
vcon = D.get("Escaner_Conector"); mcon = vcon.data.materials[0] if vcon and vcon.data.materials else None
for n in ("Escaner_Cable", "Escaner_Conector"):
    if n in D: m = D[n].data; D.remove(D[n], do_unlink=True); (None if m.users else bpy.data.meshes.remove(m))
# clavija en el lateral +X del monitor (izquierda del que lo mira), a media altura
ps = [mon.matrix_world @ v.co for v in mon.data.vertices]; tm = BVHTree.FromPolygons(ps, [tuple(q.vertices) for q in mon.data.polygons])
zc = (min(p.z for p in ps) + max(p.z for p in ps)) / 2 + .006; h, n, _, _ = tm.ray_cast(V((.3, max(p.y for p in ps) - .028, zc)), V((-1, 0, 0)))
if h is None or n.x < .99: raise SystemExit("ERROR: no encuentro el lateral del monitor")
src = D["Cable_Conector_Caja_Tele_1"]; con = D.new("Escaner_Conector", src.data.copy()); con.data.name = "Escaner_Conector"; col.objects.link(con); con.parent = mon
con.data.materials.clear()
if mcon: con.data.materials.append(mcon)
con.matrix_world = Matrix.Translation(h + V((.008 * KC - .0002, 0, 0))) @ Matrix(((0, 0, 1), (1, 0, 0), (0, 1, 0))).to_4x4() @ Matrix.Scale(KC, 4)
B = h + V((.016 * KC - .0015, 0, 0))
A = esc.matrix_world @ V((0, .0590, .0090)); s = Z_MESA + R + .0002
pts = [A, A + V((0, 0, .0065)), A + V((.0035, -.0010, .0145)), V((.0140, .3420, A.z + .0185)), V((.0290, .3350, max(A.z + .0110, s + .006))), V((.052, .3260, s)), V((.078, .3080, s)), V((.0945, .2820, s + .001)), V((.0960, .2560, s + .020)), V((.0870, B.y + .001, B.z - .009)), B + V((.010, 0, -.0006)), B]
# spline (Catmull-Rom centrípeta), muestreo uniforme y un relajado suave sin meterse en la mesa
ext = [2 * pts[0] - pts[1]] + pts + [2 * pts[-1] - pts[-2]]; fino = []
for a, b, c, d in zip(ext, ext[1:], ext[2:], ext[3:]):
    t0 = 0; t1 = t0 + (b - a).length ** .5; t2 = t1 + (c - b).length ** .5; t3 = t2 + (d - c).length ** .5
    for k in range(40):
        t = t1 + (t2 - t1) * k / 40; L = lambda p, q, u, v: p * ((v - t) / (v - u)) + q * ((t - u) / (v - u))
        a1, a2, a3 = L(a, b, t0, t1), L(b, c, t1, t2), L(c, d, t2, t3); fino.append(L(L(a1, a2, t0, t2), L(a2, a3, t1, t3), t1, t2))
fino.append(pts[-1])
def reparte(q, n):
    l = [0]
    for a, b in zip(q, q[1:]): l.append(l[-1] + (b - a).length)
    r, j = [], 0
    for i in range(n):
        x = l[-1] * i / (n - 1)
        while j < len(q) - 2 and l[j + 1] < x: j += 1
        r.append(q[j].lerp(q[j + 1], (x - l[j]) / ((l[j + 1] - l[j]) or 1)))
    return r
P = reparte(fino, N)
for _ in range(60):
    Q = [p.copy() for p in P]
    for i in range(4, N - 4):
        P[i] = Q[i] + ((Q[i - 1] + Q[i + 1]) / 2 - Q[i]) * .5
        if P[i].y < CANTO + R and P[i].z < s: P[i].z = s
P = reparte(P, N)      # las puntas no se relajan: siguen el eje de cada pieza
bm = bmesh.new(); uv = bm.loops.layers.uv.new("UVMap"); Mi = esc.matrix_world.inverted(); an = []; u = V((1, 0, 0))
for i, p in enumerate(P):
    t = (P[min(i + 1, N - 1)] - P[max(i - 1, 0)]).normalized(); u = (u - t * u.dot(t)).normalized(); w = t.cross(u)
    an.append([bm.verts.new(Mi @ (p + (u * math.cos(2 * math.pi * k / LADOS) + w * math.sin(2 * math.pi * k / LADOS)) * R)) for k in range(LADOS)])
for i in range(N - 1):
    for k in range(LADOS):
        f = bm.faces.new((an[i][k], an[i][(k + 1) % LADOS], an[i + 1][(k + 1) % LADOS], an[i + 1][k])); f.smooth = True
        for l, (x, y) in zip(f.loops, ((k, i), (k + 1, i), (k + 1, i + 1), (k, i + 1))): l[uv].uv = (x / LADOS * .044, y * (P[1] - P[0]).length / .4)
bm.faces.new(an[0]); bm.faces.new(an[-1]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
me = bpy.data.meshes.new("Escaner_Cable"); bm.to_mesh(me); bm.free(); cab = D.new("Escaner_Cable", me); col.objects.link(cab); cab.parent = esc
if mat: me.materials.append(mat)
bpy.context.view_layer.update()
radio = min(1 / max(1e-6, ((P[i + 1] - P[i]).normalized() - (P[i] - P[i - 1]).normalized()).length / (P[i + 1] - P[i]).length) for i in range(1, N - 1))
print("CE largo %.3f m, curva mas cerrada %.1f mm de radio, clavija en %s" % (sum((b - a).length for a, b in zip(P, P[1:])), radio * 1000, tuple(round(c, 3) for c in h)))
r = []
for o in D:
    if o.type == "MESH" and o not in (cab, con) and o.data.polygons:
        t = BVHTree.FromPolygons([o.matrix_world @ v.co for v in o.data.vertices], [tuple(q.vertices) for q in o.data.polygons])
        c = [(x[3] - R, i) for i, p in enumerate(P[4:-4], 4) if (x := t.find_nearest(p, .03))[0] is not None]
        if c: r.append((round(min(c)[0] * 1000, 1), o.name, min(c)[1]))
print("CE cerca (mm):", sorted(r)[:8])
if "--save" in sys.argv:
    bpy.ops.wm.save_mainfile(); print("GUARDADO")
