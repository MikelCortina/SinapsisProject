# Centra la luz (group990182483) en la pared inclinada (cara 175 de Plane.001), con la espalda pegada a la pared.
import bpy, bmesh, sys
from mathutils import Vector, Matrix
L = bpy.data.objects['group990182483']; P = bpy.data.objects['Plane.001']
bm = bmesh.new(); bm.from_mesh(P.data); bm.transform(P.matrix_world); bm.faces.ensure_lookup_table()
f = bm.faces[175]
n = f.normal.normalized()                       # hacia el interior
cen = sum((v.co for v in f.verts), Vector()) / len(f.verts)
up = (Vector((0, 0, 1)) - n * n.z).normalized()  # "arriba" a lo largo de la pared
Y = -n; Z = up; X = Y.cross(Z)
R = Matrix((X, Y, Z)).transposed()
vs = [v.co for v in L.data.vertices]
lo = Vector([min(v[i] for v in vs) for i in range(3)]); hi = Vector([max(v[i] for v in vs) for i in range(3)])
s = L.scale.copy()
anchor = Vector(((lo.x + hi.x) / 2 * s.x, hi.y * s.y, (lo.z + hi.z) / 2 * s.z))  # centro de la espalda
L.rotation_mode = 'XYZ'
L.rotation_euler = R.to_euler('XYZ')
L.location = cen - R @ anchor
bpy.context.view_layer.update()
d = [n.dot(L.matrix_world @ v - cen) for v in vs]
print("CHEQUEO centro pared", tuple(round(x, 4) for x in cen), "loc", tuple(round(x, 4) for x in L.location),
      "rot", tuple(round(x, 2) for x in (a * 57.2958 for a in L.rotation_euler)), "dist min/max a pared", round(min(d), 4), round(max(d), 4))
if '--save' in sys.argv: bpy.ops.wm.save_mainfile()
