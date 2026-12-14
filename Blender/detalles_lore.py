# Detalles de la cabina con sentido en el juego, por módulos. Cada módulo es una colección dentro de "Detalles":
#   ojo apagado en Blender = no se exporta a Unity; borrar la colección (o el objeto raíz) = fuera. No corta ninguna pared.
#   01 Remaches · 02 Tuberias · 03 Parches · 04 Conductos del techo · 05 Mapa de coordenadas · 06 Lector de cintas
#   07 Records (grabaciones) · 08 Boton de envios · 09 Voz de la IA · 10 Casco de electrodos · 11 Marcas de dias
#   12 Oxigeno · 13 Trampilla del suelo
# Uso: blender -b Capsula.blend --factory-startup --python detalles_lore.py -- [--solo 05,06] [--save]
# Re-ejecutable: rehace solo los módulos pedidos (sin --solo, todos). Lo que se haya movido a mano en ellos se pierde.
import bpy, bmesh, sys, math, random
from mathutils import Vector as V, Matrix
from mathutils.bvhtree import BVHTree

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
SOLO = ARGS[ARGS.index("--solo") + 1].split(",") if "--solo" in ARGS else None
TILE, MM = 0.4, 0.001
if bpy.context.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
D = bpy.data.objects; casco = D["Plane.001"]; C0 = casco.users_collection[0]; ESC = bpy.context.scene.collection
def modulo_activo(n): return SOLO is None or n[:2] in SOLO

# ---------- colecciones
raiz = bpy.data.collections.get("Detalles") or bpy.data.collections.new("Detalles")
if raiz.name not in ESC.children: ESC.children.link(raiz)
COL = None; AJENAS = []
if "07_Archivo_Sujetos" in bpy.data.collections and "07_Records" not in bpy.data.collections: bpy.data.collections["07_Archivo_Sujetos"].name = "07_Records"      # nombre antiguo
def guarda_ajenas(objs):
    AJENAS.extend((o.name, o.parent.name, o.matrix_world.copy()) for o in D if o.parent in objs and o.name not in {q.name for q in objs})
def modulo(n):
    """empieza un módulo: vacía su colección y la deja activa"""
    global COL
    if not modulo_activo(n): return False
    COL = bpy.data.collections.get(n) or bpy.data.collections.new(n)
    if COL.name not in raiz.children: raiz.children.link(COL)
    for o in list(COL.objects):
        m = o.data; D.remove(o, do_unlink=True)
        if m and not m.users: bpy.data.meshes.remove(m)
    print("MODULO", n); return True
for n in ("01_Remaches", "02_Tuberias", "03_Parches", "04_Conductos_Techo", "05_Mapa_Coordenadas", "06_Lector_Cintas", "07_Records", "08_Boton_Envios", "09_Voz_IA", "10_Casco_Electrodos", "11_Marcas_Dias", "12_Oxigeno", "13_Trampilla"):
    c = bpy.data.collections.get(n)
    if c and modulo_activo(n):
        guarda_ajenas(list(c.objects)); [D.remove(o, do_unlink=True) for o in list(c.objects)]

# ---------- materiales (los que ya existen se reutilizan)
COLOR = {"VPC_Marco": ((.30, .31, .32), .6, 0), "VPC_Negro": ((.012, .012, .014), .5, 0), "VPC_Metal": ((.45, .45, .46), .4, 0), "Escaner_Plastico": ((.56, .52, .43), .6, 0), "RAM_Cable": ((.02, .02, .022), .5, 0),
         "Tuberia_Oxido": ((.36, .17, .08), .85, 0), "Bombilla_Luz": ((1, .45, .1), .4, 2), "Det_Pintura": ((.15, .17, .14), .75, 0), "Det_Rojo": ((.42, .03, .02), .5, 0), "Det_Papel": ((.66, .60, .45), .9, 0),
         "Det_Verde": ((.10, .55, .16), .4, 1.5), "Det_Laton": ((.42, .28, .10), .45, 0), "Det_Cinta": ((.07, .035, .02), .4, 0), "Det_Arana": ((.02, .02, .02), .9, 0)}
def mat(n):
    m = bpy.data.materials.get(n)
    if not m:
        c, ru, em = COLOR[n]; m = bpy.data.materials.new(n); m.use_nodes = True; m.diffuse_color = (*c, 1); m.roughness = ru
        p = next(q for q in m.node_tree.nodes if q.type == "BSDF_PRINCIPLED"); p.inputs["Base Color"].default_value = (*c, 1); p.inputs["Roughness"].default_value = ru
        if em: p.inputs["Emission Color"].default_value = (*c, 1); p.inputs["Emission Strength"].default_value = em
    return m
MAR, NEG, MET, PLA, CAB, OXI, LUZ, PIN, ROJ, PAP, VER, LAT, CIN, ARA = "VPC_Marco VPC_Negro VPC_Metal Escaner_Plastico RAM_Cable Tuberia_Oxido Bombilla_Luz Det_Pintura Det_Rojo Det_Papel Det_Verde Det_Laton Det_Cinta Det_Arana".split()

# ---------- piezas (todo en mm, en el plano local: X derecha del que mira, Y arriba, Z hacia fuera de la pared)
def circ(r, z, n, x=0, y=0): return [V((x + r * math.cos(2 * math.pi * k / n), y + r * math.sin(2 * math.pi * k / n), z)) for k in range(n)]
def redondeada(ps, r, pasos=6):
    ps = [V(p) for p in ps]; out = [ps[0]]
    for a, c, b in zip(ps, ps[1:], ps[2:]):
        u, v = (a - c).normalized(), (b - c).normalized(); g = math.pi - u.angle(v)
        if g < .02: out.append(c); continue
        rr = min(r, .49 * min((a - c).length, (b - c).length) / math.tan(g / 2)); t = rr * math.tan(g / 2); O = c + (u + v).normalized() * (rr / math.cos(g / 2))
        e1 = (c + u * t - O) / rr; e2 = (-u - e1 * (-u).dot(e1)).normalized(); out += [O + (e1 * math.cos(g * i / pasos) + e2 * math.sin(g * i / pasos)) * rr for i in range(pasos + 1)]
    return out + [ps[-1]]
