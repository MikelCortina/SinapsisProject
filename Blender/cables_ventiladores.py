# Cuatro cables: de cada agujero de las esquinas del ventilador grande (VentiladorPC) al buje del ventilador pequeño
# de la mesa que tiene al lado (Ventilador_Mesa_{Izq,Der}_{1,2}), con una clavija en cada punta.
# Lee la posición actual de los ventiladores. Las clavijas son hijas de su ventilador.
# Uso: blender -b Capsula.blend --factory-startup --python cables_ventiladores.py -- [--save]
# Idempotente: solo borra y rehace Cable_Ventilador_*. Relanzar si se mueven los ventiladores o se rehacen.
import bpy, bmesh, sys, math
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

R = 0.0009                              # radio del cable
AGUJ, AGUJ_R, FONDO = 0.0276, 0.0021, 0.013     # agujeros del marco (ventilador_pc.py)
BUJE_Z = 0.0073                         # frente del buje (ventiladores.py)
SALIDA_G, SALIDA_P = 0.013, 0.012       # cuánto tira hacia fuera cada punta
CAIDA = {1: 0.0030, 2: 0.0065}          # cuelgue de los de abajo y de los de arriba
TRAMOS, LADOS, TILE = 36, 12, 0.4

if bpy.context.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
PRE = "Cable_Ventilador_"
for o in list(bpy.data.objects):
    if o.name.startswith(PRE): bpy.data.objects.remove(o, do_unlink=True)
for m in list(bpy.data.meshes):
    if m.name.startswith(PRE) and not m.users: bpy.data.meshes.remove(m)
grande = bpy.data.objects.get("VentiladorPC")
if not grande: raise SystemExit("ERROR: no existe VentiladorPC")
col = grande.users_collection[0]
def material(n, c):
    m = bpy.data.materials.get(n)
    if not m:
        m = bpy.data.materials.new(n); m.use_nodes = True; m.diffuse_color = (*c, 1); m.roughness = .5
        p = next(q for q in m.node_tree.nodes if q.type == "BSDF_PRINCIPLED")
        p.inputs["Base Color"].default_value = (*c, 1); p.inputs["Roughness"].default_value = .5
    return m
m_cab, m_cla = material("RAM_Cable", (0.02, 0.02, 0.022)), material("VPC_Negro", (0.012, 0.012, 0.014))

def tubo(bm, pts, radios, n):
    u = None; an = []
    for k, p in enumerate(pts):
        t = (pts[min(k + 1, len(pts) - 1)] - pts[max(k - 1, 0)]).normalized()
        if u is None: u = t.orthogonal()
        u = (u - t * t.dot(u)).normalized(); v = t.cross(u)
        an.append([bm.verts.new(p + (u * math.cos(2 * math.pi * i / n) + v * math.sin(2 * math.pi * i / n)) * radios[k]) for i in range(n)])
    for a, b in zip(an, an[1:]):
        for i in range(n): bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bm.faces.new(an[0]); bm.faces.new(an[-1])

def malla(bm, nombre, mat):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces: f.smooth = True
    for e in bm.edges: e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(0) < math.radians(35)
    uv = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        i = max(range(3), key=lambda i: abs(f.normal[i])); a, b = [(1, 2), (0, 2), (0, 1)][i]
        for l in f.loops: l[uv].uv = (l.vert.co[a] / TILE, l.vert.co[b] / TILE)
    m = bpy.data.meshes.new(nombre); bm.to_mesh(m); bm.free(); m.materials.append(mat); return m

def clavija(nombre, perfil):            # origen en la superficie, Z hacia fuera; perfil = (radio, z) en mm
    bm = bmesh.new(); tubo(bm, [Vector((0, 0, z / 1000)) for r, z in perfil], [r / 1000 for r, z in perfil], 20); return malla(bm, nombre, m_cla)
ALTO = 0.0040
# en el agujero: tapón que entra en él, collar y boquilla / en el buje: casquillo que lo abraza y boquilla
m_ag = clavija(PRE + "Clavija_G", [(AGUJ_R * 1000 - .05, -4), (AGUJ_R * 1000 - .0499, -.02), (2.9, 0), (2.9001, .7), (2.6, 1.0), (1.9, 1.01), (1.6, 3.0), (1.25, 4.0)])
m_bu = clavija(PRE + "Clavija_P", [(3.3, -.9), (3.3001, .5), (2.9, 1.0), (2.0, 1.01), (1.6, 3.0), (1.25, 4.0)])

