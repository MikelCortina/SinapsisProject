# Ventilador grande de PC en el panel central del hueco de la mesa: marco cuadrado con agujeros en las esquinas y aro
# interior estriado, 7 aspas curvas sobre un disco y, encima del disco, placa + disipador de aletas con tubos de calor.
# No corta la pared: va apoyado. Objetos:
#   VentiladorPC                       marco (fijo)
#   VentiladorPC_Aspas                 disco + aspas, hijo del marco; gira en su Z local
#   VentiladorPC_Disipador             placa + disipador, hijo de las aspas (gira con ellas)
# Uso: blender -b Capsula.blend --factory-startup --python ventilador_pc.py -- [--save]
# Idempotente: borra VentiladorPC* y los vuelve a crear (se pierden los retoques a mano en ellos).
import bpy, bmesh, sys, math
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

CENTRO_X, CENTRO_Z = 0.0, 0.086     # en la pared (m)
GIRO = math.radians(28)             # giro inicial del rotor
# medidas en mm; Z = hacia fuera de la pared
L, FONDO, ESQ = 33.0, 13.0, 5.5     # medio lado, grueso y radio de las esquinas del marco
RI = 29.3                           # radio de la abertura
AGUJ, AGUJ_R = 27.6, 2.1            # agujeros de las esquinas
ASPAS, R0, R1, ZA0, ZA1 = 7, 12.3, 28.2, 3.3, 10.6
ALETAS, LADO, ZD0, ZD1 = 14, 16.6, 9.4, 22.0
TILE = 0.4
MATS = {"VPC_Plastico": ((0.05, 0.052, 0.056), 0, .55), "VPC_Metal": ((0.62, 0.63, 0.65), 1, .35), "VPC_Cobre": ((0.72, 0.42, 0.28), 1, .3),
        "VPC_Placa": ((0.01, 0.10, 0.06), 0, .45), "VPC_Negro": ((0.012, 0.012, 0.014), 0, .5), "VPC_Marco": ((0.30, 0.31, 0.32), 0, .6)}
PLAS, METAL, COBRE, PLACA, NEGRO, MARCO = range(6)

if bpy.context.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
for o in list(bpy.data.objects):
    if o.name.startswith("VentiladorPC"): bpy.data.objects.remove(o, do_unlink=True)
for m in list(bpy.data.meshes):
    if m.name.startswith("VentiladorPC") and not m.users: bpy.data.meshes.remove(m)
mats = []
for n, (c, me, ru) in MATS.items():
    m = bpy.data.materials.get(n)
    if not m:
        m = bpy.data.materials.new(n); m.use_nodes = True; m.diffuse_color = (*c, 1); m.metallic = 0; m.roughness = ru    # en la vista sólida el metal sale negro
        p = next(q for q in m.node_tree.nodes if q.type == "BSDF_PRINCIPLED")
        p.inputs["Base Color"].default_value = (*c, 1); p.inputs["Metallic"].default_value = me; p.inputs["Roughness"].default_value = ru
    mats.append(m)

V = Vector
def polar(r, a, z=0): return V((r * math.cos(a), r * math.sin(a), z))

class Pieza:
    """junta piezas cerradas (cada una con sus normales hacia fuera) en una malla"""
    def __init__(s): s.bm = bmesh.new()
    def cierra(s, caras, mat, recalc=True):
        if recalc: bmesh.ops.recalc_face_normals(s.bm, faces=caras)
        for f in caras: f.material_index = mat
    def rejilla(s, anillos, mat, tapas=True):
        """anillos cerrados de puntos unidos en serie"""
        an = [[s.bm.verts.new(p) for p in a] for a in anillos]; n = len(an[0])
        c = [s.bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i])) for a, b in zip(an, an[1:]) for i in range(n)]
        if tapas: c += [s.bm.faces.new(an[0]), s.bm.faces.new(an[-1])]
        s.cierra(c, mat)
    def caja(s, c, d, mat, rot=None):
        rot = rot or Matrix.Identity(3)
        q = lambda x, y, z: V(c) + rot @ V((x * d[0] / 2, y * d[1] / 2, z * d[2] / 2))
        s.rejilla([[q(-1, -1, z), q(1, -1, z), q(1, 1, z), q(-1, 1, z)] for z in (-1, 1)], mat)
    def torno(s, perfil, n, mat): s.rejilla([[polar(r, 2 * math.pi * k / n, z) for k in range(n)] for r, z in perfil], mat)
    def tubo(s, pts, r, n, mat):
        u = None; an = []
        for k, p in enumerate(pts):
            t = (pts[min(k + 1, len(pts) - 1)] - pts[max(k - 1, 0)]).normalized()
            if u is None: u = t.orthogonal()
            u = (u - t * t.dot(u)).normalized(); v = t.cross(u)
            an.append([p + (u * math.cos(2 * math.pi * i / n) + v * math.sin(2 * math.pi * i / n)) * r for i in range(n)])
        s.rejilla(an, mat)
    def malla(s, nombre, angulo=35):
        bm = s.bm; bmesh.ops.scale(bm, vec=(0.001,) * 3, verts=bm.verts); bm.normal_update()
        for f in bm.faces: f.smooth = True
        for e in bm.edges: e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(0) < math.radians(angulo)
        uv = bm.loops.layers.uv.new("UVMap")
        for f in bm.faces:
            i = max(range(3), key=lambda i: abs(f.normal[i])); a, b = [(1, 2), (0, 2), (0, 1)][i]
            for l in f.loops: l[uv].uv = (l.vert.co[a] / TILE, l.vert.co[b] / TILE)
        m = bpy.data.meshes.new(nombre); bm.to_mesh(m); bm.free()
        for q in mats: m.materials.append(q)
        return m

