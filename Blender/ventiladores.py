# Ventiladores modelados (aro, rejilla de anillos y radios, buje y aspas) encima de los tubos del suelo:
# cuatro en el hueco de la mesa (dos por lado) y dos en la pared inclinada de enfrente (uno por lado).
# No corta ninguna pared: van apoyados. Las aspas son un objeto hijo con el origen en el eje (giran en su Z local).
# Uso: blender -b Capsula.blend --factory-startup --python ventiladores.py -- [--save]
# Idempotente: borra Ventilador_* y los vuelve a crear.
import bpy, bmesh, sys, math
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

MESA_X, MESA_Z = 0.0695, (0.073, 0.113)     # |x| y alturas en la mesa
PARED_X, PARED_Z = 0.185, (0.075,)          # |x| y altura en la pared

RO, RI = 0.0165, 0.0129     # radio exterior e interior del aro
ALTO = 0.0075               # lo que sobresale el aro
SEG = 32
ANILLOS = (0.35, 0.52, 0.69, 0.86)          # radios de los anillos de la rejilla (en partes de RI)
RADIOS = 16
HILO = 0.0009               # grosor de los alambres
ASPAS = 7
TILE = 0.4                  # escala de UV, como en uv_capsula.py

if bpy.context.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
for o in list(bpy.data.objects):
    if o.name.startswith("Ventilador_"): bpy.data.objects.remove(o, do_unlink=True)
for m in list(bpy.data.meshes):
    if m.name.startswith("Ventilador") and not m.users: bpy.data.meshes.remove(m)

casco = bpy.data.objects["Plane.001"]; col = casco.users_collection[0]
M = casco.matrix_world
arbol = BVHTree.FromPolygons([M @ v.co for v in casco.data.vertices], [tuple(p.vertices) for p in casco.data.polygons])

def torno(bm, perfil, n, cerrado=False, tapa=False):
    """revoluciona (r, z) alrededor de Z; r = 0 no permitido"""
    an = [[bm.verts.new((r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n), z)) for k in range(n)] for r, z in perfil]
    par = list(zip(an, an[1:])) + ([(an[-1], an[0])] if cerrado else [])
    for a, b in par:
        for k in range(n): bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
    if tapa: bm.faces.new(an[-1])
    return an

