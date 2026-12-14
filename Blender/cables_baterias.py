# Tres cables colgantes hasta la fila de arriba de enchufes de la caja central:
#   Cable_Bateria_E / _O: desde el canto de cada caja de 380 V (Conductos_Techo_E / _O) a la cara +X / -X de la caja
#   Cable_Grabadora:      desde el canto de arriba del lector de cintas (Cintas) a la cara diagonal +X+Y
# Cada uno: Cable_X, Cable_Conector_X (hija del aparato) y Cable_Conector_Caja_X. Sin material, como los demás cables.
# Uso: blender -b Capsula.blend --factory-startup --python cables_baterias.py -- [--save]
# Si una clavija ya está recta sobre su aparato (menos de 3 grados), se respeta tal cual (puede estar colocada a mano) y solo se rehace el cable.
# Re-ejecutable: lee dónde están los aparatos y solo borra/rehace esos nueve objetos.
import bpy, bmesh, sys, math
from mathutils import Vector as V, Matrix
from mathutils.bvhtree import BVHTree

RADIO, LADOS, ANILLOS, SUBE_FILA = 0.0028, 10, 150, 0.0195
# nombre: aparato, punto del canto (mm, en el sistema del aparato), eje de salida, escala de la clavija, giro desde la cara -Y, comba (m), tramo de salida, tramo de entrada, [fuerza con la que sale recto, 1]
CABLES = {"Bateria_E": ("Conductos_Techo_E", (10, 26, 10), (0, 1, 0), .80, 90, .055, .16, .14),
          "Bateria_O": ("Conductos_Techo_O", (-10, 26, 10), (0, 1, 0), .80, -90, .055, .16, .14),
          "Grabadora": ("Cintas", (0, 72, 14.5), (0, 1, 0), .85, 135, .075, .17, .14, .55)}

if bpy.context.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
D = bpy.data.objects; casco, cen, tele = D["Plane.001"], D["Cable_Conector_Caja_Tele_3"], D["Cable_Conector_Tele_1"]; col = casco.users_collection[0]
MANO = {}
for n, c in CABLES.items():
    o, ap = D.get("Cable_Conector_" + n), D.get(c[0])
    if o and ap and (o.matrix_world.to_3x3() @ V((0, 0, 1))).angle(ap.matrix_world.to_3x3() @ V(c[2])) < math.radians(3): MANO[n] = o.matrix_world.copy(); print("CB respeto la clavija de", n)
for n in CABLES:
    for q in ("Cable_", "Cable_Conector_", "Cable_Conector_Caja_"):
        if q + n in D:
            m = D[q + n].data; D.remove(D[q + n], do_unlink=True)
            if not m.users: bpy.data.meshes.remove(m)
def copia(src, nombre): o = D.new(nombre, src.data.copy()); o.data.name = nombre; col.objects.link(o); return o
def extremo(o): M = o.matrix_world; z = [v.co.z for v in o.data.vertices]; return M @ V((0, 0, max(z) - .003)), (M.to_3x3() @ V((0, 0, 1))).normalized()
def hermite(p0, m0, p1, m1, u): return p0 * (2 * u ** 3 - 3 * u * u + 1) + m0 * (u ** 3 - 2 * u * u + u) + p1 * (3 * u * u - 2 * u ** 3) + m1 * (u ** 3 - u * u)
K = tele.matrix_world.to_scale().x; BASE = min(v.co.z for v in tele.data.vertices) * K; hechos = {}

