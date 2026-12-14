# cables_leds.py
# Conecta cada una de las 4 luces LED del techo (group990182483, Luz_LED_2/3/4) al octógono de arriba de la caja
# central, con la misma estructura que el resto de enchufes:
#   - clavija en el enchufe hundido de la cara diagonal del octógono que mira a esa luz (copia de
#     Cable_Conector_Caja_EEG, sobresaliendo lo mismo que las de la caja), -> Cable_Conector_Octo_LED_n
#   - clavija en el centro del canto de la luz que mira a la caja (copia de Cable_Conector_Tele_1, emparentada a
#     la luz), -> Cable_Conector_LED_n
#   - cable simulado (peso + rigidez + choques con todo) convertido a malla, sin material como los demás, -> Cable_LED_n
# Requiere enchufes_octogono.py ya aplicado (para que la clavija quede en su enchufe).
# Re-ejecutable: solo borra/rehace Cable_LED_*, Cable_Conector_LED_* y Cable_Conector_Octo_LED_*.
# Después conviene volver a ejecutar cables_sueltos.py (los usa como obstáculos).
# Uso: blender -b Capsula.blend --python cables_leds.py -- --save
import bpy, bmesh, sys, math
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

LUCES = ["group990182483", "Luz_LED_2", "Luz_LED_3", "Luz_LED_4"]
RADIO = 0.0028
N = 90
STUB = 0.012
HOLGURA = 1.05
RIGIDEZ = 0.05
RIGIDEZ_PUNTAS = 0.4      # rigidez extra junto a las clavijas
PUNTA = 7                 # cuántos nodos dura esa rigidez extra (decae exponencialmente)
AJUSTE = 0.9              # la clavija de la luz ocupa este tanto del alto de su cara
SUAVE = 12                # nodos de la curva de transición clavija -> cable en cada extremo
GAP = 0.0008

scn = bpy.context.scene
for o in list(bpy.data.objects):
    if o.name.startswith(("Cable_LED_", "Cable_Conector_LED_", "Cable_Conector_Octo_LED_")):
        me = o.data; bpy.data.objects.remove(o, do_unlink=True)
        if me and me.users == 0: bpy.data.meshes.remove(me)
casco = bpy.data.objects["Plane.001"]
col = bpy.data.objects["Cable_Tele_1"].users_collection[0]
dg = bpy.context.evaluated_depsgraph_get()

def copia(src, nombre):
    o = bpy.data.objects.new(nombre, src.data.copy()); o.data.name = nombre
    col.objects.link(o)
    return o

_cs = [bpy.data.objects[n].matrix_world.translation for n in
       ("Cable_Conector_Caja_EEG", "Cable_Conector_Caja_Panel", "Cable_Conector_Caja_Tele_1", "Cable_Conector_Caja_Tele_2")]
EJE = (sum(_cs, Vector()) / 4).to_2d()

