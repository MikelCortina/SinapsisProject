# Frente +Y de la mesa: cuatro brújulas bajo la rejilla del escáner, cada una con una lamparita debajo, y dos ruletas sobre la mesa.
#   Brujula_1..4 (de izquierda a derecha mirándolas) > Brujula_N_Aguja (gira en su Z local)
#   BombillaBrujula_1..4 > _Cristal (misma malla que las demás bombillas)
#   Ruleta_1..2 > Ruleta_N_Mando (gira en su Z local)
# Uso: blender -b Capsula.blend --factory-startup --python brujulas_ruletas.py -- [--save]
# Re-ejecutable: solo borra/rehace esos objetos; la altura de las brújulas sale de dónde esté RejillaEscaner.
import bpy, bmesh, sys, math, random
from mathutils import Vector as V, Matrix
from mathutils.bvhtree import BVHTree

YF, XS, BAJO_REJILLA = 0.3377, (0.088, 0.033, -0.033, -0.088), 0.0320      # plano del frente; x (izquierda del que mira = +X); centro bajo la rejilla
AGUJAS = (172, -73, -18, -76)                # hacia dónde apunta cada aguja (grados, 0 = derecha, 90 = arriba)
BAJA_LUZ = 0.0225                            # lamparita bajo el centro de la brújula
RULETAS, Z_MESA, GIROS = ((0.042, 0.307), (-0.042, 0.307)), 0.2500, (25, -40)
TILE = 0.4
MATS = {"VPC_Marco": ((0.30, 0.31, 0.32), .6), "VPC_Negro": ((0.012, 0.012, 0.014), .5), "Brujula_Esfera": ((0.80, 0.67, 0.48), .7), "Brujula_Oxido": ((0.42, 0.22, 0.12), .8), "Ruleta_Base": ((0.20, 0.29, 0.23), .7), "Ruleta_Mando": ((0.82, 0.69, 0.50), .6)}
MAR, NEG, ESF, OXI, BAS, MAN = range(6)

if bpy.context.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
D = bpy.data.objects; PRE = ("Brujula_", "BombillaBrujula_", "Ruleta_")
for o in list(D):
    if o.name.startswith(PRE): D.remove(o, do_unlink=True)
for m in list(bpy.data.meshes):
    if m.name.startswith(PRE) and not m.users: bpy.data.meshes.remove(m)
casco, reja, b0 = D["Plane.001"], D["RejillaEscaner"], D["BombillaCama_1"]; c0 = D["BombillaCama_1_Cristal"]; col = casco.users_collection[0]; mats = []
for n, (c, ru) in MATS.items():
    m = bpy.data.materials.get(n)
    if not m:
        m = bpy.data.materials.new(n); m.use_nodes = True; m.diffuse_color = (*c, 1); m.roughness = ru
        p = next(q for q in m.node_tree.nodes if q.type == "BSDF_PRINCIPLED"); p.inputs["Base Color"].default_value = (*c, 1); p.inputs["Roughness"].default_value = ru
    mats.append(m)
def serie(bm, anillos, mt, tapa=None):
    an = [[bm.verts.new(p) for p in a] for a in anillos]; n = len(an[0])
    c = [bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i])) for a, b in zip(an, an[1:]) for i in range(n)] + [bm.faces.new(an[0]), bm.faces.new(an[-1])]
    bmesh.ops.recalc_face_normals(bm, faces=c)
    for f in c: f.material_index = mt
    if tapa is not None: c[-1].material_index = tapa
def circ(r, z, n): return [V((r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n), z)) for k in range(n)]
def torno(bm, perfil, n, mt, tapa=None): serie(bm, [circ(r, z, n) for r, z in perfil], mt, tapa)
def raya(bm, a, r0, r1, w, z0, z1, mt, w1=None):       # trazo radial
    q = Matrix.Rotation(math.radians(a), 3, "Z"); w1 = w1 or w
    serie(bm, [[q @ V(p) for p in ((r0, -w / 2, z), (r1, -w1 / 2, z), (r1, w1 / 2, z), (r0, w / 2, z))] for z in (z0, z1)], mt)
def malla(bm, nombre, suave=35):
    bmesh.ops.scale(bm, vec=(.001,) * 3, verts=bm.verts); bm.normal_update()
    for f in bm.faces: f.smooth = True
    for e in bm.edges: e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(0) < math.radians(suave)
    uv = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        i = max(range(3), key=lambda i: abs(f.normal[i])); a, b = [(1, 2), (0, 2), (0, 1)][i]
        for l in f.loops: l[uv].uv = (l.vert.co[a] / TILE, l.vert.co[b] / TILE)
    m = bpy.data.meshes.new(nombre); bm.to_mesh(m); bm.free()
    for q in mats: m.materials.append(q)
    return m
def objeto(nombre, me, mundo=None, padre=None):
    o = D.new(nombre, me); col.objects.link(o)
    if padre: o.parent = padre
    if mundo: o.matrix_world = mundo
    return o
FRENTE = lambda x, z: Matrix.Translation((x, YF, z)) @ Matrix(((-1, 0, 0), (0, 0, 1), (0, 1, 0))).to_4x4()

