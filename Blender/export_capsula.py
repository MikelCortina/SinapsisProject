# Exporta la cápsula de Blender a Unity (Assets/Sinapsis/Models/Capsula/Capsula.fbx)
# Uso: blender -b <archivo.blend> --python Blender/export_capsula.py
#  o:  blender -b --python Blender/export_capsula.py -- --fbx Blender/Capsula_origen.fbx
# - Se escala a LARGO_M de largo, sea cual sea la escala del origen (túneles ~3 m de alto, sala ~4 m)
# - Normales hacia fuera + Solidify hacia fuera: paredes con grosor, visibles desde dentro y colisionables
# - Pivote en el suelo del centro de la sala
import bpy, bmesh, mathutils, os
LARGO_M = 16.4    # largo final de la cápsula en metros (eje largo)
GROSOR_M = 0.2    # grosor de las paredes en metros
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Assets", "Sinapsis", "Models", "Capsula", "Capsula.fbx")

import sys
if "--fbx" in sys.argv:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=sys.argv[sys.argv.index("--fbx") + 1])
src = [o for o in bpy.data.objects if o.type == 'MESH' and o.visible_get()]
src = max(src, key=lambda o: len(o.data.polygons))
dg = bpy.context.evaluated_depsgraph_get()
me = bpy.data.meshes.new_from_object(src.evaluated_get(dg))
me.transform(src.matrix_world)
# El modelo está boca abajo en Blender (suelo de la sala 1,2 m por debajo de los túneles):
# girar 180° sobre el eje largo (Y) para que los túneles queden al ras del suelo.
FLIP = True
if FLIP:
    me.transform(mathutils.Matrix.Rotation(3.14159265, 4, 'Y'))

bm = bmesh.new(); bm.from_mesh(me)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
# asegurar que apuntan hacia fuera del centro de la sala
_mn = [min(v.co[i] for v in bm.verts) for i in range(3)]; _mx = [max(v.co[i] for v in bm.verts) for i in range(3)]
c = mathutils.Vector([(a + b) / 2 for a, b in zip(_mn, _mx)])
out = sum((f.normal.dot(f.calc_center_median() - c) for f in bm.faces))
if out < 0:
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
bm.to_mesh(me); bm.free()

# pivote: suelo del centro
from mathutils.bvhtree import BVHTree
bvh = BVHTree.FromPolygons([v.co for v in me.vertices], [p.vertices for p in me.polygons])
probe = mathutils.Vector((c.x, c.y, c.z))
hit = bvh.ray_cast(probe, mathutils.Vector((0, 0, -1)))
floor = hit[0] if hit[0] is not None else mathutils.Vector((c.x, c.y, min(v.co.z for v in me.vertices)))
me.transform(mathutils.Matrix.Translation(-mathutils.Vector((c.x, c.y, floor.z))))
SCALE = LARGO_M / (_mx[1] - _mn[1])
me.transform(mathutils.Matrix.Scale(SCALE, 4))

ob = bpy.data.objects.new("Capsula", me)
bpy.context.scene.collection.objects.link(ob)
mod = ob.modifiers.new("Grosor", 'SOLIDIFY')
mod.thickness = GROSOR_M
mod.offset = 1.0
mod.use_even_offset = False
mod.use_rim = True
ob.modifiers.new("Triangular", 'TRIANGULATE')  # evita polígonos auto-intersectados en Unity
mat = bpy.data.materials.get("Capsula_Hormigon") or bpy.data.materials.new("Capsula_Hormigon")
me.materials.clear(); me.materials.append(mat)
for p in me.polygons: p.use_smooth = False

for o in bpy.context.view_layer.objects: o.select_set(False)
ob.select_set(True); bpy.context.view_layer.objects.active = ob
os.makedirs(os.path.dirname(OUT), exist_ok=True)
bpy.ops.export_scene.fbx(filepath=OUT, use_selection=True, apply_unit_scale=True, apply_scale_options='FBX_SCALE_UNITS',
    bake_space_transform=True, axis_forward='-Z', axis_up='Y', use_mesh_modifiers=True, mesh_smooth_type='FACE',
    add_leaf_bones=False, bake_anim=False, object_types={'MESH'})
dims = [max(v.co[i] for v in me.vertices) - min(v.co[i] for v in me.vertices) for i in range(3)]
print("EXPORTED", OUT, "escala", round(SCALE, 3), "dims", [round(d, 2) for d in dims], "faces", len(me.polygons))