Mg = grande.matrix_world; hechos = []; clavs = []
for nom, sx in (("Izq", -1), ("Der", 1)):
    for i, sz in ((1, -1), (2, 1)):
        peq = bpy.data.objects.get("Ventilador_Mesa_%s_%d" % (nom, i))
        if not peq: raise SystemExit("ERROR: falta Ventilador_Mesa_%s_%d" % (nom, i))
        Mp = peq.matrix_world; pm = Mp.translation
        # el agujero de ese lado y esa altura, sea cual sea el giro del marco
        esq = [Mg @ Vector((a * AGUJ, b * AGUJ, FONDO)) for a in (-1, 1) for b in (-1, 1)]; cg = Mg.translation
        qg = max(esq, key=lambda p: (p - cg).x * sx + (p - cg).z * sz); qp = Mp @ Vector((0, 0, BUJE_Z))
        ng, np_ = (Mg.to_3x3() @ Vector((0, 0, 1))).normalized(), (Mp.to_3x3() @ Vector((0, 0, 1))).normalized()
        for d, q, padre, me in (("G", qg, grande, m_ag), ("P", qp, peq, m_bu)):
            c = bpy.data.objects.new("%sClavija_%s_%s_%d" % (PRE, d, nom, i), me); col.objects.link(c)
            c.parent = padre; c.matrix_world = Matrix.Translation(q) @ padre.matrix_world.to_3x3().normalized().to_4x4(); clavs.append(c)
        a, b = qg + ng * (ALTO - .0006), qp + np_ * (ALTO - .0006); cen = (a + b) / 2; pts = []
        p1, p2 = a + ng * SALIDA_G + (b - a) * .10, b + np_ * SALIDA_P + (a - b) * .10
        for k in range(TRAMOS + 1):
            t = k / TRAMOS; u = 1 - t
            pts.append(a * u ** 3 + p1 * 3 * u * u * t + p2 * 3 * u * t * t + b * t ** 3 - Vector((0, 0, CAIDA[i] * math.sin(math.pi * t) ** 2)) - cen)
        bm = bmesh.new(); tubo(bm, pts, [R] * len(pts), LADOS)
        o = bpy.data.objects.new("%s%s_%d" % (PRE, nom, i), malla(bm, "%s%s_%d" % (PRE, nom, i), m_cab)); col.objects.link(o)
        o.matrix_world = Matrix.Translation(cen); hechos.append(o)
bpy.context.view_layer.update()

def arb(o): return BVHTree.FromPolygons([o.matrix_world @ v.co for v in o.data.vertices], [tuple(q.vertices) for q in o.data.polygons])
resto = [(o.name, arb(o)) for o in bpy.data.objects if o.type == "MESH" and len(o.data.polygons) and not o.name.startswith(PRE)]
for o in hechos:
    t0 = arb(o); vs = [o.matrix_world @ v.co for v in o.data.vertices]
    cerca = sorted((min(t.find_nearest(p)[3] for p in vs), n) for n, t in resto)[:3]
    print("CV %s  cruces: %s  cerca: %s" % (o.name, [n for n, t in resto if t0.overlap(t)] or "ninguno", ", ".join("%s %.1f mm" % (n, d * 1000) for d, n in cerca)))
for c in clavs:
    t0 = arb(c); print("CV", c.name, "toca:", [n for n, t in resto if t0.overlap(t)])
asp = bpy.data.objects.get("VentiladorPC_Aspas")        # las aspas y el disipador, en todo el giro
if asp:
    rot = [asp] + list(asp.children); inv = Mg.inverted()
    rmax = max(math.hypot(*(inv @ o.matrix_world @ v.co).xy) for o in rot for v in o.data.vertices)
    rmin = min(math.hypot(*(inv @ o.matrix_world @ v.co).xy) for o in hechos for v in o.data.vertices)
    print("CV giro: el rotor llega a %.1f mm y el cable mas cercano esta a %.1f mm del eje" % (rmax * 1000, rmin * 1000))
if "--save" in sys.argv:
    bpy.ops.wm.save_mainfile(); print("GUARDADO")
