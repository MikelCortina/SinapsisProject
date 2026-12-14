# Cama en el nicho de la pared -Y (encima de los ventiladores de pared): Cama_Colchon > Cama_Almohada, Cama_Edredon,
# y una bombilla con jaula en el techo del nicho (BombillaNicho > BombillaNicho_Cristal), como las del frente de la mesa pero mayor.
# El edredón se deja caer con una simulación de tela (a escala x5, metros reales) y luego se le da grosor y acolchado.
# Uso: blender -b Capsula.blend --factory-startup --python cama_nicho.py -- [--save]
# Idempotente: borra Cama_* y BombillaNicho* y los vuelve a crear (se pierden los retoques a mano en ellos).
import bpy, bmesh, sys, math
from mathutils import Vector as V, Matrix, noise
from mathutils.bvhtree import BVHTree

# repisa del nicho (m): x +-0.312, y -1.161..-0.906, z 0.2245; techo z 0.596
X0, X1, Y0, Y1, ZB, ZT = -0.3075, 0.3075, -1.1570, -0.9105, 0.2243, 0.2610      # colchón
RC = 0.0095
PIE, CABEZA = 0.3020, -0.1500           # el edredón va de los pies (+X) hasta cerca de la almohada (-X)
CUELGA = 0.0310                         # lo que cae por delante
NX, NY, ESC = 84, 54, 5.0
CUADROS = (8, 5); GROSOR, ACOLCHADO = 0.0038, 0.0034
ALM = V((-0.2450, -1.0340)); ALM_A, ALM_B, ALM_H = 0.0520, 0.0930, 0.0200     # medio ancho (X), medio largo (Y), medio alto
LUZ_X, LUZ_Y, LUZ_ESC = 0.0, -0.975, 3.0
TILE = 0.4

if bpy.context.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
PRE = ("Cama_", "BombillaNicho")
for o in list(bpy.data.objects):
    if o.name.startswith(PRE): bpy.data.objects.remove(o, do_unlink=True)
for m in list(bpy.data.meshes):
    if m.name.startswith(PRE) and not m.users: bpy.data.meshes.remove(m)
def material(n, c, ru):
    m = bpy.data.materials.get(n)
    if not m:
        m = bpy.data.materials.new(n); m.use_nodes = True; m.diffuse_color = (*c, 1); m.roughness = ru
        p = next(q for q in m.node_tree.nodes if q.type == "BSDF_PRINCIPLED")
        p.inputs["Base Color"].default_value = (*c, 1); p.inputs["Roughness"].default_value = ru
    return m
m_col, m_alm, m_edr = material("Cama_Colchon", (0.56, 0.50, 0.40), .9), material("Cama_Almohada", (0.74, 0.71, 0.64), .9), material("Cama_Edredon", (0.20, 0.27, 0.25), .9)
casco = bpy.data.objects["Plane.001"]; col = casco.users_collection[0]; M = casco.matrix_world
arbol = BVHTree.FromPolygons([M @ v.co for v in casco.data.vertices], [tuple(q.vertices) for q in casco.data.polygons])
ruido = lambda p, f: noise.noise(V(p) * f)

def malla(bm, nombre, mat, ang=50, recalc=True):
    if recalc: bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    for f in bm.faces: f.smooth = True
    for e in bm.edges: e.smooth = len(e.link_faces) != 2 or e.calc_face_angle(0) < math.radians(ang)
    uv = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        i = max(range(3), key=lambda i: abs(f.normal[i])); a, b = [(1, 2), (0, 2), (0, 1)][i]
        for l in f.loops: l[uv].uv = (l.vert.co[a] / TILE, l.vert.co[b] / TILE)
    m = bpy.data.meshes.new(nombre); bm.to_mesh(m); bm.free(); m.materials.append(mat); return m
def objeto(nombre, me, centro, padre=None):
    me.transform(Matrix.Translation(-centro)); o = bpy.data.objects.new(nombre, me); col.objects.link(o)
    if padre: o.parent = padre
    o.matrix_world = Matrix.Translation(centro); return o
def cordon(bm, pts, r, n=6):            # ribete cerrado
    an = []; N = len(pts)
    for k, p in enumerate(pts):
        t = (pts[(k + 1) % N] - pts[k - 1]).normalized(); u = t.cross(V((0, 0, 1))).normalized(); w = u.cross(t)
        an.append([bm.verts.new(p + (u * math.cos(2 * math.pi * j / n) + w * math.sin(2 * math.pi * j / n)) * r) for j in range(n)])
    for k in range(N):
        a, b = an[k], an[(k + 1) % N]
        for j in range(n): bm.faces.new((a[j], a[(j + 1) % n], b[(j + 1) % n], b[j]))

