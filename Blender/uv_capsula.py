# UVs de la cápsula para las texturas de Unity (T_Capsula_*: damero de 8x8 cuadros, el material la repite 1 vez por unidad de UV).
# Cada cara se proyecta sobre su propio plano, con coordenadas de mundo -> el cuadro mide lo mismo en todas las caras,
# no se estira en las caras inclinadas y las caras vecinas del mismo plano continúan el damero sin cortes.
#   TILE = unidades del modelo por repetición de la textura. La cápsula va x5 en Unity: 0.4 -> 2 m (cuadros de 25 cm).
# Uso:
#   como módulo:   import uv_capsula; uv_capsula.aplicar(objeto)           (lo usan cerrar_capsula.py y procesar_capsula.py)
#   en un .blend:  blender -b Capsula.blend --python Blender/uv_capsula.py -- [--guardar]
#   o desde el editor de texto de Blender, con el archivo abierto: Run Script (pone las UVs a todas las mallas)
import bpy, bmesh, mathutils

TILE = 0.4
_UP = mathutils.Vector((0, 0, 1))   # alto de la cápsula en Blender
_X = mathutils.Vector((1, 0, 0))
_Y = mathutils.Vector((0, 1, 0))   # eje largo

def ejes(n):
    """Base (u, v) del plano de una cara, siempre igual para la misma orientación."""
    if abs(n.dot(_UP)) > 0.7:          # suelo / techo: u = ancho, v = largo
        return _X, _Y
    t = _UP.cross(n)
    if t.length < 1e-6: t = _X.copy()
    t.normalize()
    b = n.cross(t).normalized()        # "hacia arriba" dentro de la cara
    return t, b

def aplicar(ob, tile=TILE):
    me = ob.data
    mw = ob.matrix_world
    nm = mw.to_3x3().inverted_safe().transposed()
    bm = bmesh.new(); bm.from_mesh(me)
    uv = bm.loops.layers.uv.active or bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        n = (nm @ f.normal).normalized()
        if n.length < 0.5: continue
        t, b = ejes(n)
        for l in f.loops:
            w = mw @ l.vert.co
            l[uv].uv = (w.dot(t) / tile, w.dot(b) / tile)
    bm.to_mesh(me); bm.free(); me.update()
    return len(me.polygons)

if __name__ == "__main__":
    import sys
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    for o in bpy.data.objects:
        if o.type == 'MESH':
            print("UVCAPSULA", o.name, aplicar(o), "caras")
    if "--guardar" in args and bpy.data.filepath:
        bpy.ops.wm.save_mainfile()
        print("UVCAPSULA guardado", bpy.data.filepath)
