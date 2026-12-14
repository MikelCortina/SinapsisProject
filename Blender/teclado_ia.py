# Teclado para hablar con la IA, en la mesa delante del monitor Cube.002, y el cable del monitor del pasillo (Cube.003).
#   Colección Detalles > 14_Teclado_IA: Teclado > Teclado_Tecla_* (cada tecla es un objeto: se pulsa bajando en su Z local),
#     Cable_Teclado_Izq/_Der hasta los dos enchufes de arriba del frente, con sus clavijas Cable_Conector_Teclado_*.
#   Cable_Extra_1: del soporte del techo a la trasera de Cube.003 (reutiliza la clavija Cable_Conector_Soporte.002).
#   Cable_Suelto_02 cruzaba por donde va el teclado: se aparta a un lado del monitor (solo si todavía cuelga por delante).
# Uso: blender -b Capsula.blend --factory-startup --python teclado_ia.py -- [--solo teclado|monitor] [--save]
import bpy, sys, os, math
from mathutils import Vector as V, Matrix
from mathutils.bvhtree import BVHTree
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
SOLO = ARGS[ARGS.index("--solo") + 1] if "--solo" in ARGS else None
if bpy.context.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
# materiales y clase Pieza: los mismos de detalles_lore.py
_s = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "detalles_lore.py"), encoding="utf-8").read()
D = bpy.data.objects; casco = D["Plane.001"]; C0 = casco.users_collection[0]; ESC = bpy.context.scene.collection; TILE, MM = 0.4, 0.001; COL = None
import bmesh
exec(_s[_s.index("# ---------- materiales"):_s.index("# ---------- dónde está cada pared")])

def borra(o):
    m = o.data; D.remove(o, do_unlink=True)
    if m and not m.users: bpy.data.meshes.remove(m)
def bez(a, b, c, d, n=60): return [a * (1 - u) ** 3 + b * 3 * u * (1 - u) ** 2 + c * 3 * u * u * (1 - u) + d * u ** 3 for u in [k / n for k in range(n + 1)]]
def suave(ps, n=24):
    """curva de Catmull-Rom centrípeta por los puntos"""
    ps = [V(p) for p in ps]; q = [ps[0] * 2 - ps[1]] + ps + [ps[-1] * 2 - ps[-2]]; out = []
    for i in range(1, len(q) - 2):
        a, b, c, d = q[i - 1:i + 3]; t0 = 0; t1 = t0 + (b - a).length ** .5; t2 = t1 + (c - b).length ** .5; t3 = t2 + (d - c).length ** .5
        for k in range(n):
            t = t1 + (t2 - t1) * k / n; A1 = a * ((t1 - t) / (t1 - t0)) + b * ((t - t0) / (t1 - t0)); A2 = b * ((t2 - t) / (t2 - t1)) + c * ((t - t1) / (t2 - t1)); A3 = c * ((t3 - t) / (t3 - t2)) + d * ((t - t2) / (t3 - t2))
            B1 = A1 * ((t2 - t) / (t2 - t0)) + A2 * ((t - t0) / (t2 - t0)); B2 = A2 * ((t3 - t) / (t3 - t1)) + A3 * ((t - t1) / (t3 - t1)); out.append(B1 * ((t2 - t) / (t2 - t1)) + B2 * ((t - t1) / (t2 - t1)))
    return out + [ps[-1]]
def reparte(ps, n):
    s = [0]
    for a, b in zip(ps, ps[1:]): s.append(s[-1] + (b - a).length)
    out = []; j = 0
    for i in range(n):
        q = s[-1] * i / (n - 1)
        while j < len(ps) - 2 and s[j + 1] < q: j += 1
        out.append(ps[j].lerp(ps[j + 1], (q - s[j]) / ((s[j + 1] - s[j]) or 1)))
    return out
