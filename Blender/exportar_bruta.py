# Exporta la cápsula de un .blend tal cual (como File > Export > FBX desde Blender): todas las mallas visibles.
# Lo usa la sincronización automática de Unity (Sinapsis > Cápsula > Sincronizar con Capsula.blend); el resultado
# pasa después por Blender/procesar_capsula.py.
# Uso: blender -b Capsula.blend --factory-startup --python Blender/exportar_bruta.py -- <salida.fbx>
import bpy, sys
out = sys.argv[sys.argv.index("--") + 1]
obs = [o for o in bpy.context.view_layer.objects if o.type == 'MESH' and o.visible_get()]
if not obs:
    raise SystemExit("EXPORTAR: no hay mallas visibles en " + bpy.data.filepath)
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
for o in bpy.context.view_layer.objects: o.select_set(o in obs)
bpy.context.view_layer.objects.active = max(obs, key=lambda o: len(o.data.polygons))
bpy.ops.export_scene.fbx(filepath=out, use_selection=True, apply_unit_scale=True, axis_forward='Z', axis_up='Y',
                         mesh_smooth_type='FACE', add_leaf_bones=False, bake_anim=False, object_types={'MESH'})
print("EXPORTAR", len(obs), "mallas:", [o.name for o in obs], "->", out)
