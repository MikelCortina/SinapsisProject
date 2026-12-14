using System.Collections.Generic;
using Unity.Mathematics;
using UnityEngine;

namespace Sinapsis
{
    // Lógica pura del infierno: de (semilla, nivel, sector) sale siempre la misma estructura, en cualquier orden
    // y en cualquier hilo. Aquí no se toca ningún objeto de Unity.

    /// <summary>Azar determinista y rápido (splitmix64).</summary>
    public struct HellRng
    {
        ulong _s;
        public HellRng(ulong seed) { _s = seed; }

        public static ulong Mix(ulong z)
        {
            z += 0x9E3779B97F4A7C15UL;
            z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9UL;
            z = (z ^ (z >> 27)) * 0x94D049BB133111EBUL;
            return z ^ (z >> 31);
        }

        public static ulong Hash(ulong seed, int a, int b, int c, int salt = 0)
        {
            ulong h = Mix(seed ^ (uint)a);
            h = Mix(h ^ ((ulong)(uint)b << 1));
            h = Mix(h ^ ((ulong)(uint)c << 2));
            return Mix(h ^ ((ulong)(uint)salt << 3));
        }

        public static float ToFloat(ulong h) => (h >> 40) * (1f / (1 << 24));

        public float Value { get { _s += 0x9E3779B97F4A7C15UL; return ToFloat(Mix(_s)); } }
        public float Range(float a, float b) => a + Value * (b - a);
        /// <summary>Entero en [a, b], los dos incluidos.</summary>
        public int Int(int a, int b) => b <= a ? a : a + Mathf.Min((int)(Value * (b - a + 1)), b - a);
        public bool Chance(float p) => Value < p;

        /// <summary>Ruido suave 0..1.</summary>
        public static float Noise(ulong seed, float x, float y, float z)
        {
            int ix = Mathf.FloorToInt(x), iy = Mathf.FloorToInt(y), iz = Mathf.FloorToInt(z);
            float fx = x - ix, fy = y - iy, fz = z - iz;
            fx = fx * fx * (3f - 2f * fx); fy = fy * fy * (3f - 2f * fy); fz = fz * fz * (3f - 2f * fz);
            float C(int dx, int dy, int dz) => ToFloat(Hash(seed, ix + dx, iy + dy, iz + dz, 77));
            float L(float a, float b, float t) => a + (b - a) * t;
            return L(L(L(C(0, 0, 0), C(1, 0, 0), fx), L(C(0, 1, 0), C(1, 1, 0), fx), fy),
                     L(L(C(0, 0, 1), C(1, 0, 1), fx), L(C(0, 1, 1), C(1, 1, 1), fx), fy), fz);
        }
    }

    /// <summary>Caja de celdas que se añade a la masa o se le quita. max no está incluido.</summary>
    public struct HellBox { public Vector3Int min, max; public bool cut; }

    /// <summary>Plano de la estructura de un sector: cajas de celdas, todavía sin malla. Barato de calcular.</summary>
    public class HellPlan
    {
        public Vector3Int sector;
        public ulong seed;
        public InfiernoArquetipo archetype;
        public int psyche;
        public bool infinite;
        public readonly List<HellBox> boxes = new List<HellBox>();
        /// <summary>Columna de celdas que es maciza entre anchorY0 y anchorY1: ahí se agarran puentes y cables.</summary>
        public int anchorX, anchorZ, anchorY0, anchorY1;
        public Vector3Int min, max;
        /// <summary>Centro de la estructura, en celdas, respecto a la esquina del sector.</summary>
        public Vector3 Center => (Vector3)(min + max) * 0.5f;
    }

    /// <summary>Unión entre la estructura de un sector y la del vecino +X o +Z. Coordenadas en celdas del sector dueño.</summary>
    public struct HellLink { public Vector3Int a, b; public bool bridge; public ulong seed; }

    /// <summary>Tramo que queda siempre libre (coordenadas del infierno, m).</summary>
    public struct HellRoute { public double3 a, b; }

    /// <summary>Reglas del mundo, copiadas de los assets para poder usarlas desde otros hilos.</summary>
    public class HellWorld
    {
        // Celdas por sector. 40 x 60 x 40 celdas de 20 m = 800 x 1200 x 800 m.
        public const int SX = 40, SY = 60, SZ = 40;
        const int Margin = 2;

