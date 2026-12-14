# Reparte las caras de la carcasa (Plane.001, ya procesada: boca abajo, techo en -Z) entre los materiales de Unity
# mirando SOLO su geometría, no una versión antigua del modelo. Lo llama procesar_capsula.py justo antes de exportar.
#   Casco_Exterior  se ve desde fuera y no desde dentro
#   Suelo / Techo   horizontales, a la altura del suelo / en la parte alta
#   Fondo           mesa central y caja de cables del techo
#   OjoDeBuey       aro de las dos ventanas
#   Marcos          vigas: caras largas y estrechas, y los nervios del suelo y de las esquinas de la mesa que las continúan
#   Paredes         el resto
import bpy, math
from mathutils import Vector
from mathutils.bvhtree import BVHTree

NOMBRES = ["Paredes", "Suelo", "Techo", "Marcos", "Fondo", "OjoDeBuey", "Casco_Exterior"]
ANCHO_VIGA = 0.085      # una cara larga más estrecha que esto es viga
R_MESA, R_CAJA = 0.37, 0.115

def medidas(me, p):
    vs = [me.vertices[i].co for i in p.vertices]
    largo, eje = 0.0, Vector((1, 0, 0))
    for i in range(len(vs)):
        for j in range(i + 1, len(vs)):
            d = vs[j] - vs[i]
            if d.length > largo: largo, eje = d.length, d.normalized()
    otro = p.normal.cross(eje)
    q = [v.dot(otro) for v in vs]
    return largo, max(q) - min(q)

