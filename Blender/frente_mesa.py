# Frente alto de la mesa (lado -Y), encima del hueco de las memorias:
#   - respirador: ranuras cortadas en Plane.001 que doblan la esquina inferior (frente -> cara de abajo)
#   - Disquera: unidad de disco empotrada en un hueco cortado en el frente (hijos: _Boton, _LED, _Texto)
#   - Interruptor_1..4: basculantes; la tecla es hija (Interruptor_N_Tecla) y bascula en su X local (+-INCLINA)
# Uso: blender -b Capsula.blend --factory-startup --python frente_mesa.py -- [--save]
# Los cortes solo se hacen una vez (capa de caras "corte_frente"); si ya están, solo se rehacen los objetos.
# Para cambiar los cortes hay que partir de Capsula_backup_antes_frente_mesa.blend.
import bpy, bmesh, sys, math
from mathutils import Vector as V, Matrix
from mathutils.bvhtree import BVHTree

YF, YT, Z0, Z1 = -0.3377, -0.3102, 0.1887, 0.25     # plano del frente, fondo de la cara de abajo, canto inferior y superior
# respirador
RANURAS, PASO, ANCHO = 16, 0.0080, 0.0042
SUBE, ENTRA, HONDO, DESVIO = 0.0180, 0.0190, 0.0125, 0.0012     # lo que sube por el frente, lo que entra por abajo, profundidad, lado inclinado
# disquera
DZ, DW, DH, DHONDO = 0.2300, 31.0, 8.5, 0.0120      # altura del centro (m), medio ancho y medio alto (mm), fondo del hueco (m)
TEXTO = "NEURATEK"
# interruptores
IX, INCLINA = (-0.069, -0.049, 0.049, 0.069), math.radians(9)
ESTADO = (1, -1, 1, 1)
TILE = 0.4
MATS = {"VPC_Marco": ((0.30, 0.31, 0.32), .6), "VPC_Negro": ((0.012, 0.012, 0.014), .5), "VPC_Metal": ((0.62, 0.63, 0.65), .35), "Disquera_LED": ((0.10, 0.75, 0.16), .3), "Interruptor_Tecla": ((0.42, 0.43, 0.43), .45)}
MARCO, NEGRO, METAL, LED, TECLA = range(5)

if bpy.context.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
PRE = ("Disquera", "Interruptor_")
for o in list(bpy.data.objects):
    if o.name.startswith(PRE): bpy.data.objects.remove(o, do_unlink=True)
for m in list(bpy.data.meshes):
    if m.name.startswith(PRE) and not m.users: bpy.data.meshes.remove(m)
casco = bpy.data.objects["Plane.001"]; col = casco.users_collection[0]; M = casco.matrix_world; Mi = M.inverted()

