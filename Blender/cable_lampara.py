# Cable colgante desde la lámpara del nicho (BombillaNicho) hasta el enchufe de arriba de la cara -Y de la caja central.
#   Cable_Conector_Lampara (hija de BombillaNicho), Cable_Conector_Caja_Lampara y Cable_Lampara (sin material, como los demás).
# Uso: blender -b Capsula.blend --factory-startup --python cable_lampara.py -- [--save]
# Re-ejecutable: lee dónde está la lámpara y solo borra/rehace esos tres objetos.
import bpy, bmesh, sys, math
from mathutils import Vector as V, Matrix
from mathutils.bvhtree import BVHTree

RADIO, LADOS, ANILLOS = 0.0028, 10, 150
MINIMO = 0.24           # en qué parte del recorrido está el punto más bajo (0 lámpara, 1 caja)
CUELGA = 0.068          # cuánto baja el cable por debajo de la clavija de la lámpara (m)
REDONDO = 0.62          # lo llena que es la curva de subida a la lámpara (más alto = panza más plana y codo más cerrado)
INCLINA = 12             # grados que se inclina la clavija de la lámpara desde la vertical hacia la caja
SUBE_FILA = 0.0195      # de la fila de en medio de enchufes a la de arriba
NOMBRES = ("Cable_Lampara", "Cable_Conector_Lampara", "Cable_Conector_Caja_Lampara")

if bpy.context.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
D = bpy.data.objects
for n in NOMBRES:
    if n in D:
        m = D[n].data; D.remove(D[n], do_unlink=True)
        if not m.users: bpy.data.meshes.remove(m)
lam, cen, led, casco = D["BombillaNicho"], D["Cable_Conector_Caja_Tele_3"], D["Cable_Conector_LED_1"], D["Plane.001"]
col = casco.users_collection[0]
def copia(src, nombre):
    o = D.new(nombre, src.data.copy()); o.data.name = nombre; col.objects.link(o); return o

# clavija de la caja: como la de la tele, una fila más arriba
cc = copia(cen, NOMBRES[2]); cc.matrix_world = Matrix.Translation((0, 0, SUBE_FILA)) @ cen.matrix_world
for o in D:
    if o.name.startswith("Cable_Conector_") and o != cc and (o.matrix_world.translation - cc.matrix_world.translation).length < .012:
        raise SystemExit("ERROR: ese enchufe ya lo usa " + o.name)
# clavija de la lámpara: en el botón de la punta de la jaula, inclinada hacia la caja
W = lam.matrix_world; p0 = W.translation.copy(); fuera = (W.to_3x3() @ V((0, 0, 1))).normalized(); esc = W.to_scale().z
d = cc.matrix_world.translation - p0; d = (d - fuera * d.dot(fuera)).normalized()
k = led.matrix_world.to_scale().x * esc      # la clavija crece con la lámpara
cl = copia(led, NOMBRES[1]); g = math.radians(INCLINA); eje = fuera * math.cos(g) + d * math.sin(g); lado = d.cross(fuera).normalized()
punta = p0 + fuera * max(v.co.z for v in lam.data.vertices) * esc
R = Matrix((lado, eje.cross(lado), eje)).transposed().to_4x4()
cl.matrix_world = Matrix.Translation(punta - fuera * .0010 * esc + eje * .008 * k) @ R @ Matrix.Scale(k, 4)
mw = cl.matrix_world.copy(); cl.parent = lam; cl.matrix_parent_inverse = lam.matrix_world.inverted(); cl.matrix_world = mw
bpy.context.view_layer.update()

def extremo(o):         # punta de la clavija (algo por dentro) y su eje
    M = o.matrix_world; z = [v.co.z for v in o.data.vertices]; return M @ V((0, 0, max(z) - .003)), (M.to_3x3() @ V((0, 0, 1))).normalized()
