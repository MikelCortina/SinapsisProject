using System;
using System.Collections.Generic;
using Unity.Mathematics;
using UnityEngine;

namespace Sinapsis
{
    /// <summary>Copia de un <see cref="InfiernoBloque"/> que se puede leer desde otros hilos.</summary>
    public class HellBlock
    {
        public InfiernoCara face;
        public InfiernoForma shape;
        public bool tall; // sobresale mucho: nunca junto a la ruta
        // Modelo propio, ya en espacio de cara: x, y en 0..1 y z hacia fuera.
        public Vector3[] verts, normals;
        public int[] tris;
    }

    /// <summary>Geometría en bruto; se convierte en Mesh en el hilo principal.</summary>
    public class HellMeshData
    {
        public readonly List<Vector3> v = new List<Vector3>(8192);
        public readonly List<Vector3> n = new List<Vector3>(8192);
        public readonly List<Vector2> uv = new List<Vector2>(8192);
        public readonly List<int> t = new List<int>(12288);
        public Vector3 pivot;

        void Vert(Vector3 p, Vector3 normal)
        {
            v.Add(p - pivot); n.Add(normal);
            // UV en metros / 20, proyectadas por el eje dominante: las texturas casan entre bloques.
            float ax = Mathf.Abs(normal.x), ay = Mathf.Abs(normal.y), az = Mathf.Abs(normal.z);
            uv.Add((ay >= ax && ay >= az ? new Vector2(p.x, p.z) : ax >= az ? new Vector2(p.z, p.y) : new Vector2(p.x, p.y)) * 0.05f);
        }

        public void Quad(Vector3 a, Vector3 b, Vector3 c, Vector3 d)
        {
            Vector3 normal = Vector3.Cross(b - a, c - a).normalized;
            int i = v.Count;
            Vert(a, normal); Vert(b, normal); Vert(c, normal); Vert(d, normal);
            t.Add(i); t.Add(i + 1); t.Add(i + 2); t.Add(i); t.Add(i + 2); t.Add(i + 3);
        }

        public void Tri(Vector3 a, Vector3 b, Vector3 c)
        {
            Vector3 normal = Vector3.Cross(b - a, c - a).normalized;
            int i = v.Count;
            Vert(a, normal); Vert(b, normal); Vert(c, normal);
            t.Add(i); t.Add(i + 1); t.Add(i + 2);
        }

        /// <summary>Barra entre dos puntos (4 lados = viga o cable, 6 o más = tubería).</summary>
        public void Beam(Vector3 a, Vector3 b, float radius, int sides, bool caps = true)
        {
            Vector3 d = b - a;
            if (d.sqrMagnitude < 1e-6f) return;
            d.Normalize();
            Vector3 x = Mathf.Abs(d.y) < 0.95f ? Vector3.Cross(Vector3.up, d).normalized : Vector3.Cross(d, Vector3.forward).normalized;
            Vector3 y = Vector3.Cross(d, x);
            float offset = sides == 4 ? Mathf.PI * 0.25f : 0f;
            if (sides == 4) radius *= 1.41421356f;
            Vector3 prev = (x * Mathf.Cos(offset) + y * Mathf.Sin(offset)) * radius;
            for (int i = 1; i <= sides; i++)
            {
                float ang = offset + i * 2f * Mathf.PI / sides;
                Vector3 cur = (x * Mathf.Cos(ang) + y * Mathf.Sin(ang)) * radius;
                Quad(a + prev, a + cur, b + cur, b + prev);
                if (caps) { Tri(b, b + prev, b + cur); Tri(a, a + cur, a + prev); }
                prev = cur;
            }
        }

        public void AddModel(HellBlock m, HellFace f)
        {
            int i0 = v.Count;
            for (int i = 0; i < m.verts.Length; i++)
            {
                Vector3 q = m.verts[i], k = m.normals[i];
                Vert(f.P(q.x, q.y, q.z), (f.r * k.x + f.u * k.y + f.n * k.z).normalized);
            }
            foreach (int i in m.tris) t.Add(i0 + i);
        }