def curva(p, n):
    """Catmull-Rom por los puntos"""
    q = [p[0] * 2 - p[1]] + p + [p[-1] * 2 - p[-2]]; s = []
    for i in range(1, len(q) - 2):
        a, b, c, d = q[i - 1:i + 3]
        for k in range(n):
            t = k / n; s.append((b * 2 + (c - a) * t + (a * 2 - b * 5 + c * 4 - d) * t * t + (b * 3 - a - c * 3 + d) * t ** 3) / 2)
    return s + [p[-1]]

# ---------- marco ----------
SEG = 72
def cuadrado(l, r, z):
    return [V((sx * (l - r), sy * (l - r), z)) + polar(r, a0 + math.pi / 2 * k / 6)
            for sx, sy, a0 in ((1, 1, 0), (-1, 1, math.pi / 2), (-1, -1, math.pi), (1, -1, 1.5 * math.pi)) for k in range(7)]
def circulo(r, z, n, c=V((0, 0, 0))): return [c + polar(r, 2 * math.pi * k / n, z) for k in range(n)]
p = Pieza(); bm = p.bm; caras = []
def lazo(pts): return [bm.verts.new(q) for q in pts]
def une(a, b):
    n = len(a); caras.extend(bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i])) for i in range(n))
ZB = -0.3                           # la trasera entra 0,3 mm en la pared
fuera = [lazo(cuadrado(L, ESQ, ZB)), lazo(cuadrado(L, ESQ, FONDO - 0.6)), lazo(cuadrado(L - 0.6, ESQ - 0.6, FONDO))]
perfil = [(RI + 0.5, FONDO), (RI, FONDO - 0.5)]
for k in range(4):                  # estrías del aro
    z = FONDO - 2.0 - k * 2.6
    perfil += [(RI, z), (RI + 0.9, z - 0.5), (RI + 0.9, z - 1.2), (RI, z - 1.7)]
perfil += [(RI, ZB)]
dentro = [lazo(circulo(r, z, SEG)) for r, z in perfil]
tapas = [[fuera[0], dentro[-1]], [fuera[-1], dentro[0]]]
for a, b in zip(fuera, fuera[1:]): une(a, b)
for a, b in zip(dentro, dentro[1:]): une(a, b)
for sx in (-1, 1):
    for sy in (-1, 1):
        c = V((sx * AGUJ, sy * AGUJ, 0))
        h = [lazo(circulo(AGUJ_R + 0.3, FONDO, 20, c)), lazo(circulo(AGUJ_R, FONDO - 0.3, 20, c)), lazo(circulo(AGUJ_R, ZB, 20, c))]
        une(h[0], h[1]); une(h[1], h[2]); tapas[0].append(h[2]); tapas[1].append(h[0])
for t in tapas:
    ar = [bm.edges.get((l[i], l[(i + 1) % len(l)])) for l in t for i in range(len(l))]
    caras += [g for g in bmesh.ops.triangle_fill(bm, edges=ar, use_beauty=True)["geom"] if isinstance(g, bmesh.types.BMFace)]
