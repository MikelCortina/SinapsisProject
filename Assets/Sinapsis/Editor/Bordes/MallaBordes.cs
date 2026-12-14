using System;
using System.Collections.Generic;
using UnityEditor;
using UnityEngine;

namespace Sinapsis.EditorTools
{
    [Flags] public enum TipoBorde { Salientes = 1, Entrantes = 2, Abiertos = 4, Todos = 7 }

    /// <summary>
    /// Bordes de una malla: suelda los vértices que coinciden, sabe qué triángulos toca cada borde y con qué ángulo,
    /// y permite lanzar rayos. Trabaja en "espacio medido": el local del objeto por su escala, o sea, en metros.
    /// </summary>
    public class MallaBordes
    {
        const float Soldar = 1e-4f; // 0.1 mm

        public struct Triangulo
        {
            public int a, b, c;          // vértices soldados
            public int ab, bc, ca;       // aristas
            public Vector3 n;            // normal de la cara
            public Vector3 na, nb, nc;   // normales de la malla (suaves o no)
            public int Arista(int i) => i == 0 ? ab : i == 1 ? bc : ca;
            public bool Recorre(int x, int y) => (a == x && b == y) || (b == x && c == y) || (c == x && a == y);
        }
        public class Arista
        {
            public int a, b;
            public List<int> tris = new List<int>(2);
            public float angulo;         // 0 = plano; 180 = abierto
            public TipoBorde tipo;
            public int Otro(int v) => v == a ? b : a;
        }

        public readonly Mesh malla;
        public readonly Vector3 escala;
        public readonly List<Vector3> pos = new List<Vector3>();
        public readonly List<Triangulo> tris = new List<Triangulo>();
        public readonly List<Arista> aristas = new List<Arista>();
        public readonly List<int>[] porVertice;
        public readonly int[] pieza;     // por vértice: trozo suelto de la malla al que pertenece
        readonly Dictionary<long, int> indiceArista = new Dictionary<long, int>();
        readonly Dictionary<Vector3Int, List<int>> celdas = new Dictionary<Vector3Int, List<int>>();

        // ---------- Caché ----------
        static readonly Dictionary<(Mesh, Vector3), MallaBordes> cache = new Dictionary<(Mesh, Vector3), MallaBordes>();
        public static void Olvidar() => cache.Clear();
        public static MallaBordes De(MeshFilter mf)
        {
            if (mf == null || mf.sharedMesh == null || mf.GetComponent<DecalesBorde>() != null) return null;
            var clave = (mf.sharedMesh, Escala(mf));
            if (!cache.TryGetValue(clave, out var m))
            {
                if (cache.Count > 400) cache.Clear();
                cache[clave] = m = new MallaBordes(clave.Item1, clave.Item2);
            }
            return m;
        }
        static Vector3 Escala(MeshFilter mf)
        {
            var s = mf.transform.lossyScale;
            for (int i = 0; i < 3; i++) if (Mathf.Abs(s[i]) < 1e-6f) s[i] = 1e-6f;
            return s;
        }
        /// Matriz del espacio medido (metros) al mundo.
        public Matrix4x4 AMundo(MeshFilter mf) =>
            mf.transform.localToWorldMatrix * Matrix4x4.Scale(new Vector3(1 / escala.x, 1 / escala.y, 1 / escala.z));
        public Vector3 ALocal(Vector3 p) => new Vector3(p.x / escala.x, p.y / escala.y, p.z / escala.z);
        /// Normal del espacio medido a la local que Unity convertirá en la del mundo.
        public Vector3 NormalALocal(Vector3 n) => Vector3.Scale(n, escala).normalized;