class Pieza:
    def __init__(s, nombre): s.n = nombre; s.bm = bmesh.new(); s.mats = []
    def _m(s, n):
        if n not in s.mats: s.mats.append(n)
        return s.mats.index(n)
    def serie(s, anillos, m, tapas=True):
        an = [[s.bm.verts.new(p) for p in a] for a in anillos]; n = len(an[0]); k = s._m(m); fs = []
        for a, b in zip(an, an[1:]): fs += [s.bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i])) for i in range(n)]
        if tapas: fs += [s.bm.faces.new(an[0]), s.bm.faces.new(an[-1])]
        for f in fs: f.material_index = k
        bmesh.ops.recalc_face_normals(s.bm, faces=fs); return fs
    def caja(s, x, y, z0, w, h, d, m, b=0, giro=0):
        """centro x,y; de z0 a z0+d; b = chaflán del frente y de las esquinas"""
        q = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(math.radians(giro), 4, "Z"); b = min(b, w * .45, h * .45, d * .9)
        def an(e, z):
            X, Y, c = w / 2 - e, h / 2 - e, b * .7
            p = [(X, -Y + c), (X, Y - c), (X - c, Y), (-X + c, Y), (-X, Y - c), (-X, -Y + c), (-X + c, -Y), (X - c, -Y)] if b else [(X, -Y), (X, Y), (-X, Y), (-X, -Y)]
            return [q @ V((a, o, z)) for a, o in p]
        return s.serie([an(0, z0), an(0, z0 + d - b), an(b, z0 + d)] if b else [an(0, z0), an(0, z0 + d)], m)
    def torno(s, perfil, m, x=0, y=0, n=20, tapa=None):
        fs = s.serie([circ(r, z, n, x, y) for r, z in perfil], m)
        if tapa: fs[-1].material_index = s._m(tapa)
        return fs
    def tubo(s, ps, r, m, n=10, codo=0):
        eje = redondeada(ps, codo) if codo else [V(p) for p in ps]; an = []; u = None
        for i, p in enumerate(eje):
            t = (eje[min(i + 1, len(eje) - 1)] - eje[max(i - 1, 0)]).normalized(); u = t.orthogonal() if u is None else u; u = (u - t * u.dot(t)).normalized(); w = t.cross(u); R = r[i] if isinstance(r, list) else r
            an.append([p + (u * math.cos(2 * math.pi * k / n) + w * math.sin(2 * math.pi * k / n)) * R for k in range(n)])
        return s.serie(an, m)
    def raya(s, a, b, w, z0, z1, m):
        a, b = V((*a, 0)), V((*b, 0)); t = (b - a).normalized(); o = V((-t.y, t.x, 0)) * w / 2; return s.serie([[p + V((0, 0, z)) for p in (a - o, b - o, b + o, a + o)] for z in (z0, z1)], m)
    def remache(s, x, y, z, m=MET, r=2.0): return s.torno([(r, z - .2), (r * .88, z + r * .35), (r * .45, z + r * .6)], m, x, y, 6)
    def texto(s, t, x, y, z, alto, m=NEG, ancho=None):
        cu = bpy.data.curves.new("_t", "FONT"); cu.body = t; cu.size = alto * 1.4; cu.align_x, cu.align_y = "CENTER", "CENTER"; cu.extrude = .18; cu.resolution_u = 3
        o = D.new("_t", cu); ESC.objects.link(o); bpy.context.view_layer.update(); me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); D.remove(o, do_unlink=True); bpy.data.curves.remove(cu)
        xs = [v.co.x for v in me.vertices]; k = min(1, ancho / (max(xs) - min(xs))) if ancho else 1
        me.transform(Matrix.Translation((x, y, z + .1)) @ Matrix.Diagonal((k, 1, 1, 1))); n0 = len(s.bm.faces); s.bm.from_mesh(me); bpy.data.meshes.remove(me); s.bm.faces.ensure_lookup_table(); i = s._m(m)
        for f in s.bm.faces[n0:]: f.material_index = i
    def crea(s, marco=None, padre=None, pos=(0, 0, 0), rot=None):
        """marco = matriz en el mundo (raíz) · padre + pos en mm = hijo con su propio origen (para animarlo)"""
        bm = s.bm; bmesh.ops.scale(bm, vec=(MM,) * 3, verts=bm.verts); bm.normal_update()
        for f in bm.faces: f.smooth = True
        for e in bm.edges: e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(0) < math.radians(35)
        uv = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
        for f in bm.faces:
            i = max(range(3), key=lambda i: abs(f.normal[i])); a, b = [(1, 2), (0, 2), (0, 1)][i]
            for l in f.loops: l[uv].uv = (l.vert.co[a] / TILE, l.vert.co[b] / TILE)
        old = bpy.data.meshes.get(s.n)
        if old and not old.users: bpy.data.meshes.remove(old)
        me = bpy.data.meshes.new(s.n); bm.to_mesh(me); bm.free()
        for n in s.mats: me.materials.append(mat(n))
        o = D.new(s.n, me); COL.objects.link(o)
        if padre: o.parent = padre; o.location = V(pos) * MM
        if rot: o.rotation_euler = [math.radians(a) for a in rot]
        if marco: o.matrix_world = marco
        return o

# ---------- dónde está cada pared
def arbol(o): return BVHTree.FromPolygons([o.matrix_world @ v.co for v in o.data.vertices], [tuple(q.vertices) for q in o.data.polygons])
T = arbol(casco); Mc = casco.matrix_world; Nc = Mc.to_3x3().inverted().transposed()
def marco_en(p, n):
    n = V(n).normalized(); y = (V((0, 0, 1)) if abs(n.z) < .95 else V((0, 1, 0))); y = (y - n * y.dot(n)).normalized(); x = y.cross(n); return Matrix.Translation(p) @ Matrix((x, y, n)).transposed().to_4x4()
def pared(desde, hacia):
    """marco sobre la pared a la que se llega yendo de un punto interior a otro"""
    a, b = V(desde), V(hacia); h, n, _, _ = T.ray_cast(a, (b - a).normalized())
    if h is None: raise SystemExit("ERROR: no encuentro la pared en %s" % (hacia,))
    if n.dot(b - a) > 0: n = -n
    return marco_en(h, n)
def en(M, x, y, z=0): return M @ Matrix.Translation(V((x, y, z)) * MM)
def apoya(M, x, y):
    """altura (mm) de la pared real bajo el punto local x,y del marco M, o None si no es ese plano"""
    o = M @ (V((x, y, 60)) * MM); d = -(M.to_3x3() @ V((0, 0, 1))); h, n, _, r = T.ray_cast(o, d, .12)
    return None if h is None or abs(n.dot(d)) < .97 or abs(r / MM - 60) > 2.5 else 60 - r / MM
def tornillos(p, w, h, z, m=MET, r=1.7, e=5):
    for a in (-1, 1):
        for b in (-1, 1): p.remache(a * (w / 2 - e), b * (h / 2 - e), z, m, r)
def toma(p, x, y, z=9, sube=16, r=3.2):
    """tubo de alimentación: sale por el borde de un aparato y entra en la pared"""
    s = 1 if sube > 0 else -1; p.tubo([(x, y - s * 2, z), (x, y + sube, z), (x, y + sube, -3)], r, CAB, 10, 6); p.torno([(r + 2.6, -.5), (r + 2.6, 1.4), (r + 1.2, 2.2)], MET, x, y + sube, 12); p.caja(x, y + s * 1.6, z - r - 1.4, 2 * r + 3, 3.2, 2 * r + 2.8, MET, .5)
def perilla(nombre, padre, x, y, z, r, giro=0, m=NEG):
    p = Pieza(nombre); p.torno([(r * 1.15, 0), (r * 1.15, .8), (r, 1.2), (r * .9, r * .95), (r * .75, r * 1.1)], m, n=14); p.raya((0, r * .15), (0, r * .8), r * .16, r * 1.05, r * 1.16, PAP); return p.crea(padre=padre, pos=(x, y, z), rot=(0, 0, giro))