assert all(len(e.link_faces) == 2 for e in bm.edges), "marco abierto"
p.cierra(caras, MARCO)
p.torno([(9.0, ZB), (9.0, 2.2), (8.4, 2.8)], 32, PLAS)              # motor
for k in range(4):                                                  # brazos que lo sujetan
    a = math.pi / 4 + k * math.pi / 2; p.caja(polar((8.5 + RI + 0.4) / 2, a, 0.75), (RI + 0.4 - 8.5, 2.4, 1.9), PLAS, Matrix.Rotation(a, 3, "Z"))
m_marco = p.malla("VentiladorPC")

# ---------- disco + aspas ----------
p = Pieza()
p.torno([(12.4, 3.0), (13.0, 3.4), (13.0, 4.5), (12.6, 4.9)], 48, PLAS)
NA = 12; barre = math.radians(52); inclina = math.radians(7)
for k in range(ASPAS):
    a0 = 2 * math.pi * k / ASPAS; anillos = []
    for i in range(NA + 1):
        t = i / NA; r = R0 + (R1 - R0) * t; a = a0 + barre * t ** 1.5                       # en hoz
        da = barre * 1.5 * t ** 0.5 / (R1 - R0); tg = (polar(1, a) + polar(r * da, a + math.pi / 2)).normalized()
        nr = V((-tg.y, tg.x, 0)) * (0.55 - 0.2 * t); alto = ZA1 - 0.8 * t
        # inclinada: el borde de arriba va girado respecto al de abajo
        ab, ar = polar(r, a, ZA0), Matrix.Rotation(inclina, 3, "Z") @ polar(r, a, alto)
        anillos.append([ab - nr, ab + nr, ar + nr, ar - nr])
    p.rejilla(anillos, PLAS)
m_asp = p.malla("VentiladorPC_Aspas", 40)

# ---------- placa + disipador (A = eje X: normal de las aletas; B = eje Y) ----------
p = Pieza()
p.caja((0, 0, 5.3), (17.6, 16.6, 0.6), PLACA)
for x, y, dx, dy, h, mt in ((-6.8, 5.9, 2.6, 2.6, .8, NEGRO), (-6.9, -6.0, 2.2, 3.0, .7, NEGRO), (6.3, 3.4, 1.0, 7.0, 2.2, NEGRO), (7.9, 3.4, 1.0, 7.0, 2.2, NEGRO),
                            (6.6, -4.6, 2.4, 2.4, .7, NEGRO), (-3.2, 7.1, .9, .9, 1.4, METAL), (-1.8, 7.1, .9, .9, 1.4, METAL), (-.4, 7.1, .9, .9, 1.4, METAL), (3.0, 6.9, 2.6, 1.6, 1.5, NEGRO)):
    p.caja((x, y, 5.6 + h / 2 - .02), (dx, dy, h), mt)
p.caja((0, 0, 6.5), (9.0, 11.5, 1.9), METAL)                        # base sobre la CPU
paso = LADO / (ALETAS - 1)
for k in range(ALETAS): p.caja((-LADO / 2 + k * paso, 0, (ZD0 + ZD1) / 2), (0.42 if 0 < k < ALETAS - 1 else 0.55, LADO, ZD1 - ZD0), METAL)
for y in (-LADO / 2 + .9, LADO / 2 - .9):                           # varillas que unen las aletas
    for z in (ZD0 + 1.0, (ZD0 + ZD1) / 2, ZD1 - 1.0): p.caja((0, y, z), (LADO, .35, .35), METAL)
for k in range(6):                                                  # tubos de calor: de la base a las aletas
    y = (k - 2.5) * 1.95; z = 13.0 + 2.6 * (k % 2)
    pts = [V((-2.5, y * .85, 6.6)), V((-5.2, y * .85, 6.7)), V((-8.6, y * .92, 8.2)), V((-10.6, y, 10.4)), V((-10.7, y, z - 1.2)), V((-9.6, y, z - .1)), V((-8.2, y, z))]
    p.tubo(curva(pts, 4) + [V((LADO / 2 + .9, y, z))], 0.55, 8, COBRE)
    for j in range(2): p.caja((-LADO / 2 - .3, y, 18.6 + 1.6 * j), (0.1, 1.1, 0.5), NEGRO)       # ranuras de la chapa
