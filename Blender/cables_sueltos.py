# cables_sueltos.py
# Un manojo de cables que sale de UN agujero (con su arandela) en la cara inferior
# de la caja/servidor del techo, cuelga y se desparrama por la mesa, acabando
# cada uno suelto con su conector (igual que los del resto del modelo). Ninguno llega al suelo de la cápsula.
# Simulados: peso + algo de rigidez, rozamiento al apoyarse, colisiones con todo,
# entre ellos (por tramos, no solo por puntos) y con las clavijas ya puestas.
#
# Uso: Blender -> Scripting -> Open -> este archivo -> Run Script
#      o:  blender -b Capsula.blend --python cables_sueltos.py -- --save
# Se puede volver a ejecutar: SOLO borra/rehace los Cable_Suelto_* (no toca
# ningún otro cable ni conector). Cambia SEMILLA para otra disposición.

import bpy, bmesh, sys, math, random
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

NUM = 14                    # cuántos cables
SEMILLA = 7
RADIOS = (0.0019, 0.0030)   # grosor variado
LARGOS = (0.52, 0.95)       # largo de cada cable (se acorta solo si llegara al suelo)
Z_SUELO = 0.06              # ningún punto del cable por debajo de esta altura
SEG = 0.0055                # distancia entre puntos de simulación
ITER = 1800
RIGIDEZ = 0.015
DESORDEN = False            # True: se retuercen al salir del agujero; False: caen rectos en manojo
DESORDEN_AMP = (0.004, 0.016)  # al salir del agujero cada cable se aparta de su sitio hasta esto (m) y vuelve
DESORDEN_LARGO = (0.05, 0.12)  # largo de ese tramo revuelto bajo el agujero
MEMORIA = 0.25              # cuánto recuerda el cable esa curva de salida (rigidez de forma, cerca del agujero)
PREFIJO = "Cable_Suelto_"

rnd = random.Random(SEMILLA)
rnd_d = random.Random(SEMILLA + 1000)   # azar solo para el desorden de salida
scn = bpy.context.scene
dg = bpy.context.evaluated_depsgraph_get()

def ray(o, d):
    r = scn.ray_cast(dg, o, d.normalized())
    return r if r[0] else None

# --- limpiar solo lo nuestro ----------------------------------------------------
for o in list(bpy.data.objects):
    if o.name.startswith(PREFIJO):
        bpy.data.objects.remove(o, do_unlink=True)
for c in list(bpy.data.curves):
    if c.users == 0 and c.name.startswith(PREFIJO): bpy.data.curves.remove(c)
for m in list(bpy.data.meshes):
    if m.users == 0 and m.name.startswith(PREFIJO): bpy.data.meshes.remove(m)
dg.update()

ref = next((o for o in scn.objects if o.name.startswith("Cable_") and o.type in ('MESH', 'CURVE')
            and o.data.materials and not o.name.startswith("Cable_Conector")), None)
mats = list(ref.data.materials) if ref else []
cref = next((o for o in scn.objects if o.name.startswith("Cable_")), None)
col = cref.users_collection[0] if cref else scn.collection

# --- cara inferior de la caja del techo ---------------------------------------
# eje de la caja = centro de sus 4 clavijas diagonales (sigue a la caja si se mueve, p. ej. centrar_caja.py)
_cs = [bpy.data.objects[n].matrix_world.translation for n in ("Cable_Conector_Caja_EEG", "Cable_Conector_Caja_Panel",
       "Cable_Conector_Caja_Tele_1", "Cable_Conector_Caja_Tele_2")]
_e = sum(_cs, Vector()) / 4
r = ray(Vector((_e.x, _e.y, 0.6)), Vector((0, 0, 1)))
CAJA = r[1].copy()
xs, ys = [], []
for i in range(-30, 31):
    for ax in (0, 1):
        q = CAJA.copy(); q[ax] += i * 0.002; q.z -= 0.05
        h = ray(q, Vector((0, 0, 1)))
        if h and abs(h[1].z - CAJA.z) < 0.003:
            (xs if ax == 0 else ys).append(q[ax])