        // ---------- Construcción ----------
        MallaBordes(Mesh m, Vector3 s)
        {
            malla = m; escala = s;
            float signo = Mathf.Sign(s.x * s.y * s.z);
            var inv = new Vector3(1 / s.x, 1 / s.y, 1 / s.z);
            using (var datos = MeshUtility.AcquireReadOnlyMeshData(m))
            {
                var d = datos[0];
                using var v = new Unity.Collections.NativeArray<Vector3>(d.vertexCount, Unity.Collections.Allocator.Temp);
                d.GetVertices(v);
                bool hayN = d.HasVertexAttribute(UnityEngine.Rendering.VertexAttribute.Normal);
                using var nn = new Unity.Collections.NativeArray<Vector3>(d.vertexCount, Unity.Collections.Allocator.Temp);
                if (hayN) d.GetNormals(nn);
                var soldado = new int[d.vertexCount];
                var exactos = new Dictionary<Vector3, int>();
                for (int i = 0; i < soldado.Length; i++)
                {
                    var p = Vector3.Scale(v[i], s);
                    if (!exactos.TryGetValue(p, out soldado[i])) exactos[p] = soldado[i] = VerticeEn(p, true);
                }
                for (int sm = 0; sm < d.subMeshCount; sm++)
                {
                    var sub = d.GetSubMesh(sm);
                    if (sub.topology != MeshTopology.Triangles || sub.indexCount == 0) continue;
                    using var ind = new Unity.Collections.NativeArray<int>(sub.indexCount, Unity.Collections.Allocator.Temp);
                    d.GetIndices(ind, sm);
                    for (int i = 0; i + 2 < ind.Length; i += 3)
                    {
                        var t = new Triangulo { a = soldado[ind[i]], b = soldado[ind[i + 1]], c = soldado[ind[i + 2]] };
                        if (t.a == t.b || t.b == t.c || t.c == t.a) continue;
                        var cr = Vector3.Cross(pos[t.b] - pos[t.a], pos[t.c] - pos[t.a]) * signo;
                        if (cr.magnitude < 1e-10f) continue;
                        t.n = cr.normalized;
                        Vector3 N(int k) { if (!hayN) return t.n; var x = Vector3.Scale(nn[ind[k]], inv).normalized; return Vector3.Dot(x, t.n) > 0.1f ? x : t.n; }
                        t.na = N(i); t.nb = N(i + 1); t.nc = N(i + 2);
                        int id = tris.Count;
                        t.ab = Unir(t.a, t.b, id); t.bc = Unir(t.b, t.c, id); t.ca = Unir(t.c, t.a, id);
                        tris.Add(t);
                    }
                }
            }
            porVertice = new List<int>[pos.Count];
            pieza = new int[pos.Count];
            for (int i = 0; i < pos.Count; i++) { porVertice[i] = new List<int>(6); pieza[i] = i; }
            for (int i = 0; i < aristas.Count; i++)
            {
                var e = aristas[i];
                porVertice[e.a].Add(i); porVertice[e.b].Add(i);
                pieza[Raiz(e.a)] = Raiz(e.b);
                Clasificar(e);
            }
            for (int i = 0; i < pieza.Length; i++) pieza[i] = Raiz(i);
            ConstruirArbol();
        }

        int Raiz(int i) { while (pieza[i] != i) i = pieza[i] = pieza[pieza[i]]; return i; }

        static Vector3Int Celda(Vector3 p) => Vector3Int.RoundToInt(p / (Soldar * 4));
        int VerticeEn(Vector3 p, bool crear, float tol = Soldar)
        {
            var c = Celda(p);
            int mejor = -1; float dm = tol;
            for (int x = -1; x <= 1; x++) for (int y = -1; y <= 1; y++) for (int z = -1; z <= 1; z++)
                if (celdas.TryGetValue(c + new Vector3Int(x, y, z), out var l))
                    foreach (var i in l) { float d = Vector3.Distance(pos[i], p); if (d <= dm) { dm = d; mejor = i; } }
            if (mejor >= 0 || !crear) return mejor;
            if (!celdas.TryGetValue(c, out var lista)) celdas[c] = lista = new List<int>(1);
            lista.Add(pos.Count);
            pos.Add(p);
            return pos.Count - 1;
        }

        static long Clave(int a, int b) => a < b ? ((long)a << 32) | (uint)b : ((long)b << 32) | (uint)a;
        int Unir(int a, int b, int tri)
        {
            long k = Clave(a, b);
            if (!indiceArista.TryGetValue(k, out int i))
            {
                indiceArista[k] = i = aristas.Count;
                aristas.Add(new Arista { a = a, b = b });
            }
            aristas[i].tris.Add(tri);
            return i;
        }