        public Mesh ToMesh(string name)
        {
            var m = new Mesh { name = name, hideFlags = HideFlags.DontSave };
            if (v.Count > 65000) m.indexFormat = UnityEngine.Rendering.IndexFormat.UInt32;
            m.SetVertices(v); m.SetNormals(n); m.SetUVs(0, uv); m.SetTriangles(t, 0);
            m.UploadMeshData(true);
            return m;
        }
    }

    /// <summary>Cara de una celda: u (derecha) y v (arriba) de 0 a 1 sobre la pared, w hacia fuera. Unidad = una celda.</summary>
    public struct HellFace
    {
        public Vector3 o, r, u, n;
        public HellMeshData m;

        public Vector3 P(float a, float b, float w) => o + r * a + u * b + n * w;

        public void Plane() => Rect(0f, 1f, 0f, 1f);
        public void Rect(float u0, float u1, float v0, float v1, float w = 0f)
        {
            if (u1 - u0 < 1e-4f || v1 - v0 < 1e-4f) return;
            m.Quad(P(u0, v0, w), P(u1, v0, w), P(u1, v1, w), P(u0, v1, w));
        }

        public void Box(float u0, float u1, float v0, float v1, float w0, float w1) => Wedge(u0, u1, v0, v1, w0, w1, w1);

        /// <summary>Caja con la cara delantera inclinada: w1 abajo, w2 arriba. Sin cara trasera.</summary>
        public void Wedge(float u0, float u1, float v0, float v1, float w0, float w1, float w2)
        {
            m.Quad(P(u0, v0, w1), P(u1, v0, w1), P(u1, v1, w2), P(u0, v1, w2));
            m.Quad(P(u1, v0, w0), P(u1, v1, w0), P(u1, v1, w2), P(u1, v0, w1));
            m.Quad(P(u0, v0, w0), P(u0, v0, w1), P(u0, v1, w2), P(u0, v1, w0));
            m.Quad(P(u0, v1, w0), P(u0, v1, w2), P(u1, v1, w2), P(u1, v1, w0));
            m.Quad(P(u0, v0, w0), P(u1, v0, w0), P(u1, v0, w1), P(u0, v0, w1));
        }

        /// <summary>Tramo de rampa: va de la altura va (en u0) a vb (en u1), con grosor t.</summary>
        public void Ramp(float u0, float u1, float va, float vb, float t, float w)
        {
            m.Quad(P(u0, va, w), P(u1, vb, w), P(u1, vb + t, w), P(u0, va + t, w));
            m.Quad(P(u0, va + t, 0f), P(u0, va + t, w), P(u1, vb + t, w), P(u1, vb + t, 0f));
            m.Quad(P(u0, va, 0f), P(u1, vb, 0f), P(u1, vb, w), P(u0, va, w));
        }

        /// <summary>Pared con cols x rows huecos. El fondo nunca entra más que el margen, para no chocar en las esquinas.</summary>
        public void Holes(int cols, int rows, float mu, float mv, float gapU, float gapV, float depth)
        {
            float w = (1f - 2f * mu - gapU * (cols - 1)) / cols, h = (1f - 2f * mv - gapV * (rows - 1)) / rows;
            depth = Mathf.Min(depth, mu);
            float v = 0f;
            for (int j = 0; j < rows; j++)
            {
                float v0 = mv + j * (h + gapV), v1 = v0 + h;
                Rect(0f, 1f, v, v0);
                float a = 0f;
                for (int i = 0; i < cols; i++)
                {
                    float u0 = mu + i * (w + gapU), u1 = u0 + w;
                    Rect(a, u0, v0, v1);
                    Rect(u0, u1, v0, v1, -depth);
                    m.Quad(P(u0, v0, -depth), P(u0, v1, -depth), P(u0, v1, 0f), P(u0, v0, 0f));
                    m.Quad(P(u1, v0, -depth), P(u1, v0, 0f), P(u1, v1, 0f), P(u1, v1, -depth));
                    m.Quad(P(u0, v0, -depth), P(u0, v0, 0f), P(u1, v0, 0f), P(u1, v0, -depth));
                    m.Quad(P(u0, v1, -depth), P(u1, v1, -depth), P(u1, v1, 0f), P(u0, v1, 0f));
                    a = u1;
                }
                Rect(a, 1f, v0, v1);
                v = v1;
            }
            Rect(0f, 1f, v, 1f);
        }
    }

