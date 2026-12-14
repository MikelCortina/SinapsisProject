# Fondo del pasillo: la mesa corrida se recorta y queda solo a la derecha, con el monitor Cube.003, y a la izquierda va una letrina.
#   La mesa es parte de Plane.001: se corta una vez (si ya está cortada, no la vuelve a tocar) y se le pone el costado que faltaba.
#   Colección Detalles > 15_Letrina: Letrina > Letrina_Asiento (gira en su X, bisagra atrás), Letrina_Palanca (gira en su X) · Letrina_Portarrollos > Letrina_Papel.
# Uso: blender -b Capsula.blend --factory-startup --python letrina.py -- [--save]      y después: teclado_ia.py -- --solo monitor (rehace el cable del monitor)
import bpy, bmesh, sys, os, math
from mathutils import Vector as V, Matrix
from mathutils.bvhtree import BVHTree
if bpy.context.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
_s = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "detalles_lore.py"), encoding="utf-8").read()
D = bpy.data.objects; casco = D["Plane.001"]; ESC = bpy.context.scene.collection; TILE, MM = 0.4, 0.001
exec(_s[_s.index("# ---------- materiales"):_s.index("# ---------- dónde está cada pared")])
XC, ZC, PIE = -.010, .225, .050      # canto izquierdo de la mesa arriba, su altura, y cuánto se abre el costado hasta el suelo (como las paredes)
XL, YL = -.190, 1.385                # centro de la letrina

# ====================================================================== mesa
Mc = casco.matrix_world; Mi = Mc.inverted(); me = casco.data; bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
w = lambda v: Mc @ v.co
def de_mesa(f):
    """tapa, frente y el labio que la une a la pared del fondo"""
    p = [w(v) for v in f.verts]; x0, x1 = min(q.x for q in p), max(q.x for q in p); y0, y1 = min(q.y for q in p), max(q.y for q in p); z0, z1 = min(q.z for q in p), max(q.z for q in p)
    return (y0 > 1.2 and y1 < 1.5125 and z1 < .231 and ((x1 - x0 > .25 and not (z1 < .001)) or (y0 < 1.2385 and y1 > 1.37 and z0 < .001 and x1 - x0 < .06 and abs(f.normal.z) > .3 and abs(f.normal.y) > .5)))
F = [f for f in bm.faces if de_mesa(f)]; print("LE caras de la mesa:", [(f.index, len(f.verts)) for f in F])
if min(w(v).x for f in F for v in f.verts) < -.25:
    A, Bp = V((XC, 1.3, ZC)), V((XC - PIE, 1.3, 0)); n = (A - Bp).cross(V((0, 1, 0))).normalized(); n = -n if n.x > 0 else n
    nl = (Mc.to_3x3().transposed() @ n).normalized(); geo = F + list({e for f in F for e in f.edges}) + list({v for f in F for v in f.verts})
    r = bmesh.ops.bisect_plane(bm, geom=geo, plane_co=Mi @ A, plane_no=nl, dist=1e-6); F2 = [g for g in r["geom"] if isinstance(g, bmesh.types.BMFace)]
    fuera = [f for f in F2 if f.is_valid and (Mc @ f.calc_center_median() - A).dot(n) > 1e-5]; print("LE se quitan", len(fuera), "de", len(F2)); corte = {v for g in r["geom_cut"] if isinstance(g, bmesh.types.BMVert) for v in [g]}
    bmesh.ops.delete(bm, geom=fuera, context="FACES")
    # costado: por los vértices del corte, más los dos de la pared del fondo
    T = BVHTree.FromPolygons([w(v) for v in bm.verts], [[v.index for v in f.verts] for f in (bm.verts.index_update() or bm.faces)])
    xp = lambda z: XC - PIE * (ZC - z) / ZC; c = sorted(corte, key=lambda v: (w(v).y, w(v).z)); print("LE corte:", [tuple(round(a, 4) for a in w(v)) for v in c])
    pie = min(c, key=lambda v: w(v).z); sup = sorted((v for v in c if v is not pie), key=lambda v: w(v).y); atras = [bm.verts.new(Mi @ V((xp(z), y, z))) for y, z in ((1.5345, .2225), (1.4109, 0))]
    f = bm.faces.new([pie] + sup + atras); f.normal_update(); N = (Mc.to_3x3().inverted().transposed() @ f.normal)
    if N.x > 0: f.normal_flip()
    f.material_index = [m.name for m in me.materials].index("Paredes"); uv = bm.loops.layers.uv.active
    for l in f.loops: p = w(l.vert); l[uv].uv = (p.y / TILE, p.z / TILE)
    bm.to_mesh(me); me.update(); print("LE mesa cortada")
