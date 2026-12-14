# Dos tubos simétricos por el suelo: salen de los huecos de la base de la pared -Y, bajan en vertical, van encajados en
# una ranura del suelo (asoma el 33 % del tubo) y suben en vertical a las dos esquinas del hueco de la mesa.
# Las ranuras llegan hasta la mesa y, en la pared, se cierran con una rampa justo detrás del codo. También pone suelo dentro del hueco de la mesa (no tenía).
# Uso: blender -b Capsula.blend --factory-startup --python tubo_suelo.py -- [--save]
# Idempotente: borra Tubo_Suelo* y rehace esas caras del suelo enteras, estén ya cortadas o no.
import bpy, bmesh, sys, math
from mathutils import Vector
from mathutils.bvhtree import BVHTree

R = 0.007            # radio del tubo (los cables son 0.0028)
ASOMA = 0.33         # parte del diámetro que sobresale del suelo
EMBEBIDO = 0.004     # cuánto entra el tubo dentro de cada cara
COLLAR_R = R + 0.0028
COLLAR_L = 0.011     # lo que sobresale el collarín de la cara
LADOS = 20

PARED = (0.185, 0.035)      # |x|, z de la salida en la pared (misma altura y forma que en la mesa)
MESA = (0.0695, 0.035)      # |x|, z de la entrada en la mesa (centro del panel de la esquina)
BAJA_PARED = -0.814         # y de la bajada vertical junto a la pared
BAJA_MESA = -0.3377         # y de la subida vertical junto a la mesa
CODO_PARED, CODO_MESA, CODO_SUELO = 0.015, 0.015, 0.017     # radios de los codos
EJE_Z = ASOMA * 2 * R - R   # altura del eje dentro de la ranura
RANURA_W = R + 0.0035       # medio ancho
RANURA_Z = EJE_Z - R - 0.001
CIERRE = -0.819             # junto a la pared la ranura se cierra aquí, con una rampa por detrás del codo (idea del usuario)

# geometría del suelo (la malla es simétrica en x)
Y_PARED, Y_HUECO, Y_PASO, Y_MESA, Y_FONDO = -0.8282, -0.7873, -0.7505, -0.3377, -0.3102
X_PASO, X_MESA, X_REC, X_H0, X_H1 = 0.2573, 0.1203, 0.0897, 0.1208, 0.2416
CAPA = "ranura_tubo"
TOL = 0.0012

sc = bpy.context.scene
if bpy.context.mode != "OBJECT":       # por si se guardó en modo edición
    bpy.ops.object.mode_set(mode="OBJECT")
for o in list(bpy.data.objects):
    if o.name.startswith("Tubo_Suelo"):
        bpy.data.objects.remove(o, do_unlink=True)
casco = bpy.data.objects["Plane.001"]
M = casco.matrix_world; Mi = M.inverted()

def eje_x(y):
    t = min(max((y - BAJA_PARED) / (BAJA_MESA - BAJA_PARED), 0), 1)
    return PARED[0] + (MESA[0] - PARED[0]) * t

# ---------- suelo y ranuras ----------
bm = bmesh.new(); bm.from_mesh(casco.data)
uv = bm.loops.layers.uv.active
capa = bm.faces.layers.int.get(CAPA) or bm.faces.layers.int.new(CAPA)
W = lambda v: M @ v.co
cuenta = lambda: (sum(e.is_boundary for e in bm.edges), sum(not e.is_manifold for e in bm.edges))
antes = cuenta()

def plana(f): return f.calc_area() > 1e-8 and abs(f.normal.z) > 0.99 and all(abs(W(v).z) < 0.001 for v in f.verts)
def en_paso(p):
    if Y_PASO - TOL < p.y < Y_MESA + TOL:
        return abs(p.x) < X_PASO + (X_MESA - X_PASO) * (p.y - Y_PASO) / (Y_MESA - Y_PASO) + TOL
    return Y_MESA < p.y < Y_FONDO + TOL and abs(p.x) < X_REC + TOL
grupos = {"paso": [], "fondo": [], "izq": [], "der": []}
for f in bm.faces:
    if not plana(f): continue
    ps = [W(v) for v in f.verts]
    if all(en_paso(p) for p in ps): grupos["paso"].append(f)
    elif any(p.y < -1.05 for p in ps) and any(abs(p.y - Y_PASO) < TOL for p in ps): grupos["fondo"].append(f)
    elif all(Y_PARED - TOL < p.y < Y_HUECO + TOL and X_H0 - TOL < abs(p.x) < X_H1 + TOL for p in ps):
        grupos["der" if ps[0].x > 0 else "izq"].append(f)
for g, fs in grupos.items():
    if not fs: raise SystemExit("ERROR: no encuentro el suelo '%s' (¿lo has editado?)" % g)