CAJA.x, CAJA.y = _e.x, _e.y   # centro = eje de la caja (el barrido se confundía con la clavija baja de Tele_4)
# altura de la cara inferior = vértice más bajo de la caja junto al eje (la cara puede tener el hueco abierto en el
# centro, y entonces el rayo subía por él hasta el techo)
_pl = bpy.data.objects["Plane.001"]; _M = _pl.matrix_world
CAJA.z = min(w.z for w in (_M @ v.co for v in _pl.data.vertices)
             if w.z > 0.6 and (w.to_2d() - _e.to_2d()).length < 0.035)
print("CAJA cara inferior", tuple(round(v, 3) for v in CAJA))

# --- obstáculos: todo en un solo árbol (sin lo nuestro) ------------------------
verts, polys = [], []
for o in scn.objects:
    if o.type not in ('MESH', 'CURVE') or not o.visible_get():
        continue
    ev = o.evaluated_get(dg)
    try: me = ev.to_mesh()
    except RuntimeError: continue
    if me is None: continue
    base = len(verts); M = o.matrix_world
    verts.extend(M @ v.co for v in me.vertices)
    polys.extend([base + i for i in p.vertices] for p in me.polygons)
    ev.to_mesh_clear()
tree = BVHTree.FromPolygons(verts, polys)

# --- agujero: los cables salen apretados en panal --------------------------------
radios = [rnd.uniform(*RADIOS) for _ in range(NUM)]
paso = RADIOS[1] * 2 + 0.0004
celdas = []
for a in range(-4, 5):
    for b in range(-4, 5):
        p = Vector((a + b * 0.5, b * math.sqrt(3) / 2, 0)) * paso
        celdas.append(p)
celdas.sort(key=lambda p: (p.length, math.atan2(p.y, p.x)))
salidas = [Vector((CAJA.x + c.x, CAJA.y + c.y, CAJA.z)) for c in celdas[:NUM]]
R_AGUJERO = max((s - CAJA).length for s in salidas) + RADIOS[1] + 0.0015

# los más largos salen del centro del manojo -> se reparten mejor
largos = sorted((rnd.uniform(*LARGOS) for _ in range(NUM)), reverse=True)

otros = []          # (punto, radio) de cables/clavijas ya puestos (densificados)
kd_otros = None

def rehacer_kd():
    global kd_otros
    kd_otros = KDTree(len(otros))
    for i, (p, _) in enumerate(otros): kd_otros.insert(p, i)
    kd_otros.balance()

def contra_entorno(p, rad, antes):
    apoyo = False
    d = p - antes; l = d.length
    if l > 1e-9:
        loc, nor, _, _ = tree.ray_cast(antes, d / l, l + rad)
        if loc is not None:
            n = nor if (antes - loc).dot(nor) >= 0 else -nor
            t = (p - loc) - n * (p - loc).dot(n)
            p[:] = loc + t + n * rad * 1.05
            if n.z > 0.4: apoyo = True
    for _ in range(2):
        loc, nor, _, _ = tree.find_nearest(p, rad * 2.5)
        if loc is None: break
        n = nor if (antes - loc).dot(nor) >= 0 else -nor
        dd = (p - loc).dot(n)
        if dd < rad * 1.05:
            p += n * (rad * 1.05 - dd)
            if n.z > 0.4: apoyo = True
        else: break
    return apoyo

def contra_otros(q, rad):
    """Corrección para sacar el punto q de los cables ya puestos (o None)."""
    if not kd_otros: return None
    c = Vector(); hay = False
    for p, k, dist in kd_otros.find_range(q, rad + RADIOS[1] * 1.6 + 0.0005):
        lim = rad + otros[k][1] + 0.0003
        if 1e-9 < dist < lim:
            c += (q - p) / dist * (lim - dist); hay = True
    return c if hay else None