PANEL = {"NE": ((.2, .2, .42), (.545, .605, .4235)), "NO": ((-.2, .2, .42), (-.545, .605, .4235)), "BajoE": ((.45, 0, .2), (.731, 0, .112)), "BajoO": ((-.45, 0, .2), (-.731, 0, .112)),
         "BajoSE": ((.36, -.38, .2), (.521, -.579, .111)), "BajoNE": ((.36, .38, .2), (.521, .579, .111)), "BajoNO": ((-.36, .38, .2), (-.521, .579, .111)), "BajoSO": ((-.36, -.38, .2), (-.521, -.579, .111)),
         "PasilloE": ((.1, 1.05, .43), (.325, 1.05, .423)), "PasilloO": ((-.1, 1.05, .43), (-.325, 1.05, .423)), "AltoE": ((.3, 0, .45), (.59, 0, .715)), "AltoO": ((-.3, 0, .45), (-.59, 0, .715)),
         "AltoN": ((.1, .4, .5), (.11, .655, .714)), "AltoS": ((.14, -.4, .5), (.14, -.655, .714)), "CamaO": ((-.1, -1.02, .43), (-.325, -1.02, .43)), "CamaFondo": ((.1, -.95, .43), (.1, -1.18, .43))}
P = {k: pared(*v) for k, v in PANEL.items()}

# ====================================================================== 02 tuberías de presión del casco
def abrazadera(p, x, y, r, z, eje="x"):
    w, h = (6, 2 * r + 9) if eje == "x" else (2 * r + 9, 6); p.caja(x, y, 0, w, h, 1.4, MET, .4)
    c = [(a, z + math.sin(t) * (r + .9)) for t in [math.pi * k / 8 for k in range(9)] for a in [math.cos(t) * (r + .9)]]; c = [(r + .9, 0)] + c + [(-r - .9, 0)]
    for (a, za), (b, zb) in zip(c, c[1:]):
        q = [(x - 2.4, y + a, za), (x + 2.4, y + a, za), (x + 2.4, y + b, zb), (x - 2.4, y + b, zb)] if eje == "x" else [(x + a, y - 2.4, za), (x + a, y + 2.4, za), (x + b, y + 2.4, zb), (x + b, y - 2.4, zb)]
        n = V((0, (a + b) / 2, (za + zb) / 2 - z)) if eje == "x" else V(((a + b) / 2, 0, (za + zb) / 2 - z)); n = n.normalized() * 1.1 if n.length else V((0, 0, 1)); p.serie([[V(k) for k in q], [V(k) + n for k in q]], MET)
def union(p, c, d, r, largo=9, m=OXI):
    c, d = V(c), V(d).normalized(); p.tubo([c - d * largo / 2, c - d * (largo / 2 - .8), c + d * (largo / 2 - .8), c + d * largo / 2], [r + 1.2, r + 2, r + 2, r + 1.2], m, 12)
def tuberia(p, x0, x1, y, r, z, m=OXI):
    p.tubo([(x0, y, -3), (x0, y, z), (x1, y, z), (x1, y, -3)], r, m, 12, r * 1.7)
    for x in (x0, x1): p.torno([(r + 4, -.5), (r + 4, 1.8), (r + 3, 2.6)], m, x, y, 12)
def manometro(p, pre, x, y, z, r, ang, padre_fn):
    p.torno([(r, z), (r, z + 7), (r - .8, z + 8), (r - 2, z + 8), (r - 2.4, z + 6)], MET, x, y, 24, PAP)
    for k in range(11):
        a = math.radians(225 - 27 * k); p.raya((x + math.cos(a) * (r - 5.5), y + math.sin(a) * (r - 5.5)), (x + math.cos(a) * (r - 3), y + math.sin(a) * (r - 3)), .8, z + 5.9, z + 6.3, ROJ if k > 7 else NEG)
def aguja(nombre, padre, x, y, z, r, ang):
    p = Pieza(nombre); p.serie([[V((a, b, h)) for a, b in ((-.9, -r * .25), (.9, -r * .25), (.25, r * .8), (-.25, r * .8))] for h in (0, .5)], ROJ); p.torno([(1.5, -.2), (1.5, .9), (1, 1.2)], NEG, n=10); return p.crea(padre=padre, pos=(x, y, z), rot=(0, 0, ang))
if modulo("02_Tuberias"):
    M = P["BajoO"]; p = Pieza("Presion_Tuberias")                        # colector de presión bajo la ventana -X: llave y manómetro
    tuberia(p, -240, 240, 48, 8.5, 20); tuberia(p, -205, 205, 16, 6, 16)
    for x in (-150, 0, 150): union(p, (x, 48, 20), (1, 0, 0), 8.5, 12)
    for x in (-110, 95): union(p, (x, 16, 16), (1, 0, 0), 6, 9); p.tubo([(x, 16, 16), (x, 48, 20)], 5, OXI, 10); union(p, (x, 48, 20), (1, 0, 0), 8.5, 10)
    for x in (-195, 195): abrazadera(p, x, 48, 8.5, 20)
    for x in (-165, 165, 40): abrazadera(p, x, 16, 6, 16)
    p.tubo([(-48, 48, 20), (-48, 48, 38)], 4, OXI, 10); p.tubo([(62, 48, 20), (62, 48, 33)], 3.4, LAT, 10); manometro(p, "", 62, 48, 32, 17, 0, None)
    b = p.crea(M); aguja("Presion_Aguja", b, 62, 48, 39, 17, 35)
    p = Pieza("Presion_Llave"); R = 24; p.tubo([(R * math.cos(a), R * math.sin(a), 6) for a in [2 * math.pi * k / 20 for k in range(21)]], 2.6, ROJ, 8)
    for k in range(5): a = 2 * math.pi * k / 5; p.tubo([(0, 0, 4), (R * math.cos(a), R * math.sin(a), 6)], 1.7, ROJ, 6)
    p.torno([(5, 0), (5, 6), (3.6, 7.4)], MET, n=8); p.crea(padre=b, pos=(-48, 48, 37))
    M = P["BajoE"]; p = Pieza("Refrigeracion_Tuberias")                  # enfrente: línea de refrigeración del ordenador, con fuelle reparado
    tuberia(p, -240, 240, 40, 8.5, 20); p.tubo([(-120, 40, 20), (-120, -30, 20), (-120, -30, -3)], 6.5, OXI, 12, 11); p.torno([(10.5, -.5), (10.5, 1.8), (9.5, 2.6)], OXI, -120, -30, 12)
    union(p, (-120, 40, 20), (1, 0, 0), 8.5, 18); union(p, (-120, 22, 20), (0, 1, 0), 6.5, 8)
    for x in (-40, 170): union(p, (x, 40, 20), (1, 0, 0), 8.5, 12)
    for k in range(9): p.tubo([(40 + k * 7, 40, 20), (42 + k * 7, 40, 20), (45 + k * 7, 40, 20), (47 + k * 7, 40, 20)], [9, 12, 12, 9], NEG, 14)
    for x in (34, 110): p.tubo([(x - 3, 40, 20), (x + 3, 40, 20)], 12.6, MET, 14)
    for x in (-195, 205, 0): abrazadera(p, x, 40, 8.5, 20)
    p.crea(M)
    for lado, s in (("Der", -1), ("Izq", 1)):                            # dos líneas hidráulicas por el techo del pasillo, hacia el volante
        M = marco_en(T.ray_cast(V((s * .252, 1.12, .5)), V((0, 0, 1)))[0], (0, 0, -1)); p = Pieza("Hidraulica_" + lado)
        p.tubo([(0, -230, -3), (0, -230, 13), (0, 250, 13), (0, 250, -3)], 6.5, OXI, 12, 11)
        for y in (-230, 250): p.torno([(10.5, -.5), (10.5, 1.8), (9.5, 2.6)], OXI, 0, y, 12)
        for y in (-70, 110): union(p, (0, y, 13), (0, 1, 0), 6.5, 10)
        for y in (-180, 20, 200): abrazadera(p, 0, y, 6.5, 13, "y")
        p.crea(M)

