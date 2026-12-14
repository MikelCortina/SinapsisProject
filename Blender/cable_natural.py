# cable_natural.py
# Cables que bajan de la caja/base de datos del techo (centro de la cápsula) a:
#   - Cable_Panel    -> parte superior de la caja de palancas ("Cube")
#   - Cable_EEG      -> parte superior del marco EEG_Panel (junto al rollo de papel)
#   - Cable_Tele_1/2 -> parte trasera de la tele CRT (abajo, uno a cada lado)
# Cada cable se simula como un cable real (peso + algo de rigidez), sin atravesar
# techo, paredes, mesa ni los otros cables, y lleva un conector en cada extremo.
#
# Uso: Blender -> Scripting -> Open -> este archivo -> Run Script
#      o:  blender -b Capsula.blend --python cable_natural.py -- --save
# Se puede volver a ejecutar: solo rehace los Cable_* y sus conectores.

import bpy, bmesh, sys
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

RADIO = 0.0028          # grosor de los cables
N = 70                  # puntos de simulación por cable
STUB = 0.022            # tramo recto saliendo de cada conector
LARGO_CONECTOR = {}       # por cable, si hay poco hueco
STUB_FINAL = {}
ESCALA_CONECTOR = {}

scn = bpy.context.scene
dg = bpy.context.evaluated_depsgraph_get()

def obj(*nombres):
    for n in nombres:
        o = bpy.data.objects.get(n)
        if o: return o
    return None

def ray(o, d):
    r = scn.ray_cast(dg, o, d.normalized())
    return r if r[0] else None

# --- limpiar lo generado antes ----------------------------------------------
viejo_panel = obj("Cable_Panel", "BézierCurve.002")
pts_panel = None
if viejo_panel and viejo_panel.type == 'CURVE':
    sp = viejo_panel.data.splines[0]
    seq = sp.bezier_points if sp.type == 'BEZIER' else sp.points
    pts_panel = [viejo_panel.matrix_world @ (p.co if sp.type == 'BEZIER' else p.co.xyz) for p in seq]
caja_guardada = tuple(viejo_panel["caja"]) if viejo_panel and "caja" in viejo_panel else None
mats_cable = list(viejo_panel.data.materials) if viejo_panel else []
col = viejo_panel.users_collection[0] if viejo_panel else scn.collection
for o in list(bpy.data.objects):
    if o.name.startswith(("Cable_", "BézierCurve.002")):
        bpy.data.objects.remove(o, do_unlink=True)
for c in list(bpy.data.curves):
    if c.users == 0: bpy.data.curves.remove(c)
for m in list(bpy.data.meshes):
    if m.users == 0 and m.name.startswith("Cable_"): bpy.data.meshes.remove(m)
dg.update()

# --- caja del techo: centro de su cara inferior ------------------------------
panel = obj("Cube")
ref = pts_panel[0] if pts_panel else Vector((0.0, 0.05, 0.72))
if pts_panel and (pts_panel[0] - panel.matrix_world.translation).length < \
        (pts_panel[-1] - panel.matrix_world.translation).length:
    ref = pts_panel[-1]
if caja_guardada:
    ref = Vector(caja_guardada)
r = ray(ref + Vector((0, 0, -0.05)), Vector((0, 0, 1)))
CAJA = r[1].copy()
xs, ys = [], []
for i in range(-30, 31):
    for ax in (0, 1):
        q = CAJA.copy(); q[ax] += i * 0.002; q.z -= 0.05
        h = ray(q, Vector((0, 0, 1)))
        if h and abs(h[1].z - CAJA.z) < 0.003:
            (xs if ax == 0 else ys).append(q[ax])
CAJA.x = (min(xs) + max(xs)) / 2; CAJA.y = (min(ys) + max(ys)) / 2
MEDIA_X = (max(xs) - min(xs)) / 2; MEDIA_Y = (max(ys) - min(ys)) / 2