    /// <summary>Convierte un plano en malla: masa de celdas → desgaste → paso de la ruta → bloques (cerca) o masa simple (lejos).</summary>
    public class HellMesher
    {
        const int SX = HellWorld.SX, SY = HellWorld.SY, SZ = HellWorld.SZ;

        // Normal, derecha y arriba de cada cara; en todas, derecha x arriba = normal.
        static readonly Vector3Int[] N = { new Vector3Int(1, 0, 0), new Vector3Int(-1, 0, 0), new Vector3Int(0, 0, 1), new Vector3Int(0, 0, -1), new Vector3Int(0, 1, 0), new Vector3Int(0, -1, 0) };
        static readonly Vector3Int[] R = { new Vector3Int(0, 0, -1), new Vector3Int(0, 0, 1), new Vector3Int(1, 0, 0), new Vector3Int(-1, 0, 0), new Vector3Int(1, 0, 0), new Vector3Int(1, 0, 0) };
        static readonly Vector3Int[] U = { new Vector3Int(0, 1, 0), new Vector3Int(0, 1, 0), new Vector3Int(0, 1, 0), new Vector3Int(0, 1, 0), new Vector3Int(0, 0, -1), new Vector3Int(0, 0, 1) };
        static readonly int[] s_Size = { SX, SY, SZ };

        /// <summary>Uno por hilo: así se reutiliza la rejilla de celdas.</summary>
        [ThreadStatic] static HellMesher s_Instance;

        readonly bool[] _occ = new bool[SX * SY * SZ];
        readonly bool[] _mask = new bool[SY * SY];
        readonly List<int> _remove = new List<int>();
        readonly List<HellLink> _links = new List<HellLink>();
        readonly List<Vector3> _routeA = new List<Vector3>(), _routeB = new List<Vector3>();
        HellWorld _w;
        HellPlan _p;
        HellWorld.Psyche _psy;
        HellMeshData _m;
        float _b; // lado de la celda

        static int I(int x, int y, int z) => (y * SZ + z) * SX + x;

        public static HellMeshData Build(HellWorld world, HellPlan plan, bool detailed)
        {
            if (s_Instance == null) s_Instance = new HellMesher();
            return s_Instance.Run(world, plan, detailed);
        }

        HellMeshData Run(HellWorld world, HellPlan plan, bool detailed)
        {
            _w = world; _p = plan; _psy = world.psyches[plan.psyche]; _b = world.blockSize;
            _m = new HellMeshData { pivot = plan.Center * _b };

            _routeA.Clear(); _routeB.Clear();
            double3 origin = world.SectorOrigin(plan.sector);
            foreach (var route in world.routes)
                if (world.RouteTouches(plan.sector, route)) { _routeA.Add((float3)(route.a - origin)); _routeB.Add((float3)(route.b - origin)); }

            Rasterize();
            Erode();
            Carve();
            if (detailed) Blocks(); else Mass();
            Links(detailed);
            var result = _m;
            _m = null; _p = null; _w = null;
            return result;
        }

        // ------------------------------------------------------------ Masa

        void Rasterize()
        {
            Array.Clear(_occ, 0, _occ.Length);
            foreach (var box in _p.boxes)
                for (int y = box.min.y; y < box.max.y; y++)
                    for (int z = box.min.z; z < box.max.z; z++)
                        for (int x = box.min.x; x < box.max.x; x++)
                            _occ[I(x, y, z)] = !box.cut;
        }

