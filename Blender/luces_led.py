# Luces LED de pared de la cápsula.
#  - A la luz original (group990182483) le añade "Luz_Cables": en cada extremo, un conector claro por tubo
#    en la cara final de la barra oscura trasera y un cable que sale de la punta del tubo y hace una U hasta él.
#  - Copia la luz (con sus cables) centrada en otras paredes inclinadas y en la delantera (173),
#    con la misma orientación relativa a su pared que tenga la original respecto a la suya (cara 175).
# Solo borra/rehace objetos "Luz_*". Uso: blender -b Capsula.blend --python luces_led.py -- --save
import bpy, bmesh, sys, math
from mathutils import Vector, Matrix

LUZ = 'group990182483'
PARED_ORIGINAL = (175,)
PAREDES_NUEVAS = {'Luz_LED_2': (178,), 'Luz_LED_3': (177,), 'Luz_LED_4': (174,)}   # diagonales: (-X,+Y), (+X,+Y), (+X,-Y) sobre el panel de palancas

L = bpy.data.objects[LUZ]
P = bpy.data.objects['Plane.001']

for o in [o for o in bpy.data.objects if o.name.startswith('Luz_')]:
    bpy.data.objects.remove(o, do_unlink=True)
for me in [m for m in bpy.data.meshes if m.name.startswith('Luz_') and m.users == 0]:
    bpy.data.meshes.remove(me)

def mat(nombre):
    return L.data.materials[nombre] if nombre in L.data.materials else bpy.data.materials[nombre]
MAT_CONECTOR = bpy.data.materials['mat25']   # gris claro
MAT_CABLE = bpy.data.materials['mat17']      # oscuro

# ---------- geometría de cables y conectores (coordenadas locales de la malla de la luz) ----------
TUBOS_X = (-0.158, 0.162)
TUBO_Y = -0.017
EXTREMOS = ((+1, 0.914, 0.906), (-1, -0.901, -0.984))   # (sentido, punta del tubo, cara final)
CON_Y, CON_R, CON_RB, CON_L = 0.15, 0.028, 0.036, 0.05
CABLE_R, CURVA = 0.012, 0.09

bm = bmesh.new()

def cilindro(c, eje, r, z0, z1, lados=12, mi=0):
    vs0 = []; vs1 = []
    for i in range(lados):
        a = 2 * math.pi * i / lados
        off = Vector((math.cos(a) * r, math.sin(a) * r, 0))
        vs0.append(bm.verts.new(c + off + eje * z0)); vs1.append(bm.verts.new(c + off + eje * z1))
    for i in range(lados):
        j = (i + 1) % lados
        bm.faces.new((vs0[i], vs0[j], vs1[j], vs1[i])).material_index = mi
    bm.faces.new(list(reversed(vs0))).material_index = mi
    bm.faces.new(vs1).material_index = mi

def tubo_bezier(p0, p1, p2, p3, r, segs=28, lados=8, mi=1):
    pts = [];tans = []
    for k in range(segs + 1):
        t = k / segs; u = 1 - t
        pts.append(u**3 * p0 + 3 * u * u * t * p1 + 3 * u * t * t * p2 + t**3 * p3)
        tans.append((3 * u * u * (p1 - p0) + 6 * u * t * (p2 - p1) + 3 * t * t * (p3 - p2)).normalized())
    n = Vector((1, 0, 0))
    anillos = []
    for p, tg in zip(pts, tans):
        n = (n - tg * n.dot(tg)).normalized(); b = tg.cross(n)
        anillos.append([bm.verts.new(p + (n * math.cos(2 * math.pi * i / lados) + b * math.sin(2 * math.pi * i / lados)) * r) for i in range(lados)])
    for a, c in zip(anillos, anillos[1:]):
        for i in range(lados):
            j = (i + 1) % lados
            bm.faces.new((a[i], a[j], c[j], c[i])).material_index = mi
    bm.faces.new(list(reversed(anillos[0]))).material_index = mi
    bm.faces.new(anillos[-1]).material_index = mi

for s, z_tubo, z_cara in EXTREMOS:
    eje = Vector((0, 0, s))
    for x in TUBOS_X:
        base = Vector((x, CON_Y, z_cara))
        cilindro(base, eje, CON_R, 0, CON_L * s * s, mi=0)                      # cuerpo del conector
        cilindro(base, eje, CON_RB, CON_L * 0.65, CON_L, mi=0)                  # collarín
        p0 = Vector((x, TUBO_Y, z_tubo))
        p3 = Vector((x, CON_Y, z_cara + s * CON_L * 0.8))
        tubo_bezier(p0, p0 + eje * CURVA, p3 + eje * CURVA, p3, CABLE_R)
# (cilindro usa eje con signo, así que z0/z1 positivos ya salen hacia fuera en ambos extremos)

me = bpy.data.meshes.new('Luz_Cables')
bm.normal_update(); bm.to_mesh(me); bm.free()
me.materials.append(MAT_CONECTOR); me.materials.append(MAT_CABLE)
for p in me.polygons: p.use_smooth = p.material_index == 1

def colgar_cables(luz, nombre):
    c = bpy.data.objects.new(nombre, me)
    for col in luz.users_collection: col.objects.link(c)
    c.parent = luz; c.matrix_parent_inverse = Matrix.Identity(4)
    return c

colgar_cables(L, 'Luz_Cables')

# ---------- copias en las otras paredes ----------
pb = bmesh.new(); pb.from_mesh(P.data); pb.transform(P.matrix_world); pb.faces.ensure_lookup_table()

def marco(caras):
    fs = [pb.faces[i] for i in caras]
    n = sum((f.normal * f.calc_area() for f in fs), Vector()).normalized()
    vs = {v for f in fs for v in f.verts}
    cen = sum((v.co for v in vs), Vector()) / len(vs)
    Z = (Vector((0, 0, 1)) - n * n.z).normalized(); Y = -n; X = Y.cross(Z)
    return Matrix((X, Y, Z)).transposed(), cen, n

W0, _, _ = marco(PARED_ORIGINAL)
R_rel = W0.transposed() @ L.matrix_world.to_3x3().normalized()
vs = [v.co for v in L.data.vertices]
lo = Vector([min(v[i] for v in vs) for i in range(3)]); hi = Vector([max(v[i] for v in vs) for i in range(3)])
ancla = Vector(((lo.x + hi.x) / 2, hi.y, (lo.z + hi.z) / 2))   # centro de la espalda (local)

for nombre, caras in PAREDES_NUEVAS.items():
    W, cen, n = marco(caras)
    R = W @ R_rel
    o = L.copy(); o.name = nombre                      # comparte la malla con la original
    for col in L.users_collection: col.objects.link(o)
    o.rotation_mode = 'XYZ'
    o.matrix_world = Matrix.LocRotScale(Vector(), R, L.scale)
    bpy.context.view_layer.update()
    o.location = cen - (o.matrix_world.to_3x3() @ ancla)
    colgar_cables(o, nombre.replace('Luz_LED', 'Luz_Cables'))
    bpy.context.view_layer.update()
    d = [n.dot(o.matrix_world @ v - cen) for v in vs]
    print('CHEQUEO', nombre, 'centro', tuple(round(x, 3) for x in cen), 'dist pared min/max', round(min(d), 4), round(max(d), 4))

if '--save' in sys.argv:
    bpy.ops.wm.save_mainfile()
