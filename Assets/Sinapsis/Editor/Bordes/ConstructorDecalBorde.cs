using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEngine;

namespace Sinapsis.EditorTools
{
    /// <summary>
    /// Convierte bordes en tiras de decal: a cada lado recorta los triángulos de la propia malla a "ancho" metros del borde,
    /// así que la tira encaja con la superficie, no sobresale nunca y hace inglete en las esquinas.
    /// </summary>
    public static class ConstructorDecalBorde
    {
        const float CaraSeguida = 30f;  // la tira sigue por los triángulos vecinos mientras no doblen más que esto
        const float GiroTira = 50f;     // la textura corre seguida entre bordes que giran menos que esto

        struct Punto { public Vector3 p, n; }
        struct Lado
        {
            public int tri; public Vector3 a, t, d, n, pa, pb; // origen, dirección, hacia dentro de la cara, normal, planos de los extremos
            public Vector3 b; public float v;                  // v: hacia qué mitad de la textura
        }

        /// <summary>Vuelve a calcular la tira con los bordes y ajustes del componente. Devuelve cuántos bordes ya no existen en la malla.</summary>
        public static int Rehacer(DecalesBorde d)
        {
            if (d.origen == null && d.transform.parent != null) d.origen = d.transform.parent.GetComponent<MeshFilter>();
            var m = MallaBordes.De(d.origen);
            if (m == null) return d.bordes.Length;
            var sel = new HashSet<int>();
            int perdidos = 0;
            foreach (var s in d.bordes) { int i = m.Buscar(s.a, s.b); if (i >= 0) sel.Add(i); else perdidos++; }
            if (sel.Count == 0) return perdidos; // no se borra lo que había
            Material mat = d.GetComponent<MeshRenderer>().sharedMaterial;
            var tex = mat != null ? mat.mainTexture : null;
            float aspecto = tex != null ? (float)tex.width / tex.height : 4f;
            Construir(m, sel, d.ancho, d.adaptar, 2 * d.ancho * aspecto * d.largo, out var v, out var ind);
            d.Guardar(v, ind);
            EditorUtility.SetDirty(d);
            return perdidos;
        }