        bool Occ(int x, int y, int z)
        {
            if (x < 0 || z < 0 || x >= SX || z >= SZ) return false;
            if (y < 0 || y >= SY)
            {
                // La columna infinita sigue en el sector de al lado, con la misma planta.
                return _p.infinite && _occ[I(x, y < 0 ? 0 : SY - 1, z)] && !Carved(x, y, z);
            }
            return _occ[I(x, y, z)];
        }

        void Erode()
        {
            if (_psy.decay <= 0.001f) return;
            int lo = _p.infinite ? 2 : 0, hi = _p.infinite ? SY - 2 : SY; // las juntas entre sectores no se tocan
            for (int pass = 0; pass < 2; pass++)
            {
                _remove.Clear();
                for (int y = Mathf.Max(lo, _p.min.y); y < Mathf.Min(hi, _p.max.y); y++)
                    for (int z = _p.min.z; z < _p.max.z; z++)
                        for (int x = _p.min.x; x < _p.max.x; x++)
                        {
                            if (!_occ[I(x, y, z)]) continue;
                            if (Occ(x + 1, y, z) && Occ(x - 1, y, z) && Occ(x, y, z + 1) && Occ(x, y, z - 1) && Occ(x, y + 1, z) && Occ(x, y - 1, z)) continue;
                            float n = HellRng.Noise(_p.seed, x * 0.27f, y * 0.21f, z * 0.27f) * 0.85f
                                    + HellRng.ToFloat(HellRng.Hash(_p.seed, x, y, z, 51)) * 0.15f;
                            if (n < 0.1f + _psy.decay * 0.5f) _remove.Add(I(x, y, z));
                        }
                foreach (int i in _remove) _occ[i] = false;
            }
        }

        float RouteDistance(Vector3 p)
        {
            float best = float.MaxValue;
            for (int i = 0; i < _routeA.Count; i++)
            {
                Vector3 a = _routeA[i], d = _routeB[i] - a;
                float t = d.sqrMagnitude < 1e-4f ? 0f : Mathf.Clamp01(Vector3.Dot(p - a, d) / d.sqrMagnitude);
                best = Mathf.Min(best, (a + d * t - p).magnitude);
            }
            return best;
        }

        Vector3 CellCenter(int x, int y, int z) => new Vector3(x + 0.5f, y + 0.5f, z + 0.5f) * _b;

        // Margen extra: media diagonal de la celda + lo que sobresalen los bloques.
        bool Carved(int x, int y, int z) => _routeA.Count > 0 && RouteDistance(CellCenter(x, y, z)) < _w.clearRadius + _b * 1.45f;

        void Carve()
        {
            if (_routeA.Count == 0) return;
            for (int y = _p.min.y; y < _p.max.y; y++)
                for (int z = _p.min.z; z < _p.max.z; z++)
                    for (int x = _p.min.x; x < _p.max.x; x++)
                        if (_occ[I(x, y, z)] && Carved(x, y, z)) _occ[I(x, y, z)] = false;
        }

        // ------------------------------------------------------------ Lejos: caras fundidas en rectángulos grandes

