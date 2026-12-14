# Tuberías oxidadas en corchete, dos a los lados de cada ojo de buey (paredes -X y +X): salen de la pared, doblan hacia el marco y suben en vertical.
#   Tuberia_Ojo_1 (izquierda mirando la pared) y 2 en la pared -X, 3 y 4 en la +X; origen en la pared, a media altura.
# Uso: blender -b Capsula.blend --factory-startup --python tuberias_ojo.py -- [--mas] [--save]     (sin --mas: pared -X; con --mas: pared +X)
# Re-ejecutable: solo borra y rehace las dos de la pared elegida.
import bpy, bmesh, sys, math
from mathutils import Vector as V, Matrix
from mathutils.bvhtree import BVHTree

PARED, R, SEP = 1 if "--mas" in sys.argv else -1, 0.0085, 0.0200          # lado, radio del tubo, distancia del eje a la pared
Y_VERT, Y_FIN, Z0, Z1, CODO = 0.2610, 0.2230, 0.3370, 0.5050, 0.0135     # y del tramo vertical y de los extremos; alturas; radio de los codos
LADOS, TILE = 20, 0.4
if bpy.context.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
D = bpy.data.objects; PRE = "Tuberia_Ojo_"; casco = D["Plane.001"]; NUM = (3, 4) if PARED > 0 else (1, 2); MIAS = [PRE + str(i) for i in NUM]
for o in list(D):
    if o.name in MIAS: D.remove(o, do_unlink=True)
for m in list(bpy.data.meshes):
    if m.name in MIAS and not m.users: bpy.data.meshes.remove(m)
mat = bpy.data.materials.get("Tuberia_Oxido")
if not mat:                                  # óxido anaranjado con manchas oscuras
    mat = bpy.data.materials.new("Tuberia_Oxido"); mat.use_nodes = True; mat.diffuse_color = (.36, .17, .08, 1); mat.roughness = .85
    t = mat.node_tree; p = next(q for q in t.nodes if q.type == "BSDF_PRINCIPLED"); p.inputs["Roughness"].default_value = .85
    c = t.nodes.new("ShaderNodeTexCoord"); n = t.nodes.new("ShaderNodeTexNoise"); r = t.nodes.new("ShaderNodeValToRGB")
    n.inputs["Scale"].default_value = 130; n.inputs["Detail"].default_value = 9; n.inputs["Roughness"].default_value = .72
    e = r.color_ramp.elements; e[0].position, e[0].color = .40, (.030, .028, .016, 1); e[1].position, e[1].color = .56, (.46, .21, .095, 1)
    x = e.new(.47); x.color = (.14, .085, .040, 1)
    t.links.new(c.outputs["Object"], n.inputs["Vector"]); t.links.new(n.outputs[0], r.inputs[0]); t.links.new(r.outputs[0], p.inputs["Base Color"])
arbol = BVHTree.FromPolygons([casco.matrix_world @ v.co for v in casco.data.vertices], [tuple(q.vertices) for q in casco.data.polygons])
def pared(y, z):
    h, n, _, _ = arbol.ray_cast(V((0, y, z)) + V((PARED * .4, 0, 0)), V((PARED, 0, 0)))
    if h is None or abs(n.y) > .02 or n.x * PARED > -.9: raise SystemExit("ERROR: no encuentro el panel en y=%.3f z=%.3f" % (y, z))
    return h, n
def redondeada(ps, r):
    out = [ps[0]]
    for a, c, b in zip(ps, ps[1:], ps[2:]):
        u, v = (a - c).normalized(), (b - c).normalized(); g = math.pi - u.angle(v); t = r * math.tan(g / 2); O = c + (u + v).normalized() * (r / math.cos(g / 2))
        e1 = (c + u * t - O) / r; e2 = (-u - e1 * (-u).dot(e1)).normalized(); out += [O + (e1 * math.cos(g * i / 9) + e2 * math.sin(g * i / 9)) * r for i in range(10)]
    return out + [ps[-1]]