# cuánto sobresale una clavija de la caja de su cara (igual que cables_monitor2.py)
src_caja = bpy.data.objects["Cable_Conector_Caja_EEG"]
_eje = (src_caja.matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized()
_c = src_caja.matrix_world.translation
_lado = Vector((0, 0, 1)).cross(_eje).normalized() * 0.0105
_Mi = casco.matrix_world.inverted()
_ok, _p, _n, _ = casco.ray_cast(_Mi @ (_c + _lado + _eje * 0.03), (_Mi.to_3x3() @ -_eje).normalized())
assert _ok
SALIENTE = (_c - casco.matrix_world @ _p).dot(_eje)

# octógono de arriba: altura del centro de sus caras (= fila de enchufes de enchufes_octogono.py)
Mc = casco.matrix_world
zs = [(Mc @ v.co).z for v in casco.data.vertices
      if 0.80 < (Mc @ v.co).z < 0.84 and 0.03 < ((Mc @ v.co).to_2d() - EJE).length < 0.06]
Z_OCTO = (min(zs) + max(zs)) / 2

def cara_octo(direc):
    """Punto de la cara del octógono (al lado del enchufe) y normal hacia fuera, en la dirección horizontal dada."""
    best = None
    for k in range(8):
        a = math.pi / 4 * k + math.pi / 8 * 0
        n = Vector((math.cos(a), math.sin(a), 0))
        if best is None or n.dot(direc) > best.dot(direc): best = n
    # la normal real de la cara (las caras están a 0/45/90... o desplazadas: se mide con rayos)
    hits = []
    t = Vector((0, 0, 1)).cross(best)
    for s in (-0.0105, 0.0105):
        o = Vector((EJE.x, EJE.y, Z_OCTO)) + best * 0.2 + t * s
        ok, p, nn, _ = casco.ray_cast(_Mi @ o, (_Mi.to_3x3() @ -best).normalized())
        assert ok, "no encuentro la cara del octógono"
        hits.append(Mc @ p)
    p = (hits[0] + hits[1]) / 2
    n = (hits[1] - hits[0]).cross(Vector((0, 0, 1))).normalized()
    if n.dot(best) < 0: n = -n
    return p, n

_bm = bmesh.new(); _ev = casco.evaluated_get(dg); _bm.from_mesh(_ev.to_mesh()); _bm.transform(casco.matrix_world)
arbol_casco = BVHTree.FromBMesh(_bm); _bm.free(); _ev.to_mesh_clear()
SALA = Vector((EJE.x, EJE.y, 0.45))     # un punto dentro de la cápsula (para saber qué lado del techo es la sala)

def punto_luz(luz):
    """Centro del canto de la luz que mira a la caja (cara +X local, a media altura de esa cara) y eje de la
    clavija: perpendicular a esa cara, hacia la caja. Devuelve también el alto de la cara."""
    W = luz.matrix_world; Wi = W.inverted()
    x = (W.to_3x3() @ Vector((1, 0, 0))).normalized()
    ys = [v.co.y for v in luz.data.vertices]
    # rayos con TODA la escena: solo vale la parte de la cara que se ve (el techo corta la carcasa por detrás)
    hits = []
    for k in range(1, 120):
        yl = min(ys) + (max(ys) - min(ys)) * k / 120
        o = W @ Vector((0.6, yl, 0.0))            # a ~3 cm de la cara (más lejos el techo se cruza)
        ok, p, nn, _, ob, _ = scn.ray_cast(dg, o, -x)
        if ok and ob == luz: hits.append(Wi @ p)
    assert hits, "no encuentro el canto de " + luz.name
    xmax = max(h.x for h in hits)
    cara = [h for h in hits if h.x > xmax - 0.02]          # la cara de fuera (local: escala 0.1)
    # solo la parte del lado de la habitación respecto al techo (la carcasa está algo metida en él)
    def lado_sala(h):
        pw = W @ h
        loc, nor, _, d = arbol_casco.find_nearest(pw)
        if loc is None or d > 0.03: return True
        if nor.dot(SALA - loc) < 0: nor = -nor
        return (pw - loc).dot(nor) > 0.0005
    cara = [h for h in cara if lado_sala(h)]
    assert cara, "la cara de %s queda dentro del techo" % luz.name
    yc = (min(h.y for h in cara) + max(h.y for h in cara)) / 2
    pc = W @ Vector((xmax, yc, 0.0))
    alto = (max(h.y for h in cara) - min(h.y for h in cara)) * W.to_scale().y     # alto de esa cara (m)
    return pc, x, alto

# --- clavijas
src_dev = bpy.data.objects["Cable_Conector_Tele_1"]
R_CLAVIJA = max(math.hypot(v.co.x, v.co.y) for v in src_dev.data.vertices) * src_dev.matrix_world.to_scale().x
pares = []
medidas = {n: punto_luz(bpy.data.objects[n]) for n in LUCES}
# la clavija de la luz, recta sobre su cara y a escala para caber en ella (la cara es más estrecha que la clavija);
# la misma escala en las 4 luces, la que cabe en la cara más pequeña
k_luz = min(1.0, min(m[2] for m in medidas.values()) * AJUSTE / (2 * R_CLAVIJA))
for k, nombre in enumerate(LUCES, 1):
    luz = bpy.data.objects[nombre]
    pl, xl, alto = medidas[nombre]
    d = (pl.to_2d() - EJE); direc = Vector((d.x, d.y, 0)).normalized()
    po, no = cara_octo(direc)
    co = copia(src_caja, "Cable_Conector_Octo_LED_%d" % k)
    co.rotation_euler = (math.pi / 2, 0.0, math.atan2(no.x, -no.y))
    co.location = po + no * SALIENTE
    cl = copia(src_dev, "Cable_Conector_LED_%d" % k)
    z = xl; y = z.cross(Vector((0, 0, 1))).normalized(); x = y.cross(z).normalized()
    R = Matrix((x, y, z)).transposed().to_4x4()
    cl.matrix_world = Matrix.Translation(pl + z * SALIENTE * k_luz) @ R @ Matrix.Scale(k_luz, 4)
    cl.parent = luz; cl.matrix_parent_inverse = luz.matrix_world.inverted()
    pares.append((co, cl))
    print("LUZ %s  canto %s  alto cara %.4f  escala clavija %.2f  octógono %s" % (nombre, tuple(round(a, 3) for a in pl),
          alto, k_luz, tuple(round(a, 3) for a in po)))
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()

def extremo(o):
    M = o.matrix_world
    eje = M.to_3x3() @ Vector((0, 0, 1))
    zz = [v.co.z for v in o.data.vertices]
    return M @ Vector((0, 0, min(zz))), eje.normalized(), (max(zz) - min(zz)) * eje.length

arboles = {}
for o in scn.objects:
    if o.type != 'MESH' or not o.visible_get() or o.name.startswith("Cable_Suelto_"): continue
    ev = o.evaluated_get(dg); me = ev.to_mesh()
    bm = bmesh.new(); bm.from_mesh(me); bm.transform(o.matrix_world)
    arboles[o.name] = BVHTree.FromBMesh(bm); bm.free(); ev.to_mesh_clear()

def empujar(p, excl):
    for nombre, t in arboles.items():
        if nombre in excl: continue
        loc, nor, _, _ = t.find_nearest(p, RADIO * 2.2)
        if loc is not None:
            d = (p - loc).dot(nor)
            if d < RADIO * 2.0: p += nor * (RADIO * 2.0 - d)
    return p

def cable(nombre, ca, cb):
    excl = {ca.name, cb.name}
    (A, nA, la), (B, nB, lb) = extremo(ca), extremo(cb)
    A2 = A + nA * (la + STUB * 0.5); B2 = B + nB * (lb + STUB * 0.5)
    L = (B2 - A2).length * HOLGURA; seg = L / (N - 1)
    P = [A2.lerp(B2, i / (N - 1)) for i in range(N)]
    for i in range(N):
        t = i / (N - 1); P[i].z -= 0.04 * 4 * t * (1 - t)
    P1, P2 = A2 + nA * seg, B2 + nB * seg
    # más rígido cerca de las clavijas: la curva de salida se reparte en un arco en vez de un codo
    rig = [min(0.45, RIGIDEZ + RIGIDEZ_PUNTAS * (math.exp(-(i - 2) / PUNTA) + math.exp(-(N - 3 - i) / PUNTA)))
           for i in range(N)]
    prev = [p.copy() for p in P]; g = Vector((0, 0, -0.00004))
    for it in range(1500 + 80):
        final = it >= 1500
        for i in range(2, N - 2):
            v = Vector() if final else (P[i] - prev[i]) * 0.97
            prev[i] = P[i].copy(); P[i] += v + (Vector() if final else g)
        for _ in range(4 if final else 12):
            for i in range(N - 1):
                d = P[i + 1] - P[i]; l = d.length or 1e-9
                c = d * ((l - seg) / l * 0.5)
                if i > 1: P[i] += c
                if i + 1 < N - 2: P[i + 1] -= c
            for i in range(2, N - 2):
                P[i] += ((P[i - 1] + P[i + 1]) * 0.5 - P[i]) * rig[i]
            P[0], P[1], P[-2], P[-1] = A2.copy(), P1.copy(), P2.copy(), B2.copy()
        if final or it % 3 == 0:
            for i in range(2, N - 2): P[i] = empujar(P[i], excl)
    # transición suave en cada extremo: Hermite desde la clavija (su eje) hasta el nodo K del cable simulado
    def suavizar(P, nA, K):
        p0, p1 = P[0], P[K]
        t1 = (P[K + 1] - P[K - 1]).normalized()
        L = (p1 - p0).length
        m0, m1 = nA * L * 0.75, t1 * L * 0.75
        for i in range(1, K):
            u = i / K
            h00 = 2 * u ** 3 - 3 * u ** 2 + 1; h10 = u ** 3 - 2 * u ** 2 + u
            h01 = -2 * u ** 3 + 3 * u ** 2; h11 = u ** 3 - u ** 2
            P[i] = p0 * h00 + m0 * h10 + p1 * h01 + m1 * h11
    suavizar(P, nA, SUAVE)
    P.reverse(); suavizar(P, nB, SUAVE); P.reverse()
    for _ in range(3):
        for i in range(2, N - 2): P[i] = empujar(P[i], excl)
    camino = [A + nA * la * 0.5] + P + [B + nB * lb * 0.5]
    cu = bpy.data.curves.new(nombre + "_tmp", 'CURVE')
    cu.dimensions = '3D'; cu.bevel_depth = RADIO; cu.bevel_resolution = 3
    cu.resolution_u = 2; cu.use_fill_caps = True
    s = cu.splines.new('BEZIER')
    s.bezier_points.add(len(camino) - 1)
    for bp, q in zip(s.bezier_points, camino):
        bp.co = q; bp.handle_left_type = bp.handle_right_type = 'AUTO'
    tmp = bpy.data.objects.new(nombre + "_tmp", cu); col.objects.link(tmp)
    d2 = bpy.context.evaluated_depsgraph_get(); d2.update()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(d2)); me.name = nombre
    bpy.data.objects.remove(tmp); bpy.data.curves.remove(cu)
    ob = bpy.data.objects.new(nombre, me); col.objects.link(ob)
    peor = (9, "")
    for n, t in arboles.items():
        if n in excl: continue
        for q in P[2:-2]:
            r = t.find_nearest(q)
            if r[0] is not None and r[3] < peor[0]: peor = (r[3], n)
    print("CABLE %s  %s -> %s  eje-superficie min %.4f (%s, radio %.4f)  largo %.3f" %
          (nombre, ca.name, cb.name, peor[0], peor[1], RADIO, L))
    bm = bmesh.new(); bm.from_mesh(me); arboles[nombre] = BVHTree.FromBMesh(bm); bm.free()
    return ob

for k, (co, cl) in enumerate(pares, 1):
    cable("Cable_LED_%d" % k, co, cl)

if "--save" in sys.argv:
    bpy.ops.wm.save_mainfile(); print("GUARDADO")