        void Mass()
        {
            for (int dir = 0; dir < 6; dir++)
            {
                int an = N[dir].x != 0 ? 0 : N[dir].y != 0 ? 1 : 2, ar = R[dir].x != 0 ? 0 : 2, au = U[dir].y != 0 ? 1 : 2;
                bool rNeg = R[dir][ar] < 0, uNeg = U[dir][au] < 0;
                int plane = N[dir][an] > 0 ? 1 : 0;
                int W = s_Size[ar], H = s_Size[au];
                for (int layer = _p.min[an]; layer < _p.max[an]; layer++)
                {
                    bool any = false;
                    for (int j = 0; j < H; j++)
                        for (int i = 0; i < W; i++)
                        {
                            var c = new Vector3Int();
                            c[an] = layer; c[ar] = i; c[au] = j;
                            bool f = _occ[I(c.x, c.y, c.z)] && !Occ(c.x + N[dir].x, c.y + N[dir].y, c.z + N[dir].z);
                            _mask[j * W + i] = f; any |= f;
                        }
                    if (!any) continue;
                    for (int j = 0; j < H; j++)
                        for (int i = 0; i < W; i++)
                        {
                            if (!_mask[j * W + i]) continue;
                            int i1 = i + 1; while (i1 < W && _mask[j * W + i1]) i1++;
                            int j1 = j + 1;
                            for (; j1 < H; j1++)
                            {
                                int k = i; while (k < i1 && _mask[j1 * W + k]) k++;
                                if (k < i1) break;
                            }
                            for (int y = j; y < j1; y++) for (int x = i; x < i1; x++) _mask[y * W + x] = false;

                            Vector3 origin = new Vector3(), right = new Vector3(), up = new Vector3();
                            origin[an] = layer + plane; origin[ar] = rNeg ? i1 : i; origin[au] = uNeg ? j1 : j;
                            right[ar] = rNeg ? i - i1 : i1 - i; up[au] = uNeg ? j - j1 : j1 - j;
                            _m.Quad(origin * _b, (origin + right) * _b, (origin + right + up) * _b, (origin + up) * _b);
                        }
                }
            }
        }

        // ------------------------------------------------------------ Cerca: un bloque por cara

        static HellBlock Pick(HellWorld.Psyche p, int face, float value)
        {
            var w = p.weights[face]; float total = 0f;
            foreach (float k in w) total += k;
            value *= total;
            for (int i = 0; i < w.Length; i++) { value -= w[i]; if (value < 0f) return p.blocks[face][i]; }
            return null; // sin bloques para esta cara: pared lisa
        }

        void Blocks()
        {
            // Cada estructura usa pocos bloques, en franjas horizontales: el ritmo es lo que la hace brutalista.
            var r = new HellRng(HellRng.Mix(_p.seed ^ 0x5151));
            var palette = new HellBlock[r.Int(2, 4)];
            for (int i = 0; i < palette.Length; i++) palette[i] = Pick(_psy, 0, r.Value);
            var band = new int[SY];
            for (int y = 0; y < SY;)
            {
                int k = r.Int(0, palette.Length - 1), end = Mathf.Min(SY, y + r.Int(2, 9));
                for (; y < end; y++) band[y] = k;
            }

            for (int y = _p.min.y; y < _p.max.y; y++)
                for (int z = _p.min.z; z < _p.max.z; z++)
                    for (int x = _p.min.x; x < _p.max.x; x++)
                    {
                        if (!_occ[I(x, y, z)]) continue;
                        for (int d = 0; d < 6; d++)
                        {
                            if (Occ(x + N[d].x, y + N[d].y, z + N[d].z)) continue;
                            var q = new HellRng(HellRng.Hash(_p.seed, x, y, z, 60 + d));
                            HellBlock block;
                            ulong variant = HellRng.Hash(_p.seed, x, y, z, 80 + d);
                            if (d < 4)
                            {
                                block = palette[band[y]];
                                if (q.Chance(_psy.repetition)) variant = HellRng.Hash(_p.seed, band[y], 0, 0, 70); // idéntico a sus vecinos
                                else block = q.Chance(0.3f) ? Pick(_psy, 0, q.Value) : palette[q.Int(0, palette.Length - 1)];
                            }
                            else block = Pick(_psy, d == 4 ? 1 : 2, q.Value);

                            // Nada que cuelgue o sobresalga mucho dentro del paso de la cápsula.
                            if (block != null && block.tall && _routeA.Count > 0
                                && RouteDistance(CellCenter(x, y, z)) < _w.clearRadius + _b * 9f) block = null;

                            Vector3 rr = (Vector3)R[d] * _b, uu = (Vector3)U[d] * _b, nn = (Vector3)N[d] * _b;
                            var f = new HellFace { m = _m, r = rr, u = uu, n = nn, o = CellCenter(x, y, z) + (nn - rr - uu) * 0.5f };
                            if (block == null) f.Plane();
                            else if (block.verts != null) _m.AddModel(block, f);
                            else Shape(block.shape, f, new HellRng(variant));
                        }
                    }
        }