def cable(nombre, ps, r, n, col, material=None, lados=10):
    P = reparte(ps, n); cen = (P[0] + P[-1]) / 2; bm = bmesh.new(); uv = bm.loops.layers.uv.new("UVMap"); an = []; u = (P[1] - P[0]).normalized().orthogonal(); L = sum((b - a).length for a, b in zip(P, P[1:]))
    for i, p in enumerate(P):
        t = (P[min(i + 1, n - 1)] - P[max(i - 1, 0)]).normalized(); u = (u - t * u.dot(t)).normalized(); w = t.cross(u); an.append([bm.verts.new(p - cen + (u * math.cos(2 * math.pi * h / lados) + w * math.sin(2 * math.pi * h / lados)) * r) for h in range(lados)])
    for i in range(n - 1):
        for h in range(lados):
            f = bm.faces.new((an[i][h], an[i][(h + 1) % lados], an[i + 1][(h + 1) % lados], an[i + 1][h])); f.smooth = True
            for l, (a, b) in zip(f.loops, ((h, i), (h + 1, i), (h + 1, i + 1), (h, i + 1))): l[uv].uv = (a / lados * .044, L * b / (n - 1) / .4)
    bm.faces.new(an[0][::-1]); bm.faces.new(an[-1]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(nombre); bm.to_mesh(me); bm.free(); o = D.new(nombre, me); o.location = cen; col.objects.link(o)
    if material: me.materials.append(mat(material))
    return o, P
hechos = []

# ====================================================================== cable del monitor del pasillo
if SOLO in (None, "monitor"):
    tv, ini, fin = D["Cube.003"], D["Cable_Conector_Soporte.001"], D["Cable_Conector_Soporte.002"]; vs = [tv.matrix_world @ v.co for v in tv.data.vertices]
    yb = max(v.y for v in vs); x = (min(v.x for v in vs) + max(v.x for v in vs)) / 2; tras = [v.z for v in vs if v.y > yb - .0005]; k = .7; z = max(tras) - .0135
    print("TI trasera del monitor: y %.4f, z %.4f (cara de %.3f a %.3f)" % (yb, z, min(tras), max(tras)))
    base = min(v.co.z for v in fin.data.vertices); punta = max(v.co.z for v in fin.data.vertices)
    fin.parent = None; w = Matrix.Translation((x, yb - base * k - .0003, z)) @ Matrix(((1, 0, 0), (0, 0, 1), (0, -1, 0))).to_4x4() @ Matrix.Scale(k, 4); fin.parent = tv; fin.matrix_parent_inverse = Matrix(); fin.matrix_world = w
    A = ini.matrix_world @ V((0, 0, punta - .003)); B = V((x, yb + (punta - base) * k - .003, z)); col = D["Cable_Extra_1"].users_collection[0]; borra(D["Cable_Extra_1"])
    # cuelga por su peso: cae nada más salir del techo, hace panza y, pasado el borde de atrás del monitor, baja y entra dando la vuelta
    dx = B.x - A.x; t = V((dx * 2.4, .85, -.53)).normalized(); m = V((A.x + dx * .60, A.y + (B.y - A.y) * .60, A.z - (A.z - B.z) * .60 - .010))
    o, P = cable("Cable_Extra_1", bez(A, A + V((0, .030, 0)), m - t * .125, m, 90) + bez(m, m + t * .105, B + V((0, .036, 0)), B, 90)[1:], .0028, 150, col); hechos.append((o, P, .0028, {ini.name, fin.name}))

# ====================================================================== teclado
if SOLO in (None, "teclado"):
    # 1) el cable suelto que cruzaba por ahí se queda en la mesa, al lado del monitor
    o, cl = D["Cable_Suelto_02"], D["Cable_Suelto_Clavija_02"]; Mo = o.matrix_world; Mi = Mo.inverted(); n = len(o.data.vertices) // 10; R = [[Mo @ o.data.vertices[i * 10 + h].co for h in range(10)] for i in range(n)]; C = [sum(r, V()) / 10 for r in R]
    orden = list(range(1, n)) + [0] if (C[0] - C[-1]).length < (C[0] - C[1]).length else list(range(n))
    if min(c.y for c in C) < -.30:
        k = next(j for j, i in enumerate(orden) if C[i].y < -.145); p0 = C[orden[k]]; t0 = (p0 - C[orden[k - 2]]).normalized(); f, ft = C[orden[-1]], (C[orden[-1]] - C[orden[-3]]).normalized()
        e = V((.109, -.2215, .2579)); te = V((.95, -.31, 0)).normalized(); m = V((.050, -.2005, p0.z)); tm = V((.97, -.24, 0)).normalized()
        nueva = bez(p0, p0 + t0 * .038, m - tm * .024, m, 60) + bez(m, m + tm * .02, V((e.x, e.y, e.z)) - te * .022, e, 60)[1:]; N = reparte(nueva, len(orden) - k); r0 = [q - p0 for q in R[orden[k]]]; u = r0[0].normalized(); rad = r0[0].length; s = 1 if t0.cross(u).dot(r0[2]) > 0 else -1
        for j, p in enumerate(N):
            t = (N[min(j + 1, len(N) - 1)] - N[max(j - 1, 0)]).normalized(); u = (u - t * u.dot(t)).normalized(); w = t.cross(u) * s
            for h in range(10): o.data.vertices[orden[k + j] * 10 + h].co = Mi @ (p + (u * math.cos(2 * math.pi * h / 10) + w * math.sin(2 * math.pi * h / 10)) * rad)
        o.data.update(); q = ft.rotation_difference(te).to_matrix().to_4x4(); cl.matrix_world = Matrix.Translation(e) @ q @ Matrix.Translation(-f) @ cl.matrix_world; bpy.context.view_layer.update()
        zc = min((cl.matrix_world @ v.co).z for v in cl.data.vertices); print("TI Cable_Suelto_02 apartado desde el anillo", k, "- clavija a z %.4f" % zc); hechos.append((o, N[4:], rad, {cl.name}))
    # 2) colección propia
    raiz = bpy.data.collections.get("Detalles") or bpy.data.collections.new("Detalles")
    if raiz.name not in ESC.children: ESC.children.link(raiz)
    COL = bpy.data.collections.get("14_Teclado_IA") or bpy.data.collections.new("14_Teclado_IA")
    if COL.name not in raiz.children: raiz.children.link(COL)
    for o in list(COL.objects): borra(o)
    # 3) carcasa en cuña (mm; X derecha, Y hacia el monitor, Z arriba). Las teclas van sobre el plano inclinado
    W, F, ZF, ZB = 124, 48, 5.5, 13; inc = math.degrees(math.atan((ZB - ZF) / F)); y0, yf = -.3095, -.3377; mesa = casco.matrix_world.translation.z
    T0 = BVHTree.FromPolygons([casco.matrix_world @ v.co for v in casco.data.vertices], [tuple(q.vertices) for q in casco.data.polygons]); mesa = T0.ray_cast(V((.05, y0, .30)), V((0, 0, -1)))[0].z; M = Matrix.Translation((0, y0, mesa))
    p = Pieza("Teclado"); per = lambda e: [(-F / 2 + e, 1 - e * .4), (-F / 2 + e, ZF - 1.2), (-F / 2 + 1 + e, ZF - e), (F / 2 - 1.2 - e, ZB - e), (F / 2 - e, ZB - 1.4), (F / 2 - e, 1 - e * .4)]
    p.serie([[V((a, y, z)) for y, z in per(e)] for a, e in ((-W / 2, .9), (-W / 2 + .9, 0), (W / 2 - .9, 0), (W / 2, .9))], PLA)
    for a in (-50, 50):
        for b in (-18, 18): p.torno([(3, 0), (3, 1.4)], NEG, a, b, 10)        # patas de goma
    G = Matrix.Translation((0, 0, (ZF + ZB) / 2)) @ Matrix.Rotation(math.radians(inc), 4, "X")       # plano de arriba
    q = Pieza("_x"); q.caja(0, -2.9, -.3, 116, 39.4, .5, NEG)                # fondo negro entre las teclas, con su marco
    for a, b, w, h in ((0, -23.1, 120, 1.3), (0, 17.5, 120, 1.3), (-59.3, -2.8, 1.4, 41.9), (59.3, -2.8, 1.4, 41.9)): q.caja(a, b, -.4, w, h, 2, PLA, .4)
    q.caja(-40, 21, -.3, 34, 4.2, .6, NEG, .2); q.texto("NEURATEK", -40, 21, .2, 2.5, PAP, 28)
    for i, a in enumerate((34, 43, 52)): q.torno([(1.5, -.2), (1.5, .7), (.9, 1.2)], (VER, LUZ, MAR)[i], a, 21, 12)
    q.bm.transform(G); me = bpy.data.meshes.new("_x"); q.bm.to_mesh(me); q.bm.free(); n0 = len(p.bm.faces); p.bm.from_mesh(me); p.bm.faces.ensure_lookup_table(); idx = [f.material_index for f in me.polygons]; bpy.data.meshes.remove(me)
    for f, i in zip(p.bm.faces[n0:], idx): f.material_index = p._m(q.mats[i])
    for s in (-1, 1): p.tubo([(s * (W / 2 - 1), 6, 5.2), (s * (W / 2 + 2), 6, 5.2), (s * (W / 2 + 2.2), 6, 5.2), (s * (W / 2 + 7), 6, 5.2)], [3, 3, 2.6, 2.1], NEG, 12)        # salida de los cables
    tec = p.crea(M); U, PASO = 8.15, 7.7
    FILAS = [[("º", 1)] + [(c, 1) for c in "1234567890'"] + [("BORRAR", 2)], [("TAB", 1.5)] + [(c, 1) for c in "QWERTYUIOP"] + [("+", 1), ("Ç", 1.5)], [("BLOQ", 1.75)] + [(c, 1) for c in "ASDFGHJKLÑ"] + [("INTRO", 2.25)],
             [("MAYÚS", 2.25)] + [(c, 1) for c in "ZXCVBNM,.-"] + [("MAYÚS", 1.75)], [("CTRL", 1.5), ("ALT", 1.5), ("", 7), ("ALT", 1.5), ("IA", 2.5)]]
    NOM = {"º": "Grado", "'": "Apostrofo", "+": "Mas", "Ç": "Cedilla", "Ñ": "Enie", ",": "Coma", ".": "Punto", "-": "Guion", "": "Espacio", "MAYÚS": "Mayus"}; vistos = {}
    for f, fila in enumerate(FILAS):
        x = -7 * U; y = 12.5 - PASO * f
        for t, u in fila:
            n = NOM.get(t, t.capitalize() if len(t) > 2 else t); vistos[n] = vistos.get(n, 0) + 1; n += "" if vistos[n] == 1 else "_%d" % vistos[n]
            w, h = u * U - .9, PASO - .9; m = ROJ if t == "IA" else (MAR if len(t) > 1 else PAP); k = Pieza("Teclado_Tecla_" + n)
            an = lambda e, z, d=0: [V((a * (w / 2 - e), b * (h / 2 - e) + d, z)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            k.serie([an(0, 0), an(.1, 1.2), an(1, 3.6, .25), an(1.35, 3.8, .25)], m)
            if t: k.texto(t, 0, .25, 3.7, 3.1 if len(t) == 1 else (2.6 if t == "IA" else 1.9), PAP if t == "IA" else NEG, None if len(t) == 1 else w - 3.6)
            k.crea(padre=tec, pos=G @ V((x + u * U / 2, y, .5)), rot=(inc, 0, 0)); x += u * U
    # 4) los dos cables, por encima del canto hasta los enchufes de arriba
    src = D["Cable_Conector_Caja_Tele_3"]; punta = max(v.co.z for v in src.data.vertices)
    for s, l in ((-1, "Izq"), (1, "Der")):
        c = D.new("Cable_Conector_Teclado_" + l, src.data.copy()); c.data.name = c.name; c.data.materials.clear(); c.data.materials.append(mat("VPC_Negro")); COL.objects.link(c)
        c.matrix_world = Matrix.Translation((s * .105, yf - .008, .18)) @ src.matrix_world.to_3x3().to_4x4(); bpy.context.view_layer.update(); B = c.matrix_world @ V((0, 0, punta - .002)); r = .0017; zt = mesa + r + .0003
        S0 = M @ (V((s * (W / 2 + 5), 6, 5.2)) * MM); X = lambda x, y, z: V((s * x, y, z))
        pts = [S0, S0 + V((s * .006, 0, -.0004)), X(.0845, -.3052, zt + .0006), X(.0965, -.3155, zt), X(.1045, -.3300, zt), X(.1078, -.3388, zt - .0004), X(.1094, -.3440, mesa - .0065), X(.1104, -.3505, mesa - .024), X(.1094, -.3610, mesa - .047), X(.1070, -.3668, .1875), X(.1054, -.3625, .1806), B]
        o, P = cable("Cable_Teclado_" + l, suave(pts), r, 130, COL, "RAM_Cable"); hechos.append((o, P, r, {tec.name, c.name}))
    print("TI teclado: %d teclas, %d triangulos en total" % (len(tec.children), sum(len(f.vertices) - 2 for o in COL.objects for f in o.data.polygons)))

# ---------- comprobaciones
bpy.context.view_layer.update(); arb = {o.name: BVHTree.FromPolygons([o.matrix_world @ v.co for v in o.data.vertices], [tuple(q.vertices) for q in o.data.polygons]) for o in D if o.type == "MESH" and o.data.polygons}
for o, P, r, ex in hechos:
    res = {}
    for k, t in arb.items():
        if k == o.name or k in ex or k.startswith("Teclado_"): continue
        for i, p in enumerate(P):
            h = t.find_nearest(p, .02)
            if h[0] is not None: res[k] = min(res.get(k, (99, 0)), (round((h[3] - r) * 1000, 1), i))
    print("TI", o.name, "cerca:", sorted((v, k) for k, v in res.items())[:5], "toca:", [k for k, t in arb.items() if k != o.name and k not in ex and arb[o.name].overlap(t)])
for n in ("Teclado", "Cable_Conector_Teclado_Izq", "Cable_Conector_Teclado_Der", "Cable_Conector_Soporte.002", "Cable_Suelto_Clavija_02"):
    if n in arb: print("TI", n, "toca:", [k for k, t in arb.items() if k != n and arb[n].overlap(t)])
if "--save" in sys.argv: bpy.ops.wm.save_mainfile(); print("GUARDADO")
