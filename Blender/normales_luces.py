# normales_luces.py
# Gira las caras de las piezas cerradas de las lámparas (Luz_Cables, group990182483
# y sus copias) cuyas normales apuntan hacia dentro (volumen con signo negativo).
# Las mallas son compartidas: se arregla una vez para todas las lámparas.
#
# Uso: blender -b Capsula.blend --python normales_luces.py -- --save

import bpy, bmesh, sys

def piezas(bm):
    vistas = set(); out = []
    for f in bm.faces:
        if f.index in vistas: continue
        pila = [f]; comp = []
        while pila:
            g = pila.pop()
            if g.index in vistas: continue
            vistas.add(g.index); comp.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if h.index not in vistas: pila.append(h)
        out.append(comp)
    return out

def volumen(comp):
    v = 0.0
    for g in comp:
        vs = [l.vert.co for l in g.loops]
        for i in range(1, len(vs) - 1): v += vs[0].dot(vs[i].cross(vs[i + 1])) / 6
    return v

mallas = {o.data for o in bpy.data.objects
          if o.type == 'MESH' and o.name.startswith(("Luz", "group990182483"))}
for me in mallas:
    bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
    giradas = 0
    for comp in piezas(bm):
        cerrada = all(e.is_manifold for g in comp for e in g.edges)
        if cerrada and volumen(comp) < 0:
            bmesh.ops.reverse_faces(bm, faces=comp); giradas += 1
    if giradas:
        bm.to_mesh(me); me.update()
    bm.free()
    print("NORMALES %s: %d piezas giradas" % (me.name, giradas))

if "--save" in sys.argv:
    bpy.ops.wm.save_mainfile(); print("GUARDADO")