for n, (ap, pto, eje, esc, giro, comba, TA, TB, *mango) in CABLES.items():
    ap = D.get(ap)
    if not ap: print("AVISO: falta el aparato de", n); continue
    cc = copia(cen, "Cable_Conector_Caja_" + n); cc.matrix_world = Matrix.Rotation(math.radians(giro), 4, "Z") @ Matrix.Translation((0, 0, SUBE_FILA)) @ cen.matrix_world
    for o in D:
        if o.name.startswith("Cable_Conector_") and o != cc and (o.matrix_world.translation - cc.matrix_world.translation).length < .012: raise SystemExit("ERROR: ese enchufe ya lo usa " + o.name)
    W = ap.matrix_world; z = (W.to_3x3() @ V(eje)).normalized(); x = (W.to_3x3() @ V((1, 0, 0))).normalized(); y = z.cross(x).normalized(); x = y.cross(z)
    cl = copia(tele, "Cable_Conector_" + n); cl.parent = ap
    cl.matrix_world = Matrix.Translation(W @ (V(pto) * .001) + z * (-BASE * esc - .0003)) @ Matrix((x, y, z)).transposed().to_4x4() @ Matrix.Scale(K * esc, 4)
    if n in MANO: cl.matrix_world = MANO[n]
    bpy.context.view_layer.update(); (A, nA), (B, nB) = extremo(cl), extremo(cc); largo = (B - A).length
    # catenaria (parábola) entre las dos clavijas; en las puntas sale por el eje de cada una y se une sin quiebros
    par = lambda t: A.lerp(B, t) - V((0, 0, 4 * comba * t * (1 - t)))
    dpar = lambda t: (B - A) - V((0, 0, 4 * comba * (1 - 2 * t)))
    fino = []
    for i in range(1201):
        t = i / 1200
        if t < TA: fino.append(hermite(A, nA * largo * TA * (mango or [1])[0], par(TA), dpar(TA) * TA, t / TA))
        elif t > 1 - TB: fino.append(hermite(par(1 - TB), dpar(1 - TB) * TB, B, -nB * largo * TB, (t - 1 + TB) / TB))
        else: fino.append(par(t))
    s = [0]
    for i in range(1200): s.append(s[-1] + (fino[i + 1] - fino[i]).length)
    P = []; j = 0
    for i in range(ANILLOS):
        q = s[-1] * i / (ANILLOS - 1)
        while j < 1199 and s[j + 1] < q: j += 1
        P.append(fino[j].lerp(fino[j + 1], (q - s[j]) / (s[j + 1] - s[j])))
    centro = (A + B) / 2; bm = bmesh.new(); uv = bm.loops.layers.uv.new("UVMap"); an = []; u = nA.orthogonal().normalized()
    for i, p in enumerate(P):
        t = nA if i == 0 else -nB if i == ANILLOS - 1 else (P[i + 1] - P[i - 1]).normalized(); u = (u - t * u.dot(t)).normalized(); w = t.cross(u)
        an.append([bm.verts.new(p - centro + (u * math.cos(2 * math.pi * h / LADOS) + w * math.sin(2 * math.pi * h / LADOS)) * RADIO) for h in range(LADOS)])
    for i in range(ANILLOS - 1):
        for h in range(LADOS):
            f = bm.faces.new((an[i][h], an[i][(h + 1) % LADOS], an[i + 1][(h + 1) % LADOS], an[i + 1][h])); f.smooth = True
            for l, (a, b) in zip(f.loops, ((h, i), (h + 1, i), (h + 1, i + 1), (h, i + 1))): l[uv].uv = (a / LADOS * .044, s[-1] * b / (ANILLOS - 1) / .4)
    bm.faces.new(an[0][::-1]); bm.faces.new(an[-1]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("Cable_" + n); bm.to_mesh(me); bm.free(); cab = D.new("Cable_" + n, me); cab.location = centro; col.objects.link(cab); hechos[n] = (cab, cl, cc, P, s[-1])

# comprobación: separación de la superficie de cada cable (sin sus clavijas) a todo lo demás
bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
arb = {}
for o in D:
    if o.type == "MESH" and o.data.polygons: e = o.evaluated_get(dg).data; arb[o.name] = BVHTree.FromPolygons([o.matrix_world @ v.co for v in e.vertices], [tuple(q.vertices) for q in e.polygons])
for n, (cab, cl, cc, P, L) in hechos.items():
    print("CB %s: largo %.3f, punto mas bajo %s" % (n, L, tuple(round(c, 3) for c in min(P, key=lambda p: p.z)))); res = {}
    for k, t in arb.items():
        if k in (cab.name, cl.name, cc.name): continue
        for i, p in enumerate(P):
            h = t.find_nearest(p, .025)
            if h[0] is not None: res[k] = min(res.get(k, (99, 0)), (round((h[3] - RADIO) * 1000, 1), i))
    for k, (d, i) in sorted(res.items(), key=lambda r: r[1])[:7]: print("CB    %5.1f mm de %s (anillo %d)" % (d, k, i))
    for q in (cl, cc, cab): c = [k for k, t in arb.items() if k not in (cab.name, cl.name, cc.name) and arb[q.name].overlap(t)]; print("CB    toca", q.name, c)
if "--save" in sys.argv:
    bpy.ops.wm.save_mainfile(); print("GUARDADO")
