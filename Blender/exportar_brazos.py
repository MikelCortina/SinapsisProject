# Exporta los brazos rigeados (Downloads/Pistol_FPS/Arms.blend) a Unity: Assets/Sinapsis/Resources/Brazos/Brazos.fbx
# No guarda ni modifica el .blend. Cambios que hace al rig por el camino:
#   - quita controles IK, restricciones y cuchillo
#   - añade anillos al antebrazo y dos huesos de torsión (forearm_t1, forearm_t2): al girar la mano, el giro se reparte
#     por el antebrazo en vez de estrangular la muñeca
#   - animación "Poses" con las posturas de los dedos de POSES, un fotograma cada 10 a 30 fps (las lee BrazosJugador.cs)
# Uso: blender -b Arms.blend --factory-startup --python exportar_brazos.py -- [salida.fbx]
import bpy, bmesh, sys, os, math
from mathutils import Matrix, Euler

# Grados respecto a la malla en reposo. Dedos: nudillo, falange media, punta (+ = cerrar) y separación lateral (+ = hacia el meñique).
# Pulgar: base (cerrar hacia la palma, rotar, separar), falange media, punta. Palma: cuánto se ahueca hacia el meñique.
POSES = [
    ("reposo",    None),
    ("relajada",  dict(index=(14, 24, 13, 0), middle=(21, 30, 16, 0), ring=(28, 33, 18, 0), pinky=(32, 32, 20, 0), thumb=(4, -4, 4, 10, 16), palma=6)),
    ("apuntar",   dict(index=(2, 10, 7, 0), middle=(58, 84, 46, 0), ring=(68, 88, 48, 0), pinky=(72, 82, 46, 0), thumb=(16, -18, -4, 34, 32), palma=8)),
    ("pulsar",    dict(index=(13, 17, -9, 0), middle=(62, 87, 48, 0), ring=(72, 90, 50, 0), pinky=(76, 84, 48, 0), thumb=(18, -18, -4, 38, 36), palma=10)),
    ("preforma",  dict(index=(2, 14, 8, -5), middle=(5, 17, 10, 0), ring=(9, 20, 11, 4), pinky=(14, 22, 12, 8), thumb=(-4, 0, -9, 5, 11), palma=2)),
    ("gafas",     dict(index=(18, 14, 12, -5), middle=(18, 18, 24, 0), ring=(28, 20, 12, 4), pinky=(38, 40, 27, 8), thumb=(-22, 4, -18, 4, 26), palma=6)),   # ajustada a la malla de las gafas
    # El pulgar siempre se opone a los dedos, con la yema apoyada en la pieza.
    # Proceso del encefalograma, ajustadas a su pieza: bola de 39 mm de radio, barra de 25, mango de 13, hoja plana y hoja enrollada de 44
    ("pomo",      dict(index=(26, 34, 25, -7), middle=(25, 40, 28, 0), ring=(38, 37, 26, 6), pinky=(48, 75, 33, 12), thumb=(-10, 13, -17, 43, 21), palma=6)),
    ("barra",     dict(index=(11, 67, 30, -1), middle=(33, 63, 34, 0), ring=(37, 56, 33, 1), pinky=(7, 68, 33, 3), thumb=(5, -7, -10, 18, 30), palma=6)),
    ("mango",     dict(index=(32, 96, 38, -1), middle=(55, 94, 43, 0), ring=(56, 86, 44, 1), pinky=(34, 93, 41, 2), thumb=(-16, -16, 2, 24, 32), palma=6)),
    ("papel",     dict(index=(-12, 2, 3, -4), middle=(-10, 2, 3, 0), ring=(-8, 3, 3, 3), pinky=(-22, 3, 3, 6), thumb=(8, -32, 0, 11, 30), palma=6)),
    ("tubo",      dict(index=(-4, 29, 25, -6), middle=(12, 35, 25, 0), ring=(18, 30, 24, 3), pinky=(-10, 34, 24, 7), thumb=(-16, 11, -22, 34, 30), palma=6)),
    ("abierta",   dict(index=(2, 14, 8, -5), middle=(5, 17, 10, 0), ring=(9, 20, 11, 4), pinky=(14, 22, 12, 8), thumb=(-24, 4, -16, 0, 8), palma=2)),   # la mano abierta del visor
]
CONTROL = ("camera", "handIK", "elbowIK")
ANILLOS = (.50, .59, .68, .77, .86)      # cortes del antebrazo (0 = codo, 1 = muñeca)

def suave(a, b, x): x = min(1, max(0, (x - a) / (b - a))); return x * x * (3 - 2 * x)

