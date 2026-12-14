# Pared inclinada de debajo de la cama (lado -Y):
#   - centro: dos huecos cortados en Plane.001 y Cajon_1 (arriba) y Cajon_2 (abajo), con caja de verdad; hijo Cajon_N_Tirador.
#     Se abren moviéndolos en +Y (hasta unos 80 mm).
#   - laterales: a cada lado del ventilador, una rejilla de 11 ranuras horizontales; encima, 3 enchufes como los demás.
# Uso: blender -b Capsula.blend --factory-startup --python cajones_cama.py -- [--save]
# Los cortes solo se hacen una vez (capa de caras "corte_cama"); si ya están, solo se rehacen los cajones.
# Para cambiar los cortes hay que partir de Capsula_backup_antes_cajones.blend.
import bpy, bmesh, sys, math
from mathutils import Vector as V, Matrix
from mathutils.bvhtree import BVHTree

Y_CEN, Y_LAT, ALTO = -0.7873, -0.8282, 0.1536               # y de cada plano en el suelo, alto de la pared medido sobre ella
U, NOR = V((0, -0.0718, 0.1358)).normalized(), V((0, 0.1358, 0.0718)).normalized()      # hacia arriba por la pared, hacia la sala
# cajones (s = altura medida sobre la pared inclinada)
CAJONES = ((0.0800, 0.1466), (0.0070, 0.0736)); MARGEN, Y_FONDO = 0.0070, -0.9450
ancho = lambda s: 0.1208 + 0.0075 * s / ALTO - MARGEN       # medio ancho del hueco: sigue el canto de la pared
# rejillas
X_REJ, MEDIO, RANURAS, PASO, ALTA, S0 = (0.1475, 0.2225), 0.0140, 11, 0.0080, 0.0042, 0.0187
CHAFLAN, HONDO, DESVIO = 0.0006, 0.0125, 0.0012
# enchufes: mismas medidas que enchufes_caja.py
X_ENC, S_ENC = (0.1475, 0.1850, 0.2225), 0.1370
R_HUECO, FONDO = 0.0076, 0.003
PATILLA_SEP, RANURA_ANCHO, RANURA_GROSOR, RANURA_FONDO = 0.0045, 0.0042, 0.0013, 0.0012
SEG, TILE, E = 24, 0.4, 0.0003
MATS = {"Cajon_Frente": ((0.46, 0.47, 0.46), .55), "VPC_Marco": ((0.30, 0.31, 0.32), .6), "VPC_Metal": ((0.62, 0.63, 0.65), .35)}

if bpy.context.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
for o in list(bpy.data.objects):
    if o.name.startswith("Cajon_"): bpy.data.objects.remove(o, do_unlink=True)
for m in list(bpy.data.meshes):
    if m.name.startswith("Cajon_") and not m.users: bpy.data.meshes.remove(m)
casco = bpy.data.objects["Plane.001"]; col = casco.users_collection[0]; M = casco.matrix_world; Mi = M.inverted()
def P(y0, x, s, d=0.0): return V((x, y0, 0)) + U * s - NOR * d      # d = hacia dentro de la pared

