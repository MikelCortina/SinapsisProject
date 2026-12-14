# Separa el volante (caras con el material "Soporte") de la malla de la cápsula en su propio objeto
# "Volante", hijo de la cápsula, con el pivote en su centro, para poder girarlo en Unity.
# El resto de la cápsula no cambia (mismos nombres, ejes y materiales).
# Uso: blender -b --python Blender/separar_volante.py -- <entrada.fbx> <salida.fbx>
import bpy, bmesh, mathutils, sys
args = sys.argv[sys.argv.index("--") + 1:]
src, dst = args[0], args[1]
MATERIAL = "Soporte"

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=src)
obs = [o for o in bpy.data.objects if o.type == 'MESH']
if any(o.name.startswith("Volante") for o in obs):
    print("VOLANTE ya separado, no hago nada"); sys.exit(0)
ob = max(obs, key=lambda o: len(o.data.polygons))
idx = [i for i, s in enumerate(ob.material_slots) if s.material and s.material.name == MATERIAL]
if not idx:
    raise SystemExit("VOLANTE: no hay material " + MATERIAL)

for o in bpy.context.view_layer.objects: o.select_set(o == ob)
bpy.context.view_layer.objects.active = ob
bpy.ops.object.mode_set(mode="EDIT")
bm = bmesh.from_edit_mesh(ob.data)
for f in bm.faces: f.select_set(f.material_index in idx)
bmesh.update_edit_mesh(ob.data)
n = sum(1 for f in bm.faces if f.select)
bpy.ops.mesh.separate(type='SELECTED')
bpy.ops.object.mode_set(mode="OBJECT")

vol = [o for o in bpy.context.selected_objects if o != ob][0]
vol.name = "Volante"; vol.data.name = "Volante"
# Solo su material (si no, Unity crea submallas vacías)
for o in bpy.context.view_layer.objects: o.select_set(o == vol)
bpy.context.view_layer.objects.active = vol
bpy.ops.object.material_slot_remove_unused()
# Pivote en el centro de su caja
for o in bpy.context.view_layer.objects: o.select_set(o == vol)
bpy.context.view_layer.objects.active = vol
bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')
# Hijo de la cápsula, sin moverlo
mw = vol.matrix_world.copy()
vol.parent = ob
vol.matrix_world = mw

for o in bpy.context.view_layer.objects: o.select_set(o in (ob, vol))
bpy.context.view_layer.objects.active = ob
bpy.ops.export_scene.fbx(filepath=dst, use_selection=True, apply_unit_scale=True, axis_forward='Z', axis_up='Y',  # mismos ejes que el FBX original
                         mesh_smooth_type='FACE', add_leaf_bones=False, bake_anim=False, object_types={'MESH'})
print("VOLANTE separado:", n, "caras; centro", tuple(round(c, 3) for c in vol.matrix_world.translation), "->", dst)
