# enchufes_octogono.py
# Igual que enchufes_caja.py pero en el octógono de ARRIBA (el que une la caja del techo con el techo, z ~0.806-0.833):
# un enchufe hundido (hueco redondo cerrado + 2 ranuras de patillas) en el centro de cada una de sus 8 caras.
# Mismas medidas que los de la caja de abajo. Las caras diagonales se usan después para los cables de los LED
# (cables_leds.py).
#
# Uso: blender -b Capsula.blend --python enchufes_octogono.py -- --save
# OJO: modifica Plane.001. Solo funciona sobre el octógono SIN enchufes (8 caras lisas); si ya los tiene, se para.

import bpy, bmesh, sys, math
from mathutils import Vector, Matrix

R_HUECO = 0.0076        # radio de cada enchufe
FONDO = 0.003           # profundidad
SEP_FILAS = 0.0195      # entre filas
PATILLA_SEP = 0.0045    # = cables_sueltos.py
RANURA_ANCHO = 0.0036 + 0.0006
RANURA_GROSOR = 0.0009 + 0.0004
RANURA_FONDO = 0.0012
_cs = [bpy.data.objects[n].matrix_world.translation for n in ("Cable_Conector_Caja_EEG", "Cable_Conector_Caja_Panel",
       "Cable_Conector_Caja_Tele_1", "Cable_Conector_Caja_Tele_2")]
EJE = (sum(_cs, Vector()) / 4).to_2d()  # eje de la caja (aprox.; se recalcula con las caras)

scn = bpy.context.scene

# quitar lo de versiones anteriores de este script
for o in list(bpy.data.objects):
    if o.name.startswith("Octo_Enchufe_"):
        bpy.data.objects.remove(o, do_unlink=True)
for m in list(bpy.data.meshes):
    if m.users == 0 and m.name.startswith("Octo_Enchufe_"): bpy.data.meshes.remove(m)

casco = bpy.data.objects["Plane.001"]
M = casco.matrix_world; Mi = M.inverted()
me = casco.data
bm = bmesh.new(); bm.from_mesh(me)
bm.faces.ensure_lookup_table()

def contar(b):
    return sum(1 for e in b.edges if e.is_boundary), sum(1 for e in b.edges if not e.is_manifold)
borde0 = contar(bm)

# --- las 8 caras laterales de la caja ----------------------------------------------
def es_lateral(f):
    c = M @ f.calc_center_median()
    return (abs(f.normal.z) < 0.1 and 0.03 < (c.xy - EJE).length < 0.06 and 0.80 < c.z < 0.84)
caras = [f for f in bm.faces if es_lateral(f)]       # todas las laterales (también escalones pequeños)
grandes = [f for f in caras if f.calc_area() > 0.0005]  # las 8 caras de verdad: llevan enchufe
if len(grandes) != 8 or any(len(f.verts) != 4 for f in grandes):
    bm.free()
    raise RuntimeError("El octógono no tiene 8 caras lisas (%d grandes, ¿ya tiene enchufes?). No se toca nada." % len(grandes))
zs = [(M @ v.co).z for f in caras for v in f.verts]
Z_BAJO, Z_ALTO = min(zs), max(zs)
EJE = sum(((M @ f.calc_center_median()).xy for f in grandes), Vector((0, 0))) / 8
mat_caja = caras[0].material_index

filas = [(Z_BAJO + Z_ALTO) / 2]           # una fila, centrada en la altura de las caras
if filas[0] - R_HUECO < Z_BAJO + 0.001 or filas[0] + R_HUECO > Z_ALTO - 0.001:
    raise RuntimeError("Los enchufes no caben en la altura del octógono")
print("OCTOGONO eje", tuple(round(v, 4) for v in EJE), "z %.4f..%.4f  filas %s" %
      (Z_BAJO, Z_ALTO, ", ".join("%.4f" % f for f in filas)))

# --- huecos: posición y orientación en cada cara -------------------------------------
huecos = []    # (punto en la cara, matriz 3x3 con Z = hacia fuera)
for f in grandes:
    c = M @ f.calc_center_median()
    n = Vector((c.x - EJE.x, c.y - EJE.y, 0)).normalized()
    fn = (M.to_3x3() @ f.normal).normalized()
    n = fn if fn.dot(n) > 0 else -fn                  # normal hacia fuera (las del casco no son fiables)
    n.z = 0; n.normalize()
    x = Vector((0, 0, 1)).cross(n).normalized(); y = n.cross(x)
    R = Matrix((x, y, n)).transposed()
    for z in filas:
        # punto del plano de la cara a esa altura, en la vertical del centro
        p = Vector((c.x, c.y, z))
        huecos.append((p, R))

# --- pieza temporal: las 8 caras + tapas = prisma cerrado, y booleana ---------------
tm = bmesh.new()
mapa = {}
for f in caras:
    vs = []
    for v in f.verts:
        if v.index not in mapa: mapa[v.index] = tm.verts.new(v.co)
        vs.append(mapa[v.index])
    nf = tm.faces.new(vs); nf.material_index = mat_caja