# altura de la caja (de su cara inferior a la superior, por dentro)
_t = ray(CAJA + Vector((0, 0, 0.001)), Vector((0, 0, 1)))
ALTO = (_t[1].z - CAJA.z) if _t and _t[1].z - CAJA.z < 0.2 else 0.06

def salida_caja(destino, giro=0.0):
    """Punto en la cara LATERAL de la caja (octogonal) que mira hacia el destino."""
    import math
    h = Vector((destino.x - CAJA.x, destino.y - CAJA.y, 0)).normalized()
    ang = round(math.degrees(math.atan2(h.y, h.x)) / 45.0) * 45.0 + giro
    d = Vector((math.cos(math.radians(ang)), math.sin(math.radians(ang)), 0))
    zc = CAJA.z + ALTO * 0.5
    o = Vector((CAJA.x, CAJA.y, zc)) + d * 0.2
    hh = ray(o, -d)
    if hh:
        return hh[1].copy(), hh[2].normalized()
    return Vector((CAJA.x, CAJA.y, CAJA.z)), Vector((0, 0, -1))

# --- extremos en los aparatos -------------------------------------------------
destinos = []   # (nombre, punto, normal, padre, holgura, giro_cara_caja_en_grados)

# caja de palancas: donde ya acababa el cable original
b = pts_panel[-1] if pts_panel else panel.matrix_world.translation
if pts_panel and (pts_panel[0] - panel.matrix_world.translation).length < (b - panel.matrix_world.translation).length:
    b = pts_panel[0]
# tapa superior del panel (la cara más alta que mira hacia arriba)
Mp = panel.matrix_world
tapa = max((f for f in panel.data.polygons if (Mp.to_3x3() @ f.normal).normalized().z > 0.5),
           key=lambda f: (Mp @ f.center).z)
vs = [Mp @ panel.data.vertices[i].co for i in tapa.vertices]
ed = [(vs[i], vs[(i + 1) % len(vs)]) for i in range(len(vs))]
largos = sorted(ed, key=lambda e: -(e[1] - e[0]).length)[:2]
delante, detras = sorted(largos, key=lambda e: e[0].z + e[1].z)   # el delantero está más bajo
def proyectar(e, p):
    a0, a1 = e; t = max(0.0, min(1.0, (p - a0).dot(a1 - a0) / (a1 - a0).length_squared))
    return a0.lerp(a1, t)
# Conector en el CENTRO de la tapa superior, perpendicular a ella (hacia arriba).
# Encima queda la pared inclinada: se mide el hueco y se acortan conector y tramo recto.
nP = (Mp.to_3x3() @ tapa.normal).normalized()
pc = sum(vs, Vector()) / len(vs)
h = ray(pc + nP * 0.01, -nP)
E_panel = h[1].copy() if h and h[4] == panel else pc
hh = ray(E_panel + nP * 0.001, nP)
hueco = (hh[1] - E_panel).length if hh else 1.0
LARGO_CONECTOR["Cable_Panel"] = max(0.008, min(0.016, hueco * 0.35))
STUB_FINAL["Cable_Panel"] = max(0.004, min(STUB, hueco * 0.30))
print("PANEL tapa centro=%s hueco_hasta_pared=%.4f" % (tuple(round(x, 3) for x in E_panel), hueco))
destinos.append(("Cable_Panel", E_panel, nP, panel, 1.10, 0.0))

