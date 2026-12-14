# Genera las texturas de la cápsula: metal sucio, pintura desconchada y óxido, con paleta corta y tramado (dithering),
# a baja resolución y repetibles sin costura. El canal alfa es el brillo (0 mate, 1 pulido).
# Cada receta con óxido se calcula dos veces (SIN_OXIDO) y da dos texturas: T_Capsula_X (limpia) y T_Capsula_X_Oxido, donde el
# alfa es el orden en que se oxida cada píxel. El control "Óxido" del material decide hasta dónde: 0 limpio, 0.5 como la receta, 1 comido.
# Para cambiar colores: PALETA y las recetas de abajo. Uso (cualquier Python con numpy, p. ej. el de Blender):
#   "C:/Program Files/Blender Foundation/Blender 5.0/5.0/python/bin/python.exe" Blender/generar_texturas.py [carpeta]
import numpy as np, zlib, struct, sys, os
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Assets", "Sinapsis", "Textures", "Capsula")

def hexa(h): return np.array([int(h[i:i+2], 16) for i in (0, 2, 4)], float) / 255
PALETA = np.array([hexa(h) for h in (
    "14130f 211f19 2e2c24 3b382d 4a4738 5c5844 "   # negros y pardos oliva
    "38402f 4a5540 5f6c50 788564 98a27d "           # verdes militares
    "3a241a 573322 7a4529 9c5c35 bd7a48 d69c68 "    # óxidos
    "8a7a5c ab9872 cdb98e e8d9b0 f3ead0 "           # cremas y metal claro
    "4d1b16 752a21 a03d30 c25a45 "                  # rojos
    "7d6a22 ab9330 d3bb4a ecd977 "                  # amarillos
    "6d6a5e 8b887a aaa797").split()])
BAYER = np.array([[0,8,2,10],[12,4,14,6],[3,11,1,9],[15,7,13,5]]) / 16 + 1/32

rng = None
def ruido(n, beta=1.6, fmin=1, fmax=None, sx=1.0, sy=1.0):
    """Ruido repetible de n x n, repartido por igual entre 0 y 1 (umbral = superficie cubierta). sx, sy: estirado."""
    f = np.fft.fft2(rng.standard_normal((n, n)))
    ky, kx = np.meshgrid(np.fft.fftfreq(n) * n, np.fft.fftfreq(n) * n, indexing="ij")
    k = np.hypot(kx * sx, ky * sy); k2 = np.where(k == 0, 1, k)
    a = k2 ** -beta * (k >= fmin) * ((k <= fmax) if fmax else 1)
    v = np.fft.ifft2(f * a).real
    r = np.empty(n * n); r[np.argsort(v.ravel(), kind="stable")] = np.linspace(0, 1, n * n)
    return r.reshape(n, n)