# ====================================================================== 03 parches soldados ("reparado con parches")
if modulo("03_Parches"):
    rnd = random.Random(7)
    def parche(nombre, M, x, y, w, h, giro, remaches=True):
        p = Pieza(nombre); z = apoya(M, x, y)
        if z is None: print("AVISO: sin pared para", nombre); return
        q = Matrix.Rotation(math.radians(giro), 2); esq = [q @ V((a * w / 2 + rnd.uniform(-4, 4), b * h / 2 + rnd.uniform(-4, 4))) for a, b in ((1, -1), (1, 1), (-1, 1), (-1, -1))]
        p.serie([[V((a.x, a.y, -2)) for a in esq], [V((a.x, a.y, 1.5)) for a in esq], [V((a.x * .985, a.y * .985, 2)) for a in esq]], rnd.choice((OXI, MET, PIN)))
        for a, b in zip(esq, esq[1:] + esq[:1]):                         # cordón de soldadura, a gotas
            L = (b - a).length; n = int(L / 4.6)
            for k in range(n): c = a.lerp(b, (k + .5) / n); p.torno([(3.3 * rnd.uniform(.85, 1.2), -2), (2.8, 1.5), (1.3, 2.6)], MET, c.x + rnd.uniform(-.4, .4), c.y + rnd.uniform(-.4, .4), 5)
        if remaches:
            for a in esq: c = a * (1 - 11 / a.length); p.remache(c.x, c.y, 2, MET, 2.6)
        p.crea(en(M, x, y, z + (1.7 if nombre.endswith("_2") else 0)))
    parche("Parche_Techo_Norte", P["AltoN"], -10, 20, 120, 78, 7); parche("Parche_Techo_Norte_2", P["AltoN"], 52, -38, 56, 50, -12, False)
    parche("Parche_Techo_Sur", P["AltoS"], -5, 10, 95, 66, -9)
    parche("Parche_Bajo_NE", P["BajoNE"], -60, 5, 105, 82, 5); parche("Parche_Bajo_NO", P["BajoNO"], 90, -10, 84, 96, -6); parche("Parche_Bajo_NO_2", P["BajoNO"], 150, 34, 50, 44, 14, False)
    parche("Parche_Bajo_SO", P["BajoSO"], 20, 5, 120, 70, -4)

# ====================================================================== 04 conductos eléctricos del techo
if modulo("04_Conductos_Techo"):
    for lado in ("E", "O"):
        M = P["Alto" + lado]; p = Pieza("Conductos_Techo_" + lado); s = 1 if lado == "E" else -1
        for k, y in enumerate((-14, 0, 14)): p.tubo([(-165 + 12 * k, y, -3), (-165 + 12 * k, y, 9), (165 - 12 * k, y, 9), (165 - 12 * k, y, -3)], 4, (MET, OXI, MET)[k], 10, 8)
        for x in (-110, -55, 70, 118): p.caja(x, 0, 0, 7, 46, 14.6, MAR, 1); p.remache(x, 19, 14.6, r=1.6); p.remache(x, -19, 14.6, r=1.6)
        p.caja(10 * s, 0, 0, 62, 52, 22, PIN, 2); p.caja(10 * s, 0, 22, 52, 42, 1.4, MAR, .5); p.texto("380 V", 10 * s, 4, 23.4, 9, PAP); p.serie([[V((10 * s + a, b, h)) for a, b in ((-5, -14), (5, -14), (0, -5.5))] for h in (23.3, 23.9)], ROJ)
        for a in (-1, 1):
            for b in (-1, 1): p.remache(10 * s + a * 22, b * 17, 23.4, r=1.6)
        p.crea(M)

# ====================================================================== 05 mapa analógico: se fijan aquí las coordenadas
if modulo("05_Mapa_Coordenadas"):
    M = P["NO"]; W, H = 330, 212; p = Pieza("Mapa"); rnd = random.Random(3)
    p.caja(0, 0, -.5, W, H, 14, PIN, 2.5); p.caja(-22, 22, 13.5, 270, 152, 1.2, PAP); X0, X1, Y0, Y1 = -155, 111, -52, 96
    for a, b, w, h in ((-22, 100, 282, 6), (-22, -56, 282, 6), (-160, 22, 6, 162), (116, 22, 6, 162)): p.caja(a, b, 13, w, h, 5, MET, .8)
    for k in range(1, 13): x = X0 + (X1 - X0) * k / 13; p.raya((x, Y0), (x, Y1), .9 if k % 4 == 0 else .4, 14.6, 14.9, MAR)
    for k in range(1, 8): y = Y0 + (Y1 - Y0) * k / 8; p.raya((X0, y), (X1, y), .9 if k % 4 == 0 else .4, 14.6, 14.95, MAR)
    for x, y, w, h, g in ((-92, 52, 30, 12, 0), (-92, 64, 12, 12, 0), (-30, 20, 14, 44, 0), (-12, 8, 22, 8, 0), (38, 60, 46, 9, 12), (52, 44, 9, 24, 12), (78, 2, 26, 26, 45)): p.caja(x, y, 14.6, w, h, .7, NEG, 0, g)      # megaestructuras ya registradas
    ruta = [(-146, -40), (-112, 22), (-58, 34), (-46, -18), (6, -30), (28, 24)]        # rumbo recorrido: siempre en línea recta
    for a, b in zip(ruta, ruta[1:]): p.raya(a, b, 1.5, 14.6, 15.4, ROJ)
    for a in ruta: p.torno([(3, 14.6), (3, 15.7), (2, 16)], ROJ, *a, n=10)
    p.texto("?", 92, 78, 14.7, 12, ROJ)
    p.caja(142, 22, 13.5, 30, 152, 1.5, NEG, .4); p.caja(142, 20, 14.8, 5, 128, .8, MET)      # columna de nivel: cuánto has bajado
    for k in range(9): p.raya((130, 80 - 15 * k), (137 if k % 2 == 0 else 134, 80 - 15 * k), .9, 15, 15.6, PAP)
    p.texto("NIVEL", 142, 91, 15, 6, PAP, 26)
    for x, t in ((-112, "X"), (-32, "Y"), (48, "Z")):                    # tres grupos de ruedas numéricas
        p.caja(x, -83, 13.5, 66, 26, 3, NEG, .8); p.texto(t, x - 26, -83, 16.5, 11, PAP)
    p.caja(124, -83, 13.5, 56, 30, 2, MET, .6); p.texto("RUMBO", 134, -75, 15.4, 6, NEG, 30)
    tornillos(p, W, H, 13.5, r=2.3, e=7); toma(p, -120, H / 2, 8, 18); toma(p, -104, H / 2, 8, 18); b = p.crea(M)
    c = Pieza("Mapa_Carro"); c.caja(0, 22, 0, 7, 168, 3, MET, .6)
    for y in (100, -56): c.caja(0, y, -1, 18, 11, 6, NEG, 1)
    c = c.crea(padre=b, pos=(28, 0, 18.4))
    q = Pieza("Mapa_Cursor"); q.serie([circ(9, -1, 20), circ(9, 4, 20), circ(6.6, 4, 20), circ(6.6, -1, 20), circ(9, -1, 20)], LAT, False); q.raya((-9, 0), (9, 0), .6, 0, .7, NEG); q.raya((0, -9), (0, 9), .6, 0, .7, NEG); q.caja(13, 0, -.4, 10, 10, 5.4, NEG, 1); q.crea(padre=c, pos=(0, 24, 1.6))
    q = Pieza("Mapa_Nivel"); q.serie([[V((a, d, h)) for a, d in ((-11, 0), (-3, 4), (10, 4), (10, -4), (-3, -4))] for h in (0, 2.6)], ROJ); q.crea(padre=b, pos=(144, 50, 15.8))
    ng = random.Random(12)
    for x, t in ((-112, "X"), (-32, "Y"), (48, "Z")):
        for k in range(3):
            r = Pieza("Mapa_Rueda_%s%d" % (t, k + 1)); n = 10; R = 11
            r.serie([[V((dx, R * math.cos(2 * math.pi * j / n), R * math.sin(2 * math.pi * j / n))) for j in range(n)] for dx in (-5.5, 5.5)], PLA); ci = ng.randrange(10); r.texto(str(ci), 0, 0, R * math.cos(math.pi / n), 5.8, NEG)
            r.crea(padre=b, pos=(x - 9 + 14 * k, -83, 8.5))
    q = Pieza("Mapa_Palanca_Rumbo"); q.tubo([(0, 0, -2), (0, 0, 24)], 2.2, MET, 10); q.torno([(3, 22), (5.6, 25), (6.4, 29), (5.2, 33), (2.4, 35)], ROJ, n=14); q.torno([(6.5, -.5), (6.5, 1), (4, 2.6)], NEG, n=14); q.crea(padre=b, pos=(108, -86, 15.5), rot=(-22, 0, 0))