def simular(S, rad, largo, ang):
    N = max(20, int(largo / SEG) + 1)
    seg = largo / (N - 1)
    dirh = Vector((math.cos(ang), math.sin(ang), 0))
    abajo = Vector((0, 0, -1))
    P = [S + Vector((0, 0, 0.012)), S + Vector((0, 0, -0.004))]   # nace dentro de la caja
    fase = rnd.uniform(0, 6.28); amp = rnd.uniform(0.2, 0.6)
    # salida desordenada: se tuerce hacia un rumbo al azar (no el de la mesa) y gira un poco mientras baja
    # (azar aparte, rnd_d: el resto del reparto sale igual que sin desorden)
    # se aparta de su sitio en el manojo, gira alrededor y vuelve a él: se retuerce y cruza solo junto al
    # agujero, y después cae en manojo como siempre
    phi = rnd_d.uniform(0, 2 * math.pi); amp = rnd_d.uniform(*DESORDEN_AMP); giro = rnd_d.uniform(-4.0, 4.0)
    Lx = rnd_d.uniform(*DESORDEN_LARGO); base = P[-1].copy(); s_ = seg
    while DESORDEN and s_ < Lx and len(P) < N - 10:
        t = s_ / Lx; a = phi + giro * t; r_ = amp * math.sin(math.pi * t)
        P.append(base + Vector((r_ * math.cos(a), r_ * math.sin(a), -s_)))
        s_ += seg
    K = len(P); T = [p.copy() for p in P]
    cayendo = True; u = 0.0
    while len(P) < N:
        q = P[-1]
        h = tree.ray_cast(q, abajo, 2.0)
        suelo = h[0].z if h[0] is not None else q.z - 1
        if cayendo and q.z - suelo > rad * 2 + seg:
            P.append(q + abajo * seg); continue
        cayendo = False; u += seg
        dh = Matrix.Rotation(amp * math.sin(u * 7 + fase), 3, 'Z') @ dirh
        for _ in range(8):
            if tree.ray_cast(q, dh, seg + 0.02)[0] is None: break
            dh = Matrix.Rotation(0.8, 3, 'Z') @ dh
        nq = q + dh * seg
        nq.z = suelo + rad * 1.5 + 0.004      # un poco por encima: se posa al simular
        h2 = tree.ray_cast(nq + Vector((0, 0, 0.01)), abajo, 2.0)
        if h2[0] is not None and h2[0].z < suelo - 0.03:
            cayendo = True; nq.z = q.z
        P.append(nq)
    fijos = 2
    A0 = P[0].copy(); A1 = P[1].copy()
    seguro = [p.copy() for p in P]
    prev = [p.copy() for p in P]
    g = Vector((0, 0, -0.00004))
    apoyos = [False] * N
    salto = int(math.ceil(rad * 2.2 / seg)) + 2
    for it in range(ITER):
        for i in range(fijos, N):
            v = (P[i] - prev[i]) * 0.97
            if apoyos[i]: v *= 0.3
            prev[i] = P[i].copy(); P[i] += v + g
        for _ in range(8):
            for i in range(N - 1):
                d = P[i + 1] - P[i]; l = d.length or 1e-9
                c = d * ((l - seg) / l * 0.5)
                if i >= fijos: P[i] += c
                else: c *= 2
                P[i + 1] -= c
            P[0] = A0.copy(); P[1] = A1.copy()
        for i in range(fijos, N - 1):
            P[i] += ((P[i - 1] + P[i + 1]) * 0.5 - P[i]) * RIGIDEZ
        mem = MEMORIA
        for i in range(fijos, K):              # memoria de la curva de salida (fuerte junto al agujero)
            P[i] += (T[i] - P[i]) * mem * (1 - (i - fijos) / max(1, K - fijos))
        apoyos = [False] * N
        # otros cables: en cada punto y en la mitad de cada tramo
        if kd_otros:
            for i in range(fijos, N):
                c = contra_otros(P[i], rad)
                if c is not None: P[i] += c; apoyos[i] = True
            for i in range(fijos - 1, N - 1):
                c = contra_otros((P[i] + P[i + 1]) * 0.5, rad)
                if c is not None:
                    if i >= fijos: P[i] += c
                    P[i + 1] += c
        if it % 4 == 0:   # que no se atraviese a sí mismo
            kd = KDTree(N)
            for i, p in enumerate(P): kd.insert(p, i)
            kd.balance()
            for i in range(fijos, N):
                for q, j, dist in kd.find_range(P[i], rad * 2.1):
                    if abs(i - j) > salto and dist > 1e-9:
                        P[i] += (P[i] - q) / dist * (rad * 2.1 - dist) * 0.5
        for i in range(fijos, N):
            if contra_entorno(P[i], rad, seguro[i]): apoyos[i] = True
            seguro[i] = P[i].copy()
        if kd_otros and it >= ITER * 0.9:      # al final, lo último es separarse de los otros cables
            for i in range(fijos, N):
                c = contra_otros(P[i], rad)
                if c is not None: P[i] += c
            for i in range(fijos - 1, N - 1):
                c = contra_otros((P[i] + P[i + 1]) * 0.5, rad)
                if c is not None:
                    if i >= fijos: P[i] += c
                    P[i + 1] += c
    # remate: separar de los otros cables (puntos y cuartos de cada tramo) hasta que no quede ningún cruce
    if kd_otros:
        for _ in range(60):
            hubo = False
            for i in range(fijos, N):
                c = contra_otros(P[i], rad)
                if c is not None: P[i] += c * 1.05; hubo = True
            for i in range(fijos - 1, N - 1):
                for f in (0.25, 0.5, 0.75):
                    c = contra_otros(P[i].lerp(P[i + 1], f), rad)
                    if c is not None:
                        if i >= fijos: P[i] += c * (1 - f) * 1.05
                        P[i + 1] += c * f * 1.05; hubo = True
            if not hubo: break
    return P, apoyos