else: print("LE la mesa ya estaba cortada")
bm.free()

# ====================================================================== monitor
tv = D["Cube.003"]
if abs(tv.matrix_world.translation.x) < .02: tv.location.x += .170; bpy.context.view_layer.update(); print("LE monitor a la derecha")

# ====================================================================== letrina (mm; X derecha, Y hacia el fondo, Z arriba; origen en el suelo)
raiz = bpy.data.collections["Detalles"]; COL = bpy.data.collections.get("15_Letrina") or bpy.data.collections.new("15_Letrina")
if COL.name not in raiz.children: raiz.children.link(COL)
for o in list(COL.objects):
    m = o.data; D.remove(o, do_unlink=True)
    if m and not m.users: bpy.data.meshes.remove(m)
def ovalo(a, b, y, z, n=40):
    """más apuntado por delante, más cuadrado por detrás"""
    out = []
    for k in range(n):
        t = 2 * math.pi * k / n; c, s = math.cos(t), math.sin(t); e = .80 if s > 0 else 1.0
        out.append(V((a * math.copysign(abs(c) ** e, c), y + b * math.copysign(abs(s) ** e, s), z)))
    return out
pared = lambda z: 1410.9 + z * (1534.5 - 1410.9) / 222.5 - YL * 1000      # la pared del fondo, inclinada
p = Pieza("Letrina")
p.serie([ovalo(41, 50, -29, 0), ovalo(41, 50, -29, 2.4), ovalo(40, 49, -29, 3)], MET)                     # pletina atornillada al suelo
for a, b in ((-34, -58), (34, -58), (-34, 0), (34, 0)): p.torno([(3, 2.5), (3, 5), (2.2, 5.8)], MAR, a, b, 6)
p.serie([ovalo(34, 43, -29, 2), ovalo(31, 40, -29, 10), ovalo(29.5, 39, -28, 40), ovalo(33, 44, -24, 66), ovalo(43, 56, -14, 92), ovalo(52, 67, -5, 112), ovalo(56, 72, -1, 124), ovalo(58, 74, 0, 128), ovalo(58, 74, 0, 132), ovalo(56.6, 72.6, 0, 133.6),
         ovalo(45, 57, -3, 133.6), ovalo(43, 55, -3, 131.5), ovalo(42, 53, -3, 122), ovalo(37, 46, -1, 104), ovalo(27, 33, 3, 86), ovalo(17, 20, 6, 76), ovalo(14, 16, 7, 70), ovalo(13, 15, 7, 58)], MET)
