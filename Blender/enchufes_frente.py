# Diez enchufes hundidos en Plane.001, en los dos montantes del frente de la mesa (lado -Y), cinco por lado.
# Mismas medidas que enchufes_caja.py y enchufes_octogono.py: valen las mismas clavijas (Cable_Suelto_Clavija_*, 2 patillas).
# Uso: blender -b Capsula.blend --factory-startup --python enchufes_frente.py -- [--save]
# OJO: modifica Plane.001. Solo funciona con los dos montantes lisos; si ya tienen enchufes, se para sin tocar nada.
import bpy, bmesh, sys, math
from mathutils import Vector as V

R_HUECO, FONDO = 0.0076, 0.003
PATILLA_SEP, RANURA_ANCHO, RANURA_GROSOR, RANURA_FONDO = 0.0045, 0.0042, 0.0013, 0.0012
YF, X_IN, X_OUT = -0.3377, 0.0897, 0.1203
ALTURAS = [0.024 + 0.039 * k for k in range(5)]
SEG, TILE, E = 24, 0.4, 0.0003

if bpy.context.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
casco = bpy.data.objects["Plane.001"]; M = casco.matrix_world; Mi = M.inverted(); me = casco.data
bm = bmesh.new(); bm.from_mesh(me); uv = bm.loops.layers.uv.active
W = lambda v: M @ v.co
contar = lambda: (sum(len(e.link_faces) == 1 for e in bm.edges), sum(len(e.link_faces) > 2 for e in bm.edges))
antes = contar(); nuevas = []
def nv(x, y, z): return bm.verts.new(Mi @ V((x, y, z)))
def cara(vs, hacia):
    f = bm.faces.new(vs); f.normal_update()
    if (M.to_3x3() @ f.normal).dot(V(hacia) - M @ f.calc_center_median()) < 0: f.normal_flip()
    nuevas.append(f)
def rellena(lazos):
    ar = []
    for l in lazos:
        for i in range(len(l)): a, b = l[i], l[(i + 1) % len(l)]; ar.append(bm.edges.get((a, b)) or bm.edges.new((a, b)))
    fs = [g for g in bmesh.ops.triangle_fill(bm, edges=ar, use_beauty=True)["geom"] if isinstance(g, bmesh.types.BMFace)]
    for f in fs:
        f.normal_update()
        if (M.to_3x3() @ f.normal).y > 0: f.normal_flip()           # visibles desde -Y
    nuevas.extend(fs); return sum(f.calc_area() for f in fs)
area_c = SEG / 2 * R_HUECO ** 2 * math.sin(2 * math.pi / SEG)

for s in (-1, 1):
    fs = [f for f in bm.faces if len(f.verts) == 4 and all(abs(W(v).y - YF) < E and X_IN - E < W(v).x * s < X_OUT + E for v in f.verts) and min(W(v).z for v in f.verts) < E]
    if len(fs) != 1: raise SystemExit("ERROR: el montante %s no es una cara lisa (¿ya tiene enchufes?). No se toca nada." % ("izquierdo" if s < 0 else "derecho"))
    f = fs[0]; mat = f.material_index; contorno = list(f.verts); area = f.calc_area(); n0 = len(nuevas)
    y = sum(W(v).y for v in contorno) / 4; x = s * (X_IN + X_OUT) / 2
    bmesh.ops.delete(bm, geom=[f], context="FACES_ONLY"); lazos = [contorno]
    for z in ALTURAS:
        c, d = ([nv(x + R_HUECO * math.cos(2 * math.pi * k / SEG), yy, z + R_HUECO * math.sin(2 * math.pi * k / SEG)) for k in range(SEG)] for yy in (y, y + FONDO))
        for k in range(SEG): cara([c[k], c[(k + 1) % SEG], d[(k + 1) % SEG], d[k]], (x, y + FONDO / 2, z))
        lazos.append(c); fondo = [d]
        for t in (-1, 1):
            xc = x + t * PATILLA_SEP / 2; g, a = RANURA_GROSOR / 2, RANURA_ANCHO / 2
            r, q = ([nv(xc + i * g, yy, z + j * a) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for yy in (y + FONDO, y + FONDO + RANURA_FONDO))
            for k in range(4): cara([r[k], r[(k + 1) % 4], q[(k + 1) % 4], q[k]], (xc, y + FONDO + RANURA_FONDO / 2, z))
            cara(q, (xc, y, z)); fondo.append(r)
        if abs(rellena(fondo) - (area_c - 2 * RANURA_GROSOR * RANURA_ANCHO)) > 1e-7: raise SystemExit("ERROR: fondo mal rellenado")
    if abs(rellena(lazos) - (area - 5 * area_c)) > 1e-6: raise SystemExit("ERROR: montante mal rellenado")
    for f in nuevas[n0:]: f.material_index = mat
for f in nuevas:
    f.smooth = False; f.normal_update()
    if uv:
        i = max(range(3), key=lambda i: abs(f.normal[i])); a, b = [(1, 2), (0, 2), (0, 1)][i]
        for l in f.loops: q = W(l.vert); l[uv].uv = (q[a] / TILE, q[b] / TILE)
desp = contar(); print("EF 10 enchufes, %d caras nuevas; bordes abiertos %d -> %d, no-manifold %d -> %d" % (len(nuevas), antes[0], desp[0], antes[1], desp[1]))
if desp != antes: raise SystemExit("ERROR: el corte abre la malla; no se aplica")
bm.to_mesh(me); bm.free(); me.update(); bpy.context.view_layer.update()
cen = [V((s * (X_IN + X_OUT) / 2, YF, z)) for s in (-1, 1) for z in ALTURAS]
cerca = sorted((min((o.matrix_world @ v.co - c).length for v in o.data.vertices), o.name) for c in cen for o in bpy.data.objects if o.type == "MESH" and o != casco and len(o.data.vertices))[:2]
print("EF lo mas cercano a un enchufe:", [(n, round(d * 1000, 1)) for d, n in cerca], "mm")
if "--save" in sys.argv:
    bpy.ops.wm.save_mainfile(); print("GUARDADO")