mapas, mats = {}, {}
for g, fs in grupos.items():      # material y mapa afín xy -> uv de cada cara
    f = max(fs, key=lambda f: f.calc_area()); mats[g] = f.material_index
    if uv:
        ls = [(W(l.vert).to_2d(), l[uv].uv.copy()) for l in f.loops]
        n = len(ls)
        i, j, k = max(((i, j, k) for i in range(n) for j in range(i + 1, n) for k in range(j + 1, n)),
                      key=lambda t: abs((ls[t[1]][0] - ls[t[0]][0]).cross(ls[t[2]][0] - ls[t[0]][0])))
        p0, q0 = ls[i]; a, b = ls[j][0] - p0, ls[k][0] - p0; qa, qb = ls[j][1] - q0, ls[k][1] - q0; det = a.cross(b)
        mapas[g] = lambda w, p0=p0, q0=q0, a=a, b=b, qa=qa, qb=qb, det=det: q0 + qa * ((w - p0).cross(b) / det) + qb * (a.cross(w - p0) / det)
contorno_fondo = [W(v) for v in max(grupos["fondo"], key=lambda f: f.calc_area()).verts]
contorno_fondo = [p for p in contorno_fondo if not (abs(p.x) < X_PASO - 0.01 and p.y > Y_PARED - TOL)]

def en_ranura(f):      # caras de dentro de la ranura, también las retocadas a mano
    ps = [W(v) for v in f.verts]
    return min(p.z for p in ps) < -0.002 and all(RANURA_Z - 0.002 < p.z < 0.001 and Y_PARED - TOL < p.y < Y_FONDO + TOL
                                                 and abs(abs(p.x) - eje_x(p.y)) < RANURA_W + TOL for p in ps)
quita = {f for fs in grupos.values() for f in fs} | {f for f in bm.faces if f[capa] or en_ranura(f)}
# caras de área cero que sobran en el hueco de la mesa
zona = lambda p: abs(p.x) < X_REC + TOL and Y_MESA - TOL < p.y < Y_FONDO + TOL and -TOL < p.z < 0.2
basura = {f for f in bm.faces if f not in quita and f.calc_area() < 1e-6 and all(zona(W(v)) for v in f.verts)}
guarda = [v for v in {v for f in quita | basura for v in f.verts}]
bmesh.ops.delete(bm, geom=list(quita | basura), context='FACES_ONLY')
bmesh.ops.delete(bm, geom=[e for e in bm.edges if not e.link_faces and any(v in set(guarda) for v in e.verts)], context='EDGES')
bmesh.ops.delete(bm, geom=[v for v in guarda if v.is_valid and not v.link_edges], context='VERTS')
bmesh.ops.remove_doubles(bm, verts=[v for v in bm.verts if zona(W(v))], dist=2e-5)
# vértices que dejaron las ranuras anteriores en el pie de las paredes
sobra = []
for v in bm.verts:
    p = W(v)
    if abs(p.z) < 1e-4 and (abs(p.y - Y_PARED) < 2e-4 or abs(p.y - Y_FONDO) < 2e-4) and len(v.link_edges) == 2:
        d = [(W(e.other_vert(v)) - p).normalized() for e in v.link_edges]
        if d[0].dot(d[1]) < -0.9999: sobra.append(v)
if sobra: bmesh.ops.dissolve_verts(bm, verts=sobra)

nuevos = {}
def V(x, y, z=0.0):
    """vértice en ese punto: reutiliza el que haya en el pie de las paredes, o parte la arista que pase por ahí"""
    k = (round(x, 5), round(y, 5), round(z, 5))
    if k in nuevos: return nuevos[k]
    p = Vector((x, y, z)); v = None
    if z == 0:
        v = next((v for v in bm.verts if v.link_faces and (W(v) - p).length < 4e-4), None)
        if v is None:
            for e in list(bm.edges):
                if not e.link_faces: continue
                a, b = W(e.verts[0]), W(e.verts[1]); L = (b - a).length
                if L < 0.005 or abs(a.z) > 1e-3 or abs(b.z) > 1e-3: continue
                t = (p - a).dot(b - a) / L ** 2
                if 0 < t < 1 and (a + (b - a) * t - p).length < 2e-4:
                    _, v = bmesh.utils.edge_split(e, e.verts[0], t); break
    if v is None: v = bm.verts.new(Mi @ p)
    nuevos[k] = v
    return v

arriba = Mi.to_3x3() @ Vector((0, 0, 1))
def cara(vs, normal, g, ranura=0, despl=None):
    f = bm.faces.new(vs); f.normal_update()
    if f.normal.dot(normal) < 0: f.normal_flip()
    f.material_index = mats[g]; f.smooth = False; f[capa] = ranura
    if uv:
        for l in f.loops:
            w = W(l.vert); l[uv].uv = mapas[g](w.to_2d() + (despl * -w.z if despl is not None else Vector((0, 0))))
    return f