(A, nA), (B, nB) = extremo(cl), extremo(cc)
# parábola (cable colgando) con el mínimo en MINIMO; en las puntas sale por el eje de cada clavija y se une suave
TB = .14; zm = A.z - CUELGA
a = (B.z - zm) / ((1 - MINIMO) ** 2 - .72 * TB * (1 - MINIMO))      # la parábola apunta algo por encima de la clavija: así el codo no hace quiebro
def par(t): p = A.lerp(B, t); p.z = zm + a * (t - MINIMO) ** 2; return p
def dpar(t): p = B - A; p.z = 2 * a * (t - MINIMO); return p
def hermite(p0, m0, p1, m1, u): return p0 * (2 * u ** 3 - 3 * u * u + 1) + m0 * (u ** 3 - 2 * u * u + u) + p1 * (3 * u * u - 2 * u ** 3) + m1 * (u ** 3 - u * u)
TA = MINIMO      # de la lámpara al punto más bajo, un cuarto de óvalo: una sola curva sin ondas
def subida(u):
    q = (A, A + nA * (CUELGA * REDONDO / -nA.z), par(TA) - dpar(TA).normalized() * (par(TA) - A).to_2d().length * REDONDO, par(TA))
    return q[0] * (1 - u) ** 3 + q[1] * 3 * u * (1 - u) ** 2 + q[2] * 3 * u * u * (1 - u) + q[3] * u ** 3
largo = (B - A).length; fino = []
for i in range(1201):
    t = i / 1200
    if t < TA: fino.append(subida(t / TA))
    elif t > 1 - TB: fino.append(hermite(par(1 - TB), dpar(1 - TB) * TB, B, -nB * largo * TB, (t - 1 + TB) / TB))
    else: fino.append(par(t))
s = [0]
for i in range(1200): s.append(s[-1] + (fino[i + 1] - fino[i]).length)
P = []; j = 0
for i in range(ANILLOS):
    q = s[-1] * i / (ANILLOS - 1)
    while j < 1199 and s[j + 1] < q: j += 1
    P.append(fino[j].lerp(fino[j + 1], (q - s[j]) / (s[j + 1] - s[j])))

centro = (A + B) / 2; bm = bmesh.new(); uv = bm.loops.layers.uv.new("UVMap"); an = []; t = nA.copy(); u = t.orthogonal().normalized()
for i, p in enumerate(P):
    t = nA if i == 0 else -nB if i == ANILLOS - 1 else (P[i + 1] - P[i - 1]).normalized()
    u = (u - t * u.dot(t)).normalized(); w = t.cross(u)
    an.append([bm.verts.new(p - centro + (u * math.cos(2 * math.pi * h / LADOS) + w * math.sin(2 * math.pi * h / LADOS)) * RADIO) for h in range(LADOS)])
for i in range(ANILLOS - 1):
    for h in range(LADOS):
        f = bm.faces.new((an[i][h], an[i][(h + 1) % LADOS], an[i + 1][(h + 1) % LADOS], an[i + 1][h])); f.smooth = True
        for l, (x, y) in zip(f.loops, ((h, i), (h + 1, i), (h + 1, i + 1), (h, i + 1))): l[uv].uv = (x / LADOS * .044, s[-1] * y / (ANILLOS - 1) / .4)
bm.faces.new(an[0][::-1]); bm.faces.new(an[-1]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
me = bpy.data.meshes.new(NOMBRES[0]); bm.to_mesh(me); bm.free(); cab = D.new(NOMBRES[0], me); cab.location = centro; col.objects.link(cab)
bpy.context.view_layer.update()

# comprobaciones: separación de la superficie del cable a todo lo demás (sin contar las dos puntas con su clavija)
print("CL largo %.3f m, punto mas bajo %s" % (s[-1], tuple(round(c, 3) for c in min(P, key=lambda p: p.z))))
res = []
for o in D:
    if o.type != "MESH" or o in (cab, cl, cc) or not o.data.polygons: continue
    t = BVHTree.FromPolygons([o.matrix_world @ v.co for v in o.data.vertices], [tuple(q.vertices) for q in o.data.polygons])
    for i, p in enumerate(P):
        h = t.find_nearest(p, .04)
        if h[0] is not None: res.append((round((h[3] - RADIO) * 1000, 1), o.name, i, tuple(round(c, 3) for c in p)))
vistos = set()
for r in sorted(res):
    if r[1] not in vistos: vistos.add(r[1]); print("CL cerca: %5.1f mm de %s (anillo %d, %s)" % r)
if "--save" in sys.argv:
    bpy.ops.wm.save_mainfile(); print("GUARDADO")