def prepara():
    """Deja solo el esqueleto que deforma, con los huesos de torsión y su reparto de pesos."""
    D = bpy.data
    if bpy.context.mode != "OBJECT": bpy.ops.object.mode_set(mode="OBJECT")
    arm, malla = D.objects["Arms"], D.objects["ArmsMesh"]
    arm.animation_data_clear()
    for p in arm.pose.bones:
        while p.constraints: p.constraints.remove(p.constraints[0])
        p.matrix_basis = Matrix.Identity(4); p.rotation_mode = "QUATERNION"
    for o in list(D.objects):
        if o not in (arm, malla): D.objects.remove(o)
    for a in list(D.actions): D.actions.remove(a)
    for o in (arm, malla): o.hide_set(False); o.hide_viewport = False; o.hide_render = False; o.select_set(True)
    bpy.context.view_layer.objects.active = arm
    for c in arm.data.collections_all: c.is_visible = True

    bpy.ops.object.mode_set(mode="EDIT"); eb = arm.data.edit_bones; ejes = {}
    for b in list(eb):
        if b.name.startswith(CONTROL): eb.remove(b)
    for s in "RL":
        f = eb["forearm." + s]; a, c = f.head.copy(), f.tail.copy(); ejes[s] = (a, c)
        for i, (u, v) in enumerate(((.40, .70), (.70, 1.0)), 1):
            t = eb.new(f"forearm_t{i}.{s}"); t.head, t.tail = a.lerp(c, u), a.lerp(c, v); t.roll = f.roll; t.parent = f; t.use_deform = True
    bpy.ops.object.mode_set(mode="OBJECT")
    for b in arm.data.bones: b.hide = False

    me = malla.data; bm = bmesh.new(); bm.from_mesh(me); dl = bm.verts.layers.deform.active
    for s, (a, c) in ejes.items():
        L = c - a; lado = a.x
        for k in ANILLOS:
            caras = [f for f in bm.faces if all(v.co.x * lado > 0 and .3 < (v.co - a).dot(L) / L.length_squared < 1.0 for v in f.verts)]
            geo = caras + list({e for f in caras for e in f.edges}) + list({v for f in caras for v in f.verts})
            bmesh.ops.bisect_plane(bm, geom=geo, plane_co=a + L * k, plane_no=L, dist=1e-6)
        ga = malla.vertex_groups["forearm." + s].index
        g1, g2 = (malla.vertex_groups.new(name=f"forearm_t{i}.{s}").index for i in (1, 2))
        for v in bm.verts:
            d = v[dl]
            if v.co.x * lado <= 0 or ga not in d: continue
            t = (v.co - a).dot(L) / L.length_squared; w = d[ga]; x, y = suave(.36, .66, t), suave(.66, .94, t)
            for g, q in ((ga, 1 - x), (g1, x * (1 - y)), (g2, x * y)):
                if w * q > 1e-4: d[g] = w * q
                elif g in d: del d[g]
    bm.to_mesh(me); bm.free()
    for p in arm.pose.bones: p.rotation_mode = "QUATERNION"
    return arm, malla

def pon(arm, pose, lados="RL"):
    """Aplica una postura de POSES a los dedos."""
    g = math.radians
    for p in arm.pose.bones:
        if not p.name.startswith(("palm", "thumb", "f_")) or p.name[-1] not in lados: continue
        m = 1 if p.name[-1] == "R" else -1; e = (0, 0, 0)
        if pose:
            d, k = p.name[:-2].replace("f_", "").split("."); k = int(k)
            if d == "palm": e = (pose["palma"] * (0, 0, .5, 1)[k - 1], 0, 0)
            elif d == "thumb": q = pose["thumb"]; e = (q[0], q[1] * m, q[2] * m) if k == 1 else (q[k + 1], 0, 0)
            else: q = pose[d]; e = (q[k - 1], 0, q[3] * m * SEP if k == 1 else 0)
        p.rotation_quaternion = Euler([g(x) for x in e]).to_quaternion()
SEP = 1

if __name__ == "__main__" and "LAB" not in globals():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    OUT = args[0] if args else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Assets", "Sinapsis", "Resources", "Brazos", "Brazos.fbx")
    arm, malla = prepara(); sc = bpy.context.scene
    for i, (_, pose) in enumerate(POSES + POSES[-1:]):
        pon(arm, pose)
        for p in arm.pose.bones: p.keyframe_insert("rotation_quaternion", frame=i * 10)
    arm.animation_data.action.name = "Poses"
    sc.render.fps = 30; sc.frame_start, sc.frame_end = 0, len(POSES) * 10; sc.frame_set(0)
    arm.name, malla.name = "Brazos", "Brazos_Malla"
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    bpy.ops.export_scene.fbx(filepath=OUT, use_selection=True, object_types={"ARMATURE", "MESH"}, apply_scale_options="FBX_SCALE_UNITS",
        add_leaf_bones=True, use_armature_deform_only=False, mesh_smooth_type="OFF", bake_anim=True, bake_anim_use_all_actions=False,
        bake_anim_use_nla_strips=False, bake_anim_simplify_factor=0, path_mode="STRIP")
    print("BRAZOS", OUT, len(malla.data.polygons), "caras", len(arm.data.bones), "huesos")