p.serie([ovalo(17.5, 20.5, 6, 76.3), ovalo(17.5, 20.5, 6, 76.8)], NEG)                                      # agua negra
# depósito: cuña entre la taza y la pared inclinada
W, yf, zt = 56, 82, 204
def seccion(x, e): z0 = 112; return [V((x, yf + e, z0 + e)), V((x, yf + e, zt - 3 - e)), V((x, yf + 3 + e, zt - e)), V((x, pared(zt) + .6, zt - e)), V((x, pared(z0) + .6, z0 + e))]
p.serie([seccion(-W, 1.6), seccion(-W + 1.6, 0), seccion(W - 1.6, 0), seccion(W, 1.6)], MET)
p.caja(0, (yf - 3 + pared(zt)) / 2, zt - .5, 2 * W + 5, pared(zt) - yf + 2.4, 4.5, MAR, 1.2)                      # tapa
for s in (-1, 1): p.torno([(2.2, zt + 3.8), (2.2, zt + 5), (1.2, zt + 5.6)], MET, s * 48, yf + 12, 8)
p.tubo([(0, yf + 8, 118), (0, yf + 8, 104), (0, 46, 92)], 8, MAR, 14, 12)                                    # codo del depósito a la taza
G = Matrix.Translation((0, yf, 0)) @ Matrix.Rotation(math.radians(90), 4, "X")                            # plano del frente del depósito
q = Pieza("_x"); q.caja(-19, 181, -.3, 52, 13, 1, NEG, .3); q.texto("RESIDUOS", -19, 181, .6, 6, PAP, 44)
for a in (-42.5, 4.5): q.remache(a, 181, .8, MET, 1)
q.torno([(7, -.3), (7, 1.6), (5, 2.4), (5, 5), (4.4, 5.6)], MAR, 35, 181, 18)                              # casquillo de la palanca
for a in (-50, 50):
    for b in (124, 145, 166): q.remache(a, b, 0, MET, 1.5)