        public static bool IsTall(InfiernoForma s) => s == InfiernoForma.Mastil || s == InfiernoForma.Chimeneas || s == InfiernoForma.Caseta
                                                   || s == InfiernoForma.Cables || s == InfiernoForma.Pilotes || s == InfiernoForma.Escalones;

        void Shape(InfiernoForma shape, HellFace f, HellRng r)
        {
            switch (shape)
            {
                case InfiernoForma.Ventanas:
                    f.Holes(r.Int(2, 3), 2, 0.1f, 0.12f, 0.1f, 0.16f, 0.08f);
                    break;
                case InfiernoForma.Nicho:
                    f.Holes(1, 1, 0.2f, r.Range(0.12f, 0.25f), 0f, 0f, 0.2f);
                    break;
                case InfiernoForma.Rendija:
                    f.Holes(1, 1, r.Range(0.4f, 0.45f), 0.03f, 0f, 0f, 0.4f);
                    break;
                case InfiernoForma.Aletas:
                {
                    f.Plane();
                    int n = r.Int(2, 5); float w = r.Range(0.1f, 0.35f);
                    for (int i = 0; i < n; i++) { float u = (i + 0.5f) / n; f.Box(u - 0.035f, u + 0.035f, 0f, 1f, 0f, w); }
                    break;
                }
                case InfiernoForma.Cornisa:
                {
                    f.Plane();
                    float w = r.Range(0.2f, 0.45f);
                    f.Box(0f, 1f, 0f, 0.1f, 0f, w);
                    if (r.Chance(0.5f)) f.Box(0f, 1f, 0.5f, 0.56f, 0f, w * 0.5f);
                    break;
                }
                case InfiernoForma.Tuberias:
                {
                    f.Plane();
                    int n = r.Int(2, 4); float u = 0.12f;
                    for (int i = 0; i < n; i++)
                    {
                        float rad = r.Range(0.03f, 0.09f);
                        u += rad;
                        _m.Beam(f.P(u, 0f, rad + 0.04f), f.P(u, 1f, rad + 0.04f), rad * _b, 6, false);
                        u += rad + r.Range(0.04f, 0.08f);
                    }
                    f.Box(0.06f, Mathf.Min(u, 0.97f), 0.46f, 0.52f, 0f, 0.1f);
                    break;
                }
                case InfiernoForma.Contrafuerte:
                    f.Plane();
                    f.Wedge(0.25f, 0.75f, 0f, 1f, 0f, r.Range(0.3f, 0.5f), 0.05f);
                    break;
                case InfiernoForma.Cajas:
                {
                    f.Plane();
                    for (int i = 0; i < 2; i++)
                        for (int j = 0; j < 2; j++)
                            if (r.Chance(0.75f)) f.Box(i * 0.5f + 0.05f, i * 0.5f + 0.45f, j * 0.5f + 0.06f, j * 0.5f + 0.44f, 0f, r.Range(0.08f, 0.42f));
                    break;
                }
                case InfiernoForma.Escalera:
                {
                    // Una escalera exterior para nadie: da la escala humana.
                    const float w = 0.14f, t = 0.035f;
                    f.Plane();
                    f.Box(0f, 0.15f, 0f, t, 0f, w); f.Ramp(0.15f, 0.85f, 0f, 0.5f, t, w);
                    f.Box(0.85f, 1f, 0.5f, 0.5f + t, 0f, w); f.Ramp(0.15f, 0.85f, 1f, 0.5f, t, w);
                    break;
                }
                case InfiernoForma.Casetones:
                    f.Plane();
                    f.Box(0f, 1f, 0f, 0.08f, 0f, 0.15f); f.Box(0f, 1f, 0.92f, 1f, 0f, 0.15f);
                    f.Box(0f, 0.08f, 0.08f, 0.92f, 0f, 0.15f); f.Box(0.92f, 1f, 0.08f, 0.92f, 0f, 0.15f);
                    break;
                case InfiernoForma.Caseta:
                {
                    f.Plane();
                    float u = r.Range(0.05f, 0.35f), v = r.Range(0.05f, 0.35f);
                    f.Box(u, u + r.Range(0.3f, 0.6f), v, v + r.Range(0.3f, 0.6f), 0f, r.Range(0.3f, 1.2f));
                    break;
                }
                case InfiernoForma.Chimeneas:
                {
                    f.Plane();
                    int n = r.Int(1, 4);
                    for (int i = 0; i < n; i++)
                    {
                        float u = r.Range(0.15f, 0.85f), v = (i + 0.5f) / n;
                        _m.Beam(f.P(u, v, 0f), f.P(u, v, r.Range(0.4f, 2f)), r.Range(0.05f, 0.1f) * _b, 8);
                    }
                    break;
                }
                case InfiernoForma.Mastil:
                {
                    f.Plane();
                    float h = r.Range(2f, 5.5f);
                    _m.Beam(f.P(0.5f, 0.5f, 0f), f.P(0.5f, 0.5f, h), 0.03f * _b, 4);
                    for (float k = h * 0.5f; k < h; k += 0.6f)
                    {
                        float arm = (h - k) * 0.2f + 0.1f;
                        _m.Beam(f.P(0.5f - arm, 0.5f, k), f.P(0.5f + arm, 0.5f, k), 0.015f * _b, 4);
                    }
                    break;
                }
                case InfiernoForma.Cables:
                {
                    f.Plane();
                    int n = r.Int(1, 5);
                    for (int i = 0; i < n; i++)
                    {
                        float u = r.Range(0.1f, 0.9f), v = r.Range(0.1f, 0.9f);
                        _m.Beam(f.P(u, v, 0f), f.P(u, v, r.Range(0.5f, 1f) * r.Range(1f, 8f)), r.Range(0.008f, 0.025f) * _b, 4);
                    }
                    break;
                }
                case InfiernoForma.Pilotes:
                {
                    f.Plane();
                    float s = r.Range(0.12f, 0.35f);
                    f.Box(0.5f - s, 0.5f + s, 0.5f - s, 0.5f + s, 0f, r.Range(0.4f, 3.5f));
                    break;
                }
                case InfiernoForma.Escalones:
                    f.Plane();
                    f.Box(0.1f, 0.9f, 0.1f, 0.9f, 0f, 0.25f);
                    f.Box(0.25f, 0.75f, 0.25f, 0.75f, 0.25f, 0.55f);
                    f.Box(0.4f, 0.6f, 0.4f, 0.6f, 0.55f, 1.1f);
                    break;
                default:
                    f.Plane();
                    break;
            }
        }