        /// <summary>Arista entre dos puntos locales del objeto (bordes guardados en un decal), o -1 si la malla ya no la tiene.</summary>
        public int Buscar(Vector3 aLocal, Vector3 bLocal)
        {
            int a = VerticeEn(Vector3.Scale(aLocal, escala), false, Soldar * 3), b = VerticeEn(Vector3.Scale(bLocal, escala), false, Soldar * 3);
            return a >= 0 && b >= 0 && indiceArista.TryGetValue(Clave(a, b), out int i) ? i : -1;
        }

        void Clasificar(Arista e)
        {
            // Ángulo: el de la cara que peor continúa al otro lado (así las mallas a dos caras no salen llenas de bordes)
            foreach (var t in e.tris) { Pareja(e, t, out float g); e.angulo = Mathf.Max(e.angulo, g); }
            e.tipo = TipoBorde.Abiertos;
            if (e.tris.Count == 2 && Pareja(e, e.tris[0], out _) >= 0)
            {
                var otro = tris[e.tris[1]];
                int op = otro.a != e.a && otro.a != e.b ? otro.a : otro.b != e.a && otro.b != e.b ? otro.b : otro.c;
                e.tipo = Vector3.Dot(tris[e.tris[0]].n, pos[op] - pos[e.a]) > 0 ? TipoBorde.Entrantes : TipoBorde.Salientes;
            }
        }

        /// <summary>Triángulo en el que continúa <paramref name="t"/> al cruzar la arista (-1 si es un borde abierto).</summary>
        public int Pareja(Arista e, int t, out float angulo)
        {
            angulo = 180; int mejor = -1;
            bool dir = tris[t].Recorre(e.a, e.b);
            foreach (var o in e.tris)
            {
                if (o == t || tris[o].Recorre(e.a, e.b) == dir) continue;
                float g = Vector3.Angle(tris[t].n, tris[o].n);
                if (mejor < 0 || g < angulo) { mejor = o; angulo = g; }
            }
            return mejor;
        }

        public bool Pasa(int i, float anguloMin, TipoBorde tipos) => aristas[i].angulo >= anguloMin && (aristas[i].tipo & tipos) != 0;

        // ---------- Selecciones ----------
        /// <summary>Tira de bordes que continúa a <paramref name="inicio"/> por ambos extremos sin girar más de <paramref name="giroMax"/> grados.</summary>
        /// <returns>Bordes en orden; "inv" indica si se recorre de b a a.</returns>
        public List<(int arista, bool inv)> Tira(int inicio, Func<int, bool> vale, float giroMax, out bool cerrada)
        {
            var res = new List<(int, bool)> { (inicio, false) };
            var usadas = new HashSet<int> { inicio };
            cerrada = false;
            for (int lado = 0; lado < 2; lado++)
            {
                int e = inicio, v = lado == 0 ? aristas[inicio].b : aristas[inicio].a;
                while (true)
                {
                    var dir = (pos[v] - pos[aristas[e].Otro(v)]).normalized;
                    int sig = -1; float mejor = giroMax;
                    foreach (var f in porVertice[v])
                    {
                        if (f == e || !vale(f)) continue;
                        float g = Vector3.Angle(dir, pos[aristas[f].Otro(v)] - pos[v]);
                        if (g < mejor) { mejor = g; sig = f; }
                    }
                    if (sig == inicio && res.Count > 2) { cerrada = true; return res; }
                    if (sig < 0 || !usadas.Add(sig)) break;
                    int w = aristas[sig].Otro(v);
                    if (lado == 0) res.Add((sig, aristas[sig].a != v)); else res.Insert(0, (sig, aristas[sig].a != w));
                    e = sig; v = w;
                }
            }
            return res;
        }