YS = [CIERRE, BAJA_PARED, Y_HUECO, Y_PASO, Y_MESA, Y_FONDO]
lado = {}
for sg in (-1, 1):
    for s in (-1, 1):     # s=+1 lado de fuera
        lado[sg, s] = [(sg * (eje_x(y) + s * RANURA_W), y) for y in YS]
T = lambda sg, s, i, z=0.0: V(*lado[sg, s][i], z)
# primero los puntos que caen en el pie de las paredes (parten sus aristas)
for sg in (-1, 1):
    for s in (-1, 1): T(sg, s, 5)
for sg, g in ((-1, "izq"), (1, "der")):
    cara([V(sg * X_H1, Y_HUECO), V(sg * X_H1, Y_PARED), V(sg * X_H0, Y_PARED), V(sg * X_H0, Y_HUECO)]      # hueco de la pared
         + [T(sg, -1, i) for i in (2, 1, 0)] + [T(sg, 1, i) for i in (0, 1, 2)], arriba, g)
    cara([T(sg, 1, i) for i in (3, 4, 5)] + [V(sg * X_REC, Y_FONDO), V(sg * X_REC, Y_MESA), V(sg * X_MESA, Y_MESA), V(sg * X_PASO, Y_PASO)], arriba, "paso")
pies = [v for v in bm.verts if v.link_faces and abs(W(v).z) < 1e-4 and abs(W(v).y - Y_FONDO) < 2e-4 and abs(W(v).x) < MESA[0] - RANURA_W - 1e-3]
pies.sort(key=lambda v: W(v).x)
cara([T(-1, -1, i) for i in (3, 4, 5)] + pies + [T(1, -1, i) for i in (5, 4, 3)], arriba, "paso")
# cara grande del fondo: con las dos muescas
i0 = next(i for i, p in enumerate(contorno_fondo) if abs(p.y - Y_PASO) < TOL and abs(contorno_fondo[(i + 1) % len(contorno_fondo)].y - Y_PASO) < TOL)
cf = contorno_fondo[i0 + 1:] + contorno_fondo[:i0 + 1]      # acaba en una esquina del borde y empieza en la otra
fin = 1 if cf[-1].x > 0 else -1
borde = []
for sg, ss in ((fin, (1, -1)), (-fin, (-1, 1))):
    borde += [T(sg, ss[0], i) for i in (3, 2, 1, 0)] + [T(sg, ss[1], i) for i in (0, 1, 2, 3)]
cara([V(p.x, p.y) for p in cf] + borde, arriba, "fondo")
# ranuras
for sg in (-1, 1):
    n = len(YS)
    bajo = lambda s, i: T(sg, s, i, RANURA_Z)
    cara([bajo(1, i) for i in range(1, n)] + [bajo(-1, i) for i in reversed(range(1, n))], arriba, "paso", 1)
    for s in (-1, 1):
        for i in range(n - 1):
            cara([T(sg, s, i), T(sg, s, i + 1), bajo(s, i + 1)] + ([bajo(s, i)] if i else []), Mi.to_3x3() @ Vector((-sg * s, 0, 0)), "paso", 1, Vector((sg * s, 0)))
    for i, j, d in ((0, 1, 1), (n - 1, n - 1, -1)):      # rampa junto a la pared, cara recta en la mesa
        cara([T(sg, 1, i), T(sg, -1, i), bajo(-1, j), bajo(1, j)], Mi.to_3x3() @ Vector((0, d, 0)), "paso", 1, Vector((0, -d)))
bm.normal_update()
print("RANURAS ok  bordes abiertos %d -> %d   no-manifold %d -> %d" % (antes[0], cuenta()[0], antes[1], cuenta()[1]))
bm.to_mesh(casco.data); bm.free(); casco.data.update()
bpy.context.view_layer.update()

# ---------- tubos ----------
me = casco.data
arbol = BVHTree.FromPolygons([M @ v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons])

def ray(o, d):
    h, n, i, dist = arbol.ray_cast(Vector(o), Vector(d).normalized())
    if h is None: raise SystemExit("ERROR: rayo sin impacto desde %s" % (tuple(o),))
    return h, n.normalized()

def redondeada(ps, rs, paso=0.005):
    """polilínea con los vértices interiores redondeados con un arco de radio rs[i]"""
    out = [ps[0]]
    for a, c, b, r in zip(ps, ps[1:], ps[2:], rs):
        u, v = (a - c).normalized(), (b - c).normalized()
        giro = math.pi - u.angle(v)
        if giro < 0.01: out.append(c); continue
        t = r * math.tan(giro / 2); bis = (u + v).normalized(); O = c + bis * (r / math.cos(giro / 2))
        e1, k = (c + u * t - O) / r, max(3, int(math.degrees(giro) / 9))
        e2 = (-u - e1 * (-u).dot(e1)).normalized()
        out += [O + (e1 * math.cos(giro * i / k) + e2 * math.sin(giro * i / k)) * r for i in range(k + 1)]
    out.append(ps[-1])
    fin = [out[0]]
    for a, b in zip(out, out[1:]):      # tramos rectos largos: algunos anillos intermedios
        n = max(1, int((b - a).length / 0.04)); fin += [a.lerp(b, i / n) for i in range(1, n + 1)]
    return fin