        // ------------------------------------------------------------ Puentes y cables

        void Links(bool detailed)
        {
            _links.Clear();
            _w.GetLinks(_p, _links);
            foreach (var link in _links)
            {
                var r = new HellRng(link.seed);
                if (link.bridge)
                {
                    // En L, siguiendo la rejilla: primero un eje y luego el otro.
                    var corner = r.Chance(0.5f) ? new Vector3Int(link.b.x, link.a.y, link.a.z) : new Vector3Int(link.a.x, link.a.y, link.b.z);
                    float w = r.Range(0.2f, 0.42f), h = r.Range(0.08f, 0.2f);
                    BridgeRun(link.a, corner, w, h, detailed, ref r);
                    BridgeRun(corner, link.b, w, h, detailed, ref r);
                }
                else Catenary(link, ref r);
            }
        }

        void BridgeRun(Vector3Int a, Vector3Int b, float w, float h, bool detailed, ref HellRng r)
        {
            int len = Mathf.Abs(b.x - a.x) + Mathf.Abs(b.z - a.z);
            if (len == 0) return;
            var dir = new Vector3Int(Math.Sign(b.x - a.x), 0, Math.Sign(b.z - a.z));
            Vector3 fwd = (Vector3)dir * _b, side = new Vector3(dir.z, 0, dir.x) * _b;
            bool hanging = r.Chance(0.5f);
            int start = -1;
            for (int i = 0; i <= len + 1; i++)
            {
                var c = a + dir * i;
                bool solid = i <= len && !Carved(c.x, c.y, c.z) && !Occ(c.x, c.y, c.z);
                if (solid && start < 0) start = i;
                if (!solid && start >= 0)
                {
                    // Si toca la masa, entra en ella; si no, acaba justo al final del ancho (así se unen las esquinas).
                    var before = a + dir * (start - 1);
                    Vector3 p0 = CellCenter(a.x + dir.x * start, a.y, a.z + dir.z * start) - fwd * (Occ(before.x, before.y, before.z) ? 0.8f : w);
                    Vector3 p1 = CellCenter(c.x - dir.x, c.y, c.z - dir.z) + fwd * (Occ(c.x, c.y, c.z) ? 0.8f : w);
                    WorldBox(p0, p1, dir, w, h);
                    start = -1;
                }
                if (!solid || !detailed) continue;

                // Costilla y barandillas a escala humana.
                Vector3 p = CellCenter(c.x, c.y, c.z), low = p + Vector3.down * (h * 1.6f * _b);
                WorldBox(low - fwd * 0.06f, low + fwd * 0.06f, dir, w * 1.15f, h);
                for (int k = -1; k <= 1; k += 2)
                {
                    Vector3 edge = p + side * (w * 0.96f * k), rail = edge + Vector3.up * (h * _b + 1.2f);
                    _m.Beam(rail - fwd * 0.5f, rail + fwd * 0.5f, 0.1f, 4, false);
                    for (int j = 0; j < 4; j++) _m.Beam(edge + fwd * (j * 0.25f - 0.375f), rail + fwd * (j * 0.25f - 0.375f), 0.08f, 4, false);
                }
                float drop = r.Range(1f, 7f) * _b;
                if (hanging && r.Chance(0.2f) && (_routeA.Count == 0 || RouteDistance(p) > _w.clearRadius + _b * 9f))
                    _m.Beam(p, p + Vector3.down * drop, 0.012f * _b, 4);
            }
        }