def aplicar(ob):
    me = ob.data
    bvh = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [list(p.vertices) for p in me.polygons])
    zs = [v.co.z for v in me.vertices]; ys = [v.co.y for v in me.vertices]
    zmax, zmin = max(zs), min(zs)
    dentro = [Vector((x, y, z)) for z in (-.25, -.5, -.7) for x, y in
              ((.5, 0), (-.5, 0), (0, .5), (0, -.5), (.4, .4), (-.4, .4), (.4, -.4), (-.4, -.4), (0, .95), (0, 1.25), (0, -.8), (0, -1.0))]
    fuera = []
    for i in range(160):
        z = 1 - 2 * (i + .5) / 160; r = math.sqrt(1 - z * z); a = i * 2.399963
        fuera.append(Vector((r * math.cos(a), r * math.sin(a), z)) * 5 + Vector((0, (max(ys) + min(ys)) / 2, -.4)))
    def ve(o, c, i):
        d = c - o
        if d.length < 1e-6: return False
        h = bvh.ray_cast(o, d.normalized(), d.length + .01)
        return h[0] is not None and (h[2] == i or (h[0] - c).length < .002)
    # Que los puntos de dentro lo estén de verdad (ni en la mesa ni al otro lado de una pared)
    dentro = [p for p in dentro if sum(1 for q in fuera if bvh.ray_cast(p, (q - p).normalized())[0] is None) < 12]
    # Suelo: lo que hay bajo los pies en la sala
    h = bvh.ray_cast(Vector((.5, .0, -.4)), Vector((0, 0, 1)))
    suelo = h[0].z
    idx = {}
    for n in NOMBRES:
        k = next((i for i, s in enumerate(ob.material_slots) if s.material and s.material.name == n), None)
        if k is None:
            me.materials.append(bpy.data.materials.get(n) or bpy.data.materials.new(n)); k = len(me.materials) - 1
        idx[n] = k
    cnt = {}
    for p in me.polygons:
        c = p.center; n = p.normal
        # puntos de la cara: el centro de un polígono cóncavo puede caer fuera de él
        pts = [c] + [c.lerp(me.vertices[i].co, .9) for i in list(p.vertices)[:6]]
        es_dentro = any(ve(o, q, p.index) for q in pts for o in dentro)
        if not es_dentro and any(ve(o, q, p.index) for q in pts[:3] for o in fuera): m = "Casco_Exterior"
        else:
            r = math.hypot(c.x, c.y); horiz = abs(n.z) > .75
            largo, ancho = medidas(me, p)
            radios = [math.hypot(me.vertices[i].co.y, me.vertices[i].co.z - OJO_Z) for i in p.vertices]
            if horiz and c.z > suelo - .02 and r > .05: m = "Suelo"
            elif r < R_MESA and c.z > -.34: m = "Fondo"
            elif r < R_CAJA and c.z < -.6: m = "Fondo"
            elif abs(c.x) > .6 and max(radios) < R_OJO: m = "OjoDeBuey"
            elif abs(c.x) > .6 and min(radios) < R_OJO: m = "Paredes"  # abanico de triángulos alrededor de la ventana
            elif largo > .15 and ancho < ANCHO_VIGA: m = "Marcos"
            elif horiz and c.z < -.8: m = "Techo"
            else: m = "Paredes"
        p.material_index = idx[m]; cnt[m] = cnt.get(m, 0) + 1
    # Esquinas donde se juntan las vigas: caras pequeñas con vigas en dos o más de sus lados
    por_arista = {}
    for p in me.polygons:
        for k in p.edge_keys: por_arista.setdefault(k, []).append(p.index)
    vigas = {p.index for p in me.polygons if p.material_index == idx["Marcos"]}
    for p in me.polygons:
        if p.material_index not in (idx["Paredes"], idx["Suelo"], idx["Techo"]) or p.area > .009: continue
        if len({q for k in p.edge_keys for q in por_arista[k] if q in vigas}) >= 2:
            p.material_index = idx["Marcos"]; cnt["Marcos"] += 1
    # Tiras estrechas que son la continuación plana de un panel (p. ej. el borde del hueco de las ventanas): van con el panel
    quedan = True; n_tiras = 0
    while quedan:
        quedan = False
        for p in me.polygons:
            if p.material_index != idx["Marcos"]: continue
            for q in {q for k in p.edge_keys for q in por_arista[k]}:
                o = me.polygons[q]
                if o.material_index in (idx["Paredes"], idx["Techo"]) and o.normal.dot(p.normal) > .9995 and abs((o.center - p.center).dot(p.normal)) < .001:
                    print("CLASIFICAR tira->panel", p.index, [round(v, 3) for v in p.center], round(p.area, 4), "con", q)
                    cnt["Marcos"] -= 1; m = NOMBRES[[idx[x] for x in NOMBRES].index(o.material_index)]; cnt[m] += 1
                    p.material_index = o.material_index; quedan = True; n_tiras += 1
                    break
    # Nervios: las vigas siguen por el suelo (tapa unos 5 mm por encima del piso) y suben por las esquinas de la mesa
    def a_marcos(p):
        if p.material_index == idx["Marcos"]: return
        for k, i in idx.items():
            if i == p.material_index: cnt[k] -= 1
        p.material_index = idx["Marcos"]; cnt["Marcos"] += 1
    def vecinas(caras): return {q for i in caras for k in me.polygons[i].edge_keys for q in por_arista[k]} - set(caras)
    med = {p.index: medidas(me, p) for p in me.polygons}
    piso = max((p for p in me.polygons if p.material_index == idx["Suelo"]), key=lambda p: p.area).center.z
    tapas = {p.index for p in me.polygons if abs(p.normal.z) > .95 and .003 < piso - p.center.z < .0058 and med[p.index][0] > .04 and med[p.index][1] < .075
             and p.material_index != idx["Casco_Exterior"]}
    cantos = {i for i in vecinas(tapas) if abs(me.polygons[i].normal.z) < .5 and med[i][1] < .0105 and abs(me.polygons[i].center.z - piso) < .005}
    vertical = lambda i, w0, w1: abs(me.polygons[i].normal.z) < .1 and med[i][0] > .2 and w0 < med[i][1] < w1 and math.hypot(*me.polygons[i].center.xy) < R_MESA
    frentes = {i for i in vecinas(tapas) if vertical(i, .009, .026)}
    esquinas = frentes | {i for i in vecinas(frentes) if vertical(i, .009, .0115)}
    for i in tapas | cantos | esquinas: a_marcos(me.polygons[i])
    print("CLASIFICAR nervios: tapas", sorted(tapas), "cantos", len(cantos), "esquinas de la mesa", sorted(esquinas))
    print("CLASIFICAR suelo z", round(suelo, 3), "puntos dentro", len(dentro), cnt)
    return cnt

OJO_Z, R_OJO = -.43, .155

def pantallas(obs):
    """Monitores (Cube.001, .002...): la rejilla abombada del frente (-Y local) es la pantalla; el resto, la carcasa."""
    import re
    for o in obs:
        if o.type != 'MESH' or not re.match(r"^Cube\.\d{3}$", o.name): continue
        me = o.data
        caras = [p.index for p in me.polygons if p.normal.y < -.9 and 4e-5 < p.area < 8e-5 and max(abs(p.center.x), abs(p.center.z)) < .045]
        if len(caras) < 50 or len(me.materials): continue
        me.materials.append(bpy.data.materials.get("Plastico") or bpy.data.materials.new("Plastico"))
        me.materials.append(bpy.data.materials.get("Pantalla") or bpy.data.materials.new("Pantalla"))
        for i in caras: me.polygons[i].material_index = 1
        print("CLASIFICAR pantalla", o.name, len(caras), "caras")