def paso(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def mezcla(a, b, t): return a + (b - a) * t[..., None]
def liso(n, h): return np.ones((n, n, 3)) * hexa(h)
def arañazos(n, cuantos, largo):
    m = np.zeros((n, n))
    for _ in range(cuantos):
        x, y = rng.random(2) * n; a = rng.normal(0, .5) + (np.pi / 2 if rng.random() < .25 else 0); l = rng.random() * largo
        t = np.arange(0, l, .5); m[(y + np.sin(a) * t).astype(int) % n, (x + np.cos(a) * t).astype(int) % n] = rng.uniform(.3, 1)
    return m
ROJOS = slice(22, 26)   # en PALETA: solo los usan las pinturas roja y amarilla (si no, el óxido se vuelve rojo al tramar)
def cuantizar(nombre, c, tramado=.11):
    n = c.shape[0]
    d = np.tile(BAYER, (n // 4, n // 4))[..., None] - .5
    q = np.clip(c + d * tramado, 0, 1)
    peso = np.array([.5, .8, .4])   # distancia perceptual aproximada
    d2 = (((q[:, :, None] - PALETA[None, None]) ** 2) * peso).sum(-1)
    if nombre not in ("Pintura_Roja", "Pintura_Amarilla"): d2[..., ROJOS] = 9
    idx = d2.argmin(-1)
    rgb = PALETA[idx]
    if nombre == "Casco_Exterior": rgb = np.repeat((rgb @ [.3, .59, .11])[..., None], 3, 2)   # fuera todo es blanco y negro
    return rgb
def guardar(nombre, rgb, alfa):
    n = rgb.shape[0]
    px = np.round(np.dstack([rgb, np.clip(alfa, 0, 1)]) * 255).astype(np.uint8)
    raw = b"".join(b"\0" + f.tobytes() for f in px)
    ch = lambda t, b: struct.pack(">I", len(b)) + t + b + struct.pack(">I", zlib.crc32(t + b))
    with open(os.path.join(OUT, "T_Capsula_" + nombre + ".png"), "wb") as fh:
        fh.write(b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 6, 0, 0, 0)) + ch(b"IDAT", zlib.compress(raw, 9)) + ch(b"IEND", b""))
    print("TEXTURA", nombre, n)

SIN_OXIDO = False
OXIDOS = ("3a241a", "573322", "7a4529", "9c5c35")
def limpio(h, otro="4a4738"): return otro if SIN_OXIDO and h in OXIDOS else h

def pintura(n, base, sombra, luz, imprimacion, borde, metal, desconchado, chorreo=.0, manchas=.5, oxido=.5):
    """Pintura vieja: base manchada, desconchones con filo claro e imprimación, óxido dentro y churretes hacia abajo."""
    imprimacion, metal = limpio(imprimacion), limpio(metal, "5c5844")
    g, m, fino = ruido(n, 1.7), ruido(n, 1.3, 3), ruido(n, .5, n / 16)
    c = mezcla(liso(n, base), hexa(sombra), paso(1 - manchas, 1, g) * .9)
    c = mezcla(c, hexa(luz), paso(.72, .98, m) * .55)
    c = c * (1 + (fino[..., None] - .5) * .22)
    if chorreo:
        ch = ruido(n, 1.1, 4, sx=1, sy=.12) * .75 + g * .25
        if not SIN_OXIDO: c = mezcla(c, hexa("573322"), paso(1 - chorreo, 1, ch) * .7)
    h = ruido(n, 1.25, 4) * .8 + ruido(n, .7, n / 24) * .2
    u = 1 - desconchado
    c = mezcla(c, hexa(borde), paso(u - .03, u - .022, h))
    c = mezcla(c, hexa(imprimacion), paso(u, u + .006, h))
    d = paso(u + .035, u + .05, h)
    ox = ruido(n, 1.2, 5)
    dentro = mezcla(liso(n, metal), hexa("7a4529"), paso(1 - oxido, 1.2 - oxido, ox) * (not SIN_OXIDO)) * (.8 + fino[..., None] * .4)
    c = c * (1 - d[..., None]) + dentro * d[..., None]
    r = arañazos(n, n // 6, n / 6)
    c = mezcla(c, hexa(borde), r * .55)
    return c, .35 * (1 - d) * (1 - .6 * paso(.5, 1, g)) + .25 * d * (1 - ox)

def metal(n, base, oscuro, claro, oxido=.15, color_ox="7a4529", arañado=1):
    g, m, fino = ruido(n, 1.6), ruido(n, 1.2, 4), ruido(n, .4, n / 12)
    c = mezcla(liso(n, oscuro), hexa(base), paso(.15, .6, g))
    c = mezcla(c, hexa(claro), paso(.7, 1, m) * .6) * (.86 + fino[..., None] * .28)
    ox = ruido(n, 1.15, 3); o = paso(1 - oxido, 1.08 - oxido, ox) * (not SIN_OXIDO)
    c = mezcla(c, hexa(color_ox), o * .9)
    c = mezcla(c, hexa("3a241a"), paso(1.1 - oxido, 1.25 - oxido, ox) * .7 * (not SIN_OXIDO))
    c = mezcla(c, hexa(claro), arañazos(n, int(n / 4 * arañado), n / 5) * .6)
    return c, (.6 - .35 * fino) * (1 - o) * paso(0, .5, g)

def receta(nombre, semilla):
    def deco(f):
        global rng, SIN_OXIDO
        def calcular(sin):
            global rng, SIN_OXIDO
            rng = np.random.default_rng(semilla); SIN_OXIDO = sin; c, s = f(); SIN_OXIDO = False
            return cuantizar(nombre, c), s
        con, _ = calcular(False); sin, s = calcular(True)
        guardar(nombre, sin, s)
        hay = np.abs(con - sin).sum(-1) > 1e-6
        if not hay.any(): return
        n = hay.shape[0]
        # Orden de oxidación: primero el corazón de las manchas de la receta y luego, hacia fuera, el resto de la chapa
        k = np.hypot(np.fft.fftfreq(n)[:, None], np.fft.fftfreq(n)[None])
        cerca = np.fft.ifft2(np.fft.fft2(hay * 1.0) * np.exp(-2 * (np.pi * k * 5) ** 2)).real
        cerca = (cerca - cerca.min()) / max(np.ptp(cerca), 1e-9)
        clave = -(cerca + .3 * ruido(n, 1.2, 4) + .1 * ruido(n, .5, n / 12))
        orden = np.empty(n * n); h = hay.ravel(); v = clave.ravel()
        for sel, a, b in ((np.flatnonzero(h), .02, .45), (np.flatnonzero(~h), .55, .98)):
            if len(sel): orden[sel[np.argsort(v[sel], kind="stable")]] = np.linspace(a, b, len(sel))
        g, m = ruido(n, 1.4, 2), ruido(n, .6, n / 16)
        ox = mezcla(liso(n, "7a4529"), hexa("573322"), paso(.4, .75, g)); ox = mezcla(ox, hexa("9c5c35"), paso(.7, 1, 1 - g) * .6)
        if nombre == "Laton": ox = mezcla(liso(n, "4a5540"), hexa("5f6c50"), paso(.4, .8, g))   # el latón cría verdín, no óxido
        ox = cuantizar(nombre, ox * (.8 + m[..., None] * .4))
        guardar(nombre + "_Oxido", np.where(hay[..., None], con, ox), orden.reshape(n, n))
        print("OXIDO", nombre, "cubre ahora %.0f %%" % (hay.mean() * 100))
    return deco

# ---------------------------------------------------------------- carcasa (512 px = 2 m)
@receta("Paredes", 11)
def _():
    c, s = pintura(512, "4a4b3a", "2e2c24", "5f6c50", "573322", "8a7a5c", "4a4738", .10, chorreo=.2, manchas=.7, oxido=.5)
    return c, s
@receta("Marcos", 12)
def _():  # refuerzos: imprimación marrón óxido gastada hasta el acero, para que se separen de los paneles verdes
    c, s = pintura(512, limpio("573322", "5c5844"), "2e2c24", limpio("7a4529", "6d6a5e"), "3a241a", "ab9872", "8a7a5c", .17, manchas=.65, oxido=.35)
    return mezcla(c, hexa("4a4738"), np.full((512, 512), .3)), s
@receta("Techo", 13)
def _():
    c, s = pintura(512, "3b382d", "211f19", "4a5540", "573322", "5c5844", "3a241a", .1, manchas=.75, oxido=.5)
    return c, s * .6
@receta("Suelo", 14)
def _():  # chapa con relieve de lágrima, gastada en las crestas y con mugre en los huecos
    n = 512; c, s = metal(n, "4a4738", "211f19", "6d6a5e", .22)
    y, x = np.mgrid[0:n, 0:n]; p = 32
    i, j = x // p, y // p; u, v = (x % p) - p / 2 + .5, (y % p) - p / 2 + .5
    s2 = np.where((i + j) % 2 == 0, 1, -1); a = (u + v * s2) / 1.414; b = (u - v * s2) / 1.414
    e = (a / 11.5) ** 2 + (b / 3.2) ** 2; lag = e < 1
    sombra = (((a - 1.2 * (s2 > 0)) / 11.5) ** 2 + ((b - 2) / 3.4) ** 2 < 1) & ~lag
    roce = ruido(n, 1.4, 2)
    c = mezcla(c, hexa("14130f"), sombra * .75)
    c = mezcla(c, hexa("8a7a5c"), lag * paso(.25, .8, roce) * .75)
    c = mezcla(c, hexa("14130f"), paso(.72, 1, ruido(n, 1.8)) * .75)
    return c, s * (.5 + .5 * lag)
@receta("Fondo", 15)
def _(): return pintura(512, "3b382d", "211f19", "4a5540", "7a4529", "8a7a5c", "573322", .09, manchas=.5, oxido=.5)
@receta("OjoDeBuey", 16)
def _(): return metal(512, "8a7a5c", "5c5844", "cdb98e", .42, "9c5c35")
@receta("Casco_Exterior", 17)
def _():
    c, s = metal(512, "6d6a5e", "3b382d", "8b887a", .3)
    g = c @ np.array([.3, .59, .11]); return np.repeat(g[..., None], 3, 2) * hexa("8b887a") / hexa("8b887a").mean(), s * .5

# ---------------------------------------------------------------- objetos (256 px = 50 cm)
N = 256
@receta("Pintura_Verde", 21)
def _(): return pintura(N, "5f6c50", "38402f", "788564", "9c5c35", "cdb98e", "7a4529", .2, manchas=.45, oxido=.6)
@receta("Pintura_Amarilla", 22)
def _(): return pintura(N, "d3bb4a", "ab9330", "ecd977", "752a21", "ecd977", "4d1b16", .3, manchas=.35, oxido=.4)
@receta("Pintura_Roja", 23)
def _(): return pintura(N, "a03d30", "752a21", "c25a45", "4d1b16", "d69c68", "5c5844", .16, manchas=.4, oxido=.4)
@receta("Oxido", 24)
def _():
    g, m, f = ruido(N, 1.5), ruido(N, 1.1, 4), ruido(N, .5, 12)
    c = mezcla(liso(N, limpio("9c5c35", "6d6a5e")), hexa(limpio("573322")), paso(.4, .75, g)); c = mezcla(c, hexa("8a7a5c" if SIN_OXIDO else "bd7a48"), paso(.62, .9, m))
    c = mezcla(c, hexa("4a5540"), paso(.74, .8, ruido(N, 1.3, 3)) * .9); c = mezcla(c, hexa("ab9872" if SIN_OXIDO else "d69c68"), paso(.9, 1, m * .6 + f * .4))
    return c * (.82 + f[..., None] * .36), .1 + 0 * f
@receta("Acero", 25)
def _(): return metal(N, "8b887a", "5c5844", "cdb98e", .2, "9c5c35")
@receta("Acero_Oscuro", 26)
def _(): return metal(N, "4a4738", "2e2c24", "8a7a5c", .14)
@receta("Laton", 27)
def _(): return metal(N, "ab9330", "7d6a22", "ecd977", .18, "4a5540")
@receta("Negro", 28)
def _():
    c, s = metal(N, "2e2c24", "14130f", "4a4738", .04, "5c5844", .7); return c, s * .8
@receta("Plastico", 29)
def _(): # plástico de ordenador amarilleado
    g, f = ruido(N, 1.6), ruido(N, .5, 16)
    c = mezcla(liso(N, "ab9872"), hexa("cdb98e"), paso(.4, 1, g)); c = mezcla(c, hexa("5c5844"), paso(.74, 1, ruido(N, 1.5, 2)) * .75)
    return mezcla(c, hexa("5c5844"), arañazos(N, 40, 30) * .6) * (.92 + f[..., None] * .16), .3 * (1 - g)
@receta("Papel", 30)
def _():
    g, f = ruido(N, 1.5), ruido(N, .4, 16)
    c = mezcla(liso(N, "e8d9b0"), hexa("cdb98e"), paso(.4, .9, g)); c = mezcla(c, hexa("bd7a48"), paso(.8, 1, ruido(N, 1.4, 2)) * .7)
    return mezcla(c, hexa("573322"), (ruido(N, .3, 20) > .985) * .7) * (.94 + f[..., None] * .12), 0 * f
@receta("Goma", 31)   # claro y neutro: el color de cada cable lo pone su material
def _():
    g, f = ruido(N, 1.3, 2), ruido(N, .5, 12)
    c = mezcla(liso(N, "e8d9b0"), hexa("aaa797"), paso(.4, .7, g)); c = mezcla(c, hexa("4a4738"), paso(.76, .9, ruido(N, 1.2, 4)) * .85)
    return c * (.85 + f[..., None] * .3), .35 * (1 - g)
@receta("Tela", 32)
def _():
    y, x = np.mgrid[0:N, 0:N]; g = ruido(N, 1.7)
    trama = .5 + .5 * np.where(((x // 2 + y // 2) % 2) == 0, 1, -.6)
    c = mezcla(liso(N, "cdb98e"), hexa("ab9872"), trama * .8); c = mezcla(c, hexa("8a7a5c"), paso(.55, .9, g) * .8)
    return mezcla(c, hexa("7a4529"), paso(.86, 1, ruido(N, 1.6, 2)) * .6), 0 * g
@receta("Placa", 33)
def _():
    y, x = np.mgrid[0:N, 0:N]; c = liso(N, "38402f"); f = ruido(N, 1.2, 4)
    r = rng.random((N // 8, N // 8)); t = np.kron(r, np.ones((8, 8)))
    pista = ((x % 8 == 3) & (t < .5)) | ((y % 8 == 3) & (t >= .5) & (t < .85))
    c = mezcla(c, hexa("788564"), pista * .8); c = mezcla(c, hexa("d3bb4a"), ((x % 8 - 3) ** 2 + (y % 8 - 3) ** 2 < 3) * (t > .7))
    return mezcla(c, hexa("2e2c24"), paso(.6, .95, f) * .8), .3 * (1 - f)
@receta("Pantalla", 34)
def _():
    y, x = np.mgrid[0:N, 0:N]; g = ruido(N, 1.6)
    c = mezcla(liso(N, "14130f"), hexa("38402f"), (y % 4 < 2) * .5); return mezcla(c, hexa("5c5844"), paso(.8, 1, g) * .5), .9 - .5 * paso(.6, 1, g)