p.caja((0, -8.6, 7.1), (16.4, 0.4, 4.2), METAL)                     # chapa de conectores
for x, z, dx, dz in ((-6.2, 6.6, 1.5, 1.0), (-6.2, 8.1, 1.5, 1.0), (-3.9, 6.6, 1.5, 1.0), (-3.9, 8.1, 1.5, 1.0), (-1.2, 7.3, 1.9, 2.2), (6.6, 7.3, 1.2, 1.8)): p.caja((x, -8.84, z), (dx, .1, dz), NEGRO)
for i in range(4):
    for j in range(3): p.caja((1.6 + i * 1.0, -8.84, 6.2 + j * 1.05), (.55, .1, .55), NEGRO)
for x, dx in ((3.2, 2.4), (5.2, 4.2)):                              # antenas
    a, b = V((x, -8.7, 8.6)), V((x + dx, -17.5, 14.6)); p.tubo([a, a.lerp(b, .16)], .55, 8, NEGRO); p.tubo([a.lerp(b, .15), b], .42, 8, NEGRO)
for k in range(5):                                                  # mazo de cables
    h = 8.0 + .45 * k; p.tubo(curva([V((-5.6 + .55 * k, 7.0, 5.7)), V((-5.9 + .5 * k, 8.7, h - 1)), V((-3.2 + .45 * k, 9.6 + .2 * k, h)), V((.9 + .4 * k, 8.8, h - .9)), V((2.0 + .45 * k, 7.0, 6.9))], 5), .24, 6, (NEGRO, METAL)[k % 2])
m_dis = p.malla("VentiladorPC_Disipador", 40)

# ---------- colocar ----------
casco = bpy.data.objects["Plane.001"]; col = casco.users_collection[0]; M = casco.matrix_world
arbol = BVHTree.FromPolygons([M @ v.co for v in casco.data.vertices], [tuple(q.vertices) for q in casco.data.polygons])
d = V((0, 1, 0)); h, n, _, _ = arbol.ray_cast(V((CENTRO_X, -0.5, CENTRO_Z)), d)
if h is None: raise SystemExit("ERROR: no encuentro la pared")
if n.dot(d) > 0: n = -n
ez = n.normalized(); ey = (V((0, 0, 1)) - ez * ez.z).normalized(); ex = ey.cross(ez)
for i in range(-4, 5):
    for j in range(-4, 5):
        q0 = h + (ex * i + ey * j) * L / 4000; q = arbol.ray_cast(q0 + ez * 0.03, -ez)[0]
        if q is None or abs((q - q0).dot(ez)) > 0.0003: raise SystemExit("ERROR: el marco no cabe en la zona plana del panel")
marco = bpy.data.objects.new("VentiladorPC", m_marco); asp = bpy.data.objects.new("VentiladorPC_Aspas", m_asp); dis = bpy.data.objects.new("VentiladorPC_Disipador", m_dis)
for o in (marco, asp, dis): col.objects.link(o)
marco.matrix_world = Matrix.Translation(h) @ Matrix((ex, ey, ez)).transposed().to_4x4()
asp.parent = marco; asp.rotation_euler.z = GIRO; dis.parent = asp
bpy.context.view_layer.update()

tri = lambda m: sum(len(q.vertices) - 2 for q in m.polygons)
print("VPC triangulos: marco %d, aspas %d, disipador %d" % (tri(m_marco), tri(m_asp), tri(m_dis)))
def arb(o): return BVHTree.FromPolygons([o.matrix_world @ v.co for v in o.data.vertices], [tuple(q.vertices) for q in o.data.polygons])
ta, tm, td = arb(asp), arb(marco), arb(dis)
print("VPC cruces aspas-marco %d, aspas-disipador %d, disipador-marco %d" % (len(ta.overlap(tm)), len(ta.overlap(td)), len(td.overlap(tm))))
rr = lambda m: max(math.hypot(v.co.x, v.co.y) for v in m.vertices) * 1000
print("VPC radio de giro: aspas %.1f, disipador %.1f (abertura %.1f mm); sobresale %.1f mm" % (rr(m_asp), rr(m_dis), RI, max(v.co.z for v in m_dis.vertices) * 1000))
res = []
for o in bpy.data.objects:
    if o.type != "MESH" or not len(o.data.polygons) or o == casco or o.name.startswith("VentiladorPC"): continue
    t = arb(o); res.append((min(min(t.find_nearest(p.matrix_world @ v.co)[3] for v in p.data.vertices) for p in (marco, asp, dis)), o.name))
print("VPC lo mas cercano:", ["%s a %.1f mm" % (q, x * 1000) for x, q in sorted(res)[:3]])
if "--save" in sys.argv:
    bpy.ops.wm.save_mainfile(); print("GUARDADO")