# ------------------------------------------------------------------ cortes
def cortar():
    bm = bmesh.new(); bm.from_mesh(casco.data); bm.faces.ensure_lookup_table()
    if bm.faces.layers.int.get("corte_frente"): print("FM cortes: ya estaban, no se tocan"); bm.free(); return
    abiertas = lambda: sum(len(e.link_faces) == 1 for e in bm.edges)
    raras = lambda: sum(len(e.link_faces) > 2 for e in bm.edges)
    antes = abiertas(), raras(); E = 0.0002
    W = lambda v: M @ v.co
    frente = [f for f in bm.faces if all(abs(W(v).y - YF) < E and W(v).z > Z0 - E for v in f.verts)]
    abajo = [f for f in bm.faces if all(abs(W(v).z - Z0) < E and YF - E < W(v).y < YT + E and abs(W(v).x) < 0.0899 for v in f.verts)]
    if len(abajo) != 1 or not frente or abs(sum(f.calc_area() for f in frente) - (0.1794 + 0.2406) / 2 * (Z1 - Z0)) > 2e-5:
        raise SystemExit("ERROR: el frente de la mesa no es como esperaba (%d y %d caras)" % (len(frente), len(abajo)))
    capa = bm.faces.layers.int.new("corte_frente"); uv = bm.loops.layers.uv.active
    frente = [f for f in bm.faces if all(abs(W(v).y - YF) < E and W(v).z > Z0 - E for v in f.verts)]      # crear la capa invalida las referencias
    abajo = [f for f in bm.faces if all(abs(W(v).z - Z0) < E and YF - E < W(v).y < YT + E and abs(W(v).x) < 0.0899 for v in f.verts)]
    mat = frente[0].material_index; nuevas = []
    vs_ab = list(abajo[0].verts); izq = min((v for v in vs_ab if abs(W(v).y - YF) < E), key=lambda v: W(v).x); der = max((v for v in vs_ab if abs(W(v).y - YF) < E), key=lambda v: W(v).x)
    fi, fd = (next(v for v in vs_ab if abs(W(v).y - YT) < E and W(v).x * s > 0) for s in (-1, 1))
    arriba = sorted({v for f in frente for v in f.verts if abs(W(v).z - Z1) < E}, key=lambda v: W(v).x)
    viejos = {v for f in frente for v in f.verts}
    bmesh.ops.delete(bm, geom=frente + abajo, context="FACES_ONLY")
    nv = lambda x, y, z: bm.verts.new(Mi @ V((x, y, z)))
    def cara(vs, hacia):            # hacia = punto del lado visible
        f = bm.faces.new(vs); f.normal_update()
        if (M.to_3x3() @ f.normal).dot(V(hacia) - M @ f.calc_center_median()) < 0: f.normal_flip()
        nuevas.append(f)
    borde_f, borde_a = [izq], [izq]
    for k in range(RANURAS):
        x0 = (k - (RANURAS - 1) / 2) * PASO - ANCHO / 2; x1 = x0 + ANCHO; i0, i1 = x0 + DESVIO, x1
        o = [[nv(x, YF, Z0 + SUBE), nv(x, YF, Z0), nv(x, YF + ENTRA, Z0)] for x in (x0, x1)]
        d = [[nv(x, YF + HONDO, Z0 + SUBE - .0015), nv(x, YF + HONDO, Z0 + HONDO), nv(x, YF + ENTRA - .0015, Z0 + HONDO)] for x in (i0, i1)]
        p = ((x0 + x1) / 2 + .0005, YF + HONDO * .45, Z0 + HONDO * .45)      # un punto dentro de la ranura
        for j in (0, 1):
            for s in (0, 1): cara([o[s][j], o[s][j + 1], d[s][j + 1], d[s][j]], p)
            cara([d[0][j], d[0][j + 1], d[1][j + 1], d[1][j]], p)
        cara([o[0][0], o[1][0], d[1][0], d[0][0]], p); cara([o[0][2], o[1][2], d[1][2], d[0][2]], p)
        borde_f += [o[0][1], o[0][0], o[1][0], o[1][1]]; borde_a += [o[0][1], o[0][2], o[1][2], o[1][1]]
    # hueco de la disquera
    w, h = DW / 1000, DH / 1000
    bo, fo = ([nv(x, y, DZ + z) for x, z in ((-w, -h), (w, -h), (w, h), (-w, h))] for y in (YF, YF + DHONDO))
    for i in range(4): cara([bo[i], bo[(i + 1) % 4], fo[(i + 1) % 4], fo[i]], (0, YF + DHONDO / 2, DZ))
    cara(fo, (0, YF, DZ))
    def rellena(lazos, n):
        ar = []
        for l in lazos:
            for i in range(len(l)):
                a, b = l[i], l[(i + 1) % len(l)]; ar.append(bm.edges.get((a, b)) or bm.edges.new((a, b)))
        fs = [g for g in bmesh.ops.triangle_fill(bm, edges=ar, use_beauty=True)["geom"] if isinstance(g, bmesh.types.BMFace)]
        for f in fs: f.normal_update()
        fs = list(bmesh.ops.join_triangles(bm, faces=fs, angle_face_threshold=.01, angle_shape_threshold=3.1)["faces"]) + [f for f in fs if f.is_valid]
        fs = list(dict.fromkeys(fs))
        for f in fs:
            f.normal_update()
            if (M.to_3x3() @ f.normal).dot(V(n)) < 0: f.normal_flip()
        nuevas.extend(fs); return sum(f.calc_area() for f in fs)
    aF = rellena([borde_f + [der] + arriba[::-1], bo], (0, -1, 0)); aA = rellena([borde_a + [der, fd, fi]], (0, 0, -1))
    eF = (0.1794 + 0.2406) / 2 * (Z1 - Z0) - RANURAS * ANCHO * SUBE - 4 * w * h; eA = 0.1794 * (YT - YF) - RANURAS * ANCHO * ENTRA
    if abs(aF - eF) > 2e-5 or abs(aA - eA) > 2e-5: raise SystemExit("ERROR: relleno incorrecto (%.6f/%.6f, %.6f/%.6f)" % (aF, eF, aA, eA))
    bmesh.ops.delete(bm, geom=[v for v in viejos if v.is_valid and not v.link_faces], context="VERTS")
    bmesh.ops.delete(bm, geom=[e for e in bm.edges if not e.link_faces and all(abs(W(v).y - YF) < E for v in e.verts)], context="EDGES")
    for f in nuevas:
        f.material_index = mat; f[capa] = 1; f.smooth = False; f.normal_update()
        if uv:
            i = max(range(3), key=lambda i: abs(f.normal[i])); a, b = [(1, 2), (0, 2), (0, 1)][i]
            for l in f.loops: q = M @ l.vert.co; l[uv].uv = (q[a] / TILE, q[b] / TILE)
    print("FM cortes: %d caras nuevas; bordes abiertos %d -> %d, no-manifold %d -> %d" % (len(nuevas), antes[0], abiertas(), antes[1], raras()))
    if abiertas() > antes[0] or raras() > antes[1]: raise SystemExit("ERROR: el corte abre la malla")
    bm.to_mesh(casco.data); bm.free(); casco.data.update()