def tubo(nombre, eje, radio):
    bm = bmesh.new()
    tang = [(eje[min(i + 1, len(eje) - 1)] - eje[max(i - 1, 0)]).normalized() for i in range(len(eje))]
    u = tang[0].cross(Vector((1, 0, 0))).normalized()
    anillos = []
    for i, p in enumerate(eje):
        if i: u = (u - tang[i] * u.dot(tang[i])).normalized()
        w = tang[i].cross(u)
        anillos.append([bm.verts.new(p + (u * math.cos(2 * math.pi * k / LADOS) + w * math.sin(2 * math.pi * k / LADOS)) * radio) for k in range(LADOS)])
    for a, b in zip(anillos, anillos[1:]):
        for k in range(LADOS):
            bm.faces.new((a[k], a[(k + 1) % LADOS], b[(k + 1) % LADOS], b[k])).smooth = True
    for an in (anillos[0], anillos[-1]): bm.faces.new(an)     # tapas planas
    for e in bm.edges:
        if any(len(f.verts) > 4 for f in e.link_faces): e.smooth = False
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    m = bpy.data.meshes.new(nombre); bm.to_mesh(m); bm.free()
    o = bpy.data.objects.new(nombre, m); casco.users_collection[0].objects.link(o)
    return o

ejes = {}
for sg, nom in ((-1, "Izq"), (1, "Der")):
    A, nA = ray((sg * PARED[0], -0.6, PARED[1]), (0, -1, 0))
    nA = Vector((0, 1, 0))      # sale en horizontal aunque la pared esté inclinada, igual que en la mesa
    B, nB = ray((sg * MESA[0], -0.5, MESA[1]), (0, 1, 0))
    if nB.y > 0: nB = -nB
    if abs(A.y + 0.847) > 0.004 or abs(B.y - Y_FONDO) > 0.004:
        raise SystemExit("ERROR: los extremos no caen en los huecos (pared y=%.3f, mesa y=%.3f)" % (A.y, B.y))
    C = A + nA * ((BAJA_PARED - A.y) / nA.y)          # donde la salida de la pared corta a la vertical
    pts = redondeada([A - nA * 0.008, C, Vector((sg * PARED[0], BAJA_PARED, EJE_Z)),
                      Vector((sg * MESA[0], BAJA_MESA, EJE_Z)), Vector((sg * MESA[0], BAJA_MESA, B.z)), B - nB * EMBEBIDO],
                     [CODO_PARED, CODO_SUELO, CODO_SUELO, CODO_MESA])
    ejes[nom] = pts
    tubo("Tubo_Suelo_" + nom, pts, R)
    tubo("Tubo_Suelo_%s_Collar_Pared" % nom, [A - nA * 0.009, A + nA * COLLAR_L], COLLAR_R)
    tubo("Tubo_Suelo_%s_Collar_Mesa" % nom, [B - nB * 0.003, B + nB * COLLAR_L], COLLAR_R)
    dens = [a.lerp(b, k / 10) for a, b in zip(pts, pts[1:]) for k in range(10)]
    libres = [p for p in dens if (p - A).length > 0.012 and (p - B).length > 0.012]
    q = min(libres, key=lambda p: arbol.find_nearest(p)[3])
    print("TUBO %s  largo %.3f  eje-superficie min %.4f (radio %.4f) en (%.3f,%.3f,%.3f)  asoma %.0f%%" % (nom,
          sum((b - a).length for a, b in zip(pts, pts[1:])), arbol.find_nearest(q)[3], R, *q, (EJE_Z + R) / (2 * R) * 100))
print("SIMETRIA max %.6f" % max((Vector((-a.x, a.y, a.z)) - b).length for a, b in zip(ejes["Izq"], ejes["Der"])))
for o in bpy.data.objects:
    if o.type == 'MESH' and o.name.startswith("Cable_") and len(o.data.polygons):
        tr = BVHTree.FromPolygons([o.matrix_world @ v.co for v in o.data.vertices], [tuple(p.vertices) for p in o.data.polygons])
        d = min(tr.find_nearest(p)[3] for ps in ejes.values() for p in ps) - R
        if d < 0.01: print("TUBO cerca de", o.name, "%.4f" % d)

if "--save" in sys.argv:
    bpy.ops.wm.save_mainfile()
    print("GUARDADO")