        /// <summary>Bordes que rodean la cara (todos los triángulos que continúan sin doblar más del ángulo).</summary>
        public List<int> BordesDeCara(int tri, float anguloMin)
        {
            var visto = new HashSet<int> { tri }; var cola = new Queue<int>(); cola.Enqueue(tri);
            var res = new HashSet<int>();
            while (cola.Count > 0)
            {
                int t = cola.Dequeue();
                for (int k = 0; k < 3; k++)
                {
                    int e = tris[t].Arista(k);
                    int o = Pareja(aristas[e], t, out float g);
                    if (o < 0 || g >= anguloMin) res.Add(e);
                    else if (visto.Add(o)) cola.Enqueue(o);
                }
            }
            return new List<int>(res);
        }

        // ---------- Rayos ----------
        struct Nodo { public Bounds caja; public int izq, der, ini, num; }
        readonly List<Nodo> nodos = new List<Nodo>();
        int[] orden;

        void ConstruirArbol()
        {
            orden = new int[tris.Count];
            var centros = new Vector3[tris.Count];
            for (int i = 0; i < orden.Length; i++) { orden[i] = i; var t = tris[i]; centros[i] = (pos[t.a] + pos[t.b] + pos[t.c]) / 3; }
            if (orden.Length > 0) Partir(0, orden.Length, centros);
        }
        int Partir(int ini, int num, Vector3[] centros)
        {
            var t0 = tris[orden[ini]];
            var caja = new Bounds(pos[t0.a], Vector3.zero); var cc = new Bounds(centros[orden[ini]], Vector3.zero);
            for (int i = ini; i < ini + num; i++)
            {
                var t = tris[orden[i]];
                caja.Encapsulate(pos[t.a]); caja.Encapsulate(pos[t.b]); caja.Encapsulate(pos[t.c]); cc.Encapsulate(centros[orden[i]]);
            }
            caja.Expand(1e-4f);
            int id = nodos.Count;
            nodos.Add(new Nodo { caja = caja, izq = -1, ini = ini, num = num });
            if (num <= 6) return id;
            int eje = cc.size.x > cc.size.y && cc.size.x > cc.size.z ? 0 : cc.size.y > cc.size.z ? 1 : 2;
            var claves = new float[num];
            for (int i = 0; i < num; i++) claves[i] = centros[orden[ini + i]][eje];
            var trozo = new int[num]; Array.Copy(orden, ini, trozo, 0, num);
            Array.Sort(claves, trozo); Array.Copy(trozo, 0, orden, ini, num);
            int izq = Partir(ini, num / 2, centros), der = Partir(ini + num / 2, num - num / 2, centros);
            nodos[id] = new Nodo { caja = caja, izq = izq, der = der };
            return id;
        }

        /// <summary>Primer triángulo de frente que toca el rayo (en espacio medido) antes de <paramref name="max"/>, o -1.</summary>
        public int Rayo(Ray r, float max, out float dist)
        {
            dist = max; int res = -1;
            if (nodos.Count == 0) return -1;
            var pila = new Stack<int>(); pila.Push(0);
            while (pila.Count > 0)
            {
                var n = nodos[pila.Pop()];
                if (!n.caja.IntersectRay(r, out float dc) || dc > dist) continue;
                if (n.izq >= 0) { pila.Push(n.izq); pila.Push(n.der); continue; }
                for (int i = n.ini; i < n.ini + n.num; i++)
                {
                    var t = tris[orden[i]];
                    if (Vector3.Dot(t.n, r.direction) >= 0) continue;
                    Vector3 e1 = pos[t.b] - pos[t.a], e2 = pos[t.c] - pos[t.a], p = Vector3.Cross(r.direction, e2);
                    float det = Vector3.Dot(e1, p);
                    if (Mathf.Abs(det) < 1e-14f) continue;
                    var s = r.origin - pos[t.a];
                    float u = Vector3.Dot(s, p) / det; if (u < 0 || u > 1) continue;
                    var q = Vector3.Cross(s, e1);
                    float v = Vector3.Dot(r.direction, q) / det; if (v < 0 || u + v > 1) continue;
                    float d = Vector3.Dot(e2, q) / det;
                    if (d > 1e-5f && d < dist) { dist = d; res = orden[i]; }
                }
            }
            return res;
        }
    }
}