        static void Construir(MallaBordes m, HashSet<int> sel, float ancho, bool adaptar, float metrosPorTextura,
            out DecalesBorde.Vertice[] verts, out int[] indices)
        {
            var vs = new List<DecalesBorde.Vertice>(); var ind = new List<int>();
            var hechas = new HashSet<int>();
            foreach (int inicio in sel.OrderBy(i => i))
            {
                if (hechas.Contains(inicio)) continue;
                var tira = m.Tira(inicio, i => sel.Contains(i) && !hechas.Contains(i), GiroTira, out bool cerrada);
                foreach (var x in tira) hechas.Add(x.arista);

                float total = tira.Sum(x => Largo(m, x.arista));
                float metros = metrosPorTextura;
                if (cerrada) metros = total / Mathf.Max(1, Mathf.Round(total / metros)); // que el dibujo cierre sin costura
                var p0 = m.pos[m.aristas[inicio].a];
                float u0 = Mathf.Repeat(Mathf.Sin(Vector3.Dot(p0, new Vector3(12.99f, 78.23f, 37.72f))) * 437.58f, 1f); // cada tira empieza en otro sitio

                // Lados de toda la tira
                var lados = new List<(Lado l, float s, Vector3 nMedia)>();
                float s0 = 0;
                foreach (var (arista, inv) in tira)
                {
                    var e = m.aristas[arista];
                    int a = inv ? e.b : e.a, b = inv ? e.a : e.b;
                    var t = (m.pos[b] - m.pos[a]).normalized;
                    var media = Vector3.zero;
                    foreach (var k in e.tris) media += m.tris[k].n;
                    media = media.sqrMagnitude > 1e-4f ? media.normalized : m.tris[e.tris[0]].n;
                    foreach (var k in e.tris) lados.Add((CrearLado(m, sel, arista, k, a, b, t, media), s0, media));
                    s0 += Largo(m, arista);
                }

                // Ancho: se estrecha en caras pequeñas, pero igual en toda la tira (si no, va a escalones)
                var anchoLado = new Dictionary<float, float>();
                foreach (var g in lados.GroupBy(x => x.l.v))
                {
                    float w = ancho;
                    if (adaptar)
                    {
                        var medidas = g.Select(x => (fondo: Fondo(m, sel, x.l, ancho * 2.3f), largo: Vector3.Distance(x.l.a, x.l.b))).OrderBy(x => x.fondo).ToList();
                        float mitad = medidas.Sum(x => x.largo) / 2, acum = 0;
                        foreach (var x in medidas) { acum += x.largo; if (acum >= mitad) { if (x.fondo < ancho * 2.2f) w = Mathf.Min(ancho, x.fondo * 0.45f); break; } }
                    }
                    anchoLado[g.Key] = Mathf.Max(w, 1e-4f);
                }

                foreach (var (l, s, media) in lados)
                {
                    float w = anchoLado[l.v];
                    Recorrer(m, sel, l, w, (tri, poli) =>
                    {
                        int b0 = vs.Count;
                        foreach (var q in poli)
                        {
                            float dist = Mathf.Clamp(Vector3.Dot(q.p - l.a, l.d), 0, w);
                            vs.Add(new DecalesBorde.Vertice
                            {
                                pos = m.ALocal(q.p),
                                normalCara = m.NormalALocal(q.n),
                                normalBorde = m.NormalALocal(Vector3.Lerp(media, q.n, dist / w).normalized),
                                uv = new Vector2(u0 + (s + Vector3.Dot(q.p - l.a, l.t)) / metros, 0.5f + l.v * 0.5f * dist / w)
                            });
                        }
                        for (int i = 2; i < poli.Count; i++) { ind.Add(b0); ind.Add(b0 + i - 1); ind.Add(b0 + i); }
                    });
                }
            }
            verts = vs.ToArray(); indices = ind.ToArray();
            // El recorte conserva el sentido de los triángulos originales, también con escala negativa
        }

        static float Largo(MallaBordes m, int i) => Vector3.Distance(m.pos[m.aristas[i].a], m.pos[m.aristas[i].b]);

        static Lado CrearLado(MallaBordes m, HashSet<int> sel, int arista, int tri, int a, int b, Vector3 t, Vector3 media)
        {
            var T = m.tris[tri];
            var l = new Lado { tri = tri, a = m.pos[a], b = m.pos[b], t = t, n = T.n };
            l.d = Vector3.Cross(T.n, t).normalized;
            int op = T.a != a && T.a != b ? T.a : T.b != a && T.b != b ? T.b : T.c;
            if (Vector3.Dot(m.pos[op] - l.a, l.d) < 0) l.d = -l.d;
            l.v = Vector3.Dot(Vector3.Cross(t, media), l.d) >= 0 ? 1 : -1;
            l.pa = Extremo(m, sel, arista, tri, a, t, l.d, l.n);
            l.pb = Extremo(m, sel, arista, tri, b, -t, l.d, l.n);
            return l;
        }

        /// <summary>
        /// Plano que corta la tira en un extremo (normal hacia la parte que se queda): la bisectriz con el borde elegido que sigue
        /// en la misma cara, o perpendicular si no hay ninguno. <paramref name="t"/> sale del vértice hacia el borde.
        /// </summary>
        static Vector3 Extremo(MallaBordes m, HashSet<int> sel, int arista, int tri, int v, Vector3 t, Vector3 d, Vector3 n)
        {
            int e = arista, k = tri;
            for (int vueltas = 0; vueltas < 64; vueltas++)
            {
                // la otra arista de este triángulo que llega al vértice
                int sig = -1;
                for (int i = 0; i < 3; i++) { int x = m.tris[k].Arista(i); if (x != e && (m.aristas[x].a == v || m.aristas[x].b == v)) sig = x; }
                if (sig < 0 || sig == arista) return t;
                if (sel.Contains(sig))
                {
                    var g = Vector3.ProjectOnPlane(m.pos[m.aristas[sig].Otro(v)] - m.pos[v], n).normalized;
                    if (g == Vector3.zero) return t;
                    float gd = Vector3.Dot(g, d), gt = Vector3.Dot(g, t);
                    if (gd < 0 && gt > 0) return t; // esquina de más de 270°: no hay inglete razonable
                    var bis = t + g;
                    bis = bis.magnitude < 0.02f ? d : gd < 0 ? -bis.normalized : bis.normalized;
                    var plano = Vector3.Cross(n, bis).normalized;
                    return Vector3.Dot(plano, t) >= 0 ? plano : -plano;
                }
                int o = m.Pareja(m.aristas[sig], k, out float ang);
                if (o < 0 || ang > CaraSeguida) return t;
                e = sig; k = o;
            }
            return t;
        }