q.bm.transform(G); t = bpy.data.meshes.new("_x"); q.bm.to_mesh(t); q.bm.free(); n0 = len(p.bm.faces); p.bm.from_mesh(t); p.bm.faces.ensure_lookup_table()
for f, i in zip(p.bm.faces[n0:], [f.material_index for f in t.polygons]): f.material_index = p._m(q.mats[i])
bpy.data.meshes.remove(t)
# toma de agua oxidada hasta la pared izquierda, con brida y llave
zp = 160; xp2 = -(287 + zp * .2123) - XL * 1000; yp = pared(zp) - 13
p.tubo([(-W + 2, yp, zp), (xp2 + .5, yp, zp)], 4.6, OXI, 14)
for a, b in ((-W - 5, -W + 1), (xp2 - 1.5, xp2 + 4)): p.tubo([(a, yp, zp), (b, yp, zp)], 8.2, OXI, 16)
xm = (-W + xp2) / 2 - 1; p.tubo([(xm - 6, yp, zp), (xm + 6, yp, zp)], 6.4, LAT, 14); p.tubo([(xm, yp, zp), (xm, yp - 15, zp)], 2.2, LAT, 10)
p.tubo([(xm + 9 * math.cos(k * math.pi / 12), yp - 15, zp + 9 * math.sin(k * math.pi / 12)) for k in range(25)], 1.7, ROJ, 8)
for k in range(3): a = k * math.pi / 3; p.tubo([(xm - 9 * math.cos(a), yp - 15, zp - 9 * math.sin(a)), (xm + 9 * math.cos(a), yp - 15, zp + 9 * math.sin(a))], 1.1, ROJ, 6)
for s in (-1, 1): p.caja(s * 22, 68, 131, 9, 9, 6, MAR, 1)                                                 # soportes de la bisagra
let = p.crea(Matrix.Translation((XL, YL, 0)))
# asiento: origen en la bisagra
h = V((0, 70, 138.6)); a = Pieza("Letrina_Asiento")
a.serie([ovalo(*r, z - h.z) if False else [v - V((0, h.y, h.z)) for v in ovalo(*r, z)] for r, z in (((58.5, 71, -5), 134.4), ((60, 72.5, -5), 136), ((60, 72.5, -5), 139), ((57, 69.5, -5), 141.6), ((45, 57, -7), 141.2), ((41, 52, -7), 139), ((40.5, 51.5, -7), 136), ((42, 53, -7), 134.4), ((58.5, 71, -5), 134.4))], NEG, False)
bmesh.ops.remove_doubles(a.bm, verts=a.bm.verts, dist=1e-4); bmesh.ops.recalc_face_normals(a.bm, faces=a.bm.faces)
for s in (-1, 1): a.tubo([(s * 14, 0, 0), (s * 30, 0, 0)], 3, NEG, 12)
a.crea(padre=let, pos=h)
b = Pieza("Letrina_Palanca"); b.tubo([(0, 0, 0), (0, -5, 0), (0, -9, -2), (0, -11, -24)], 2, MET, 10, 4); b.tubo([(0, -10.9, -22), (0, -11.2, -34)], [3.4, 2.9], ROJ, 12)
b.crea(padre=let, pos=(35, yf - 5, 181))
# papel, en el costado de la mesa
z = .165; inc = math.atan(PIE / ZC); P = V((XC - PIE * (ZC - z) / ZC, 1.352, z)); M = Matrix.Translation(P) @ Matrix(((0, math.sin(inc), -math.cos(inc)), (1, 0, 0), (0, math.cos(inc), math.sin(inc)))).to_4x4() @ Matrix.Diagonal((-1, 1, 1, 1)) @ Matrix.Diagonal((1, 1, 1, 1))
M = Matrix.Translation(P) @ Matrix((( 0, math.sin(inc), -math.cos(inc)), (-1, 0, 0), (0, math.cos(inc), math.sin(inc)))).to_4x4()
c = Pieza("Letrina_Portarrollos"); c.caja(0, 8, -.2, 46, 13, 1.6, MAR, .5)
for s in (-1, 1): c.tubo([(s * 20, 8, 1), (s * 20, 8, 12), (s * 20, 0, 22)], 1.5, MET, 8, 5); c.remache(s * 13, 8, 1.4, MET, 1.3)
c.tubo([(-21.5, 0, 22), (21.5, 0, 22)], 1.8, MET, 10); po = c.crea(M)
d = Pieza("Letrina_Papel"); R, r = 15.5, 5
d.serie([[V((x, e * math.cos(k * math.pi / 14), e * math.sin(k * math.pi / 14))) for k in range(28)] for x, e in ((-16, R - .4), (-15.6, R), (15.6, R), (16, R - .4), (16, r), (-16, r), (-16, R - .4))], PAP, False); bmesh.ops.remove_doubles(d.bm, verts=d.bm.verts, dist=1e-4); bmesh.ops.recalc_face_normals(d.bm, faces=d.bm.faces)
sg, cg = math.sin(inc), math.cos(inc)      # la hoja suelta cuelga a plomo desde el borde del rollo
d.serie([[V((x, -sg * q - cg * l, cg * q - sg * l)) for x, q in ((-15.4, R - .3 + g), (15.4, R - .3 + g), (15.4, R + .2 + g), (-15.4, R + .2 + g))] for l, g in ((-2, -.2), (8, 0), (20, .3), (31, 1.2))], PAP)
d.crea(padre=po, pos=(0, 0, 22))

# ---------- comprobaciones
bpy.context.view_layer.update(); T = {o.name: BVHTree.FromPolygons([o.matrix_world @ v.co for v in o.data.vertices], [tuple(q.vertices) for q in o.data.polygons]) for o in D if o.type == "MESH" and o.data.polygons}
for n in [o.name for o in COL.objects] + ["Cube.003"]:
    vs = [D[n].matrix_world @ v.co for v in D[n].data.vertices]; print("LE", n, [tuple(round(f(v[i] for v in vs), 3) for i in range(3)) for f in (min, max)], "toca:", [k for k, t in T.items() if k != n and T[n].overlap(t)])
print("LE triangulos:", sum(len(f.vertices) - 2 for o in COL.objects for f in o.data.polygons))
if "--save" in sys.argv: bpy.ops.wm.save_mainfile(); print("GUARDADO")