def tubo(bm, eje, radios, dire=None):
    an = []; u = None
    for i, p in enumerate(eje):
        t = dire or (eje[min(i + 1, len(eje) - 1)] - eje[max(i - 1, 0)]).normalized(); u = t.orthogonal() if u is None else u; u = (u - t * u.dot(t)).normalized(); w = t.cross(u)
        an.append([bm.verts.new(p + (u * math.cos(2 * math.pi * k / LADOS) + w * math.sin(2 * math.pi * k / LADOS)) * radios[i]) for k in range(LADOS)])
    for a, b in zip(an, an[1:]):
        for k in range(LADOS): bm.faces.new((a[k], a[(k + 1) % LADOS], b[(k + 1) % LADOS], b[k]))
    bm.faces.new(an[0]); bm.faces.new(an[-1])
def aro(bm, c, d, largo, alto):              # anillo de unión con los cantos matados y un surco en medio
    h, b = largo / 2, .0007; s = [(-h, R - .0012), (-h, R + alto - b), (-h + b, R + alto), (-h * .28, R + alto), (-h * .16, R + alto - .0006), (h * .16, R + alto - .0006), (h * .28, R + alto), (h - b, R + alto), (h, R + alto - b), (h, R - .0012)]
    tubo(bm, [c + d * x for x, _ in s], [r for _, r in s], d)
hechos = []
for i, sy in zip(NUM, (-1, 1)):
    if PARED > 0: sy = -sy
    (a, n), (b, _) = pared(sy * Y_FIN, Z0), pared(sy * Y_FIN, Z1); cen = pared(sy * Y_VERT, (Z0 + Z1) / 2)[0]; f = V((0, sy * (Y_VERT - Y_FIN), 0)); up = (b - a).normalized()
    ps = [a - n * .004, a + n * SEP, a + n * SEP + f, b + n * SEP + f, b + n * SEP, b - n * .004]; ps = [p - cen for p in ps]
    eje = redondeada(ps, CODO); bm = bmesh.new(); tubo(bm, eje, [R] * len(eje)); m = (ps[2] + ps[3]) / 2; L = (ps[3] - ps[2]).length
    aro(bm, m, up, .0130, .0027)                                                             # el aro grande, como el de la referencia
    for s in (-1, 1): aro(bm, m + up * s * (L / 2 - CODO - .0040), up, .0065, .0019)         # y uno donde empieza cada codo
    for q in (a, b): q = q - cen; tubo(bm, [q - n * .002, q + n * .0022, q + n * .0030], [R + .0048, R + .0048, R + .0040])    # placa en la pared
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.normal_update()
    for g in bm.faces: g.smooth = True
    for e in bm.edges: e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(0) < math.radians(35)
    uv = bm.loops.layers.uv.new("UVMap")
    for g in bm.faces:
        k = max(range(3), key=lambda k: abs(g.normal[k])); x, y = [(1, 2), (0, 2), (0, 1)][k]
        for l in g.loops: l[uv].uv = (l.vert.co[x] / TILE, l.vert.co[y] / TILE)
    me = bpy.data.meshes.new(PRE + str(i)); bm.to_mesh(me); bm.free(); me.materials.append(mat)
    o = D.new(PRE + str(i), me); casco.users_collection[0].objects.link(o); o.location = cen; hechos.append(o)
bpy.context.view_layer.update()
for o in hechos:
    vs = [o.matrix_world @ v.co for v in o.data.vertices]; t0 = BVHTree.FromPolygons(vs, [tuple(q.vertices) for q in o.data.polygons]); cruza = []; ce = []
    for q in D:
        if q.type == "MESH" and q.data.polygons and q != o:
            t = BVHTree.FromPolygons([q.matrix_world @ v.co for v in q.data.vertices], [tuple(k.vertices) for k in q.data.polygons])
            if t0.overlap(t): cruza.append((q.name, sorted({k for _, k in t0.overlap(t)}) if q == casco else ""))
            ce.append((round(min((t.find_nearest(p, .6)[3] or 9) for p in vs) * 1000, 1), q.name))
    print("TO %s en %s caras %d  cruza %s  cerca %s  y %.3f..%.3f z %.3f..%.3f" % (o.name, tuple(round(c, 3) for c in o.location), len(o.data.polygons), cruza, sorted(ce)[1:3], min(p.y for p in vs), max(p.y for p in vs), min(p.z for p in vs), max(p.z for p in vs)))
if "--save" in sys.argv:
    bpy.ops.wm.save_mainfile(); print("GUARDADO")
