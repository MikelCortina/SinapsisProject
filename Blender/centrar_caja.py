# centrar_caja.py
# Lleva la caja/servidor del techo (parte de Plane.001) al centro de la cápsula, con todo lo que cuelga de ella:
#   - vértices de la caja en Plane.001 (cilindro alrededor de su eje, por encima de z 0.69)
#   - las clavijas Cable_Conector_Caja_*
#   - los cables conectados a esas clavijas: se deforman, no se rehacen. El extremo de la caja se mueve entero y el
#     desplazamiento se reparte según el avance horizontal hacia el otro extremo, hasta 0 allí: las caídas verticales
#     siguen verticales y las curvas conservan su forma.
# Los cables sueltos (Cable_Suelto_*) NO se tocan aquí: después hay que volver a ejecutar cables_sueltos.py.
# Centro de la cápsula = centro del anillo del techo (vértices de Plane.001 a z ~0.80), que coincide con la mesa.
# Idempotente: si la caja ya está centrada, no hace nada.
# Uso: blender -b Capsula.blend --python centrar_caja.py -- --save   (--prueba: solo informa, no cambia nada)
import bpy, bmesh, sys
from mathutils import Vector
from mathutils.kdtree import KDTree

R_CAJA, Z_CAJA = 0.06, 0.69
pl = bpy.data.objects["Plane.001"]
M, Mi = pl.matrix_world, pl.matrix_world.inverted()
prueba = "--prueba" in sys.argv

def eje_caja():
    cs = [bpy.data.objects[n].matrix_world.translation for n in
          ("Cable_Conector_Caja_EEG", "Cable_Conector_Caja_Panel", "Cable_Conector_Caja_Tele_1", "Cable_Conector_Caja_Tele_2")]
    c = sum(cs, Vector()) / 4
    return Vector((c.x, c.y, 0))

vs = [M @ v.co for v in pl.data.vertices]
anillo = [v for v in vs if abs(v.z - 0.80) < 0.01]
centro = Vector(((min(v.x for v in anillo) + max(v.x for v in anillo)) / 2,
                 (min(v.y for v in anillo) + max(v.y for v in anillo)) / 2, 0))
E = eje_caja()
D = centro - E
print("CENTRO cápsula %s  eje caja %s  desplazamiento %s" % (tuple(round(a, 4) for a in centro),
      tuple(round(a, 4) for a in E), tuple(round(a, 4) for a in D)))
if D.length < 1e-4:
    print("La caja ya está centrada"); sys.exit(0) if bpy.app.background else None

# --- vértices de la caja
sel = {i for i, v in enumerate(vs) if v.z > Z_CAJA and (Vector((v.x, v.y, 0)) - E).length < R_CAJA}
mixtas = [p for p in pl.data.polygons if 0 < sum(1 for i in p.vertices if i in sel) < len(p.vertices)]
zs_mix = sorted({round(vs[i].z, 3) for p in mixtas for i in p.vertices})
print("CAJA %d vértices; caras que se estiran (unen caja y resto): %d  z %s" % (len(sel), len(mixtas), zs_mix))

# --- cables conectados a la caja
clav = [o for o in bpy.data.objects if o.name.startswith("Cable_Conector_Caja_")]
def eje_cable(o):
    import collections
    me = o.data; W = o.matrix_world; p = [W @ v.co for v in me.vertices]
    par = list(range(len(p)))
    def f(x):
        while par[x] != x: par[x] = par[par[x]]; x = par[x]
        return x
    for e in me.edges:
        a, b = e.vertices
        if (p[a] - p[b]).length < 0.0019: par[f(a)] = f(b)
    g = collections.defaultdict(list)
    for i, v in enumerate(p): g[f(i)].append(v)
    return [sum(l, Vector()) / len(l) for l in g.values() if len(l) >= 6], p
cables = []
for o in bpy.data.objects:
    if o.type != 'MESH' or not o.name.startswith("Cable_") or o.name.startswith(("Cable_Conector", "Cable_Suelto")):
        continue
    cs, p = eje_cable(o)
    if len(cs) < 10: continue
    # extremos del eje: los dos centros más alejados entre sí (aprox: el más cercano/lejano a la caja)
    cerca = min(cs, key=lambda c: min((c - k.matrix_world.translation).length for k in clav))
    dmin = min((cerca - k.matrix_world.translation).length for k in clav)
    if dmin > 0.03: continue
    lejos = max(cs, key=lambda c: (c - cerca).length)
    cables.append((o, cs, p, cerca, lejos))
print("CABLES a deformar:", [c[0].name for c in cables])

if prueba:
    sys.exit(0)

for i in sel:
    pl.data.vertices[i].co = Mi @ (vs[i] + D)
pl.data.update()
for k in clav:
    k.location += D          # sin padre: location es mundo
for o, cs, p, A, B in cables:
    u = Vector((B.x - A.x, B.y - A.y, 0)); h = u.length; u.normalize()
    kd = KDTree(len(cs))
    for j, c in enumerate(cs): kd.insert(c, j)
    kd.balance()
    peso = [1.0 - max(0.0, min(1.0, (c - A).dot(u) / h)) for c in cs]
    Wi = o.matrix_world.inverted()
    for v, q in zip(o.data.vertices, p):
        _, j, _ = kd.find(q)
        v.co = Wi @ (q + D * peso[j])
    o.data.update()
print("HECHO: caja, %d clavijas y %d cables movidos" % (len(clav), len(cables)))
if "--save" in sys.argv:
    bpy.ops.wm.save_mainfile(); print("GUARDADO")