# ---------- colchón: caja redondeada, con botones hundidos arriba y ribete en los dos cantos
def caja_redonda(nx, ny, nz):
    bm = bmesh.new(); c = {}
    P = lambda i, j, k: V((X0 + (X1 - X0) * i / nx, Y0 + (Y1 - Y0) * j / ny, ZB + (ZT - ZB) * k / nz))
    def v(i, j, k):
        if (i, j, k) not in c: c[i, j, k] = bm.verts.new(P(i, j, k))
        return c[i, j, k]
    for i in range(nx):
        for j in range(ny):
            for k in (0, nz): bm.faces.new((v(i, j, k), v(i + 1, j, k), v(i + 1, j + 1, k), v(i, j + 1, k)))
    for k in range(nz):
        for i in range(nx):
            for j in (0, ny): bm.faces.new((v(i, j, k), v(i + 1, j, k), v(i + 1, j, k + 1), v(i, j, k + 1)))
        for j in range(ny):
            for i in (0, nx): bm.faces.new((v(i, j, k), v(i, j + 1, k), v(i, j + 1, k + 1), v(i, j, k + 1)))
    return bm
bm = caja_redonda(62, 26, 5)
BX = [X0 + (X1 - X0) * (k + .5) / 9 for k in range(9)]; BY = [Y0 + (Y1 - Y0) * (k + .5) / 4 for k in range(4)]
for v in bm.verts:
    p = v.co.copy(); q = V((min(max(p.x, X0 + RC), X1 - RC), min(max(p.y, Y0 + RC), Y1 - RC), min(max(p.z, ZB + RC), ZT - RC))); d = p - q
    if d.length > 1e-9: p = q + d.normalized() * RC
    if p.z > ZT - .001:
        p.z += .0009 * ruido((p.x, p.y, 0), 22) - sum(.0032 * math.exp(-((p.x - x) ** 2 + (p.y - y) ** 2) / .0085 ** 2) for x in BX for y in BY)
    v.co = p
def contorno(z, sale, r):
    x0, x1, y0, y1 = X0 - sale, X1 + sale, Y0 - sale, Y1 + sale; pts = []
    for cx, cy, a0 in ((x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180), (x1 - r, y0 + r, 270)):
        pts += [V((cx + r * math.cos(math.radians(a0 + 15 * k)), cy + r * math.sin(math.radians(a0 + 15 * k)), z)) for k in range(7)]
    return pts
s = RC * (1 - math.cos(math.radians(45)))
for z in (ZB + s, ZT - s): cordon(bm, contorno(z, -s, RC), .0013)
colchon = objeto("Cama_Colchon", malla(bm, "Cama_Colchon", m_col), V(((X0 + X1) / 2, (Y0 + Y1) / 2, ZB)))

# ---------- almohada
bm = bmesh.new(); na, nb = 26, 40; filas = {}
zA = ZT + ALM_H * .78
for cara in (1, -1):
    for i in range(na + 1):
        for j in range(nb + 1):
            u, w = -math.cos(math.pi * i / na), -math.cos(math.pi * j / nb)         # más densa en los cantos
            borde = i in (0, na) or j in (0, nb)
            if borde and cara < 0: filas[cara, i, j] = filas[1, i, j]; continue
            h = (max(0, 1 - u ** 4) * max(0, 1 - w ** 4)) ** .48
            x, y = ALM_A * u * (1 - .085 * math.cos(w * math.pi / 2)), ALM_B * w * (1 - .05 * math.cos(u * math.pi / 2))
            z = cara * ALM_H * h * (1 if cara > 0 else .78)
            if cara > 0:
                z -= .0085 * math.exp(-((x + .004) ** 2 / .026 ** 2 + y ** 2 / .042 ** 2))                        # hueco de la cabeza
                z += h * (.0016 * ruido((x, y, 3), 34) + .0011 * math.sin(9 * math.atan2(w, u) + 3 * ruido((x, y, 7), 20)) * (u * u + w * w) / 2)     # arrugas hacia las esquinas
            z += .0030 * (u * w) ** 2 * (1 if borde else 0)
            filas[cara, i, j] = bm.verts.new((x, y, z))
for cara in (1, -1):
    for i in range(na):
        for j in range(nb): bm.faces.new((filas[cara, i, j], filas[cara, i + 1, j], filas[cara, i + 1, j + 1], filas[cara, i, j + 1]))
per = [filas[1, i, 0] for i in range(na)] + [filas[1, na, j] for j in range(nb)] + [filas[1, na - i, nb] for i in range(na)] + [filas[1, 0, nb - j] for j in range(nb)]
cordon(bm, [v.co.copy() for v in per], .0009)
bm.transform(Matrix.Translation((ALM.x, ALM.y, zA)) @ Matrix.Rotation(math.radians(5), 4, "Z") @ Matrix.Rotation(math.radians(7), 4, "Y"))
minz = min(v.co.z for v in bm.verts); bmesh.ops.translate(bm, vec=(0, 0, ZT - .0150 - minz), verts=bm.verts)
for v in bm.verts:                      # asentada: lo que quedaría dentro del colchón se aplana contra él
    if v.co.z < ZT + .004: v.co.z = ZT + .0004 + .0036 * math.exp((v.co.z - ZT - .004) / .0036)
