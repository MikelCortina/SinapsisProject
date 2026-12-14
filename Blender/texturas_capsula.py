# Genera un damero oscuro por material de la cápsula y del visor (estilo: cuadros gris oscuro + cuadros más oscuros tintados).
# Uso: blender -b --python Blender/texturas_capsula.py
import bpy, os, random
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Assets", "Sinapsis", "Textures", "Capsula")
SIZE, N = 512, 8                 # 8x8 cuadros por textura
CLARO = (42, 42, 42)             # cuadros "claros" (sRGB 0-255), iguales en todos
OSCUROS = {                      # color de los cuadros oscuros de cada material
    "Paredes": (24, 30, 44), "Suelo": (40, 30, 22), "Techo": (30, 30, 36), "Marcos": (44, 28, 22),
    "Fondo": (34, 24, 40), "Monitor": (16, 16, 16), "Pantalla": (18, 40, 42), "Soporte": (40, 36, 20),
    "Poste": (24, 38, 26), "OjoDeBuey": (44, 22, 26), "Casco_Exterior": (28, 28, 28), "Cables": (12, 12, 14),
}
# Visor (Assets/Sinapsis/Models/Visor): mismas reglas, texturas T_Visor_<Material>
OSCUROS_VISOR = {"Base": (30, 34, 40), "Cristal": (18, 36, 40), "Protectores": (42, 30, 20), "Conector": (40, 38, 18)}
OUT_VISOR = os.path.join(os.path.dirname(OUT), "Visor")
TRABAJOS = [(OUT, "T_Capsula_", OSCUROS), (OUT_VISOR, "T_Visor_", OSCUROS_VISOR)]
cell = SIZE // N
for out_dir, prefix, name, dark in [(o, p, n, d) for o, p, t in TRABAJOS for n, d in t.items()]:
    os.makedirs(out_dir, exist_ok=True)
    rnd = random.Random(name)
    jitter = [[rnd.uniform(-3, 3) for _ in range(N)] for _ in range(N)]
    px = [0.0] * (SIZE * SIZE * 4)
    for y in range(SIZE):
        cy = y // cell
        for x in range(SIZE):
            cx = x // cell
            base = dark if (cx + cy) % 2 else CLARO
            j = jitter[cy][cx] + rnd.uniform(-1.5, 1.5)
            # junta fina y algo más oscura entre cuadros
            if x % cell == 0 or y % cell == 0: j -= 4
            i = (y * SIZE + x) * 4
            for k in range(3):
                px[i + k] = max(0.0, min(255.0, base[k] + j)) / 255.0
            px[i + 3] = 1.0
    img = bpy.data.images.new(prefix + name, SIZE, SIZE, alpha=False)
    img.colorspace_settings.name = 'sRGB'
    img.pixels[:] = px
    img.filepath_raw = os.path.join(out_dir, prefix + name + ".png")
    img.file_format = 'PNG'
    img.save()
    print("TEX", img.filepath_raw)