def cortar():
    bm = bmesh.new(); bm.from_mesh(casco.data)
    if bm.faces.layers.int.get("corte_cama"): print("CJ cortes: ya estaban, no se tocan"); bm.free(); return
    capa = bm.faces.layers.int.new("corte_cama"); uv = bm.loops.layers.uv.active; W = lambda v: M @ v.co
    cuenta = lambda: (sum(len(e.link_faces) == 1 for e in bm.edges), sum(len(e.link_faces) > 2 for e in bm.edges)); antes = cuenta(); nuevas = []
    def en_plano(f, y0, x0, x1): return all(abs((W(v) - V((0, y0, 0))).dot(NOR)) < E and x0 - E < W(v).x < x1 + E and -E < W(v).z < 0.1358 + E for v in f.verts)
    centro = [f for f in bm.faces if en_plano(f, Y_CEN, -0.1283, 0.1283)]
    lados = [[f for f in bm.faces if en_plano(f, Y_LAT, min(s * .1208, s * .2567), max(s * .1208, s * .2567))] for s in (-1, 1)]
    tabique = [f for f in bm.faces if all(abs(W(v).x) < E and -E < W(v).z < .1358 + E and -.9 - E < W(v).y < Y_CEN + E for v in f.verts)]
    if len(centro) != 2 or any(len(l) != 1 for l in lados) or len(tabique) > 1: raise SystemExit("ERROR: la pared no es como esperaba: %d, %s, %d" % (len(centro), [len(l) for l in lados], len(tabique)))
    def cara(ps, hacia):
        f = bm.faces.new(ps); f.normal_update()
        if f.normal.dot(hacia - M @ f.calc_center_median()) < 0: f.normal_flip()
        nuevas.append(f)
    nv = lambda p: bm.verts.new(Mi @ p)
    def tubo(anillos, hacia, fondo=True):
        for a, b in zip(anillos, anillos[1:]):
            for i in range(len(a)): cara([a[i], a[(i + 1) % len(a)], b[(i + 1) % len(a)], b[i]], hacia)
        if fondo: cara(anillos[-1], hacia)
    def rellena(lazos, area):
        ar = []
        for l in lazos:
            for i in range(len(l)): a, b = l[i], l[(i + 1) % len(l)]; ar.append(bm.edges.get((a, b)) or bm.edges.new((a, b)))
        fs = [g for g in bmesh.ops.triangle_fill(bm, edges=ar, use_beauty=True)["geom"] if isinstance(g, bmesh.types.BMFace)]
        for f in fs:
            f.normal_update()
            if f.normal.dot(NOR) < 0: f.normal_flip()
        nuevas.extend(fs); r = sum(f.calc_area() for f in fs)
        if abs(r - area) > 2e-6: raise SystemExit("ERROR: relleno incorrecto %.7f / %.7f" % (r, area))
    def area(vs):
        c = sum((W(v) for v in vs), V()) / len(vs); return sum((W(a) - c).cross(W(b) - c).length for a, b in zip(vs, vs[1:] + vs[:1])) / 2
    mat = centro[0].material_index
    # --- centro
    vs = {v for f in centro for v in f.verts}; c = sum((W(v) for v in vs), V()) / len(vs)
    borde = sorted(vs, key=lambda v: math.atan2((W(v) - c).dot(U), (W(v) - c).x)); total = sum(f.calc_area() for f in centro)
    bmesh.ops.delete(bm, geom=centro + tabique, context="FACES_ONLY")      # el tabique es un resto interior que cruzaría los huecos
    bmesh.ops.delete(bm, geom=[e for e in bm.edges if not e.link_faces and all(abs(W(v).x) < E and -.9 - E < W(v).y < Y_CEN + E and W(v).z < .1358 + E for v in e.verts)], context="EDGES")
    lazos, quita = [borde], 0
    for s0, s1 in CAJONES:
        b = [P(Y_CEN, x, s) for x, s in ((-ancho(s0), s0), (ancho(s0), s0), (ancho(s1), s1), (-ancho(s1), s1))]
        a, d = [nv(p) for p in b], [nv(V((p.x, Y_FONDO, p.z))) for p in b]
        tubo([a, d], V((0, (b[0].y + Y_FONDO) / 2 - .02, (b[0].z + b[2].z) / 2))); lazos.append(a); quita += area(a)
    rellena(lazos, total - quita)
    # --- laterales
    for s, (f,) in zip((-1, 1), lados):
        borde = list(f.verts); total = f.calc_area(); bmesh.ops.delete(bm, geom=[f], context="FACES_ONLY"); lazos, quita = [borde], 0
        for xr in X_REJ:
            for k in range(RANURAS):
                x, z = s * xr, S0 + PASO * k
                def r(g, d, baja=0): return [nv(P(Y_LAT, x + i * (MEDIO + g), z + j * (ALTA / 2 + g) - baja, d)) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                an = [r(CHAFLAN, 0), r(0, CHAFLAN), r(0, HONDO, DESVIO)]; h = P(Y_LAT, x, z - DESVIO * .4, HONDO * .4)
                for a, b, q in ((an[0], an[1], P(Y_LAT, x, z, -.002)), (an[1], an[2], h)):
                    tubo([a, b], q, False)
                cara(an[2], h); lazos.append(an[0]); quita += area(an[0])
        for xe in X_ENC:
            x = s * xe
            c0, c1 = ([nv(P(Y_LAT, x + R_HUECO * math.cos(2 * math.pi * k / SEG), S_ENC + R_HUECO * math.sin(2 * math.pi * k / SEG), d)) for k in range(SEG)] for d in (0, FONDO))
            tubo([c0, c1], P(Y_LAT, x, S_ENC, FONDO / 2), False); lazos.append(c0); quita += area(c0); fondo, af = [c1], area(c1)
            for t in (-1, 1):
                xc = x + t * PATILLA_SEP / 2
                a, b = ([nv(P(Y_LAT, xc + i * RANURA_GROSOR / 2, S_ENC + j * RANURA_ANCHO / 2, d)) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for d in (FONDO, FONDO + RANURA_FONDO))
                tubo([a, b], P(Y_LAT, xc, S_ENC, FONDO + RANURA_FONDO / 2)); fondo.append(a); af -= area(a)
            rellena(fondo, af)
        rellena(lazos, total - quita)
    for f in nuevas:
        f.material_index = mat; f[capa] = 1; f.smooth = False; f.normal_update()
        if uv:
            i = max(range(3), key=lambda i: abs(f.normal[i])); a, b = [(1, 2), (0, 2), (0, 1)][i]
            for l in f.loops: q = W(l.vert); l[uv].uv = (q[a] / TILE, q[b] / TILE)
    desp = cuenta(); print("CJ cortes: %d caras nuevas; bordes abiertos %d -> %d, no-manifold %d -> %d, tabique interior quitado: %d" % (len(nuevas), antes[0], desp[0], antes[1], desp[1], len(tabique)))
    if desp[0] > antes[0] or desp[1] > antes[1]: raise SystemExit("ERROR: el corte abre la malla; no se aplica")
    bm.to_mesh(casco.data); bm.free(); casco.data.update()
cortar()

# ---------- cajones
mats = []
for n, (c, ru) in MATS.items():
    m = bpy.data.materials.get(n)
    if not m:
        m = bpy.data.materials.new(n); m.use_nodes = True; m.diffuse_color = (*c, 1); m.roughness = ru
        q = next(q for q in m.node_tree.nodes if q.type == "BSDF_PRINCIPLED"); q.inputs["Base Color"].default_value = (*c, 1); q.inputs["Roughness"].default_value = ru
    mats.append(m)
def serie(bm, anillos, mat):
    an = [[bm.verts.new(p) for p in a] for a in anillos]; n = len(an[0])
    c = [bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i])) for a, b in zip(an, an[1:]) for i in range(n)] + [bm.faces.new(an[0]), bm.faces.new(an[-1])]
    bmesh.ops.recalc_face_normals(bm, faces=c)
    for f in c: f.material_index = mat