almohada = objeto("Cama_Almohada", malla(bm, "Cama_Almohada", m_alm), V((ALM.x, ALM.y, ZT)), colchon)

# ---------- edredón: simulación en una escena aparte
esc = bpy.data.scenes.new("tmp_tela"); esc.gravity = (0, 0, -9.81); esc.frame_start, esc.frame_end = 1, 90
basura = []
def obj_sim(nombre, bm):
    m = bpy.data.meshes.new(nombre); bm.to_mesh(m); bm.free(); o = bpy.data.objects.new(nombre, m); esc.collection.objects.link(o); basura.append(o); return o
LARGO, ANCHO = PIE - CABEZA, (Y1 - Y0) + CUELGA - .003
Wg = lambda p: V((p.x, p.y, p.z)) * ESC
bm = bmesh.new(); bmesh.ops.create_cube(bm, size=2)         # colchón para chocar
for v in bm.verts: v.co = Wg(V((X0 - .05 if v.co.x < 0 else X1 + .05, Y0 - .05 if v.co.y < 0 else Y1, ZB - .2 if v.co.z < 0 else ZT - .0005)))
bmesh.ops.bevel(bm, geom=[e for e in bm.edges if all(v.co.y > (Y1 - .001) * ESC and v.co.z > 0 for v in e.verts) and all(v.co.z > ZT * ESC - .01 for v in e.verts)], offset=RC * ESC, segments=5, affect="EDGES", profile=.5)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces); c = obj_sim("tmp_col", bm); c.modifiers.new("Collision", "COLLISION"); c.collision.thickness_outer = .012; c.collision.cloth_friction = 12
bm = bmesh.new(); g = {}
for i in range(NX + 1):
    for j in range(NY + 1):
        a, b = LARGO * i / NX, ANCHO * j / NY
        z = ZT + .014 + .0050 * ruido((a, b, 1), 11) + .0028 * math.sin(a * 48 + 5 * ruido((a, b, 4), 9)) * (.3 + .7 * b / ANCHO)      # entra ya algo arrugado
        g[i, j] = bm.verts.new(Wg(V((CABEZA + a + .004 * ruido((b, 0, 9), 12), Y0 + .003 + b, z))))
for i in range(NX + 1): g[i, 0].co.z = (ZT + .0032) * ESC
bm.verts.ensure_lookup_table(); bm.verts.index_update(); idx = {k: v.index for k, v in g.items()}
for i in range(NX):
    for j in range(NY): bm.faces.new((g[i, j], g[i + 1, j], g[i + 1, j + 1], g[i, j + 1]))
tela = obj_sim("tmp_tela", bm); md = tela.modifiers.new("Cloth", "CLOTH"); cs = md.settings
vg = tela.vertex_groups.new(name="pin"); vg.add([idx[i, 0] for i in range(NX + 1)], 1, "REPLACE"); cs.vertex_group_mass = "pin"      # remetido por detrás
cs.quality = 12; cs.mass = .35; cs.tension_stiffness = cs.compression_stiffness = 20; cs.shear_stiffness = 8; cs.bending_stiffness = 1.2; cs.air_damping = 2
md.collision_settings.collision_quality = 4; md.collision_settings.distance_min = .012; md.point_cache.frame_start, md.point_cache.frame_end = 1, 90
vl = esc.view_layers[0]
for f in range(1, 91): esc.frame_set(f)
dg = vl.depsgraph; dg.update(); ev = tela.evaluated_get(dg); ms = ev.to_mesh()
P = {k: ms.vertices[n].co / ESC for k, n in idx.items()}; ev.to_mesh_clear()
for o in basura: m = o.data; bpy.data.objects.remove(o, do_unlink=True); bpy.data.meshes.remove(m)
bpy.data.scenes.remove(esc)
print("CN tela: z %.4f..%.4f  y %.4f..%.4f" % (min(p.z for p in P.values()), max(p.z for p in P.values()), min(p.y for p in P.values()), max(p.y for p in P.values())))

# normal de cada punto de la tela, grosor, acolchado y embozo (el borde de la cabecera vuelto sobre sí mismo)
def nor(i, j):
    a = P[min(i + 1, NX), j] - P[max(i - 1, 0), j]; b = P[i, min(j + 1, NY)] - P[i, max(j - 1, 0)]; return a.cross(b).normalized()