        public class Psyche
        {
            public string label, code;
            public float regionWeight, density, widthScale, heightScale, repetition, decay, bridgeChance, cableChance;
            public InfiernoPsique.ArchetypeWeight[] archetypes;
            public HellBlock[][] blocks = new HellBlock[3][]; // por InfiernoCara
            public float[][] weights = new float[3][];
        }

        public ulong seed;
        public float blockSize, density, infiniteChance, clearRadius;
        public int regionSize;
        public Psyche[] psyches;
        /// <summary>Se sustituye entera (nunca se modifica), así los hilos leen una copia coherente.</summary>
        public volatile HellRoute[] routes = new HellRoute[0];

        public Vector3 SectorSize => new Vector3(SX, SY, SZ) * blockSize;
        public double3 SectorOrigin(Vector3Int s) => new double3((double)s.x * SX, (double)s.y * SY, (double)s.z * SZ) * blockSize;
        public Vector3Int SectorAt(double3 p) => new Vector3Int(
            (int)math.floor(p.x / (SX * blockSize)), (int)math.floor(p.y / (SY * blockSize)), (int)math.floor(p.z / (SZ * blockSize)));

        /// <summary>A qué psique pertenece una columna de sectores (regiones irregulares, iguales a cualquier altura).</summary>
        public int PsycheAt(int x, int z)
        {
            int size = Mathf.Max(1, regionSize);
            int rx = Mathf.FloorToInt(x / (float)size), rz = Mathf.FloorToInt(z / (float)size);
            float best = float.MaxValue; ulong owner = 0;
            for (int i = -1; i <= 1; i++)
                for (int j = -1; j <= 1; j++)
                {
                    ulong h = HellRng.Hash(seed, rx + i, rz + j, 0, 11);
                    var r = new HellRng(h);
                    float dx = (rx + i + r.Value) * size - x - 0.5f, dz = (rz + j + r.Value) * size - z - 0.5f;
                    float d = dx * dx + dz * dz;
                    if (d < best) { best = d; owner = h; }
                }
            float total = 0f;
            foreach (var p in psyches) total += p.regionWeight;
            float pick = HellRng.ToFloat(HellRng.Mix(owner ^ 0xABCDEF)) * total;
            for (int i = 0; i < psyches.Length; i++) { pick -= psyches[i].regionWeight; if (pick < 0f) return i; }
            return 0;
        }

        /// <summary>Estructura de un sector, o null si está vacío.</summary>
        public HellPlan GetPlan(Vector3Int s)
        {
            int pi = PsycheAt(s.x, s.z);
            var p = psyches[pi];
            ulong column = HellRng.Hash(seed, s.x, 0, s.z, 21);
            bool infinite = HellRng.ToFloat(column) < infiniteChance;

            ulong h = HellRng.Hash(seed, s.x, s.y, s.z, 31);
            if (!infinite)
            {
                // El vacío respira: zonas apretadas y zonas sin nada.
                float cluster = HellRng.Noise(seed, s.x * 0.37f, s.y * 0.5f, s.z * 0.37f);
                if (HellRng.ToFloat(h) >= density * p.density * Mathf.Lerp(0.1f, 1.9f, cluster)) return null;
            }

            var plan = new HellPlan { sector = s, seed = h, psyche = pi, infinite = infinite };
            var r = new HellRng(HellRng.Mix(h));
            plan.archetype = infinite ? InfiernoArquetipo.ColumnaInfinita : PickArchetype(p, ref r);
            Compose(plan, p, ref r, column);

            plan.min = new Vector3Int(SX, SY, SZ); plan.max = Vector3Int.zero;
            foreach (var b in plan.boxes)
                if (!b.cut) { plan.min = Vector3Int.Min(plan.min, b.min); plan.max = Vector3Int.Max(plan.max, b.max); }
            return plan;
        }

        static InfiernoArquetipo PickArchetype(Psyche p, ref HellRng r)
        {
            float total = 0f;
            foreach (var a in p.archetypes) if (a.archetype != InfiernoArquetipo.ColumnaInfinita) total += a.weight;
            float pick = r.Value * total;
            foreach (var a in p.archetypes)
            {
                if (a.archetype == InfiernoArquetipo.ColumnaInfinita) continue;
                pick -= a.weight;
                if (pick < 0f) return a.archetype;
            }
            return InfiernoArquetipo.Torre;
        }

