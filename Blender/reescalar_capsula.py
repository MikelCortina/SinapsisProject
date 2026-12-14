# Igual que reescalar.py, pero los vértices que no están en la referencia (retoques posteriores: soporte del volante)
# no saltan con el monitor: su desplazamiento se interpola desde los vecinos (suelo escalado / monitor movido),
# así no se rasgan. El volante se mueve como el vértice de la carcasa más cercano a él.
import bpy, mathutils, sys
from mathutils.kdtree import KDTree
a = sys.argv[sys.argv.index("--")+1:]; REF, OUT = a[0], a[1]
with bpy.data.libraries.load(REF) as (src, dst): dst.meshes = list(src.meshes)
rme = max([m for m in dst.meshes if m], key=lambda m: len(m.vertices))
rv = [mathutils.Vector((-v.co.x, v.co.y, -v.co.z)) for v in rme.vertices]
for m in dst.meshes:
    if m: bpy.data.meshes.remove(m)
kd = KDTree(len(rv)); [kd.insert(p, i) for i, p in enumerate(rv)]; kd.balance()
rmn = [min(p[i] for p in rv) for i in range(3)]; rmx = [max(p[i] for p in rv) for i in range(3)]
shell = bpy.data.objects["Plane.001"]; me = shell.data
nmn = [min(v.co[i] for v in me.vertices) for i in range(3)]; nmx = [max(v.co[i] for v in me.vertices) for i in range(3)]
sc = [(rmx[i]-rmn[i])/(nmx[i]-nmn[i]) for i in range(3)]
def M(p): return mathutils.Vector([rmn[i] + (p[i]-nmn[i])*sc[i] for i in range(3)])
D = {"Monitor": mathutils.Vector((0,-0.529,-0.345)), "Poste": mathutils.Vector((0,-0.412,-0.405))}
TOL = 0.006
disp = {}; free = []; cnt = {}
for v in me.vertices:
    p = v.co.copy()
    cands = [("Carcasa", kd.find(M(p))[2], M(p) - p)] + [(k, kd.find(p - d)[2], -d) for k, d in D.items()]
    k, dist, dv = min(cands, key=lambda t: t[1])
    if dist <= TOL: disp[v.index] = dv
    else: free.append(v.index); k = "libre"
    cnt[k] = cnt.get(k, 0) + 1
nb = {i: [] for i in range(len(me.vertices))}
for e in me.edges:
    i, j = e.vertices; nb[i].append(j); nb[j].append(i)
cur = {i: mathutils.Vector() for i in free}
for it in range(2000):  # interpolación armónica del desplazamiento
    for i in free:
        ns = nb[i]
        if ns: cur[i] = sum(((disp[j] if j in disp else cur[j]) for j in ns), mathutils.Vector()) / len(ns)
disp.update(cur)
orig = [v.co.copy() for v in me.vertices]
for v in me.vertices: v.co = v.co + disp[v.index]
me.update()
print("RESC escala", [round(s,4) for s in sc], "vértices", cnt)
for i in free: print("RESC libre", i, tuple(round(x,3) for x in orig[i]), "desplazado", tuple(round(x,3) for x in disp[i]))
ok = KDTree(len(orig)); [ok.insert(p, i) for i, p in enumerate(orig)]; ok.balance()
for o in bpy.data.objects:
    if o.type == 'MESH' and o != shell:
        o.data.transform(o.matrix_basis); o.matrix_basis = mathutils.Matrix()
        vs = [v.co for v in o.data.vertices]; c = sum(vs, mathutils.Vector()) / len(vs)
        # vértice de la carcasa más cercano entre los "libres" (el soporte) si hay, si no cualquiera
        near = min(free, key=lambda i: (orig[i]-c).length) if free else ok.find(c)[1]
        o.data.transform(mathutils.Matrix.Translation(disp[near])); o.data.update()
        print("RESC", o.name, "movido como el vértice", near, tuple(round(x,3) for x in disp[near]))
bpy.ops.wm.save_as_mainfile(filepath=OUT)