# ====================================================================== 06 lector de cintas: las bobinas y el cabezal que inyecta el patrón
if modulo("06_Lector_Cintas"):
    M = en(P["NE"], -118, 38); W, H = 262, 144; p = Pieza("Cintas"); p.caja(0, 0, -.5, W, H, 26, PIN, 3); p.caja(0, 0, 25, 246, 130, 1.6, MAR, .8); Z = 26.6
    for x in (-62, 62): p.torno([(46, Z - .4), (46, Z + .5), (45, Z + .8)], NEG, x, 12, 32)
    # Recorrido de una sola cinta, como en un magnetófono: bobina llena -> rodillo -> guía -> tres cabezales -> cabrestante -> rodillo -> bobina vacía.
    # El borde de arriba de la cinta, en la recta, está en y = YC; todo lo que la toca se apoya justo ahí. Las dos bobinas giran igual (antihorario).
    YC, GR, RR, CZ0, CZ1 = -50, .7, 6, Z + 2.8, Z + 7.8; BOB = ((-62, 12, 38), (62, 12, 22)); ROD = ((-100, YC + RR), (100, YC + RR))
    for (x, y), s in zip(ROD, (-1, 1)):                                  # rodillos sobre su brazo tensor
        q = (s * 80, -58); p.raya((x, y), q, 7, Z - .2, Z + 1.4, MET); p.torno([(5, Z - .2), (5, Z + 2), (3.6, Z + 2.8)], MAR, *q, n=14); p.torno([(1.8, Z + 2.6), (1.8, Z + 3.6)], NEG, *q, n=6)
        p.torno([(8, Z + 1.2), (8, Z + 2.2), (RR, Z + 2.5), (RR, Z + 8.1), (8, Z + 8.4), (8, Z + 9.4), (7, Z + 10)], MET, x, y, 24); p.torno([(2.4, Z + 9.8), (2.4, Z + 11), (1.6, Z + 11.6)], NEG, x, y, 10)
    p.torno([(5, Z - .2), (5, Z + 2.2), (3, Z + 2.5), (3, Z + 8.1), (5, Z + 8.4), (5, Z + 9.4), (4, Z + 10)], MET, -44, YC + 3, 18)        # guía de entrada
    p.caja(0, YC + 14, Z - .2, 62, 18, 11.4, MET, 1.5); p.caja(0, YC + 14, Z + 11, 48, 10.5, .8, NEG, .3); p.texto("INYECCIÓN", 0, YC + 14, Z + 11.7, 5.5, PAP, 40)        # tapa de los cabezales
    for x in (-18, 0, 18):                                               # cabezales: asoman por debajo de la tapa y rozan la cinta; debajo, su fieltro
        p.torno([(6, Z - .2), (6, Z + 9.4), (5.4, Z + 10)], LAT if x == 0 else MET, x, YC + 6, 24); p.caja(x, YC - GR - 2.2, CZ0 - .6, 8, 4.4, 6.2, PAP, .4)
    p.caja(0, YC - 8.4, Z - .2, 62, 7.6, 7, MET, 1)
    p.torno([(4.4, Z - .2), (4.4, Z + 1.6), (2, Z + 2), (2, Z + 12.4), (1.4, Z + 13)], MET, 45, YC + 2, 16)        # cabrestante y rodillo de goma que pellizcan la cinta
    p.torno([(6.2, Z + 1.4), (6.2, Z + 9.4), (5.6, Z + 10)], NEG, 45, YC - GR - 6.2, 24); p.torno([(3, Z - .2), (3, Z + 11), (2.2, Z + 11.8)], MET, 45, YC - GR - 6.2, 12)
    tornillos(p, W, H, 25.5, r=2.3, e=7); toma(p, 84, H / 2, 10, 14); toma(p, 100, H / 2, 10, 14); b = p.crea(M)
    c = Pieza("Cintas_Cinta"); m = GR / 2; arc = lambda o, R, a0, a1: [V((o[0] + R * math.cos(a), o[1] + R * math.sin(a))) for a in [a0 + (a1 - a0) * k / max(2, round(abs(a1 - a0) / .12)) for k in range(max(2, round(abs(a1 - a0) / .12)) + 1)]]
    def tangente(o1, r1, o2, r2):
        """ángulo del punto por el que la cinta, girando antihoraria, salta de un círculo a otro"""
        d = V(o2) - V(o1); return math.atan2(d.y, d.x) - math.acos((r1 - r2) / d.length)
    (x1, y1, r1), (x2, y2, r2) = BOB; r1 += .2; r2 += .2; rr = RR + m; t1 = tangente((x1, y1), r1, ROD[0], rr); t2 = tangente(ROD[1], rr, (x2, y2), r2); d90 = math.radians(-90)
    while t1 > d90: t1 -= 2 * math.pi
    while t2 < d90: t2 += 2 * math.pi
    eje = arc((x1, y1), r1, t1 - 2.2, t1) + arc(ROD[0], rr, t1, d90) + arc(ROD[1], rr, d90, t2) + arc((x2, y2), r2, t2, t2 + 2.2); an = []
    for i, q in enumerate(eje):
        t = (eje[min(i + 1, len(eje) - 1)] - eje[max(i - 1, 0)]).normalized(); o = V((-t.y, t.x)) * m; an.append([V((*(q + o), CZ0)), V((*(q + o), CZ1)), V((*(q - o), CZ1)), V((*(q - o), CZ0))])
    c.serie(an, CIN); c.crea(padre=b)
    for i, (x, y, rt) in enumerate(BOB, 1):                              # bobinas: giran en Z
        r = Pieza("Cintas_Bobina_%d" % i); n = 40; vueltas = [(rt, 2), (rt, 7)]; k = rt - 1.6
        while k > 15: vueltas += [(k + .5, 7), (k + .25, 6.6), (k, 7)]; k -= 3.4        # surcos de las vueltas de cinta
        r.torno(vueltas, CIN, n=n); r.torno([(13.5, .5), (13.5, 8.5)], MET, n=20)        # núcleo
        for z in (0, 8):                                                 # tapa con tres ventanas
            for k in range(3):
                a0 = 2 * math.pi * k / 3; ar = [a0 + math.radians(36) * j / 5 for j in range(6)]
                r.serie([[V((R * math.cos(a), R * math.sin(a), h)) for R, a in [(12, a) for a in ar] + [(43, a) for a in reversed(ar)]] for h in (z, z + 1)], MET)
            r.serie([circ(44, z, n), circ(44, z + 1, n), circ(39, z + 1, n), circ(39, z, n), circ(44, z, n)], MET, False); r.torno([(16, z), (16, z + 1)], MET, n=20)
        r.torno([(6, 8.5), (6, 12), (4.6, 13)], NEG, n=6); r.crea(padre=b, pos=(x, y, Z + .8), rot=(0, 0, 20 + 50 * i))