        /// <summary>Cuánto se aleja la cara del borde, en metros, midiendo como mucho hasta <paramref name="max"/>.</summary>
        static float Fondo(MallaBordes m, HashSet<int> sel, Lado l, float max)
        {
            float f = 0;
            l.pa = l.t; l.pb = -l.t;
            Recorrer(m, sel, l, max, (_, poli) => { foreach (var q in poli) f = Mathf.Max(f, Vector3.Dot(q.p - l.a, l.d)); });
            return f;
        }

        /// <summary>Recorta la superficie a la franja del borde, empezando en su triángulo y siguiendo por los vecinos.</summary>
        static void Recorrer(MallaBordes m, HashSet<int> sel, Lado l, float w, System.Action<int, List<Punto>> alSalir)
        {
            var visto = new HashSet<int> { l.tri }; var cola = new Queue<int>(); cola.Enqueue(l.tri);
            while (cola.Count > 0)
            {
                int k = cola.Dequeue();
                var T = m.tris[k];
                var poli = new List<Punto> { new Punto { p = m.pos[T.a], n = T.na }, new Punto { p = m.pos[T.b], n = T.nb }, new Punto { p = m.pos[T.c], n = T.nc } };
                poli = Cortar(poli, l.d, l.a);
                poli = Cortar(poli, -l.d, l.a + l.d * w);
                poli = Cortar(poli, l.pa, l.a);
                poli = Cortar(poli, l.pb, l.b);
                poli = Cortar(poli, l.n, l.a - l.n * w); // sin alejarse del plano de la cara
                poli = Cortar(poli, -l.n, l.a + l.n * w);
                if (poli.Count < 3 || Area(poli) < 1e-10f) continue;
                alSalir(k, poli);
                for (int i = 0; i < 3; i++)
                {
                    int e = T.Arista(i);
                    if (sel.Contains(e)) continue;
                    int o = m.Pareja(m.aristas[e], k, out float ang);
                    if (o < 0 || ang > CaraSeguida || Vector3.Angle(m.tris[o].n, l.n) > 60f || !visto.Add(o)) continue;
                    cola.Enqueue(o);
                }
            }
        }

        static float Area(List<Punto> p)
        {
            var s = Vector3.zero;
            for (int i = 2; i < p.Count; i++) s += Vector3.Cross(p[i - 1].p - p[0].p, p[i].p - p[0].p);
            return s.magnitude / 2;
        }

        static List<Punto> Cortar(List<Punto> p, Vector3 n, Vector3 o)
        {
            const float eps = 1e-6f;
            var r = new List<Punto>(p.Count + 1);
            for (int i = 0; i < p.Count; i++)
            {
                var a = p[i]; var b = p[(i + 1) % p.Count];
                float da = Vector3.Dot(a.p - o, n), db = Vector3.Dot(b.p - o, n);
                if (da >= -eps) r.Add(a);
                if ((da > eps && db < -eps) || (da < -eps && db > eps))
                {
                    float x = da / (da - db);
                    r.Add(new Punto { p = Vector3.Lerp(a.p, b.p, x), n = Vector3.Lerp(a.n, b.n, x).normalized });
                }
            }
            return r;
        }
    }
}
