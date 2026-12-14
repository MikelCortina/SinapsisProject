# cables_monitor2.py
# Conecta el segundo monitor (Cube.002, copia de la tele Cube.001 girada para mirar a -Y) a la caja del techo,
# igual que la tele original: dos clavijas en la trasera del monitor (copias de Cable_Conector_Tele_1/2 con la
# misma posición relativa) y dos en la cara -Y de la caja, enchufadas en los enchufes hundidos de la fila del
# medio y la de abajo (las caras diagonales -Y ya las usan Cable_EEG y Cable_Panel).
# Cables simulados (peso + rigidez + colisiones, como cable_entre_seleccion.py) y convertidos a malla como los
# demás. Sin material: Unity les pone "Cables".
# Re-ejecutable: solo borra/rehace Cable_Tele_3/4, Cable_Conector_Tele_3/4 y Cable_Conector_Caja_Tele_3/4.
# Uso: blender -b Capsula.blend --python cables_monitor2.py -- --save
import bpy, bmesh, sys, math
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

MONITOR, REF = "Cube.002", "Cube.001"
RADIO = 0.0028
N = 70
STUB = 0.012
CODOS = (0.045, 0.02)    # radio del codo de salida: el de arriba sale más para pasar por delante del de abajo
LATERAL = 0.5            # cuánto se conserva la desviación lateral de la plantilla
_cs = [bpy.data.objects[n].matrix_world.translation for n in ("Cable_Conector_Caja_EEG", "Cable_Conector_Caja_Panel",
       "Cable_Conector_Caja_Tele_1", "Cable_Conector_Caja_Tele_2")]
EJE = (sum(_cs, Vector()) / 4).to_2d()  # eje de la caja octogonal del techo (centro de sus clavijas diagonales)
Z_FILAS = (0.7332, 0.7332 - 0.0195)   # fila del medio (altura de los otros conectores) y la de abajo

scn = bpy.context.scene
NOMBRES = ["Cable_Tele_3", "Cable_Tele_4", "Cable_Conector_Tele_3", "Cable_Conector_Tele_4",
           "Cable_Conector_Caja_Tele_3", "Cable_Conector_Caja_Tele_4"]
for n in NOMBRES:
    o = bpy.data.objects.get(n)
    if o:
        me = o.data; bpy.data.objects.remove(o, do_unlink=True)
        if me and me.users == 0: bpy.data.meshes.remove(me)
mon, ref = bpy.data.objects[MONITOR], bpy.data.objects[REF]
casco = bpy.data.objects["Plane.001"]
col = bpy.data.objects["Cable_Tele_1"].users_collection[0]

def copia(src, nombre):
    o = bpy.data.objects.new(nombre, src.data.copy()); o.data.name = nombre
    col.objects.link(o)
    return o

# --- clavijas en la trasera del monitor: misma posición relativa que en la tele original
mon_con = []
for i in (1, 2):
    src = bpy.data.objects["Cable_Conector_Tele_%d" % i]
    o = copia(src, "Cable_Conector_Tele_%d" % (i + 2))
    o.parent = mon
    o.matrix_parent_inverse = src.matrix_parent_inverse.copy()
    o.matrix_basis = src.matrix_basis.copy()
    mon_con.append(o)

