# mover_conector_panel.py
# El conector del cable de la caja de palancas (Cable_Conector_Panel) estaba
# pegado a la pared inclinada de detrás: la pared lo atravesaba, y también la
# punta del cable. Esto:
#   1) devuelve Cable_Panel a su forma de antes de arreglar_cable_panel.py
#      (copia las posiciones de sus vértices de la copia de seguridad), y
#   2) desplaza conector y punta del cable hacia dentro (alejándose de la pared,
#      sobre la tapa de la caja) lo justo para que no se toquen; el cable se
#      va desplazando poco a poco en sus últimos centímetros.
#
# Uso: blender -b Capsula.blend --python mover_conector_panel.py -- --save

import bpy, sys, math, os
from mathutils import Vector, Matrix

RESPALDO = r"C:\Users\mkmik\Documents\Capsula_backup_antes_cable_panel.blend"
CABLE, CONECTOR, CAJA = "Cable_Panel", "Cable_Conector_Panel", "Cube"
HOLGURA = 0.0025          # separación que queremos entre conector/cable y la pared
TRAMO = 0.12              # metros de cable (desde la punta) que acompañan al movimiento

scn = bpy.context.scene
cab = bpy.data.objects[CABLE]; con = bpy.data.objects[CONECTOR]; caja = bpy.data.objects[CAJA]
casco = bpy.data.objects["Plane.001"]

# --- 1) forma de antes del cable ---------------------------------------------------
if os.path.exists(RESPALDO):
    with bpy.data.libraries.load(RESPALDO, link=False) as (src, dst):
        dst.meshes = [cab.data.name]
    viejo = dst.meshes[0]
    if viejo and len(viejo.vertices) == len(cab.data.vertices):
        for a, b in zip(cab.data.vertices, viejo.vertices): a.co = b.co.copy()
        cab.data.update(); print("CABLE restaurado de", os.path.basename(RESPALDO))
    else:
        print("AVISO: no se pudo restaurar el cable (malla distinta)")
    if viejo: bpy.data.meshes.remove(viejo)
dg = bpy.context.evaluated_depsgraph_get(); dg.update()

def hit_casco(o, d, dist):
    p = o.copy(); rem = dist
    while rem > 0:
        r = scn.ray_cast(dg, p, d, distance=rem)
        if not r[0]: return None
        if r[4] == casco: return (r[1] - o).length, r[2]
        paso = (r[1] - p).length + 1e-5; p = r[1] + d * 1e-5; rem -= paso
    return None

def dentro_pared(centro, puntos):
    return sum(1 for w in puntos if (w - centro).length > 1e-7 and
               hit_casco(centro, (w - centro).normalized(), (w - centro).length))

def pared_cercana(c):
    best = None
    for i in range(600):
        z = 1 - 2 * (i + 0.5) / 600; r = math.sqrt(1 - z * z); t = i * 2.39996
        d = Vector((r * math.cos(t), r * math.sin(t), z)); h = hit_casco(c, d, 0.2)
        if h and (best is None or h[0] < best[0]): best = (h[0], d, h[1])
    return best

CM = con.matrix_world.copy()
ax = (CM.to_3x3() @ Vector((0, 0, 1))).normalized()       # normal de la tapa
centro = CM @ Vector((0, 0, 0))
rmax = max(math.hypot(v.co.x, v.co.y) for v in con.data.vertices) * CM.to_scale().x
dist, dirp, npared = pared_cercana(centro)
npared = npared if npared.dot(-dirp) > 0 else -npared      # normal hacia la habitación
mover = (npared - ax * npared.dot(ax)).normalized()         # deslizar sobre la tapa
falta = rmax + HOLGURA - dist
s = max(0.0, falta / max(mover.dot(npared), 0.2))
delta = mover * s
print("CONECTOR: pared a %.4f del centro, radio %.4f -> se mueve %.4f m hacia %s" %
      (dist, rmax, s, tuple(round(x, 3) for x in mover)))

# --- 2) mover conector ---------------------------------------------------------------
con.matrix_world = Matrix.Translation(delta) @ CM
# ¿sigue entero sobre la tapa? (cada vértice de la base tiene la caja debajo)
dg.update()
CM2 = con.matrix_world
zs = [v.co.z for v in con.data.vertices]; zb = min(zs)
from mathutils.geometry import intersect_ray_tri
Mp = caja.matrix_world
tapa = max((f for f in caja.data.polygons if (Mp.to_3x3() @ f.normal).normalized().z > 0.5),
           key=lambda f: (Mp @ f.center).z)
tv = [Mp @ caja.data.vertices[i].co for i in tapa.vertices]
fuera = 0
for v in con.data.vertices:
    if abs(v.co.z - zb) < 1e-6:
        w = CM2 @ v.co
        dentro = any(intersect_ray_tri(tv[0], tv[k], tv[k + 1], -ax, w + ax * 0.01, True) or
                     intersect_ray_tri(tv[0], tv[k], tv[k + 1], ax, w - ax * 0.01, True)
                     for k in range(1, len(tv) - 1))
        if not dentro: fuera += 1
print("CONECTOR base fuera de la tapa: %d vértices" % fuera)

# --- 3) arrastrar la punta del cable -------------------------------------------------
M = cab.matrix_world; Mi = M.inverted()
K = 10
vs = [M @ v.co for v in cab.data.vertices]
n = len(vs) // K
C = [sum(vs[i * K:i * K + K], Vector()) / K for i in range(n)]
camino = list(range(1, n))
if (C[camino[0]] - centro).length < (C[camino[-1]] - centro).length: camino.reverse()
acum = [0.0]
for a, b in zip(reversed(camino[:-1]), reversed(camino[1:])):
    acum.append(acum[-1] + (C[a] - C[b]).length)
desde_punta = dict(zip(reversed(camino), acum))
desde_punta[0] = 0.0
dl = Mi.to_3x3() @ delta
for ri in range(n):
    s_ = desde_punta.get(ri, 9)
    if s_ >= TRAMO: continue
    t = 1 - s_ / TRAMO; w = t * t * (3 - 2 * t)               # suave
    for k in range(ri * K, ri * K + K):
        cab.data.vertices[k].co += dl * w
cab.data.update(); dg.update()

# --- comprobación ----------------------------------------------------------------------
vs = [M @ v.co for v in cab.data.vertices]
C = [sum(vs[i * K:i * K + K], Vector()) / K for i in range(n)]
malos = [ri for ri in range(1, n) if dentro_pared(C[ri], vs[ri * K:ri * K + K])]
cc = con.matrix_world @ Vector((0, 0, 0))
mc = dentro_pared(cc, [con.matrix_world @ v.co for v in con.data.vertices])
print("CHEQUEO conector: %d vértices dentro de la pared; cable: anillos dentro de la pared %s; pared a %.4f del centro" %
      (mc, malos, pared_cercana(cc)[0]))

if "--save" in sys.argv:
    bpy.ops.wm.save_mainfile(); print("GUARDADO")