cortar()

# ------------------------------------------------------------------ piezas (mm; X derecha, Y arriba, Z hacia fuera, z=0 en la pared)
mats = []
for n, (c, ru) in MATS.items():
    m = bpy.data.materials.get(n)
    if not m:
        m = bpy.data.materials.new(n); m.use_nodes = True; m.diffuse_color = (*c, 1); m.roughness = ru
        p = next(q for q in m.node_tree.nodes if q.type == "BSDF_PRINCIPLED")
        p.inputs["Base Color"].default_value = (*c, 1); p.inputs["Roughness"].default_value = ru
    mats.append(m)
def serie(bm, anillos, mat, t0=True, t1=True, mat1=None):
    an = [[bm.verts.new(p) for p in a] for a in anillos]; n = len(an[0])
    c = [bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i])) for a, b in zip(an, an[1:]) for i in range(n)]
    if t0: c.append(bm.faces.new(an[0]))
    if t1: c.append(bm.faces.new(an[-1]))
    bmesh.ops.recalc_face_normals(bm, faces=c)
    for f in c: f.material_index = mat
    if mat1 is not None: c[-1].material_index = mat1
def R(x0, x1, y0, y1, z): return [V((x0, y0, z)), V((x1, y0, z)), V((x1, y1, z)), V((x0, y1, z))]
def bloque(bm, x0, x1, y0, y1, z0, z1, mat, b=0.25):
    serie(bm, [R(x0, x1, y0, y1, z0), R(x0, x1, y0, y1, z1 - b), R(x0 + b, x1 - b, y0 + b, y1 - b, z1)], mat)
def malla(bm, nombre, suave=35):
    bmesh.ops.scale(bm, vec=(0.001,) * 3, verts=bm.verts); bm.normal_update()
    for f in bm.faces: f.smooth = True
    for e in bm.edges: e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(0) < math.radians(suave)
    uv = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        i = max(range(3), key=lambda i: abs(f.normal[i])); a, b = [(1, 2), (0, 2), (0, 1)][i]
        for l in f.loops: l[uv].uv = (l.vert.co[a] / TILE, l.vert.co[b] / TILE)
    m = bpy.data.meshes.new(nombre); bm.to_mesh(m); bm.free()
    for q in mats: m.materials.append(q)
    return m
