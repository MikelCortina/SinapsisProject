# Gafas nuevas del visor VHS (Assets/Sinapsis/Models/Visor/Visor.fbx), pequeñas para caber dentro del último tramo del brazo (brazo_visor.py).
#   Un solo objeto "Visor" con los mismos 4 materiales (Base, Cristal, Protectores, Conector), ejes y escala que el modelo anterior:
#   Unity lo cambia en su sitio sin perder el componente ni las referencias. Ancho 51, alto 24 y fondo 27 mm (x5 en el juego).
# Uso: blender -b --factory-startup --python gafas_visor.py -- <salida.fbx> [copia.blend]
import bpy, bmesh, sys, os, math
from mathutils import Vector as V, Matrix
args = sys.argv[sys.argv.index("--") + 1:]; AQUI = os.path.dirname(os.path.abspath(__file__))
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=os.path.join(AQUI, "Visor_anterior.fbx"))
ob = next(o for o in bpy.data.objects if o.type == "MESH"); viejo = ob.data; NOMBRES = [m.name for m in viejo.materials]; BAS, CRI, PRO, CON = [NOMBRES.index(n) for n in ("Base", "Cristal", "Protectores", "Conector")]
bm = bmesh.new()                                              # en mm: X ancho, Y arriba, Z hacia los ojos

def serie(an, m, tapas=(1, 1)):
    vs = [[bm.verts.new(p) for p in a] for a in an]; n = len(vs[0]); fs = [bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i])) for a, b in zip(vs, vs[1:]) for i in range(n)]
    if tapas[0]: fs.append(bm.faces.new(vs[0]))
    if tapas[1]: fs.append(bm.faces.new(vs[-1]))
    bmesh.ops.recalc_face_normals(bm, faces=fs)
    for f in fs: f.material_index = m
    return fs
def contorno(a, b, nariz=0, n=56, e=3.6):                     # rectángulo muy redondeado con el hueco de la nariz abajo
    out = []
    for k in range(n):
        t = 2 * math.pi * (k + .5) / n; c, s = math.cos(t), math.sin(t); x = a * math.copysign(abs(c) ** (2 / e), c); y = b * math.copysign(abs(s) ** (2 / e), s)
        if y < 0: y += nariz * math.exp(-(x / 5.2) ** 2) * min(1, -y / b * 1.2)
        out.append((x, y))
    return out
def aro(z, *a, **k): return [V((x, y, z)) for x, y in contorno(*a, **k)]
def torno(c, eje, perfil, m, n=24, tapas=(1, 1)):              # perfil = (radio, altura a lo largo del eje)
    c, w = V(c), V(eje).normalized(); u = w.orthogonal().normalized(); v = w.cross(u); return serie([[c + w * h + (u * math.cos(2 * math.pi * k / n) + v * math.sin(2 * math.pi * k / n)) * r for k in range(n)] for r, h in perfil], m, tapas)