N = {k: nor(*k) for k in P}
def hincha(i, j):
    u, w = abs(math.sin(math.pi * CUADROS[0] * i / NX)), abs(math.sin(math.pi * CUADROS[1] * j / NY)); return ACOLCHADO * (u * w) ** .42
EMB = 12; ALT = GROSOR + ACOLCHADO + .0022
col_sup, col_inf = [], []           # columnas (listas de NY+1 puntos), cara de fuera y cara de dentro
for i in range(EMB, 0, -1):         # embozo, por encima
    col_sup.append([P[i, j] + N[i, j] * (ALT + GROSOR + .7 * hincha(i, j)) for j in range(NY + 1)]); col_inf.append([P[i, j] + N[i, j] * (ALT + .0002) for j in range(NY + 1)])
for k in range(1, 6):               # vuelta
    a = math.pi * k / 6; r0, r1 = (ALT + GROSOR) / 2, (ALT - GROSOR) / 2
    d = [(P[0, j] - P[1, j]).normalized() for j in range(NY + 1)]
    col_sup.append([P[0, j] + N[0, j] * (r0 + r0 * math.cos(a)) + d[j] * r0 * math.sin(a) for j in range(NY + 1)])
    col_inf.append([P[0, j] + N[0, j] * (r0 + r1 * math.cos(a)) + d[j] * r1 * math.sin(a) for j in range(NY + 1)])
for i in range(1, NX + 1):          # resto: aquí fuera es hacia arriba, así que la cara de "fuera" de la vuelta pasa a ser la de abajo
    col_sup.append([P[i, j] - N[i, j] * .0002 for j in range(NY + 1)])
    col_inf.append([P[i, j] + N[i, j] * (GROSOR + (hincha(i, j) if i > EMB else min(hincha(i, j), .0012))) for j in range(NY + 1)])
bm = bmesh.new(); A = [[bm.verts.new(p) for p in c] for c in col_sup]; B = [[bm.verts.new(p) for p in c] for c in col_inf]; K = len(A)
for q in (A, B):
    for i in range(K - 1):
        for j in range(NY): bm.faces.new((q[i][j], q[i + 1][j], q[i + 1][j + 1], q[i][j + 1]))
for i in range(K - 1):
    for j in (0, NY): bm.faces.new((A[i][j], A[i + 1][j], B[i + 1][j], B[i][j]))
for j in range(NY):
    for i in (0, K - 1): bm.faces.new((A[i][j], A[i][j + 1], B[i][j + 1], B[i][j]))
assert all(len(e.link_faces) == 2 for e in bm.edges), "edredón abierto"
edredon = objeto("Cama_Edredon", malla(bm, "Cama_Edredon", m_edr, 75), V(((PIE + CABEZA) / 2, (Y0 + Y1) / 2, ZT)), colchon)

# ---------- bombilla del techo
mj, mc = bpy.data.meshes.get("Bombilla_Jaula"), bpy.data.objects.get("Bombilla_1_Cristal")
if not mj or not mc: raise SystemExit("ERROR: faltan las bombillas del frente (bombillas_frente.py)")
h, n, _, _ = arbol.ray_cast(V((LUZ_X, LUZ_Y, .45)), V((0, 0, 1)))
if h is None or abs(abs(n.z) - 1) > .01: raise SystemExit("ERROR: no encuentro el techo del nicho")
dz = mc.matrix_local.translation * LUZ_ESC; j2, c2 = mj.copy(), mc.data.copy(); j2.name, c2.name = "BombillaNicho", "BombillaNicho_Cristal"
for m in (j2, c2): m.transform(Matrix.Scale(LUZ_ESC, 4))
lam = bpy.data.objects.new("BombillaNicho", j2); cri = bpy.data.objects.new("BombillaNicho_Cristal", c2); col.objects.link(lam); col.objects.link(cri)
lam.matrix_world = Matrix.Translation(h) @ Matrix.Rotation(math.pi, 4, "X"); cri.parent = lam; cri.location = dz
bpy.context.view_layer.update()

# ---------- comprobaciones
def arb(o): return BVHTree.FromPolygons([o.matrix_world @ v.co for v in o.data.vertices], [tuple(q.vertices) for q in o.data.polygons])
for o in (colchon, almohada, edredon, lam):
    ps = [o.matrix_world @ v.co for v in o.data.vertices]; print("CN %s: %d triangulos, x %.3f..%.3f y %.3f..%.3f z %.3f..%.3f, cruces con la capsula %d" % (o.name, sum(len(q.vertices) - 2 for q in o.data.polygons),
        *(f(p[i] for p in ps) for i in range(3) for f in (min, max)), len(arb(o).overlap(arbol))))
if "--save" in sys.argv:
    bpy.ops.wm.save_mainfile(); print("GUARDADO")
