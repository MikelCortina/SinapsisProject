# Bombilla piloto a la izquierda de cada palanca pequeña del panel (visto de frente):
#   BombillaPalanca_1..3 (casquillo metálico) > BombillaPalanca_N_Cristal (pieza aparte, para poder encenderla y apagarla)
# Cuelgan de Palanca_N_Base: en su espacio local la cara del panel es z=0, hacia fuera es -Z, arriba +Y e izquierda +X.
# Uso: blender -b Capsula.blend --factory-startup --python bombillas_palancas.py -- [--save]     (se puede repetir)
import bpy, bmesh, math, sys
from mathutils import Matrix, Vector as V
LADO = 0.0225                 # del centro de la palanca al de la bombilla
SEG = 24
if bpy.context.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
D = bpy.data.objects
for i in (1, 2, 3):
    for n in (f"BombillaPalanca_{i}_Cristal", f"BombillaPalanca_{i}"):
        if n in D: D.remove(D[n], do_unlink=True)
for n in ("BombillaPalanca", "BombillaPalanca_Cristal"):
    if n in bpy.data.meshes: bpy.data.meshes.remove(bpy.data.meshes[n])
bpy.context.view_layer.update()

def torno(nombre, perfil, material):
    """Revoluciona (radio, altura hacia fuera) alrededor del eje Z; el primer y el último punto pueden estar en el eje."""
    bm = bmesh.new(); aros = []
    for r, h in perfil:
        aros.append([bm.verts.new((0, 0, -h))] if r == 0 else
                    [bm.verts.new((r * math.cos(2 * math.pi * k / SEG), r * math.sin(2 * math.pi * k / SEG), -h)) for k in range(SEG)])
    for a, b in zip(aros, aros[1:]):
        for k in range(SEG):
            j = (k + 1) % SEG
            vs = [a[k % len(a)], a[j % len(a)], b[j % len(b)], b[k % len(b)]]
            bm.faces.new(list(dict.fromkeys(vs)))
    bm.normal_update()
    uv = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:                       # proyección de caja, como el resto de props
        e = max(range(3), key=lambda q: abs(f.normal[q]))
        for l in f.loops: l[uv].uv = [l.vert.co[q] * 10 for q in range(3) if q != e]
    # Que las caras miren hacia fuera: la media hacia -Z y en contra del eje
    if sum(f.normal.dot(V((f.calc_center_median().x, f.calc_center_median().y, -.002))) * f.calc_area() for f in bm.faces) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(nombre); bm.to_mesh(me); bm.free(); me.materials.append(material)
    for p in me.polygons: p.use_smooth = True
    me.set_sharp_from_angle(angle=math.radians(35))
    return me

blanco = bpy.data.materials.get("Piloto_Blanco") or bpy.data.materials.new("Piloto_Blanco")      # en Unity lleva LED.mat
blanco.use_nodes = True; blanco.diffuse_color = (.95, .93, .86, 1)
nodo = blanco.node_tree.nodes.get("Principled BSDF"); nodo.inputs["Base Color"].default_value = (.95, .93, .86, 1); nodo.inputs["Roughness"].default_value = .25

# Casquillo: base ancha, aro y vuelta hacia dentro hasta el cristal
casq = torno("BombillaPalanca", [(.0062, 0), (.0062, .0012), (.0058, .0016), (.0049, .0016), (.0049, .0030), (.0045, .0034), (.0038, .0034), (.0038, .0018)],
             D["Palanca_1_Base"].data.materials[0])
R, H0, H1 = .0037, .0042, .0046      # cristal: cilindro corto y cúpula alargada
cris = torno("BombillaPalanca_Cristal", [(R, .0018), (R, H0)] + [(R * math.cos(a), H0 + H1 * math.sin(a)) for a in (math.pi / 2 * k / 7 for k in range(1, 7))] + [(0, H0 + H1)],
             blanco)
panel = D["Cube"]; Pi = panel.matrix_world.inverted()
for i in (1, 2, 3):
    b = D[f"Palanca_{i}_Base"]
    # el panel tiene que ser liso y estar a ras debajo de toda la base
    for k in range(8):
        q = V((LADO + .0062 * math.cos(k * math.pi / 4), .0062 * math.sin(k * math.pi / 4), -.004)); d = V((0, 0, 1))
        M = Pi @ b.matrix_world; h = panel.ray_cast(M @ q, (M.to_3x3() @ d).normalized())
        assert h[0], (i, k); z = (M.inverted() @ h[1]).z
        assert abs(z) < .0004, ("el panel no está a ras", i, k, z)
    o = D.new(f"BombillaPalanca_{i}", casq); c = D.new(f"BombillaPalanca_{i}_Cristal", cris)
    for x, p in ((o, b), (c, o)):
        b.users_collection[0].objects.link(x); x.parent = p; x.matrix_parent_inverse = Matrix.Identity(4)
    o.location = (LADO, 0, 0)
    bpy.context.view_layer.update(); print("BP", o.name, tuple(round(v, 4) for v in o.matrix_world.translation))
if "--save" in sys.argv: bpy.ops.wm.save_mainfile(); print("BP guardado")