def caja(c, t, m, b=.4):                                      # centro, tamaño; chaflán arriba y abajo (Y)
    x, y, z = (q / 2 for q in t); r = lambda e, h: [V(c) + V((sx * (x - e), h, sz * (z - e))) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; return serie([r(b, -y), r(0, -y + b), r(0, y - b), r(b, y)], m)
def tubo(ps, r, m, n=8):
    ps = [V(p) for p in ps]; an = []; u = None
    for i, p in enumerate(ps):
        t = (ps[min(i + 1, len(ps) - 1)] - ps[max(i - 1, 0)]).normalized(); u = t.orthogonal() if u is None else u; u = (u - t * u.dot(t)).normalized(); w = t.cross(u); an.append([p + (u * math.cos(2 * math.pi * k / n) + w * math.sin(2 * math.pi * k / n)) * r for k in range(n)])
    return serie(an, m)

# cuerpo
serie([aro(-11, 16.5, 7), aro(-10.2, 18, 8, .2), aro(-7.6, 19.2, 8.6, .5), aro(-7, 20.6, 9.3, .8), aro(-1, 22.3, 10, 1.6), aro(-.8, 21.8, 9.5, 1.6), aro(.2, 21.8, 9.5, 1.8), aro(.4, 22.5, 10.1, 1.8), aro(6.4, 22.6, 10.1, 3.2), aro(7.4, 21.6, 9.2, 3.2)], BAS)
# goma de la cara: labio blando y cubeta hasta el fondo de los oculares
serie([aro(6.8, 21.8, 9.5, 3.3), aro(7.6, 22.8, 10.3, 3.8), aro(10.4, 23.4, 10.7, 4.4), aro(12, 23, 10.4, 4.6), aro(12.9, 21.9, 9.5, 4.4), aro(12.6, 20.8, 8.6, 4.1), aro(11, 20.1, 8, 3.8), aro(6.2, 19.4, 7.5, 3)], PRO)
for s in (-1, 1):                                             # oculares
    torno((s * 10, .8, 0), (0, 0, 1), [(6.9, 6), (6.9, 8.6), (6.4, 9.2), (5.6, 9.2), (5.2, 8.6), (5.0, 6.9)], BAS, 28, (0, 0))
    torno((s * 10, .8, 0), (0, 0, 1), [(5.05, 7), (4.6, 7.55), (3.7, 8.05), (2.5, 8.4), (1.2, 8.6), (.3, 8.65)], CRI, 28, (0, 1))
    for k in range(10): a = 2 * math.pi * k / 10; torno((s * 10 + 6.9 * math.cos(a), .8 + 6.9 * math.sin(a), 0), (0, 0, 1), [(.55, 6.2), (.55, 8.3), (.3, 8.5)], PRO, 6)      # moleteado del enfoque
    # costados: ruedas de ajuste y enganches de la correa
    torno((s * 21.2, 2, -3.5 + 6.5), (s, 0, 0), [(3.4, 0), (3.4, 2.2), (3, 2.6), (2, 2.6), (1.8, 2.2)], PRO, 14); torno((s * 21.2, 2, 3), (s, 0, 0), [(1.3, 0), (1.3, 3), (1, 3.3)], CON, 10)
    caja((s * 21.4, 0, -4), (2.2, 9, 2.6), CON, .4); caja((s * 22.4, 0, -4), (1, 5.4, 3.4), PRO, .3)
    for k in range(4): caja((s * 7, 4.4 - k * 2.3, -11), (6, 1.1, .9), PRO, .15) if s > 0 else None                                                                 # rejilla delantera
    for x in (14.8,):
        for y in (-5.4, 5.6): torno((s * x, y, -10.7), (0, 0, -1), [(.9, -.5), (.9, .4), (.6, .6)], CON, 8)
torno((-7, .3, -10.6), (0, 0, -1), [(5.4, -1), (5.4, 1.6), (4.9, 2.2), (4.2, 2.2), (3.9, 1.4)], PRO, 26); torno((-7, .3, -10.6), (0, 0, -1), [(3.9, 1.2), (2.6, 1.7), (.4, 2)], BAS, 26)       # cámara delantera
torno((12.6, 5.2, -10.8), (0, 0, -1), [(.8, 0), (.8, .6), (.5, .8)], CON, 10)
# puente de arriba, del que cuelgan los cables (a +-14 mm) y la clavija del cable rizado
caja((0, 10.1, -.5), (36, 1.9, 10), CON, .5); caja((0, 11.1, -.5), (31, .7, 6.4), PRO, .2)
for s in (-1, 1):
    caja((s * 14, 11.5, -.5), (4.6, 1.6, 5), CON, .4); torno((s * 14, 11.9, -.5), (0, 1, 0), [(1.3, 0), (1.3, .8), (.8, 1.1)], PRO, 10); torno((s * 8.4, 11, -.5), (0, 1, 0), [(.9, 0), (.9, .7), (.6, .9)], CON, 6)
torno((0, 11, -.5), (0, 1, 0), [(3, 0), (3, 1), (2.4, 1.4), (2.4, 2)], CON, 14)
# cable que entra en el cuerpo por un costado de la clavija
tubo([(3, 11.7, -1.5), (6, 11.9, -4), (9, 11.4, -6.2), (11, 10, -7.2), (11.4, 8.4, -7.2)], .55, PRO)

bm.verts.ensure_lookup_table(); mn = [min(v.co[i] for v in bm.verts) for i in range(3)]; mx = [max(v.co[i] for v in bm.verts) for i in range(3)]; print("GV mm", [round(a, 2) for a in mn], [round(a, 2) for a in mx], "caras", len(bm.faces))
# al espacio del modelo anterior: ancho -> Y, arriba -> Z, ojos -> +X; 1 mm = 0,05 (el objeto lleva escala propia en Y)
W = Matrix(((0, 0, 1), (1, 0, 0), (0, 1, 0))).to_4x4() @ Matrix.Scale(.05, 4); bm.transform(ob.matrix_world.inverted() @ Matrix.Translation(-V((0, 0, 0))) @ W)
if (ob.matrix_world.inverted() @ W).determinant() < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces)
Mw = ob.matrix_world.copy(); bm.normal_update(); uv = bm.loops.layers.uv.new("UVMap"); N3 = Mw.to_3x3()
for f in bm.faces: f.smooth = True
for e in bm.edges: e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(0) < math.radians(38)
for f in bm.faces:                                            # proyección cúbica, como el resto: 1 repetición = 4 unidades
    n = N3.inverted().transposed() @ f.normal; i = max(range(3), key=lambda i: abs(n[i])); a, b = [(1, 2), (0, 2), (0, 1)][i]
    for l in f.loops: w = Mw @ l.vert.co; l[uv].uv = (w[a] / 4 + .5, w[b] / 4 + .5)
me = bpy.data.meshes.new("tmp"); bm.to_mesh(me); bm.free()
for m in viejo.materials: me.materials.append(m)
nom = viejo.name; viejo.name = "viejo"; ob.data = me; me.name = nom; bpy.data.meshes.remove(viejo)
for m, c in zip(me.materials, [(.42, .41, .36, 1), (.08, .16, .2, 1), (.03, .03, .035, 1), (.4, .4, .42, 1)]): m.diffuse_color = c
print("GV", ob.name, me.name, [round(x, 3) for x in ob.dimensions], "tris", sum(len(p.vertices) - 2 for p in me.polygons))
bpy.ops.object.select_all(action="SELECT"); bpy.context.view_layer.objects.active = ob
bpy.ops.export_scene.fbx(filepath=args[0], use_selection=True, object_types={"MESH"}, bake_anim=False, add_leaf_bones=False, mesh_smooth_type="FACE")
if len(args) > 1: bpy.ops.wm.save_as_mainfile(filepath=args[1])