def objeto(nombre, me, padre=None, loc=(0, 0, 0), mundo=None):
    o = bpy.data.objects.new(nombre, me); col.objects.link(o)
    if padre: o.parent = padre; o.location = V(loc) / 1000
    if mundo: o.matrix_world = mundo
    return o
BASE = lambda x, z: Matrix.Translation((x, YF, z)) @ Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0))).to_4x4()

# --- disquera: cuerpo con junta de 0,35 mm, ranura para el disco arriba y panel abajo
bm = bmesh.new(); J = 0.35; X, Y = DW - J, DH - J; F = 0.7
serie(bm, [R(-DW + .02, DW - .02, -DH + .02, DH - .02, -3.0), R(-DW + .02, DW - .02, -DH + .02, DH - .02, -2.9)], NEGRO)     # fondo oscuro de la junta
caras = []
def lazo(p): return [bm.verts.new(q) for q in p]
def une(a, b, mt):
    for i in range(4): f = bm.faces.new((a[i], a[(i + 1) % 4], b[(i + 1) % 4], b[i])); f.material_index = mt; caras.append(f)
L0, L1, L2 = lazo(R(-X, X, -Y, Y, -8)), lazo(R(-X, X, -Y, Y, F - .4)), lazo(R(-X + .4, X - .4, -Y + .4, Y - .4, F))
une(L0, L1, MARCO); une(L1, L2, MARCO); f = bm.faces.new(L0); f.material_index = MARCO; caras.append(f)
lz = [L2]
for (x0, x1, y0, y1), hondo, mt in (((-28.6, 28.6, 4.3, 6.3), -6.5, NEGRO), ((-28.6, 28.6, -6.7, 3.0), -1.6, MARCO)):
    a, b, c = lazo(R(x0, x1, y0, y1, F)), lazo(R(x0 + .35, x1 - .35, y0 + .35, y1 - .35, F - .5)), lazo(R(x0 + .35, x1 - .35, y0 + .35, y1 - .35, hondo))
    une(a, b, MARCO); une(b, c, mt); f = bm.faces.new(c); f.material_index = mt; caras.append(f); lz.append(a)
ar = [bm.edges.get((l[i], l[(i + 1) % 4])) for l in lz for i in range(4)]
for g in bmesh.ops.triangle_fill(bm, edges=ar, use_beauty=True)["geom"]:
    if isinstance(g, bmesh.types.BMFace): g.material_index = MARCO; caras.append(g)
bmesh.ops.recalc_face_normals(bm, faces=caras)
assert all(len(e.link_faces) == 2 for e in bm.edges), "disquera abierta"
bloque(bm, -27.6, 27.6, -5.7, 2.0, -1.7, 0.35, MARCO, .45)                  # panel en relieve
bloque(bm, -27.6, 27.6, 4.95, 5.2, -6.0, -0.6, MARCO, .08)                  # labio de la ranura
for k in range(3): bloque(bm, 11.2 + k * 1.1, 11.7 + k * 1.1, -4.2, .6, .2, .6, NEGRO, .05)    # tres rayitas junto al logo
disq = objeto("Disquera", malla(bm, "Disquera"), mundo=BASE(0, DZ))
bm = bmesh.new(); bloque(bm, -3.2, 3.2, -1.2, 1.2, -1.0, .75, TECLA, .3); objeto("Disquera_Boton", malla(bm, "Disquera_Boton"), disq, (22.6, -2.9, .35))
bm = bmesh.new(); bloque(bm, -1.1, 1.1, -.45, .45, -.3, .25, LED, .12); objeto("Disquera_LED", malla(bm, "Disquera_LED"), disq, (24.7, .4, .35))
cu = bpy.data.curves.new("tmp_texto", "FONT"); cu.body = TEXTO; cu.size = 5.2; cu.extrude = .14; cu.align_x = "CENTER"; cu.align_y = "CENTER"; cu.space_character = 1.12; cu.resolution_u = 3
to = bpy.data.objects.new("tmp_texto", cu); col.objects.link(to); bpy.context.view_layer.update()
mt = bpy.data.meshes.new_from_object(to.evaluated_get(bpy.context.evaluated_depsgraph_get())); bm = bmesh.new(); bm.from_mesh(mt); bpy.data.meshes.remove(mt); bpy.data.objects.remove(to); bpy.data.curves.remove(cu)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.0005)
for f in bm.faces: f.material_index = NEGRO
ancho = max(v.co.x for v in bm.verts) - min(v.co.x for v in bm.verts)
objeto("Disquera_Texto", malla(bm, "Disquera_Texto", 20), disq, (-8.5, -1.85, .42))