def objeto(bm, nombre, origen, padre=None):
    bm.normal_update()
    for f in bm.faces: f.smooth = True
    for e in bm.edges: e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(0) < math.radians(35)
    uv = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        i = max(range(3), key=lambda i: abs(f.normal[i])); a, b = [(1, 2), (0, 2), (0, 1)][i]
        for l in f.loops: l[uv].uv = (l.vert.co[a] / TILE, l.vert.co[b] / TILE)
    bmesh.ops.translate(bm, vec=-origen, verts=bm.verts); me = bpy.data.meshes.new(nombre); bm.to_mesh(me); bm.free()
    for m in mats: me.materials.append(m)
    o = bpy.data.objects.new(nombre, me); col.objects.link(o); o.location = origen - (padre.location if padre else V()); o.parent = padre; return o
JUNTA, SALE, GRUESO = .0006, .0017, .0070
for k, (s0, s1) in enumerate(CAJONES, 1):
    def marco(i, y): return [P(Y_CEN, x, s) + V((0, y, 0)) for x, s in ((-ancho(s0) + i, s0 + i), (ancho(s0) - i, s0 + i), (ancho(s1) - i, s1 - i), (-ancho(s1) + i, s1 - i))]
    bm = bmesh.new()
    serie(bm, [marco(JUNTA, -GRUESO), marco(JUNTA, SALE - .0007), marco(JUNTA + .0006, SALE), marco(.0062, SALE), marco(.0070, SALE - .0010)], 0)      # frente con panel rehundido
    z0, z1 = P(0, 0, s0).z + .0020, P(0, 0, s1).z - .0090; w, t, yb = ancho(s0) - .0030, .0015, Y_FONDO + .0030
    def caja(z, g): yf = Y_CEN + z * U.y / U.z - GRUESO + .0003; return [V((-w + g, yf - g, z)), V((w - g, yf - g, z)), V((w - g, yb + g, z)), V((-w + g, yb + g, z))]
    serie(bm, [caja(z0, 0), caja(z1, 0), caja(z1, t), caja(z0 + t, t)], 1)
    cen = P(Y_CEN, 0, (s0 + s1) / 2); cj = objeto(bm, "Cajon_%d" % k, cen)
    bm = bmesh.new(); b = cen + V((0, SALE - .0010, 0)); n = 28; X = V((1, 0, 0))
    serie(bm, [[b + NOR * h / 1000 + (X * math.cos(2 * math.pi * i / n) + U * math.sin(2 * math.pi * i / n)) * r / 1000 for i in range(n)] for r, h in
        ((5.4, -.4), (5.4, .7), (4.9, 1.2), (3.0, 1.6), (2.8, 5.0), (3.6, 6.4), (6.3, 7.8), (7.0, 9.0), (7.0, 10.2), (6.3, 11.4), (4.6, 12.0), (2.2, 12.2))], 2)
    objeto(bm, "Cajon_%d_Tirador" % k, b, cj)