def densificar(P, rad, sub=4):
    out = []
    for a, b in zip(P, P[1:]):
        for k in range(sub):
            out.append((a.lerp(b, k / sub), rad))
    out.append((P[-1].copy(), rad))
    return out

def curva(nombre, camino, rad):
    cu = bpy.data.curves.new(nombre, 'CURVE')
    cu.dimensions = '3D'; cu.bevel_depth = rad; cu.bevel_resolution = 3
    cu.resolution_u = 4; cu.use_fill_caps = True
    for m in mats: cu.materials.append(m)
    s = cu.splines.new('BEZIER')
    idx = list(range(0, len(camino) - 1, 2)) + [len(camino) - 1]
    s.bezier_points.add(len(idx) - 1)
    for bp, k in zip(s.bezier_points, idx):
        bp.co = camino[k]; bp.handle_left_type = bp.handle_right_type = 'AUTO'
    o = bpy.data.objects.new(nombre, cu); col.objects.link(o)
    return o

# La cabeza es una COPIA del conector que llevan los demás cables del modelo
# (Cable_Conector_*), escalada al grosor de cada cable. Su eje local Z sale de la
# superficie: base ancha (collar) abajo, cuello estrecho arriba por donde entra el cable.
RADIO_REF = 0.0028      # grosor de los cables para los que se hizo ese conector
# patillas (tamaño para un cable de RADIO_REF; iguales que las ranuras de los enchufes)
PATILLA_SEP = 0.0045    # entre centros
PATILLA_ANCHO = 0.0036
PATILLA_GROSOR = 0.0009
PATILLA_LARGO = 0.0075
_ref = next((bpy.data.objects.get(n) for n in ("Cable_Conector_Panel", "Cable_Conector_Tele_1",
             "Cable_Conector_EEG", "Cable_Conector_Caja_Panel") if bpy.data.objects.get(n)), None)