# --- interruptores: bisel con hueco + tecla en V que bascula
bm = bmesh.new()
serie(bm, [R(-4.6, 4.6, -8.2, 8.2, -.2), R(-4.6, 4.6, -8.2, 8.2, .9), R(-4.1, 4.1, -7.7, 7.7, 1.4), R(-3.3, 3.3, -6.5, 6.5, 1.4), R(-3.3, 3.3, -6.5, 6.5, .1)], MARCO, mat1=NEGRO)
m_base = malla(bm, "Interruptor_Base")
bm = bmesh.new()
per = [(-6.1, -1.0), (-6.1, 2.1), (-5.8, 2.45), (-3, 1.75), (0, 1.5), (3, 1.75), (5.8, 2.45), (6.1, 2.1), (6.1, -1.0)]
serie(bm, [[V((x, y * e, z - dz)) for y, z in per] for x, e, dz in ((-3.0, .985, .25), (-2.7, 1, 0), (2.7, 1, 0), (3.0, .985, .25))], TECLA)
bloque(bm, -.2, .2, 2.9, 4.7, 1.2, 2.32, NEGRO, .04)                       # marca I
n = 16; an = [[V((r * math.cos(2 * math.pi * k / n), -3.8 + r * math.sin(2 * math.pi * k / n), z + (3.8 - r * math.sin(2 * math.pi * k / n) - 3.8) * .12)) for k in range(n)] for r, z in ((.95, 1.6), (.95, 2.09), (.6, 2.09), (.6, 1.6))]
serie(bm, an + [an[0]], NEGRO, False, False); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)   # marca O
m_tec = malla(bm, "Interruptor_Tecla")
for i, (x, e) in enumerate(zip(IX, ESTADO)):
    b = objeto("Interruptor_%d" % (i + 1), m_base, mundo=BASE(x, DZ)); t = objeto("Interruptor_%d_Tecla" % (i + 1), m_tec, b, (0, 0, 1.2)); t.rotation_euler.x = INCLINA * e
bpy.context.view_layer.update()

# ------------------------------------------------------------------ comprobaciones
def arb(o): return BVHTree.FromPolygons([o.matrix_world @ v.co for v in o.data.vertices], [tuple(q.vertices) for q in o.data.polygons])
mios = [o for o in bpy.data.objects if o.name.startswith(PRE)]; tc = arb(casco)
print("FM triangulos:", sum(len(q.vertices) - 2 for o in mios for q in o.data.polygons), " ancho del texto %.1f mm" % ancho)
otros = [(o.name, arb(o), [o.matrix_world @ v.co for v in o.data.vertices]) for o in bpy.data.objects if o.type == "MESH" and len(o.data.polygons) and o != casco and o not in mios]
for o in mios:
    if o.parent and o.parent not in mios: continue
    t = arb(o); d, n = min((min(min(tt.find_nearest(o.matrix_world @ v.co)[3] for v in o.data.vertices), min(t.find_nearest(p)[3] for p in ps)), n) for n, tt, ps in otros)
    print("FM %s: lo mas cercano %s a %.1f mm" % (o.name, n, d * 1000))
if "--save" in sys.argv:
    bpy.ops.wm.save_mainfile(); print("GUARDADO")
