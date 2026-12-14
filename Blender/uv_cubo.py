# Reemplaza las UVs de un FBX por una proyección en cubo en espacio mundo (tamaño de cuadro uniforme),
# sin tocar transformaciones, materiales ni nombres. Exporta con los mismos ejes que el FBX original.
# Uso: blender -b --python Blender/uv_cubo.py -- <entrada.fbx> <salida.fbx> <unidades_por_repeticion>
import bpy, bmesh, sys
args = sys.argv[sys.argv.index("--") + 1:]
src, dst, tile = args[0], args[1], float(args[2])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=src)
for ob in [o for o in bpy.data.objects if o.type == 'MESH']:
    mw = ob.matrix_world; nmat = mw.to_3x3().inverted().transposed()
    bm = bmesh.new(); bm.from_mesh(ob.data)
    uv = bm.loops.layers.uv.active or bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        n = (nmat @ f.normal).normalized()
        ax = max(range(3), key=lambda i: abs(n[i]))
        a, b = [(1, 2), (0, 2), (0, 1)][ax]
        for l in f.loops:
            w = mw @ l.vert.co
            l[uv].uv = (w[a] / tile, w[b] / tile)
    bm.to_mesh(ob.data); bm.free()
    print("UVCUBO", ob.name, len(ob.data.polygons))
bpy.ops.object.select_all(action='SELECT')
bpy.ops.export_scene.fbx(filepath=dst, use_selection=True, apply_unit_scale=True, axis_forward='Z', axis_up='Y',
                         mesh_smooth_type='FACE', add_leaf_bones=False, bake_anim=False, object_types={'MESH', 'EMPTY'})