        /// <summary>Viga alineada con los ejes de p0 a p1, con media anchura w y media altura h (en celdas).</summary>
        void WorldBox(Vector3 p0, Vector3 p1, Vector3Int dir, float w, float h)
        {
            Vector3 s = new Vector3(Mathf.Abs(dir.z), 0, Mathf.Abs(dir.x)) * (w * _b) + Vector3.up * (h * _b);
            Vector3 lo = Vector3.Min(p0, p1) - s, size = Vector3.Max(p0, p1) + s - lo;
            for (int d = 0; d < 6; d++)
            {
                Vector3 rr = Vector3.Scale(R[d], size), uu = Vector3.Scale(U[d], size), nn = Vector3.Scale(N[d], size);
                new HellFace { m = _m, r = rr, u = uu, n = nn, o = lo + size * 0.5f + (nn - rr - uu) * 0.5f }.Plane();
            }
        }

        void Catenary(HellLink link, ref HellRng r)
        {
            const int segments = 16;
            Vector3 a = CellCenter(link.a.x, link.a.y, link.a.z), b = CellCenter(link.b.x, link.b.y, link.b.z), prev = a;
            float sag = r.Range(0.08f, 0.35f) * (b - a).magnitude, radius = r.Range(0.015f, 0.05f) * _b;
            for (int i = 1; i <= segments; i++)
            {
                float t = i / (float)segments;
                Vector3 p = Vector3.Lerp(a, b, t) + Vector3.down * (sag * 4f * t * (1f - t));
                // Un cable que cruce la ruta se queda cortado.
                if (_routeA.Count == 0 || RouteDistance((p + prev) * 0.5f) > _w.clearRadius + (p - prev).magnitude * 0.5f) _m.Beam(prev, p, radius, 4, false);
                prev = p;
            }
        }
    }
}
