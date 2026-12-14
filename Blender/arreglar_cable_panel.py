# arreglar_cable_panel.py
# El cable Cable_Panel (ya convertido a malla) entraba en su conector de la caja
# de palancas doblándose justo encima, así que la curva se metía por el borde del
# conector. Esto rehace solo el último tramo de la malla: sale recto del conector
# siguiendo su eje y luego se curva suavemente hasta unirse al cable de siempre.
# El resto del cable no se toca.
#
# Uso: blender -b Capsula.blend --python arreglar_cable_panel.py -- --save
#      (o Scripting -> Run Script)

import bpy, sys
from mathutils import Vector
from mathutils.bvhtree import BVHTree

CABLE = "Cable_Panel"
CONECTOR = "Cable_Conector_Panel"
RECTO = 0.015        # tramo recto por encima del conector
LARGO_ARREGLO = 0.20 # longitud (desde la punta) que se rehace
SUAVIZAR_ANTES = 8   # anillos antes de ese tramo que también se suavizan

o = bpy.data.objects[CABLE]; me = o.data; M = o.matrix_world; Mi = M.inverted()
con = bpy.data.objects[CONECTOR]
CM = con.matrix_world
ax = (CM.to_3x3() @ Vector((0, 0, 1))).normalized()
zs = [v.co.z for v in con.data.vertices]
tope = CM @ Vector((0, 0, max(zs)))          # centro de la boca del conector
base = CM @ Vector((0, 0, min(zs)))

# anillos de 10 vértices; el 0 es una copia del último
K = 10
vs = [M @ v.co for v in me.vertices]
n = len(vs) // K
anillos = [list(range(i * K, i * K + K)) for i in range(n)]
C = [sum((vs[j] for j in r), Vector()) / K for r in anillos]
camino = list(range(1, n))
if (C[camino[0]] - tope).length < (C[camino[-1]] - tope).length:
    camino.reverse()                          # que el camino acabe en el conector
assert (C[camino[-1]] - C[0]).length < 1e-4, "estructura de anillos inesperada"

P = [C[i] for i in camino]
# punto donde empieza el arreglo
acum = 0.0; j = len(P) - 1
while j > 0 and acum < LARGO_ARREGLO:
    acum += (P[j] - P[j - 1]).length; j -= 1
A = P[j]; tA = (P[j + 1] - P[j - 1]).normalized()
B = tope + ax * RECTO
E = P[-1]                                     # punta (dentro del conector): igual
# Bezier A->B (llega bajando por el eje) + recta B->E
h1 = (B - A).length * 0.35; h2 = 0.05
b0, b1, b2, b3 = A, A + tA * h1, B + ax * h2, B
def bez(t):
    s = 1 - t
    return b0 * s**3 + b1 * 3 * s * s * t + b2 * 3 * s * t * t + b3 * t**3
muestras = [bez(i / 200) for i in range(201)]
largo_e = (B - E).length
for i in range(1, 41):
    muestras.append(B.lerp(E, i / 40))
L = [0.0]
for a, b in zip(muestras, muestras[1:]): L.append(L[-1] + (b - a).length)
def en(s):
    for i in range(1, len(L)):
        if L[i] >= s:
            t = (s - L[i - 1]) / ((L[i] - L[i - 1]) or 1)
            return muestras[i - 1].lerp(muestras[i], t)
    return muestras[-1]
# distribuir los anillos j..fin en el camino nuevo, conservando su separación relativa
viejo = [0.0]
for a, b in zip(P[j:], P[j + 1:]): viejo.append(viejo[-1] + (b - a).length)
nuevoP = [en(s / viejo[-1] * L[-1]) for s in viejo]

# suavizar también un poco antes de A (el cable traía un pico ahí), sin tocar
# el tramo recto que entra en el conector
j0 = max(1, j - SUAVIZAR_ANTES)
nuevoP = P[j0:j] + nuevoP
fijos_final = sum(1 for p in nuevoP if (p - tope).dot(ax) < 0.004)
for _ in range(15):
    Q = [p.copy() for p in nuevoP]
    for i in range(1, min(len(nuevoP) - fijos_final - 1, (j - j0) + 4)):
        nuevoP[i] = Q[i] + ((Q[i - 1] + Q[i + 1]) * 0.5 - Q[i]) * 0.5
j = j0

def tang(lst, i):
    a = lst[max(i - 1, 0)]; b = lst[min(i + 1, len(lst) - 1)]
    return (b - a).normalized()
viejoP = P[j:]
for k, ring in enumerate(camino[j:]):
    tv = tang(viejoP, k); tn = tang(nuevoP, k)
    q = tv.rotation_difference(tn)
    for vi in anillos[ring]:
        w = nuevoP[k] + q @ (vs[vi] - viejoP[k])
        me.vertices[vi].co = Mi @ w
# el anillo 0 es copia del último
for a, b in zip(anillos[0], anillos[camino[-1]]):
    me.vertices[a].co = me.vertices[b].co.copy()
me.update()

# comprobación: distancia del eje del cable al borde del conector y al casco
dg = bpy.context.evaluated_depsgraph_get()
def arbol(ob):
    ev = ob.evaluated_get(dg); m = ev.to_mesh(); W = ob.matrix_world
    t = BVHTree.FromPolygons([W @ v.co for v in m.vertices], [list(p.vertices) for p in m.polygons])
    ev.to_mesh_clear(); return t
radio = (vs[anillos[camino[0]][0]] - C[camino[0]]).length
tc = arbol(con); tcasco = arbol(bpy.data.objects["Plane.001"]); tcube = arbol(bpy.data.objects["Cube"])
peor_con = min(tc.find_nearest(p)[3] for p in nuevoP if (p - tope).dot(ax) > 0.001)
peor_casco = min(tcasco.find_nearest(p)[3] for p in nuevoP)
peor_cube = min(tcube.find_nearest(p)[3] for p in nuevoP if (p - tope).dot(ax) > 0.001)
print("ARREGLO %s: %d anillos rehechos (%.3f m). radio %.4f. Distancia del eje: conector %.4f, casco %.4f, caja %.4f"
      % (CABLE, len(nuevoP), viejo[-1], radio, peor_con, peor_casco, peor_cube))

if "--save" in sys.argv:
    bpy.ops.wm.save_mainfile(); print("GUARDADO")