def barra(bm, puntos, lado, ancho, alto):
    """barra de sección rectangular por una línea de puntos; lado = dirección del ancho"""
    s = []
    for p in puntos:
        s.append([bm.verts.new(p + lado * (a * ancho / 2) + Vector((0, 0, c * alto / 2))) for a, c in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    for a, b in zip(s, s[1:]):
        for k in range(4): bm.faces.new((a[k], a[(k + 1) % 4], b[(k + 1) % 4], b[k]))
    bm.faces.new(s[0]); bm.faces.new(s[-1])

def malla(bm, nombre, angulo=35):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces: f.smooth = True
    for e in bm.edges: e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(0) < math.radians(angulo)
    uv = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        i = max(range(3), key=lambda i: abs(f.normal[i])); a, b = [(1, 2), (0, 2), (0, 1)][i]
        for l in f.loops: l[uv].uv = (l.vert.co[a] / TILE, l.vert.co[b] / TILE)
    m = bpy.data.meshes.new(nombre); bm.to_mesh(m); bm.free(); return m

domo = lambda r: 0.0048 + 0.0016 * (1 - (r / RI) ** 2)

bm = bmesh.new()        # aro + fondo + rejilla + buje
aro = torno(bm, [(RO, -0.001), (RO, 0.0040), (RO - 0.0010, 0.0066), (RO - 0.0022, ALTO), (RI + 0.0006, ALTO - 0.0004), (RI, 0.0060), (RI, 0.0004)], SEG)
bm.faces.new(aro[-1])
for q in ANILLOS:
    r, h = q * RI, HILO / 2
    torno(bm, [(r - h, domo(r) - h), (r + h, domo(r) - h), (r + h, domo(r) + h), (r - h, domo(r) + h)], SEG, cerrado=True)
for k in range(RADIOS):
    a = 2 * math.pi * k / RADIOS; d = Vector((math.cos(a), math.sin(a), 0)); lado = Vector((-d.y, d.x, 0))
    r0 = 0.0024 if k % 2 == 0 else ANILLOS[0] * RI      # la mitad llega al buje y la otra mitad al primer anillo
    rs = [r0] + [q * RI for q in ANILLOS if q * RI > r0 + 1e-5] + [RI + 0.0003]
    barra(bm, [d * r + Vector((0, 0, domo(r))) for r in rs], lado, HILO * 0.85, HILO * 0.85)
torno(bm, [(0.0030, domo(0) - 0.0007), (0.0030, domo(0) + 0.0004), (0.0020, domo(0) + 0.0011)], 16, tapa=True)
cuerpo = malla(bm, "Ventilador")

bm = bmesh.new()        # aspas
torno(bm, [(0.0032, 0.0002), (0.0032, 0.0034), (0.0024, 0.0040)], 16, tapa=True)
for k in range(ASPAS):
    a0 = 2 * math.pi * k / ASPAS; ab = math.radians(37)
    caras = []
    for z in (0.0, 0.0004):
        fila = []
        for r, giro in ((0.0028, 0.0), (0.0072, 0.14), (0.0119, 0.30)):      # pala en hoz, inclinada
            fila.append([bm.verts.new((r * math.cos(a0 + giro + s * ab / 2), r * math.sin(a0 + giro + s * ab / 2), 0.0021 - s * 0.0011 + z)) for s in (-1, 0, 1)])
        caras.append(fila)
    ab_, ar = caras
    for i in range(2):
        for j in range(2):
            bm.faces.new((ar[i][j], ar[i + 1][j], ar[i + 1][j + 1], ar[i][j + 1]))
            bm.faces.new((ab_[i][j], ab_[i][j + 1], ab_[i + 1][j + 1], ab_[i + 1][j]))
    borde = lambda c: [c[0][0], c[1][0], c[2][0], c[2][1], c[2][2], c[1][2], c[0][2], c[0][1]]
    p, q = borde(ab_), borde(ar)
    for i in range(8): bm.faces.new((p[i], p[(i + 1) % 8], q[(i + 1) % 8], q[i]))
aspas = malla(bm, "Ventilador_Aspas")

sitios = []
for sg, nom in ((-1, "Izq"), (1, "Der")):
    for i, z in enumerate(MESA_Z): sitios.append(("Mesa_%s_%d" % (nom, i + 1), (sg * MESA_X, -0.5, z), (0, 1, 0)))
    for z in PARED_Z: sitios.append(("Pared_%s" % nom, (sg * PARED_X, -0.6, z), (0, -1, 0)))
hechos = []
for nom, org, dr in sitios:
    h, n, i, d = arbol.ray_cast(Vector(org), Vector(dr))
    if h is None: raise SystemExit("ERROR: no encuentro pared para " + nom)
    if n.dot(Vector(dr)) > 0: n = -n
    z = n.normalized(); y = (Vector((0, 0, 1)) - z * z.z).normalized(); x = y.cross(z)
    # la pared tiene que ser plana bajo todo el aro
    peor = 0
    for k in range(16):
        p = h + (x * math.cos(k * math.pi / 8) + y * math.sin(k * math.pi / 8)) * RO
        q = arbol.ray_cast(p + z * 0.02, -z)[0]
        peor = max(peor, abs((q - p).dot(z)) if q else 9)
    if peor > 0.0005: raise SystemExit("ERROR: %s no cabe en una zona plana (%.4f)" % (nom, peor))
    o = bpy.data.objects.new("Ventilador_" + nom, cuerpo); col.objects.link(o)
    o.matrix_world = Matrix.Translation(h) @ Matrix((x, y, z)).transposed().to_4x4()
    a = bpy.data.objects.new("Ventilador_%s_Aspas" % nom, aspas); col.objects.link(a); a.parent = o
    hechos.append((o, h, z))
bpy.context.view_layer.update()
tri = lambda m: sum(len(p.vertices) - 2 for p in m.polygons)
print("VENTILADOR triangulos por unidad: %d + %d aspas" % (tri(cuerpo), tri(aspas)))
otros = [o for o in bpy.data.objects if o.type == 'MESH' and o != casco and not o.name.startswith("Ventilador_") and len(o.data.polygons)]
for o, h, z in hechos:
    ps = [o.matrix_world @ v.co for v in cuerpo.vertices]; mejor = (9, "")
    for q in otros:
        c = q.matrix_world.inverted()
        if min((q.matrix_world @ Vector(b) - h).length for b in q.bound_box) > 0.6: continue
        t = BVHTree.FromPolygons([q.matrix_world @ v.co for v in q.data.vertices], [tuple(p.vertices) for p in q.data.polygons])
        mejor = min(mejor, (min(t.find_nearest(p)[3] for p in ps[::3]), q.name))
    print("VENTILADOR %s (%.3f,%.3f,%.3f)  lo mas cercano: %s a %.4f" % (o.name, *h, mejor[1], mejor[0]))

if "--save" in sys.argv:
    bpy.ops.wm.save_mainfile(); print("GUARDADO")
