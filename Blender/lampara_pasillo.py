# Bombilla con jaula en el techo del pasillo del visor, igual que la del nicho de la cama (comparte malla con ella), con su cable
# hasta el enchufe de arriba de la cara +Y de la caja central. El cable lo hace cable_lampara.py, aquí con otros nombres y otro destino:
#   BombillaPasillo > BombillaPasillo_Cristal, Cable_Conector_LamparaPasillo;  Cable_Conector_Caja_LamparaPasillo;  Cable_LamparaPasillo
# Uso: blender -b Capsula.blend --factory-startup --python lampara_pasillo.py -- [--save]     (se puede repetir)
import bpy, os
from mathutils import Vector as V, Matrix
PX, PY = 0.0, 1.05          # sitio en el techo
if bpy.context.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
D = bpy.data.objects
for n in ("Cable_Conector_LamparaPasillo", "BombillaPasillo_Cristal", "BombillaPasillo"):
    if n in D: D.remove(D[n], do_unlink=True)
bpy.context.view_layer.update(); a, ac, casco = D["BombillaNicho"], D["BombillaNicho_Cristal"], D["Plane.001"]; Mi = casco.matrix_world.inverted()
def techo(x, y):
    h = casco.ray_cast(Mi @ V((x, y, .5)), (Mi.to_3x3() @ V((0, 0, 1))).normalized()); assert h[0], (x, y); return (casco.matrix_world @ h[1]).z
p = a.matrix_world.translation; z0 = techo(p.x, p.y); zs = [techo(PX + i * .018, PY + j * .018) for i in (-1, 0, 1) for j in (-1, 0, 1)]; assert max(zs) - min(zs) < .0005, ("el techo no es liso ahí", zs)
o = D.new("BombillaPasillo", a.data); a.users_collection[0].objects.link(o); o.matrix_world = Matrix.Translation((PX - p.x, PY - p.y, zs[4] - z0)) @ a.matrix_world
c = D.new("BombillaPasillo_Cristal", ac.data); ac.users_collection[0].objects.link(c); c.parent = o; c.matrix_parent_inverse = ac.matrix_parent_inverse.copy(); c.matrix_basis = ac.matrix_basis.copy(); bpy.context.view_layer.update()
print("LP bombilla", tuple(round(q, 4) for q in o.matrix_world.translation), "techo", round(zs[4], 4))
s = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cable_lampara.py"), encoding="utf-8").read()
def cambia(x, y):
    global s
    assert s.count(x) == 1, x; s = s.replace(x, y)
cambia('NOMBRES = ("Cable_Lampara", "Cable_Conector_Lampara", "Cable_Conector_Caja_Lampara")', 'NOMBRES = ("Cable_LamparaPasillo", "Cable_Conector_LamparaPasillo", "Cable_Conector_Caja_LamparaPasillo")')
cambia('D["BombillaNicho"]', 'D["BombillaPasillo"]'); cambia('D["Cable_Conector_Caja_Tele_3"]', 'D["Cable_Conector_Caja_Lampara"]')
cambia("Matrix.Translation((0, 0, SUBE_FILA)) @ cen.matrix_world", 'Matrix.Rotation(math.pi, 4, "Z") @ cen.matrix_world')      # la misma clavija, en la cara de enfrente
cambia("CUELGA = 0.068", "CUELGA = 0.055")
exec(compile(s, "cable_lampara.py", "exec"))