        void Compose(HellPlan plan, Psyche p, ref HellRng r, ulong column)
        {
            bool swap = r.Chance(0.5f);
            int cx = SX / 2 + r.Int(-3, 3), cz = SZ / 2 + r.Int(-3, 3);

            // Media anchura en celdas, ya con la escala de la psique.
            int Half(ref HellRng q, int a, int b, int lo = 1, int hi = 16) =>
                Mathf.Clamp(Mathf.RoundToInt(q.Range(a, b) * p.widthScale), lo, hi);

            void Box(int x0, int y0, int z0, int x1, int y1, int z1, bool cut = false)
            {
                var a = new Vector3Int(x0, y0, z0); var b = new Vector3Int(x1, y1, z1);
                if (swap) { a = new Vector3Int(z0, y0, x0); b = new Vector3Int(z1, y1, x1); }
                a = Vector3Int.Max(a, new Vector3Int(Margin, 0, Margin));
                b = Vector3Int.Min(b, new Vector3Int(SX - Margin, SY, SZ - Margin));
                if (a.x < b.x && a.y < b.y && a.z < b.z) plan.boxes.Add(new HellBox { min = a, max = b, cut = cut });
            }

            void Anchor(int x, int z, int y0, int y1)
            {
                plan.anchorX = swap ? z : x; plan.anchorZ = swap ? x : z;
                plan.anchorY0 = y0; plan.anchorY1 = y1;
            }

            int height = Mathf.Clamp(Mathf.RoundToInt(r.Range(34f, 57f) * p.heightScale), 8, SY - 2);
            int bottom = r.Int(1, SY - 1 - height), top = bottom + height;

            switch (plan.archetype)
            {
                case InfiernoArquetipo.Torre:
                {
                    int hx = Half(ref r, 3, 7), hz = Half(ref r, 3, 7);
                    for (int y = bottom; y < top;)
                    {
                        int y1 = Mathf.Min(top, y + r.Int(4, 15));
                        Box(cx - hx, y, cz - hz, cx + hx, y1, cz + hz);
                        // Collar: ensanchamiento corto entre tramos.
                        if (r.Chance(0.35f)) { int c = r.Int(1, 4); Box(cx - hx - c, y1 - r.Int(1, 2), cz - hz - c, cx + hx + c, y1, cz + hz + c); }
                        hx = Mathf.Clamp(hx + r.Int(-2, 1), 2, 12); hz = Mathf.Clamp(hz + r.Int(-2, 1), 2, 12);
                        y = y1;
                    }
                    Anchor(cx, cz, bottom, top);
                    break;
                }
                case InfiernoArquetipo.Monolito:
                {
                    int hx = r.Int(1, 2), hz = Half(ref r, 5, 12, 4);
                    Box(cx - hx, bottom, cz - hz, cx + hx, top, cz + hz);
                    if (r.Chance(0.7f))
                    {
                        // Una hendidura que deja ver la luz al otro lado.
                        int z = cz + r.Int(2, hz - 2) * (r.Chance(0.5f) ? 1 : -1);
                        int y0 = bottom + r.Int(2, height / 3);
                        Box(cx - hx, y0, z, cx + hx, y0 + r.Int(height / 4, height / 2), z + 1, true);
                    }
                    Anchor(cx, cz, bottom, top);
                    break;
                }
                case InfiernoArquetipo.Muro:
                {
                    int hx = r.Int(1, 3), hz = Half(ref r, 13, 17, 10, 18);
                    Box(cx - hx, bottom, cz - hz, cx + hx, top, cz + hz);
                    // Vanos regulares de lado a lado.
                    int w = r.Int(2, 3), gap = r.Int(2, 4), h = r.Int(2, 8), vgap = r.Int(3, 7);
                    float missing = r.Range(0f, 0.6f);
                    for (int y = bottom + vgap; y + h < top - 1; y += h + vgap)
                        for (int k = 2; k + w < hz; k += w + gap)
                        {
                            if (!r.Chance(missing)) Box(cx - hx, y, cz + k, cx + hx, y + h, cz + k + w, true);
                            if (!r.Chance(missing)) Box(cx - hx, y, cz - k - w, cx + hx, y + h, cz - k, true);
                        }
                    Anchor(cx, cz, bottom, top);
                    break;
                }
                case InfiernoArquetipo.Losas:
                {
                    int y = top - 2, slabs = r.Int(1, 4);
                    for (int i = 0; i < slabs && y > bottom + 4; i++)
                    {
                        int hx = Half(ref r, 5, 10, 3), hz = Half(ref r, 9, 16, 4);
                        int ox = r.Int(-hx + 2, hx - 2) / 2, oz = r.Int(-hz + 2, hz - 2) / 2;
                        int t = r.Int(1, 2);
                        Box(cx + ox - hx, y - t, cz + oz - hz, cx + ox + hx, y, cz + oz + hz);
                        // Pilares que bajan hacia el abismo sin llegar a ningún sitio.
                        int pillars = r.Int(1, 6);
                        for (int k = 0; k < pillars; k++)
                        {
                            int px = cx + ox + r.Int(-hx + 1, hx - 2), pz = cz + oz + r.Int(-hz + 1, hz - 2), s = r.Int(1, 2);
                            Box(px, Mathf.Max(bottom, y - t - r.Int(5, 40)), pz, px + s, y - t, pz + s);
                        }
                        y -= r.Int(7, 16);
                    }
                    Box(cx - 1, bottom, cz - 1, cx + 1, top, cz + 1);
                    Anchor(cx, cz, bottom, top);
                    break;
                }
                case InfiernoArquetipo.Pila:
                {
                    for (int y = bottom; y < top;)
                    {
                        // Cada caja contiene la columna central, pero casi nada más la sostiene.
                        int wx = Half(ref r, 4, 14, 3, 20), wz = Half(ref r, 4, 14, 3, 20), y1 = Mathf.Min(top, y + r.Int(3, 9));
                        int x0 = cx - r.Int(1, wx - 1), z0 = cz - r.Int(1, wz - 1);
                        Box(x0, y, z0, x0 + wx, y1, z0 + wz);
                        y = y1;
                    }
                    Anchor(cx, cz, bottom, top);
                    break;
                }
                case InfiernoArquetipo.Marco:
                {
                    // Una puerta sin edificio.
                    int hx = r.Int(1, 3), hz = Half(ref r, 9, 15, 6, 15), leg = r.Int(2, 4), lintel = r.Int(3, 8);
                    Box(cx - hx, bottom, cz - hz, cx + hx, top, cz + hz);
                    Box(cx - hx, bottom, cz - hz + leg, cx + hx, top - lintel, cz + hz - leg, true);
                    if (r.Chance(0.5f))
                    {
                        int y = r.Int(bottom + height / 4, top - lintel - 4);
                        Box(cx - 1, y, cz - hz, cx + 1, y + r.Int(1, 2), cz + hz);
                    }
                    Anchor(cx, cz - hz + leg - 1, bottom, top);
                    break;
                }
                case InfiernoArquetipo.Pozo:
                {
                    int hw = Half(ref r, 6, 10, 5, 14), t = r.Int(1, 2);
                    Box(cx - hw, bottom, cz - hw, cx + hw, top, cz + hw);
                    Box(cx - hw + t, bottom, cz - hw + t, cx + hw - t, top, cz + hw - t, true);
                    // Abierto por un lado: se ve el interior al pasar.
                    int open = r.Int(1, hw - t - 1);
                    Box(cx + hw - t, bottom + r.Int(2, 8), cz - open, cx + hw, top - r.Int(2, 8), cz + open, true);
                    for (int y = bottom + r.Int(4, 9); y < top - 3; y += r.Int(6, 14))
                        Box(cx - hw, y, cz - 1, cx + hw, y + 1, cz + 1);
                    Anchor(cx - hw, cz, bottom, top);
                    break;
                }
                case InfiernoArquetipo.Zigurat:
                {
                    // Pirámide escalonada colgada del revés.
                    height = Mathf.Max(8, height * 2 / 3); bottom = r.Int(1, SY - 1 - height); top = bottom + height;
                    int hx = Half(ref r, 10, 16, 6, 17), hz = Half(ref r, 10, 16, 6, 17), step = r.Int(1, 3);
                    for (int y = top; y > bottom;)
                    {
                        int y0 = Mathf.Max(bottom, y - r.Int(2, 6));
                        Box(cx - hx, y0, cz - hz, cx + hx, y, cz + hz);
                        hx = Mathf.Max(1, hx - step); hz = Mathf.Max(1, hz - step);
                        y = y0;
                    }
                    Anchor(cx, cz, bottom, top);
                    break;
                }
                case InfiernoArquetipo.ColumnaInfinita:
                {
                    // La planta sale de la columna (x, z): encaja con los sectores de encima y de debajo.
                    var c = new HellRng(HellRng.Mix(column));
                    swap = false;
                    cx = SX / 2 + c.Int(-3, 3); cz = SZ / 2 + c.Int(-3, 3);
                    int hx = Half(ref c, 4, 9, 3), hz = Half(ref c, 4, 9, 3);
                    Box(cx - hx, 0, cz - hz, cx + hx, SY, cz + hz);
                    int grooves = c.Int(0, 2);
                    for (int i = 0; i < grooves; i++)
                    {
                        int z = cz + (i == 0 ? 1 : -2);
                        Box(cx + hx - 1, 0, z, cx + hx, SY, z + 1, true);
                        Box(cx - hx, 0, z, cx - hx + 1, SY, z + 1, true);
                    }
                    int collars = r.Int(1, 5);
                    for (int i = 0; i < collars; i++)
                    {
                        int y = r.Int(2, SY - 8), e = r.Int(1, 5);
                        Box(cx - hx - e, y, cz - hz - e, cx + hx + e, y + r.Int(1, 5), cz + hz + e);
                    }
                    Anchor(cx, cz, 0, SY);
                    break;
                }
            }
        }