# ---------- brújulas
m_agu = None; z = min((reja.matrix_world @ v.co).z for v in reja.data.vertices) - BAJO_REJILLA
for i, (x, ang) in enumerate(zip(XS, AGUJAS), 1):
    rnd = random.Random(40 + i); bm = bmesh.new()
    torno(bm, [(13, -.3), (13, 2.0), (12.5, 2.9), (12.1, 3.1), (11.3, 3.1), (10.9, 2.8), (10.9, 1.2)], 40, MAR, ESF)
    for a in (225, 315): raya(bm, a, 6.6, 9.9, .95, 1.1, 1.32, NEG)                       # las dos marcas grandes de abajo
    for a in range(0, 360, 30):
        if a % 90 == 0: raya(bm, a, 8.6, 10.2, .6, 1.1, 1.3, NEG)
        else: raya(bm, a, 9.3, 10.2, .35, 1.1, 1.3, NEG)
    for _ in range(16):                                                                   # motas de óxido, sobre todo arriba
        a = math.radians(rnd.gauss(90, 42)); r = 10.5 - abs(rnd.gauss(0, 2.6)); t = rnd.uniform(.25, .75); n = 7; c = V((r * math.cos(a), r * math.sin(a), 0))
        if c.length < 3 or c.length + t * 1.3 > 10.85: continue
        rr = [t * rnd.uniform(.6, 1.3) for _ in range(n)]
        serie(bm, [[c + V((rr[k] * math.cos(2 * math.pi * k / n), rr[k] * math.sin(2 * math.pi * k / n), h)) for k in range(n)] for h in (1.1, 1.24)], OXI)
    br = objeto("Brujula_%d" % i, malla(bm, "Brujula_%d" % i), FRENTE(x, z))
    if not m_agu:
        bm = bmesh.new(); per = [(-2.6, -1.0), (-1.2, -1.75), (2.0, -1.55), (8.9, -.45), (9.3, 0), (8.9, .45), (2.0, 1.55), (-1.2, 1.75), (-2.6, 1.0)]
        serie(bm, [[V((y, x_, h)) for x_, y in per] for h in (1.75, 2.35)], NEG); torno(bm, [(1.3, 1.1), (1.3, 2.6), (.9, 2.9)], 16, MAR); m_agu = malla(bm, "Brujula_Aguja")
    ag = objeto("Brujula_%d_Aguja" % i, m_agu, None, br); ag.rotation_euler.z = math.radians(ang - 90)
    o = objeto("BombillaBrujula_%d" % i, b0.data, FRENTE(x, z - BAJA_LUZ) @ Matrix.Scale(b0.matrix_world.to_scale().x, 4))
    c = objeto("BombillaBrujula_%d_Cristal" % i, c0.data, None, o); c.matrix_local = c0.matrix_local.copy()

# ---------- ruletas
bm = bmesh.new(); torno(bm, [(14, -.2), (14, 1.1), (13.5, 1.9), (12.2, 2.4), (11.2, 2.6)], 36, BAS); mb = malla(bm, "Ruleta_Base")
bm = bmesh.new(); torno(bm, [(10.8, 2.4), (10.8, 3.4), (10.5, 4.2), (9.3, 7.4), (8.6, 8.2), (7.4, 8.7), (4.0, 9.0)], 36, MAN)
for k in range(20):                                                                        # marcas que bajan por el canto
    q = Matrix.Rotation(2 * math.pi * k / 20, 3, "Z"); w = .42 if k % 2 else .62; baja = 4.2 if k % 2 == 0 else 5.4
    f = lambda h: 10.5 - (h - 4.2) * 1.2 / 3.2
    serie(bm, [[q @ V(p) for p in ((f(baja) + d, -w, baja), (f(7.3) + d, -w, 7.3), (f(7.3) + d, w, 7.3), (f(baja) + d, w, baja))] for d in (-.3, .16)], OXI)
raya(bm, 90, 2.2, 7.2, 1.1, 8.5, 9.15, NEG, .8)                                            # indicador
mm = malla(bm, "Ruleta_Mando")
for i, ((x, y), g) in enumerate(zip(RULETAS, GIROS), 1):
    r = objeto("Ruleta_%d" % i, mb, Matrix.Translation((x, y, Z_MESA)) @ Matrix.Rotation(math.pi, 4, "Z")); t = objeto("Ruleta_%d_Mando" % i, mm, None, r); t.rotation_euler.z = math.radians(180 + g)
bpy.context.view_layer.update()

# ---------- comprobaciones
def arb(o): return BVHTree.FromPolygons([o.matrix_world @ v.co for v in o.data.vertices], [tuple(q.vertices) for q in o.data.polygons])
mios = [o for o in D if o.name.startswith(PRE)]; otros = [(o.name, arb(o)) for o in D if o.type == "MESH" and o != casco and o not in mios and o.data.polygons]
print("BR triangulos", sum(len(q.vertices) - 2 for o in mios for q in o.data.polygons))
for o in mios:
    if o.parent: continue
    ps = [o.matrix_world @ v.co for v in o.data.vertices]; d, n = min((min((t.find_nearest(p, .2)[3] or 9) for p in ps), n) for n, t in otros)
    print("BR %s en %s: lo mas cercano %s a %.1f mm" % (o.name, tuple(round(c, 3) for c in o.matrix_world.translation), n, d * 1000))
if "--save" in sys.argv:
    bpy.ops.wm.save_mainfile(); print("GUARDADO")