tm.edges.ensure_lookup_table()
bmesh.ops.holes_fill(tm, edges=[e for e in tm.edges if e.is_boundary], sides=0)
bmesh.ops.recalc_face_normals(tm, faces=tm.faces)
mtemp = bpy.data.meshes.new("Octo_Enchufe_tmp")
tm.to_mesh(mtemp); tm.free()
for m in me.materials: mtemp.materials.append(m)
otemp = bpy.data.objects.new("Octo_Enchufe_tmp", mtemp); scn.collection.objects.link(otemp)
otemp.matrix_world = M

def cortador(nombre, piezas):
    b = bmesh.new()
    for M4, kind, dims in piezas:
        if kind == 'cil':
            r, h = dims
            bmesh.ops.create_cone(b, cap_ends=True, segments=24, radius1=r, radius2=r, depth=h, matrix=M4)
        else:
            bmesh.ops.create_cube(b, size=1.0, matrix=M4 @ Matrix.Diagonal(dims.to_4d()))
    m = bpy.data.meshes.new(nombre); b.to_mesh(m); b.free()
    o = bpy.data.objects.new(nombre, m); scn.collection.objects.link(o)
    return o

def restar(obj, cut):
    mod = obj.modifiers.new("corte", 'BOOLEAN')
    mod.operation = 'DIFFERENCE'; mod.object = cut; mod.solver = 'EXACT'
    mod.material_mode = 'INDEX'
    d2 = bpy.context.evaluated_depsgraph_get(); d2.update()
    nuevo = bpy.data.meshes.new_from_object(obj.evaluated_get(d2))
    viejo = obj.data; obj.modifiers.remove(mod); obj.data = nuevo
    bpy.data.meshes.remove(viejo)
    cm = cut.data; bpy.data.objects.remove(cut); bpy.data.meshes.remove(cm)

piezas = []
for p, R in huecos:
    h = FONDO + 0.003
    piezas.append((Matrix.Translation(p + R @ Vector((0, 0, 0.003 - h / 2))) @ R.to_4x4(), 'cil', (R_HUECO, h)))
restar(otemp, cortador("Octo_Enchufe_corte1", piezas))
piezas = []
for p, R in huecos:
    for sx in (-1, 1):
        c = p + R @ Vector((sx * PATILLA_SEP * 0.5, 0, -FONDO - RANURA_FONDO / 2 + 0.0004))
        piezas.append((Matrix.Translation(c) @ R.to_4x4(), 'box',
                       Vector((RANURA_GROSOR, RANURA_ANCHO, RANURA_FONDO + 0.0008))))
restar(otemp, cortador("Octo_Enchufe_corte2", piezas))

# --- volver a meter la pieza en Plane.001 (sin las tapas) -------------------------
res = otemp.data
nuevas_v = []
cara_quitar = set(f.index for f in caras)
borde_viejo = set(v for f in caras for v in f.verts)
bmesh.ops.delete(bm, geom=caras, context='FACES_ONLY')
idx = {}
eps = 1e-5
def es_tapa(p):
    zs = [(M @ res.vertices[i].co).z for i in p.vertices]
    return (all(abs(z - Z_BAJO) < eps for z in zs) or all(abs(z - Z_ALTO) < eps for z in zs))
uv = bm.loops.layers.uv.active
puestas = 0; caras_nuevas = []
for p in res.polygons:
    if es_tapa(p): continue
    vs = []
    for i in p.vertices:
        if i not in idx:
            idx[i] = bm.verts.new(res.vertices[i].co); nuevas_v.append(idx[i])
        vs.append(idx[i])
    try:
        nf = bm.faces.new(vs)
    except ValueError:
        continue
    nf.material_index = mat_caja; puestas += 1; caras_nuevas.append(nf)
bm.verts.ensure_lookup_table()
nuevas_set = set(nuevas_v)
bmesh.ops.remove_doubles(bm, verts=nuevas_v + list(borde_viejo), dist=eps)
bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.is_valid and not v.link_edges], context='VERTS')
# UV planas por cara (como uv_capsula.py: proyección según el eje dominante, TILE 0.4)
if uv:
    for f in caras_nuevas:
        if not f.is_valid: continue
        n = f.normal; ax = max(range(3), key=lambda i: abs(n[i]))
        a, b = [(1, 2), (0, 2), (0, 1)][ax]
        for l in f.loops:
            w = M @ l.vert.co
            l[uv].uv = (w[a] / 0.4, w[b] / 0.4)
borde1 = contar(bm)
bpy.data.objects.remove(otemp); bpy.data.meshes.remove(res)

print("ENCHUFES: %d huecos, %d caras nuevas. Bordes abiertos antes=%d despues=%d, no-manifold antes=%d despues=%d"
      % (len(huecos), puestas, borde0[0], borde1[0], borde0[1], borde1[1]))
if borde1[0] != borde0[0]:
    bm.free()
    raise RuntimeError("Quedarían agujeros abiertos en Plane.001: no se aplica")
bm.to_mesh(me); bm.free(); me.update()

if "--save" in sys.argv:
    bpy.ops.wm.save_mainfile()
    print("GUARDADO")