bpy.context.view_layer.update()

# ---------- comprobaciones
def arb(o, dy=0): return BVHTree.FromPolygons([o.matrix_world @ v.co + V((0, dy, 0)) for v in o.data.vertices], [tuple(q.vertices) for q in o.data.polygons])
mios = [o for o in bpy.data.objects if o.name.startswith("Cajon_")]; otros = [(o.name, arb(o)) for o in bpy.data.objects if o.type == "MESH" and o not in mios and o.data.polygons]
print("CJ triangulos:", sum(len(q.vertices) - 2 for o in mios for q in o.data.polygons))
for dy in (0, .04, .08): print("CJ cruces con los cajones abiertos %d mm:" % (dy * 1000), [(o.name, n) for o in mios for n, t in otros if arb(o, dy).overlap(t)] or "ninguno")
tc = arb(casco)      # lo que hay pegado a la pared no debe tapar ni rejillas ni enchufes
for o in bpy.data.objects:
    if o.type == "MESH" and o not in mios and o != casco and len(o.data.vertices):
        ps = [o.matrix_world @ v.co for v in o.data.vertices]
        pl = [(abs(p.x), (p - V((0, Y_LAT, 0))).dot(U)) for p in ps if -.005 < (p - V((0, Y_LAT, 0))).dot(NOR) < .006 and .12 < abs(p.x) < .26 and 0 < p.z < .136]
        tapa = [q for q in pl if (any(abs(q[0] - x) < MEDIO + .001 for x in X_REJ) and S0 - .003 < q[1] < S0 + PASO * (RANURAS - 1) + .003) or any(math.hypot(q[0] - x, q[1] - S_ENC) < .010 for x in X_ENC)]
        if pl: print("CJ en la pared: %s, |x| %.3f..%.3f, tapa %d puntos" % (o.name, min(q[0] for q in pl), max(q[0] for q in pl), len(tapa)))
if "--save" in sys.argv:
    bpy.ops.wm.save_mainfile(); print("GUARDADO")