if _ref is None:
    _m = bpy.data.meshes.new(PREFIJO + "Conector_Ref"); _bm = bmesh.new()
    _r = RADIO_REF * 2.4; _l = 0.016
    bmesh.ops.create_cone(_bm, cap_ends=True, segments=12, radius1=_r, radius2=_r * 0.8, depth=_l)
    _c = bmesh.ops.create_cone(_bm, cap_ends=True, segments=12, radius1=_r * 1.35, radius2=_r * 1.35, depth=_l * 0.25)
    bmesh.ops.translate(_bm, verts=_c["verts"], vec=Vector((0, 0, -_l * 0.375)))
    _bm.to_mesh(_m); _bm.free()
    MALLA_REF = _m; ESC_REF = 1.0
else:
    MALLA_REF = _ref.data; ESC_REF = _ref.matrix_world.to_scale().z
print("CLAVIJA copia de", _ref.name if _ref else "(conector generado)")
_zs = [v.co.z for v in MALLA_REF.vertices]
Z0, Z1 = min(_zs), max(_zs)
R0 = max(math.hypot(v.co.x, v.co.y) for v in MALLA_REF.vertices)

def medidas_clavija(rad):
    k = ESC_REF * rad / RADIO_REF
    return R0 * k, (Z1 - Z0) * k

def clavija(nombre, punta, d, rad):
    """Conector suelto en la punta del cable: el cable entra por el cuello y el
    collar queda en el extremo libre (dirección d)."""
    k = ESC_REF * rad / RADIO_REF
    R, L = medidas_clavija(rad)
    me = MALLA_REF.copy(); me.name = nombre
    me.materials.clear()
    for m in mats: me.materials.append(m)
    # patillas planas saliendo del collar (medidas = ranuras de enchufes_caja.py)
    bm = bmesh.new(); bm.from_mesh(me)
    e = 1.0 / ESC_REF
    for sx in (-1, 1):
        c = bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, verts=c["verts"], vec=Vector((PATILLA_GROSOR, PATILLA_ANCHO, PATILLA_LARGO + 0.001)) * e)
        bmesh.ops.translate(bm, verts=c["verts"],
                            vec=Vector((sx * PATILLA_SEP * 0.5 * e, 0, Z0 - (PATILLA_LARGO - 0.001) * 0.5 * e)))
    bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(nombre, me); col.objects.link(o)
    z = -d                                     # Z local apunta de vuelta hacia el cable
    origen = punta + d * (Z1 * k - L * 0.25)   # el cable se mete 1/4 en el cuello
    y = z.cross(Vector((0, 0, 1)))             # patillas planas y una encima de otra
    if y.length < 1e-3: y = z.cross(Vector((1, 0, 0)))
    y.normalize(); x = y.cross(z).normalized()
    rot = Matrix((x, y, z)).transposed().to_4x4()
    o.matrix_world = Matrix.Translation(origen) @ rot @ Matrix.Scale(k, 4)
    return o

def arandela():
    """Arandela + fondo oscuro del agujero en la cara inferior de la caja."""
    me = bpy.data.meshes.new(PREFIJO + "Agujero"); bm = bmesh.new()
    n = 32; Ri = R_AGUJERO; Re = R_AGUJERO + 0.0035; h = 0.004
    def anillo(r_, z_):
        return [bm.verts.new((math.cos(2 * math.pi * k / n) * r_, math.sin(2 * math.pi * k / n) * r_, z_))
                for k in range(n)]
    ia, ib = anillo(Ri, 0.0005), anillo(Ri, -h)
    ea, eb = anillo(Re, 0.0005), anillo(Re * 0.93 + Ri * 0.07, -h)
    for k in range(n):
        k2 = (k + 1) % n
        bm.faces.new((ia[k], ia[k2], ib[k2], ib[k]))     # pared interior
        bm.faces.new((eb[k], eb[k2], ea[k2], ea[k]))     # pared exterior
        bm.faces.new((ib[k], ib[k2], eb[k2], eb[k]))     # canto de abajo
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    for m in mats: me.materials.append(m)
    o = bpy.data.objects.new(me.name, me); col.objects.link(o)
    o.location = CAJA
    # fondo negro (justo por debajo de la cara, dentro de la arandela)
    mf = bpy.data.meshes.new(PREFIJO + "Agujero_Fondo"); bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, segments=n, radius=Ri * 0.999)
    bm.to_mesh(mf); bm.free()
    negro = bpy.data.materials.get("Agujero_Negro") or bpy.data.materials.new("Agujero_Negro")
    negro.diffuse_color = (0.01, 0.01, 0.01, 1)
    if negro.use_nodes and negro.node_tree.nodes.get("Principled BSDF"):
        negro.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.005, 0.005, 0.005, 1)
    mf.materials.append(negro)
    f = bpy.data.objects.new(mf.name, mf); col.objects.link(f)
    f.location = CAJA + Vector((0, 0, -0.0003))
    f.parent = o; f.matrix_world = Matrix.Translation(CAJA + Vector((0, 0, -0.0003)))