# --- clavijas en la cara -Y de la caja, enchufadas en los enchufes hundidos
dg = bpy.context.evaluated_depsgraph_get()
caja_con = []
src = bpy.data.objects["Cable_Conector_Caja_EEG"]
# cuánto sobresale una clavija original de su cara (centro de la clavija -> cara, a lo largo de su eje), para que
# las nuevas queden igual de fuera y no medio metidas en la caja
_eje = (src.matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized()
_c = src.matrix_world.translation
_lado = Vector((0, 0, 1)).cross(_eje).normalized() * 0.0105        # al lado del enchufe: cara lisa, no el hueco
_Mi = casco.matrix_world.inverted()
_ok, _p, _n, _ = casco.ray_cast(_Mi @ (_c + _lado + _eje * 0.03), (_Mi.to_3x3() @ -_eje).normalized())
assert _ok, "no encuentro la cara de Cable_Conector_Caja_EEG"
SALIENTE = (_c - casco.matrix_world @ _p).dot(_eje)
print("SALIENTE clavija original %.4f" % SALIENTE)
for k, z in enumerate(Z_FILAS):
    # el rayo apunta al lado del enchufe (x = 0.0105, fuera del hueco) para dar con la cara lisa
    hits = []
    for dx in (-0.0105, 0.0105):
        ok, p, n, fi, ob, _ = scn.ray_cast(dg, Vector((EJE.x + dx, EJE.y - 0.2, z)), Vector((0, 1, 0)))
        assert ok and ob == casco, "no encuentro la cara -Y de la caja"
        hits.append((p, n))
    p = (hits[0][0] + hits[1][0]) / 2
    n = hits[0][1].normalized()
    if n.y > 0: n = -n
    n.z = 0; n.normalize()
    o = copia(src, "Cable_Conector_Caja_Tele_%d" % (k + 3))
    o.rotation_euler = (math.pi / 2, 0.0, math.atan2(n.x, -n.y))   # Z local = hacia fuera de la cara
    o.location = p + n * SALIENTE
    caja_con.append(o)
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()

def extremo(o):
    M = o.matrix_world
    eje = M.to_3x3() @ Vector((0, 0, 1))
    zs = [v.co.z for v in o.data.vertices]
    return M @ Vector((0, 0, min(zs))), eje.normalized(), (max(zs) - min(zs)) * eje.length

# obstáculos: un árbol por objeto; cada cable ignora solo SUS dos clavijas (las del otro cable sí chocan)
arboles = {}
for o in scn.objects:
    if o.type != 'MESH' or not o.visible_get(): continue
    ev = o.evaluated_get(dg); me = ev.to_mesh()
    bm = bmesh.new(); bm.from_mesh(me); bm.transform(o.matrix_world)
    arboles[o.name] = BVHTree.FromBMesh(bm); bm.free(); ev.to_mesh_clear()
lineas = []          # ejes de los cables ya hechos en este script (choque cable-cable exacto)
GAP = 0.0008         # holgura extra entre superficies
RIGIDEZ = 0.05      # suavizado por vuelta (bajo: conserva el arco de la Bézier, sin codos en las clavijas)
ITER_RELAX = 60     # pocas vueltas: solo asentar y apartar de choques

def empujar(p, excl):
    for nombre, t in arboles.items():
        if nombre in excl: continue
        loc, nor, _, _ = t.find_nearest(p, RADIO * 2.2)
        if loc is not None:
            d = (p - loc).dot(nor)
            if d < RADIO * 2.0: p += nor * (RADIO * 2.0 - d)
    return p

def cerca_linea(p, L):
    mejor = None
    for a, b in zip(L, L[1:]):
        ab = b - a; t = max(0.0, min(1.0, (p - a).dot(ab) / (ab.length_squared or 1e-12)))
        q = a + ab * t; d = (p - q).length
        if mejor is None or d < mejor[0]: mejor = (d, q)
    return mejor

def separar(P, fijos):
    # aleja puntos y puntos medios de los ejes de los otros cables (2·radio + GAP)
    lim = RADIO * 2 + GAP
    for L in lineas:
        for i in range(len(P) - 1):
            for m, idxs in ((P[i], (i,)), ((P[i] + P[i + 1]) * 0.5, (i, i + 1))):
                d, q = cerca_linea(m, L)
                if d < lim:
                    dirv = (m - q).normalized() if d > 1e-7 else Vector((0, -1, 0))
                    for k in idxs:
                        if k not in fijos: P[k] += dirv * (lim - d)

def eje_cable(nombre):
    # eje de un cable-malla ya hecho: agrupa cada anillo (aristas cortas) y los encadena desde el extremo de la caja
    import collections
    o = bpy.data.objects[nombre]; me = o.data; M = o.matrix_world
    vs = [M @ v.co for v in me.vertices]
    par = list(range(len(vs)))
    def f(x):
        while par[x] != x: par[x] = par[par[x]]; x = par[x]
        return x
    for e in me.edges:
        i, k = e.vertices
        if (vs[i] - vs[k]).length < 0.0019: par[f(i)] = f(k)
    g = collections.defaultdict(list)
    for i, v in enumerate(vs): g[f(i)].append(v)
    cs = [sum(l, Vector()) / len(l) for l in g.values() if len(l) >= 6]
    orden = [max(cs, key=lambda c: c.z)]; resto = [c for c in cs if c is not orden[0]]
    while resto:
        nx = min(resto, key=lambda c: (c - orden[-1]).length); orden.append(nx); resto.remove(nx)
    return orden

def cable(nombre, ca, cb, plantilla, codo):
    excl = {ca.name, cb.name}
    (A, nA, la), (B, nB, lb) = extremo(ca), extremo(cb)
    A2 = A + nA * (la + STUB * 0.5); B2 = B + nB * (lb + STUB * 0.5)
    # forma de partida: la del cable equivalente de la tele original (plantilla), llevada a los extremos nuevos:
    # avance horizontal y caída se escalan por separado (cae casi vertical y entra en J al monitor).
    # Los primeros 2.5 cm de la plantilla (salida por una cara diagonal) se cambian por un codo redondo de radio
    # `codo` que sale recto de la clavija y gira hacia abajo.
    R = eje_cable(plantilla)
    z0 = R[0].z
    R = [q for q in R if q.z < z0 - 0.025]
    a, b = R[0], R[-1]
    S = A2 + nA * codo + Vector((0, 0, -codo))
    def marco(p, q):
        u = Vector((q.x - p.x, q.y - p.y, 0)).normalized()
        return u, Vector((0, 0, 1)).cross(u)
    ur, wr = marco(a, b); un, wn = marco(S, B2)
    hr, hn = (b - a).dot(ur), (B2 - S).dot(un)
    zr, zn = b.z - a.z, B2.z - S.z
    k = 0.55 * codo
    P = [A2 * (1 - t) ** 3 + (A2 + nA * k) * 3 * (1 - t) ** 2 * t + (S + Vector((0, 0, k))) * 3 * (1 - t) * t * t
         + S * t ** 3 for t in (i / 12 for i in range(12))]
    for q in R:
        r = q - a
        P.append(S + un * (r.dot(ur) / hr * hn) + wn * (r.dot(wr) * LATERAL)
                 + Vector((0, 0, r.z / zr * zn)))
    # remuestreo a pasos iguales
    acum = [0.0]
    for a, b in zip(P, P[1:]): acum.append(acum[-1] + (b - a).length)
    Q, j = [], 0
    for i in range(N):
        s = acum[-1] * i / (N - 1)
        while j < len(P) - 2 and acum[j + 1] < s: j += 1
        f = (s - acum[j]) / ((acum[j + 1] - acum[j]) or 1e-12); Q.append(P[j].lerp(P[j + 1], f))
    P = Q; seg = acum[-1] / (N - 1)
    fijos = {0, 1, N - 2, N - 1}               # el 2º y penúltimo punto fijan la salida recta de la clavija
    P1, P2 = A2 + nA * seg, B2 + nB * seg
    def colisiones():
        for i in range(2, N - 2): P[i] = empujar(P[i], excl)
        separar(P, fijos)
    # relajación sin inercia: longitud + rigidez a flexión + un poco de peso; solo se mueve si choca
    g = Vector()   # sin peso: la plantilla ya cuelga
    for it in range(ITER_RELAX):
        for i in range(2, N - 2): P[i] += g
        for _ in range(6):
            for i in range(N - 1):
                d = P[i + 1] - P[i]; l = d.length or 1e-9
                c = d * ((l - seg) / l * 0.5)
                if i > 1: P[i] += c
                if i + 1 < N - 2: P[i + 1] -= c
            for i in range(2, N - 2):
                P[i] += ((P[i - 1] + P[i + 1]) * 0.5 - P[i]) * RIGIDEZ
            P[0], P[1], P[-2], P[-1] = A2.copy(), P1.copy(), P2.copy(), B2.copy()
        colisiones()
    camino = [A + nA * la * 0.5] + P + [B + nB * lb * 0.5]
    cu = bpy.data.curves.new(nombre + "_tmp", 'CURVE')
    cu.dimensions = '3D'; cu.bevel_depth = RADIO; cu.bevel_resolution = 3
    cu.resolution_u = 2; cu.use_fill_caps = True
    s = cu.splines.new('BEZIER')
    s.bezier_points.add(len(camino) - 1)          # un punto por nodo: la curva no recorta esquinas
    for bp, q in zip(s.bezier_points, camino):
        bp.co = q; bp.handle_left_type = bp.handle_right_type = 'AUTO'
    tmp = bpy.data.objects.new(nombre + "_tmp", cu); col.objects.link(tmp)
    d2 = bpy.context.evaluated_depsgraph_get(); d2.update()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(d2)); me.name = nombre
    bpy.data.objects.remove(tmp); bpy.data.curves.remove(cu)
    ob = bpy.data.objects.new(nombre, me); col.objects.link(ob)
    # chequeo: eje a superficie de los demás objetos (>= radio) y eje a eje de los otros cables (>= 2·radio)
    peor = (9, "")
    for n, t in arboles.items():
        if n in excl: continue
        for q in P[1:-1]:
            r = t.find_nearest(q)
            if r[0] is not None and r[3] < peor[0]: peor = (r[3], n)
    ejes = min((cerca_linea(q, L2)[0] for L2 in lineas for q in P), default=9)
    print("CABLE %s  %s -> %s  eje-superficie min %.4f (%s, radio %.4f)  eje-eje %.4f (min %.4f)" %
          (nombre, ca.name, cb.name, peor[0], peor[1], RADIO, ejes, 2 * RADIO))
    lineas.append([p.copy() for p in P])
    bm = bmesh.new(); bm.from_mesh(me); arboles[nombre] = BVHTree.FromBMesh(bm); bm.free()
    return ob

# fila de arriba -> clavija del monitor de menor X, fila de abajo -> la otra.
# Primero el de abajo (sale y baja enseguida); el de arriba sale más largo para pasar por delante sin tocarlo.
arriba, abajo = sorted(caja_con, key=lambda o: -o.matrix_world.translation.z)
mons = sorted(mon_con, key=lambda o: o.matrix_world.translation.x)
cable("Cable_Tele_4", abajo, mons[1], "Cable_Tele_1", CODOS[1])
cable("Cable_Tele_3", arriba, mons[0], "Cable_Tele_2", CODOS[0])

if "--save" in sys.argv:
    bpy.ops.wm.save_mainfile(); print("GUARDADO")