# ====================================================================== 07 records: aquí se van acumulando las grabaciones. 21 huecos, Grabacion_01..21 en orden de llenado
if modulo("07_Records"):
    M = en(P["NE"], 128, 0); W, H = 190, 214; p = Pieza("Records"); p.caja(0, 0, -.5, W, H, 3, PIN, .8)
    for x in (-W / 2 + 3, W / 2 - 3): p.caja(x, 0, 2, 6, H, 30, PIN, 1.2)
    for y in (H / 2 - 3, 33, -35, -H / 2 + 3): p.caja(0, y, 2, W - 8, 6, 30, PIN, 1)
    for y in (45, -23, -91): p.caja(0, y, 27, W - 12, 5, 2, MET, .4)      # barra que retiene las cintas
    for y in (68, 0, -68):
        for k in range(6): p.caja(-63 + 25.2 * k, y - 15, 2, 1.4, 34, 18, MAR)        # separadores: se ve el hueco aunque falte la cinta
    p.caja(0, H / 2 + 8, 0, 120, 16, 4, MET, .8); p.texto("RECORDS", 0, H / 2 + 8, 4, 8.5, NEG, 90); b = p.crea(M); rnd = random.Random(5)
    for i in range(21):
        fila, k = divmod(i, 7); c = Pieza("Grabacion_%02d" % (i + 1)); c.caja(0, 0, 0, 21, 50, 22, NEG, 1.2); c.caja(0, 3, 21.9, 16, 32, .4, PAP); c.texto("%02d" % (i + 1), 0, 10, 22.2, 9, NEG, 13)
        g = [(-6 + 1.2 * j, -4 + (rnd.uniform(1.2, 5) * (1 if j % 2 else -1) if 0 < j < 10 else 0)) for j in range(11)]        # la onda grabada, distinta en cada una
        for a, e in zip(g, g[1:]): c.raya(a, e, .7, 22.2, 22.6, ROJ)
        c.crea(padre=b, pos=(-75.6 + 25.2 * k, (70, 2, -66)[fila] - .5, 3))

# ====================================================================== 08 botón para pedir más encefalogramas a la Tierra
if modulo("08_Boton_Envios"):
    M = en(P["PasilloE"], 20, 0); W, H = 120, 150; p = Pieza("Envios"); p.caja(0, 0, -.5, W, H, 22, PIN, 3); p.caja(0, -18, 21.5, 92, 84, 1.4, MET, .8); Z = 22.9
    for k in range(10): x = -42 + 9.3 * k; p.serie([[V((x + a, y, h)) for a, y in ((0, 25.5), (4.6, 25.5), (8, 33), (3.4, 33))] for h in (21.6, 22.1)], (LAT if k % 2 else NEG))      # franja de aviso
    p.texto("SOLICITAR ENVÍO", 0, 63, 21.6, 8, PAP, 100); p.texto("TIERRA", 0, 41, 21.6, 6, PAP, 40)
    for k in range(5): p.torno([(4.2, 21), (4.2, 23), (3, 25.4), (1.4, 26.2)], LUZ if k < 2 else MAR, -36 + 18 * k, 51.5, 12)        # envíos en camino
    p.torno([(27, Z - .3), (27, Z + 3), (25, Z + 4), (21, Z + 4), (20.5, Z)], NEG, 0, -16, 28)
    for x in (-34, 34): p.caja(x, 18, Z - .3, 8, 10, 9, MET, 1)
    p.torno([(6, Z - .3), (6, Z + 2), (5, Z + 3)], LAT, 34, -50, 16); p.raya((34, -54), (34, -46), 1.4, Z + 2.8, Z + 3.3, NEG)
    tornillos(p, W, H, 21.5, r=2.3, e=7); toma(p, -20, -H / 2, 8, -22); b = p.crea(M)
    q = Pieza("Envios_Boton"); q.torno([(17, 0), (17, 6), (20, 7), (20, 10), (18, 13), (12, 15), (5, 15.6)], ROJ, n=24); q.crea(padre=b, pos=(0, -16, Z))
    q = Pieza("Envios_Tapa")                                             # jaula con bisagra: cerrada = rot X 0, abierta = rot X -100
    q.tubo([(-30, 0, 0), (30, 0, 0)], 2, MET, 8)
    for x in (-28, -14, 0, 14, 28): q.tubo([(x, 0, 0), (x, -4, 19), (x, -62, 19), (x, -64, 2)], 1.5, ROJ, 6, 5)
    for y, z in ((-4, 19), (-33, 19), (-62, 19), (-64, 3)): q.tubo([(-28, y, z), (28, y, z)], 1.5, ROJ, 6)
    q.crea(padre=b, pos=(0, 18, Z + 5))

# ====================================================================== 09 por aquí habla la IA
if modulo("09_Voz_IA"):
    M = en(P["PasilloO"], -20, 0); W, H = 124, 168; p = Pieza("IA_Voz"); p.caja(0, 0, -.5, W, H, 22, PIN, 3); Z = 21.5
    p.torno([(46, Z - .3), (46, Z + 3), (44, Z + 4), (41, Z + 4), (40, Z + .4)], MET, 0, -26, 36, NEG)
    for k in range(-4, 5): y = k * 8.2; x = math.sqrt(max(0, 39.6 ** 2 - y * y)); p.caja(0, -26 + y, Z + .2, 2 * x, 3.6, 3, MAR, .6)
    p.torno([(19, Z - .3), (19, Z + 5), (17, Z + 7), (13.5, Z + 7), (12.5, Z + 3)], MET, -32, 52, 28, NEG); p.torno([(11, Z + 2.5), (10.2, Z + 5), (7, Z + 7), (3, Z + 8)], NEG, -32, 52, 20, LUZ)      # el ojo
    for k in range(9): p.caja(-2 + 6.6 * k, 62, Z - .2, 4.6, 14, 1.6, (VER if k < 4 else (LUZ if k < 6 else MAR)), .3)        # nivel de voz
    p.texto("SINAPSIS", 24, 44, Z - .1, 7, PAP, 56); tornillos(p, W, H, Z, r=2.3, e=7); toma(p, 30, H / 2 - .5, 9, 14)
    b = p.crea(M); perilla("IA_Volumen", b, 46, 27, Z, 6.5, 60)
    q = Pieza("IA_Hablar"); q.caja(0, 0, 0, 22, 9, 4, ROJ, 1); q.crea(padre=b, pos=(8, 30, Z))