arandela()

caminos = []
orden = list(range(NUM))
for n_, k in enumerate(orden, 1):
    S = salidas[k]; rad = radios[k]; largo = largos[k]
    ang = (n_ * 2.39996) + rnd.uniform(-0.3, 0.3)       # repartidos alrededor
    for intento in range(5):
        P, apoyos = simular(S, rad, largo, ang)
        zmin = min(p.z for p in P)
        if zmin >= Z_SUELO: break
        # largo que sobra: lo que hay por debajo de Z_SUELO + margen
        seg = largo / (len(P) - 1)
        sobra = sum(1 for p in P if p.z < Z_SUELO + 0.02) * seg
        largo = max(0.3, largo - sobra - 0.04)
    nombre = "%s%02d" % (PREFIJO, n_)
    # clavija: si la punta está apoyada, la clavija queda tumbada y la punta del
    # cable sube un poco para entrar en ella; si cuelga, sigue la dirección del cable
    d = (P[-1] - P[-4]).normalized()
    R, L = medidas_clavija(rad)
    if apoyos[-1] or apoyos[-2]:
        dh = Vector((d.x, d.y, 0))
        d = dh.normalized() if dh.length > 1e-4 else Vector((1, 0, 0))
        h = tree.ray_cast(P[-1] + Vector((0, 0, 0.02)), Vector((0, 0, -1)), 0.1)
        zs = (h[0].z if h[0] is not None else P[-1].z - rad) + R + 0.0003
        sube = zs - P[-1].z
        for j in range(1, 5):
            P[-j] = P[-j] + Vector((0, 0, sube * (1 - (j - 1) / 4)))
    base = P[-1]
    curva(nombre, P, rad)
    clavija("%sClavija_%02d" % (PREFIJO, n_), base, d, rad)
    caminos.append((densificar(P[2:], rad), rad))
    otros.extend(densificar(P[2:], rad))
    otros.extend((base + d * (L * t), R) for t in (0.0, 0.25, 0.5, 0.75))
    rehacer_kd()
    print("CABLE %s radio=%.4f largo=%.2f punta=%s z_min=%.3f" % (
        nombre, rad, largo, tuple(round(v, 3) for v in P[-1]), min(p.z for p in P)))

# chequeo: distancia mínima entre ejes de cables distintos (debe ser >= suma de radios)
peor = 9
for i, (pa, ra) in enumerate(caminos):
    for pb, rb in caminos[i + 1:]:
        kd = KDTree(len(pb))
        for j, (q, _) in enumerate(pb): kd.insert(q, j)
        kd.balance()
        for p, _ in pa:
            hq = kd.find(p)[2] - ra - rb
            if hq < peor: peor, donde = hq, p.copy()
print("CHEQUEO hueco minimo entre cables = %.4f m (negativo = se tocan/meten) en %s" % (peor, tuple(round(v, 3) for v in donde)))

if "--save" in sys.argv:
    bpy.ops.wm.save_mainfile()
    print("GUARDADO")