# marco EEG: centro de su borde superior (en sus ejes locales)
eeg = obj("EEG_Panel")
if eeg:
    vz = [v.co for v in eeg.data.vertices]
    zmax = max(v.z for v in vz)
    top = [v for v in vz if v.z > zmax - 1e-4]
    c = sum(top, Vector()) / len(top)
    n = (eeg.matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized()
    destinos.append(("Cable_EEG", eeg.matrix_world @ c, n, eeg, 1.10, 0.0))

# tele: cara trasera (la achaflanada), abajo, dos cables separados
tele = obj("Tele", "Cube.001")
if tele:
    M = tele.matrix_world
    atras = (M.to_3x3() @ Vector((0, 1, 0))).normalized()   # local +Y = trasera (rotada 180º)
    ctr = M.translation
    # buscar la cara plana trasera: rayos desde atrás hacia la tele
    lado = (M.to_3x3() @ Vector((1, 0, 0))).normalized()
    arriba = Vector((0, 0, 1))
    planos = []
    for k in range(-40, 41):
        o = ctr + atras * 0.3 + arriba * (k * 0.002)
        hh = ray(o, -atras)
        if hh and hh[4] == tele and hh[2].normalized().dot(atras) > 0.98:
            planos.append(hh[1].copy())
    if planos:
        zbaja = min(p.z for p in planos)
        for i, s in enumerate((-1, 1)):
            o = ctr + atras * 0.3 + lado * (s * 0.011) + Vector((0, 0, zbaja + 0.012 - ctr.z))
            hh = ray(o, -atras)
            if hh and hh[4] == tele:
                destinos.append(("Cable_Tele_%d" % (i + 1), hh[1].copy(), hh[2].normalized(),
                                 tele, 1.025, s * 45.0))   # en la caja: cada uno por su cara diagonal

# soporte del techo del compartimento del fondo (+Y): entra en horizontal en el palo
# vertical del soporte, justo bajo su placa, por el lado que mira a la caja.
PISTA_SOPORTE = Vector((0.0, 1.16, 0.56))
hh = ray(Vector((PISTA_SOPORTE.x, PISTA_SOPORTE.y - 0.15, PISTA_SOPORTE.z)), Vector((0, 1, 0)))
if hh and (hh[1] - PISTA_SOPORTE).length < 0.03:
    ESCALA_CONECTOR["Cable_Soporte"] = 0.7      # el palo es estrecho
    LARGO_CONECTOR["Cable_Soporte"] = 0.012
    destinos.append(("Cable_Soporte", hh[1].copy(), Vector((0, -1, 0)), None, 1.05, 0.0))

# --- obstáculos ----------------------------------------------------------------
trees = []
for o in scn.objects:
    if o.type != 'MESH' or not o.visible_get():
        continue
    ev = o.evaluated_get(dg); me = ev.to_mesh()
    bm = bmesh.new(); bm.from_mesh(me); bm.transform(o.matrix_world)
    trees.append(BVHTree.FromBMesh(bm)); bm.free(); ev.to_mesh_clear()
otros = []   # puntos de cables ya simulados

def empujar(p):
    for t in trees:
        loc, nor, _, _ = t.find_nearest(p, RADIO * 2.2)
        if loc is not None:
            d = (p - loc).dot(nor)
            if d < RADIO * 2.0:
                p += nor * (RADIO * 2.0 - d)
    if otros:
        for q, _, dist in kd.find_range(p, RADIO * 2.1):
            if dist > 1e-9:
                p += (p - q) / dist * (RADIO * 2.1 - dist) * 0.5
    return p

def simular(S, nS, E, nE, holgura, stub_e=STUB):
    S2 = S + nS * STUB; E2 = E + nE * stub_e
    L = (E2 - S2).length * holgura; seg = L / (N - 1)
    P = [S2.lerp(E2, i / (N - 1)) for i in range(N)]
    for i in range(N):
        t = i / (N - 1); P[i].z -= 0.10 * 4 * t * (1 - t)
    for i in range(1, N - 1):
        P[i] = empujar(P[i])
    prev = [p.copy() for p in P]
    g = Vector((0, 0, -0.00004))
    for it in range(1500):
        for i in range(1, N - 1):
            v = (P[i] - prev[i]) * 0.97
            prev[i] = P[i].copy(); P[i] += v + g
        for _ in range(12):
            for i in range(N - 1):
                d = P[i + 1] - P[i]; l = d.length or 1e-9
                c = d * ((l - seg) / l * 0.5)
                if i > 0: P[i] += c
                if i + 1 < N - 1: P[i + 1] -= c
            for i in range(1, N - 1):
                P[i] += ((P[i - 1] + P[i + 1]) * 0.5 - P[i]) * 0.08
            P[0] = S2.copy(); P[-1] = E2.copy()
        if it % 3 == 0:
            for i in range(1, N - 1):
                P[i] = empujar(P[i])
    return [S + nS * 0.004] + P + [E + nE * 0.002]

def curva(nombre, camino):
    cu = bpy.data.curves.new(nombre, 'CURVE')
    cu.dimensions = '3D'; cu.bevel_depth = RADIO; cu.bevel_resolution = 3
    cu.resolution_u = 6; cu.use_fill_caps = True
    for m in mats_cable: cu.materials.append(m)
    s = cu.splines.new('BEZIER')
    idx = [0, 1] + list(range(4, len(camino) - 3, 3)) + [len(camino) - 2, len(camino) - 1]
    s.bezier_points.add(len(idx) - 1)
    for bp, k in zip(s.bezier_points, idx):
        bp.co = camino[k]; bp.handle_left_type = bp.handle_right_type = 'AUTO'
    o = bpy.data.objects.new(nombre, cu); col.objects.link(o)
    return o

def conector(nombre, base, normal, padre, largo=0.016, escala=1.0):
    radio = RADIO * 2.4 * escala
    me = bpy.data.meshes.new(nombre); bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=radio, radius2=radio * 0.8, depth=largo)
    r2 = bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=radio * 1.35,
                               radius2=radio * 1.35, depth=largo * 0.25)
    bmesh.ops.translate(bm, verts=r2["verts"], vec=Vector((0, 0, -largo * 0.375)))
    bm.to_mesh(me); bm.free()
    for m in mats_cable: me.materials.append(m)
    o = bpy.data.objects.new(nombre, me); col.objects.link(o)
    o.matrix_world = Matrix.Translation(base + normal * largo * 0.5) @ \
        normal.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    if padre:
        mw = o.matrix_world.copy(); o.parent = padre; o.matrix_world = mw
    return o