# ====================================================================== 10 los electrodos de la propia cabeza (acto III), colgados junto a la almohada
if modulo("10_Casco_Electrodos"):
    M = P["CamaO"]; p = Pieza("Electrodos"); p.caja(0, 62, -.5, 44, 26, 4, MET, 1); p.tubo([(0, 66, 2), (0, 66, 34), (0, 78, 38)], 3, MET, 10, 8); tornillos_ = [p.remache(s * 16, 62, 3.5, r=2) for s in (-1, 1)]
    p.caja(58, -18, -.5, 48, 62, 14, PIN, 2); p.texto("ELECTRODOS", 58, 3, 13.4, 5, PAP, 40); p.torno([(11, 13), (11, 16), (9.6, 17), (8, 17), (7.6, 12)], MET, 58, -14, 18, NEG)
    p.torno([(3, 13), (3, 14.6), (1.8, 16.4)], ROJ, 58, -38, 10); tor = [p.remache(58 + a * 19, -18 + c * 26, 13.4, r=1.5) for a in (-1, 1) for c in (-1, 1)]; b = p.crea(M)
    q = Pieza("Electrodos_Casco"); R = 31; n = 24                        # cintas de cuero y discos; cuelga de la cinta de arriba
    def aro(f, w, m):
        pts = [f(2 * math.pi * k / n) for k in range(n)]; cen = sum((a for a, _ in pts), V()) / n; an = []
        for a, nrm in pts: e = V(nrm); an.append([a - e * w / 2 - (a - cen).normalized() * .6, a + e * w / 2 - (a - cen).normalized() * .6, a + e * w / 2 + (a - cen).normalized() * .6, a - e * w / 2 + (a - cen).normalized() * .6])
        q.serie(an + [an[0]], m, False)
    aro(lambda t: (V((R * .9 * math.cos(t), -20, R * math.sin(t))), (0, 1, 0)), 8, CIN)
    def arco(giro, m):
        an = []; q3 = Matrix.Rotation(math.radians(giro), 3, "Y")
        for k in range(15):
            t = math.pi * k / 14; a = q3 @ V((R * .94 * math.cos(t), 0, 0)); a = V((a.x, -20 + R * 1.02 * math.sin(t), a.z)); e = q3 @ V((0, 0, 1)); d = (a - V((0, -20, 0))).normalized(); an.append([a - e * 3 - d * .6, a + e * 3 - d * .6, a + e * 3 + d * .6, a - e * 3 + d * .6])
        q.serie(an, m)
    for g in (0, 60, 120): arco(g, CIN)
    cab = []
    for g in range(0, 360, 60):
        for el in (12, 52):
            if el == 52 and g % 120: continue
            a, e = math.radians(g), math.radians(el); d = V((math.cos(e) * math.cos(a), math.sin(e), math.cos(e) * math.sin(a))); c = V((0, -20, 0)) + V((d.x * R * .95, d.y * R, d.z * R)); q.tubo([c - d * 1.2, c + d * 2, c + d * 3.2], [4.6, 4.6, 2.6], LAT, 12); cab.append(c + d * 2.8)
    nudo = V((22, -62, 4))
    for c in cab: d = V((c.x, 0, c.z)); d = d.normalized() if d.length else V((1, 0, 0)); q.tubo([c, c + d * 6 + V((0, 2, 0)), V((c.x * .7 + 10, -44, c.z * .7 + 4)), nudo], .9, (ROJ, NEG, MET)[cab.index(c) % 3], 5, 7)
    q.tubo([nudo + V((0, 5, 0)), nudo - V((0, 6, 0))], 4, NEG, 10); q.tubo([nudo - V((0, 4, 0)), nudo + V((4, -28, 2)), nudo + V((14, -44, 2)), nudo + V((24, -34, 2)), nudo + V((26, -20, 4))], 2.2, CAB, 8, 10)
    q.tubo([nudo + V((26, -22, 4)), nudo + V((26, -12, 4)), nudo + V((26, -11, 4)), nudo + V((26, -4, 4))], [4, 4, 5.6, 5.6], NEG, 12)
    q.crea(padre=b, pos=(0, 52, 38))

