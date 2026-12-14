# Dos cables negros como los de los ventiladores: de la mesa, delante de cada ruleta, al agujero de ese lado del escáner.
#   Cable_Ruleta_1..2, con Cable_Ruleta_Clavija_M_N (hija de Ruleta_N) y Cable_Ruleta_Clavija_E_N (hija de Escaner).
# Uso: blender -b Capsula.blend --factory-startup --python cables_ruletas.py -- [--save]
# Re-ejecutable: lee dónde están las ruletas y el escáner; solo borra/rehace Cable_Ruleta_*.
import bpy, bmesh, sys, math
from mathutils import Vector as V, Matrix
from mathutils.bvhtree import BVHTree

R, K = 0.0011, 1.18                         # radio del cable y escala de las clavijas (las de los ventiladores = 1)
DELANTE, AGUJ, CARA = 0.0215, (0.0695, 0.0030), 0.0200      # del eje de la ruleta al agujero de la mesa; agujeros del escáner (escaner_eeg.py)
TRAMOS, LADOS, TILE = 48, 12, 0.4
if bpy.context.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
D = bpy.data.objects; PRE = "Cable_Ruleta_"
for o in list(D):
    if o.name.startswith(PRE): D.remove(o, do_unlink=True)
for m in list(bpy.data.meshes):
    if m.name.startswith(PRE) and not m.users: bpy.data.meshes.remove(m)
esc, casco = D["Escaner"], D["Plane.001"]; col = casco.users_collection[0]; m_cab, m_cla = bpy.data.materials["RAM_Cable"], bpy.data.materials["VPC_Negro"]
def tubo(pts, radios, n, nombre, mat):
    bm = bmesh.new(); u = None; an = []
    for k, p in enumerate(pts):
        t = (pts[min(k + 1, len(pts) - 1)] - pts[max(k - 1, 0)]).normalized()
        u = t.orthogonal() if u is None else u; u = (u - t * t.dot(u)).normalized(); v = t.cross(u)
        an.append([bm.verts.new(p + (u * math.cos(2 * math.pi * i / n) + v * math.sin(2 * math.pi * i / n)) * radios[k]) for i in range(n)])
    for a, b in zip(an, an[1:]):
        for i in range(n): bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bm.faces.new(an[0]); bm.faces.new(an[-1]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces: f.smooth = True
    for e in bm.edges: e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(0) < math.radians(35)
    uv = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        i = max(range(3), key=lambda i: abs(f.normal[i])); a, b = [(1, 2), (0, 2), (0, 1)][i]
        for l in f.loops: l[uv].uv = (l.vert.co[a] / TILE, l.vert.co[b] / TILE)
    m = bpy.data.meshes.new(nombre); bm.to_mesh(m); bm.free(); m.materials.append(mat); return m
perfil = [(2.05, -3.2), (2.0501, -.02), (2.9, 0), (2.9001, .7), (2.6, 1.0), (1.9, 1.01), (1.6, 3.0), (1.25, 4.0)]      # (radio, altura) en mm, origen en la superficie
mc = tubo([V((0, 0, z * K / 1000)) for r, z in perfil], [r * K / 1000 for r, z in perfil], 20, PRE + "Clavija", m_cla); PUNTA = (4.0 * K - .7) / 1000
hechos, clavs = [], []
for i in (1, 2):
    ru = D["Ruleta_%d" % i]; c = ru.matrix_world.translation; s = 1 if c.x > esc.matrix_world.translation.x else -1
    a0 = c + V((0, DELANTE, 0)); Me = esc.matrix_world; b0 = Me @ V((-s * AGUJ[0], AGUJ[1], CARA))      # el X local del escáner va al revés
    for t, q, padre, rot in (("M", a0, ru, Matrix.Identity(4)), ("E", b0, esc, Me.to_3x3().normalized().to_4x4())):
        k = D.new("%sClavija_%s_%d" % (PRE, t, i), mc); col.objects.link(k); k.parent = padre; k.matrix_world = Matrix.Translation(q) @ rot; clavs.append(k)
    a, b = a0 + V((0, 0, PUNTA)), b0 + V((0, PUNTA, 0)); cen = (a + b) / 2
    p1, p2 = a + V((s * .0110, .0090, .0250)), b + V((s * .0180, .0330, .0210)); pts = []
    for k in range(TRAMOS + 1): t = k / TRAMOS; u = 1 - t; pts.append(a * u ** 3 + p1 * 3 * u * u * t + p2 * 3 * u * t * t + b * t ** 3 - cen)
    # las puntas salen rectas de su clavija
    for k in range(TRAMOS + 1):
        for e, q, n in ((k, a, V((0, 0, 1))), (TRAMOS - k, b, V((0, 1, 0)))):
            if e <= 7: w = (1 - e / 7) ** 2; p = pts[k] + cen; d = (p - q).length; pts[k] = p.lerp(q + n * d, w) - cen
    o = D.new("%s%d" % (PRE, i), tubo(pts, [R] * len(pts), LADOS, "%s%d" % (PRE, i), m_cab)); col.objects.link(o); o.location = cen; hechos.append(o)
bpy.context.view_layer.update()
def arb(o): return BVHTree.FromPolygons([o.matrix_world @ v.co for v in o.data.vertices], [tuple(q.vertices) for q in o.data.polygons])
resto = [(o.name, arb(o)) for o in D if o.type == "MESH" and o.data.polygons and not o.name.startswith(PRE)]
for o in hechos + clavs:
    t0 = arb(o); vs = [o.matrix_world @ v.co for v in o.data.vertices]; ce = sorted((min((t.find_nearest(p, .05)[3] or 9) for p in vs), n) for n, t in resto)[:3]
    print("CR %s cruza: %s  cerca: %s" % (o.name, [n for n, t in resto if t0.overlap(t)] or "nada", ", ".join("%s %.1f mm" % (n, d * 1000) for d, n in ce)))
if "--save" in sys.argv:
    bpy.ops.wm.save_mainfile(); print("GUARDADO")