        /// <summary>Puentes y cables que salen de esta estructura hacia los sectores +X y +Z.</summary>
        public void GetLinks(HellPlan a, List<HellLink> links)
        {
            for (int d = 0; d < 2; d++)
            {
                var dir = d == 0 ? new Vector3Int(1, 0, 0) : new Vector3Int(0, 0, 1);
                var b = GetPlan(a.sector + dir);
                if (b == null) continue;
                int y0 = Mathf.Max(a.anchorY0, b.anchorY0) + 1, y1 = Mathf.Min(a.anchorY1, b.anchorY1) - 2;
                if (y1 <= y0) continue;
                var p = psyches[a.psyche];
                var r = new HellRng(HellRng.Hash(a.seed, d, 0, 0, 41));
                var off = new Vector3Int(dir.x * SX, 0, dir.z * SZ);

                if (r.Chance(p.bridgeChance))
                {
                    int n = r.Chance(0.25f) ? 2 : 1;
                    for (int i = 0; i < n; i++)
                    {
                        int y = r.Int(y0, y1);
                        links.Add(new HellLink { a = new Vector3Int(a.anchorX, y, a.anchorZ), b = off + new Vector3Int(b.anchorX, y, b.anchorZ), bridge = true, seed = HellRng.Hash(a.seed, d, i, 0, 42) });
                    }
                }
                if (r.Chance(p.cableChance))
                {
                    int n = r.Int(2, 6);
                    for (int i = 0; i < n; i++)
                        links.Add(new HellLink { a = new Vector3Int(a.anchorX, r.Int(y0, y1), a.anchorZ), b = off + new Vector3Int(b.anchorX, r.Int(y0, y1), b.anchorZ), seed = HellRng.Hash(a.seed, d, i, 0, 43) });
                }
            }
        }