# ====================================================================== 11 el operador cuenta los días, y guarda una foto
if modulo("11_Marcas_Dias"):
    M = P["CamaFondo"]; p = Pieza("Marcas_Dias"); rnd = random.Random(23); z = apoya(M, 0, 0) or 0; dias = 23
    for d in range(dias):
        g, k = divmod(d, 5); cx, cy = 34 * (g % 3), -38 * (g // 3); j = lambda a: rnd.uniform(-a, a)
        if k < 4: p.raya((cx + 5.5 * k + j(.8), cy + j(1.5)), (cx + 5.5 * k + j(1.4), cy + 22 + j(2)), 1.3, -.3, .7, ARA)
        else: p.raya((cx - 4 + j(1), cy + 5 + j(2)), (cx + 21 + j(1), cy + 17 + j(2)), 1.3, -.3, .9, ARA)
    p.crea(en(M, -10, 20, z))
    q = Pieza("Foto_Operador"); q.caja(0, 0, 0, 44, 52, .7, PAP); q.caja(0, 5, .6, 36, 34, .3, MAR); q.torno([(5.4, .8), (5.4, 1.3)], PAP, -6, 9, 12); q.torno([(4.4, .8), (4.4, 1.3)], PAP, 8, 5, 12); q.caja(-6, -4, .8, 14, 14, .5, NEG, .3); q.caja(8, -6, .8, 11, 11, .5, NEG, .3); q.caja(2, 27, .4, 18, 8, .6, PLA, 0, 8)
    q.crea(en(M, 130, 26, z) @ Matrix.Rotation(math.radians(-6), 4, "Z"))
    q = Pieza("Nota_Protocolo"); q.caja(0, 0, 0, 52, 68, .6, PAP); q.texto("PROTOCOLO", 0, 26, .6, 6, NEG, 42)
    for k in range(7): q.raya((-20, 15 - 6 * k), (rnd.uniform(4, 20), 15 - 6 * k), .9, .5, .9, NEG)
    q.raya((-21, -15), (14, -15), 1.6, .6, 1.2, ROJ); q.caja(0, 34, .4, 16, 7, .6, PLA, 0, -5); q.crea(en(M, 198, 30, z) @ Matrix.Rotation(math.radians(4), 4, "Z"))

# ====================================================================== 12 oxígeno
if modulo("12_Oxigeno"):
    M = P["BajoSE"]; p = Pieza("Oxigeno")
    for x in (-30, 30):
        ej = [(x, -84, 24), (x, -82, 24), (x, -76, 24), (x, 36, 24), (x, 44, 24), (x, 50, 24), (x, 54, 24), (x, 62, 24)]; p.tubo(ej, [14, 19, 22, 22, 19.5, 12, 8, 8], (PIN, OXI)[x > 0], 18); p.tubo([(x, 60, 24), (x, 70, 24)], 5, LAT, 8)
        p.tubo([(x, 12, 24), (x, 20, 24)], 22.5, PAP, 18)
    for y in (-52, 26): p.caja(0, y, -.5, 116, 12, 6, MET, 1); [p.tubo([(x, y - 5, 24), (x, y + 5, 24)], 23.2, MET, 18) for x in (-30, 30)]; [p.remache(s * 53, y, 5.5, r=2.2) for s in (-1, 1)]
    p.tubo([(-30, 66, 24), (-30, 66, 34), (30, 66, 34), (30, 66, 24)], 3, LAT, 8, 6); p.tubo([(0, 66, 34), (0, 66, 42)], 3, LAT, 8); manometro(p, "", 0, 66, 40, 14, 0, None)
    p.tubo([(30, 66, 32), (62, 66, 30), (84, 40, 22), (84, 10, 10), (84, 10, -3)], 3.2, CAB, 8, 14); p.torno([(7, -.5), (7, 1.6), (5.6, 2.4)], MET, 84, 10, 12); b = p.crea(M); aguja("Oxigeno_Aguja", b, 0, 66, 47, 14, 62)
    for i, x in enumerate((-30, 30), 1):
        q = Pieza("Oxigeno_Llave_%d" % i); q.torno([(9, 0), (9, 4)], ROJ, n=8); q.torno([(3, 4), (3, 5)], MET, n=8); q.crea(padre=b, pos=(x, 70, 24), rot=(-90, 0, 0))

# ====================================================================== 13 trampilla a las baterías
if modulo("13_Trampilla"):
    h = T.ray_cast(V((0, .60, .2)), V((0, 0, -1)))[0]; M = marco_en(h, (0, 0, 1)); W, H = 190, 130; p = Pieza("Trampilla"); p.caja(0, 0, -.5, W + 16, H + 16, 1.5, MET, .5); p.caja(0, 0, .8, W, H, 1.2, MAR, .5)
    for a in range(-5, 6):
        for c in range(-3, 4):
            if abs(a) < 3 and abs(c) < 2 or abs(a) > 4 and abs(c) > 2: continue
            p.caja(a * 16, c * 17, 1.9, 10, 2.8, 1, MET, 0, 45 if (a + c) % 2 else -45)
    p.caja(0, 0, 1.9, 74, 40, .5, MET, .2); p.texto("BATERÍAS", 0, 10, 2.3, 9, NEG, 62); p.caja(0, -8, 2.2, 40, 8, .3, NEG)
    for a in (-1, 0, 1):
        for c in (-1, 1): p.remache(a * 88, c * (H / 2 + 4), 1, r=2.4)
    for a in (-1, 1): p.remache(a * (W / 2 + 4), 0, 1, r=2.4)
    p.crea(M)

# ====================================================================== 01 remaches en los bordes de los paneles del casco
if modulo("01_Remaches"):
    ZON = {"Medio_NE": (.545, .605, .423), "Medio_NO": (-.545, .605, .423), "Medio_SE": (.545, -.605, .423), "Medio_SO": (-.545, -.605, .423), "Bajo_E": (.731, 0, .112), "Bajo_O": (-.731, 0, .112), "Bajo_NE": (.521, .579, .111), "Bajo_NO": (-.521, .579, .111),
           "Bajo_SE": (.521, -.579, .111), "Bajo_SO": (-.521, -.579, .111), "Alto_E": (.59, 0, .715), "Alto_O": (-.59, 0, .715), "Alto_NE": (.42, .467, .715), "Alto_NO": (-.42, .467, .715), "Alto_SE": (.42, -.467, .715), "Alto_SO": (-.42, -.467, .715), "Alto_S": (0, -.655, .715),
           "Cama_Fondo": (0, -1.18, .423), "Cama_E": (.325, -1.015, .423), "Cama_O": (-.325, -1.015, .423), "Pasillo_E": (.325, 1.05, .423), "Pasillo_O": (-.325, 1.05, .423), "Cabina_E": (.325, 1.346, .423), "Cabina_O": (-.325, 1.346, .423)}
    QUAD = {"Ventana_E": [(.741, -.287, .541), (.741, .287, .541), (.788, .309, .305), (.788, -.309, .305)], "Ventana_O": [(-.741, .287, .541), (-.741, -.287, .541), (-.788, -.309, .305), (-.788, .309, .305)], "Alto_N": [(-.269, .785, .615), (.269, .785, .615), (.17, .526, .814), (-.17, .526, .814)]}
    pol = [(Mc @ f.center, f) for f in casco.data.polygons if f.area > .04]
    for k, c in ZON.items():
        d, f = min(((q - V(c)).length, f.index) for q, f in pol); f = casco.data.polygons[f]
        if d > .02 or len(f.vertices) != 4: print("AVISO: no encuentro el panel", k, round(d, 3)); continue
        QUAD[k] = [tuple(Mc @ casco.data.vertices[i].co) for i in f.vertices]
    propios = {o.name for o in raiz.all_objects}; previos = [arbol(o) for o in D if o.type == "MESH" and o != casco and o.name not in propios and o.data.polygons]; tot = 0
    for k, q in QUAD.items():
        q = [V(a) for a in q]; c = sum(q, V()) / 4; n = (q[1] - q[0]).cross(q[2] - q[0]).normalized(); interior = V((0, max(-1.0, min(1.25, c.y)) if abs(c.y) > .9 else 0, .42)); n = n if n.dot(interior - c) > 0 else -n
        M = marco_en(c, n); Mi = M.inverted(); L = [Mi @ a / MM for a in q]; p = Pieza("Remaches_" + k); hechos = 0; ins = []
        for a, b_, e in zip(L[-1:] + L[:-1], L, L[1:] + L[:1]):          # esquina metida hacia dentro
            u, v = (a - b_).normalized(), (e - b_).normalized(); s = math.sin(u.angle(v)); ins.append(b_ + (u + v) * (12 / s))
        for a, b_ in zip(ins, ins[1:] + ins[:1]):
            m = max(1, round((b_ - a).length / 44))
            for i in range(m):
                r = a.lerp(b_, i / m); z = apoya(M, r.x, r.y)
                if z is None: continue
                w = M @ (V((r.x, r.y, z)) * MM)
                if any((t.find_nearest(w, .006)[0]) is not None for t in previos): continue
                p.remache(r.x, r.y, z, MET, 3.1); hechos += 1
        if hechos: p.crea(M); tot += hechos
        else: p.bm.free()
    print("REMACHES", tot)

for n, p, w in AJENAS:
    if n in D and p in D: D[n].parent = D[p]; D[n].matrix_parent_inverse = Matrix(); D[n].matrix_world = w; print("RECOLOCO", n, "en", p)
    else: print("AVISO:", n, "se queda sin", p)
# ---------- comprobaciones
bpy.context.view_layer.update(); mios = [o for o in raiz.all_objects if o.type == "MESH"]; otros = [(o.name, arbol(o)) for o in D if o.type == "MESH" and o not in mios and o != casco and o.data.polygons]; tris = 0; ar = {}
for o in mios: ar[o.name] = arbol(o); tris += sum(len(f.vertices) - 2 for f in o.data.polygons)
def fam(o):
    while o.parent: o = o.parent
    return o.name
for o in mios:
    c = [n for n, t in otros if ar[o.name].overlap(t)] + [q.name for q in mios if q.name > o.name and fam(q) != fam(o) and not (o.name.startswith("Remaches") or q.name.startswith("Remaches")) and ar[o.name].overlap(ar[q.name])]
    if c: print("CHOCA", o.name, "con", c[:6])
for c in raiz.children: print("COLECCION %s: %d objetos, %d triangulos" % (c.name, len(c.objects), sum(len(f.vertices) - 2 for o in c.objects for f in o.data.polygons)))
print("TOTAL %d objetos, %d triangulos" % (len(mios), tris))
if "--save" in sys.argv:
    bpy.ops.wm.save_mainfile(); print("GUARDADO")
