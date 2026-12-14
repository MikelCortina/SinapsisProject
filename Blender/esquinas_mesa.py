# Repite en las 8 esquinas de la mesa central lo que se hizo a mano en una de ellas:
# la tira del suelo que sale de cada esquina "sube" por el chaflán de la mesa. Sus vértices del borde de la mesa se
# separan un poco (DESPLAZ) hacia fuera, el chaflán vertical se sustituye por caras inclinadas que van del borde
# de arriba de la mesa a esos vértices, y dos triángulos tapan los lados contra las paredes de la mesa.
# Las esquinas ya hechas (vértices de la tira ya separados) se dejan como están.
# Uso:
#   - Con Capsula.blend abierto: pestaña Scripting > Open > Blender/esquinas_mesa.py > Run Script (y guardar).
#   - Sin abrirlo:  blender -b Capsula.blend --python Blender/esquinas_mesa.py -- --guardar
import bpy, bmesh, os, sys
from mathutils import Vector

DESPLAZ = 0.01        # lo que se separa la tira de la mesa (igual que la esquina hecha a mano)
TOL = 0.002
HERE = "C:/Users/mkmik/SinapsisProject/Blender"
sys.path.insert(0, HERE)
import uv_capsula

ob = bpy.data.objects["Plane.001"]
modo = ob.mode
if modo != 'OBJECT':
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='OBJECT')
me = ob.data
bm = bmesh.new(); bm.from_mesh(me)
bm.verts.ensure_lookup_table()

# Tapa de la mesa: la cara grande horizontal con chaflanes (polígono de 20 vértices)
tapa = max((f for f in bm.faces if abs(f.normal.z) > 0.99 and len(f.verts) >= 16), key=lambda f: len(f.verts))
z_top = tapa.verts[0].co.z
anillo = [l.vert for l in tapa.loops]
centro = sum((v.co for v in anillo), Vector()) / len(anillo)
n = len(anillo)
lado_largo = [(anillo[i].co - anillo[(i + 1) % n].co).length > 0.05 for i in range(n)]

# Esquinas = cadenas de vértices unidos por aristas cortas (chaflán)
esquinas, i0 = [], next(i for i in range(n) if lado_largo[i])
cad = []
for k in range(1, n + 1):
    i = (i0 + k) % n
    cad.append(anillo[i])
    if lado_largo[i]:
        esquinas.append(cad); cad = []

def cerca(p, z, r):
    best = None
    for v in bm.verts:
        if abs(v.co.z - z) < 1e-3:
            d = (v.co.xy - p.xy).length
            if d < r and (best is None or d < best[0]): best = (d, v)
    return best

# z de la base de la mesa y de la cara de arriba de las tiras
z_base = min(v.co.z for v in bm.verts if (v.co.xy - anillo[0].co.xy).length < TOL and v is not anillo[0])
zs = sorted({round(v.co.z, 4) for v in bm.verts if (v.co.xy - anillo[0].co.xy).length < 0.02} - {round(z_top, 4), round(z_base, 4)})
z_tira = min(zs, key=lambda z: abs(z - z_base))

mat = None
hechas, nuevas_caras = 0, []
for cad in esquinas:
    top = cad
    bot = [cerca(t.co, z_base, TOL)[1] for t in top]
    tira = [cerca(t.co, z_tira, 0.02) for t in top]
    if any(b is None for b in bot) or any(s is None for s in tira):
        print("ESQUINAS: no encuentro la tira en", tuple(round(c, 3) for c in top[0].co)); continue
    ya = max(d for d, s in tira) > DESPLAZ * 0.5
    tira = [s for d, s in tira]
    if ya:
        # esquina hecha a mano: copiar su material
        for f in bm.faces:
            if set(f.verts) & set(top) and set(f.verts) & set(tira):
                mat = f.material_index
        hechas += 1
        continue
    # dirección de la tira (hacia la pared), media de las aristas largas que salen de sus vértices
    d = Vector((0, 0, 0))
    for s in tira:
        for e in s.link_edges:
            o = e.other_vert(s)
            if abs(o.co.z - z_tira) < 1e-3 and (o.co - s.co).length > 0.1:
                d += (o.co - s.co).normalized()
    d.z = 0
    if d.length < 1e-6: d = (top[len(top) // 2].co - centro); d.z = 0
    d.normalize()
    # quitar lo que hubiera en el chaflán (caras verticales o un intento anterior)
    grupo = set(top) | set(bot) | set(tira)
    borrar = [f for f in bm.faces if f is not tapa and set(f.verts) <= grupo and set(f.verts) & set(top)]
    bmesh.ops.delete(bm, geom=borrar, context='FACES_ONLY')
    for s in tira:
        s.co += d * DESPLAZ
    caras = [[tira[i], top[i], top[i + 1], tira[i + 1]] for i in range(len(top) - 1)]
    caras += [[tira[0], top[0], bot[0]], [top[-1], tira[-1], bot[-1]]]
    for vs in caras:
        f = bm.faces.new(vs)
        f.normal_update()
        fuera = f.calc_center_median() - centro; fuera.z = 0
        if f.normal.dot(fuera) < 0:
            f.normal_flip()
        nuevas_caras.append(f)

for f in nuevas_caras:
    f.material_index = mat if mat is not None else 1
# UVs como el resto de la cápsula (uv_capsula: proyección por cara, coordenadas de mundo)
uv = bm.loops.layers.uv.active or bm.loops.layers.uv.new("UVMap")
mw = ob.matrix_world; nm = mw.to_3x3().inverted_safe().transposed()
for f in nuevas_caras:
    nn = (nm @ f.normal).normalized()
    t, b = uv_capsula.ejes(nn)
    for l in f.loops:
        w = mw @ l.vert.co
        l[uv].uv = (w.dot(t) / uv_capsula.TILE, w.dot(b) / uv_capsula.TILE)

bm.to_mesh(me); bm.free(); me.update()
if modo != 'OBJECT':
    bpy.ops.object.mode_set(mode=modo)
print("ESQUINAS: %d esquinas, %d ya hechas, %d caras nuevas" % (len(esquinas), hechas, len(nuevas_caras)))

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
if "--guardar" in args and bpy.data.filepath:
    bpy.ops.wm.save_mainfile()