        /// <summary>¿Puede alguna ruta afectar a la malla de este sector? (puentes hacia el vecino incluidos)</summary>
        public bool RouteTouches(Vector3Int s, HellRoute route)
        {
            double3 o = SectorOrigin(s);
            float3 size = SectorSize;
            float3 center = size; // la malla ocupa, como mucho, este sector y los vecinos +X / +Z
            center.y = size.y * 0.5f;
            float3 half = new float3(size.x, size.y * 0.5f + blockSize * 20f, size.z) + clearRadius + blockSize * 9f; // en vertical, lo que se descuelgan los cables
            float3 a = (float3)(route.a - o) - center, b = (float3)(route.b - o) - center;
            // Segmento contra caja (slabs).
            float t0 = 0f, t1 = 1f;
            for (int i = 0; i < 3; i++)
            {
                float d = b[i] - a[i];
                if (math.abs(d) < 1e-4f) { if (math.abs(a[i]) > half[i]) return false; continue; }
                float u0 = (-half[i] - a[i]) / d, u1 = (half[i] - a[i]) / d;
                if (u0 > u1) (u0, u1) = (u1, u0);
                t0 = math.max(t0, u0); t1 = math.min(t1, u1);
                if (t0 > t1) return false;
            }
            return true;
        }
    }
}