for nombre, E, nE, padre, holg, lat in destinos:
    S, nS = salida_caja(E, lat)
    camino = simular(S, nS, E, nE, holg, STUB_FINAL.get(nombre, STUB))
    cv = curva(nombre, camino)
    if nombre == "Cable_Panel":
        cv["caja"] = (CAJA.x, CAJA.y, CAJA.z + 0.01)
    conector(nombre.replace("Cable_", "Cable_Conector_Caja_"), S, nS, None)
    conector(nombre.replace("Cable_", "Cable_Conector_"), E, nE, padre, LARGO_CONECTOR.get(nombre, 0.016),
             ESCALA_CONECTOR.get(nombre, 1.0))
    otros.extend(camino)
    kd = KDTree(len(otros))
    for i, p in enumerate(otros): kd.insert(p, i)
    kd.balance()
    holgura_min = min(min((t.find_nearest(q)[3] for t in trees), default=9) for q in camino[2:-2])
    cortes = sum(1 for a_, b_ in zip(camino, camino[1:]) for t in trees
                 if t.ray_cast(a_, (b_ - a_).normalized(), (b_ - a_).length)[0] is not None)
    print("CHEQUEO %s  distancia_minima_a_paredes=%.4f (radio %.4f)  segmentos_que_atraviesan=%d" % (nombre, holgura_min, RADIO, cortes))
    print("CABLE %s  E=%s  punto_mas_bajo_z=%.3f" % (nombre, tuple(round(x, 3) for x in E),
                                                    min(p.z for p in camino)))

if "--save" in sys.argv:
    bpy.ops.wm.save_mainfile()
    print("GUARDADO")
