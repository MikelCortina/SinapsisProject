using System.Collections.Generic;
using UnityEngine;

namespace Sinapsis
{
    /// <summary>
    /// Papel del encefalograma como malla: se le da la curva que sigue a lo largo y los trazos de tinta, y construye la hoja
    /// por las dos caras con la tinta encima. Lo usan la tira de la máquina y la hoja cortada.
    /// "u" es siempre la posición a lo largo del rollo (m), así la textura y los trazos van pegados al papel.
    /// </summary>
    public class PapelEEG
    {
        public struct Punto { public float u; public Vector3 pos, tangente; } // en ejes del papel: X a lo largo, Y arriba, Z hacia la pared

        public readonly Transform transform;
        readonly GameObject _go;
        readonly Mesh _papel, _tinta;
        readonly Renderer _rPapel, _rTinta;
        readonly float _alto, _tam;
        readonly List<Vector3> _v = new List<Vector3>(), _n = new List<Vector3>();
        readonly List<Vector2> _uv = new List<Vector2>();
        readonly List<int> _t = new List<int>();
        const float GrosorTinta = 0.0036f, SobreElPapel = 0.0011f;

        public PapelEEG(string nombre, Material papel, Material tinta, Renderer como, float alto)
        {
            _alto = alto;
            _tam = papel.HasProperty("_Tamano") ? papel.GetFloat("_Tamano") : 0.5f;
            _go = new GameObject(nombre);
            transform = _go.transform;
            _papel = Pieza(_go, papel, como, out _rPapel);
            var t = new GameObject("Tinta");
            t.transform.SetParent(transform, false);
            _tinta = Pieza(t, tinta, como, out _rTinta);
            _rTinta.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
        }

        static Mesh Pieza(GameObject go, Material m, Renderer como, out Renderer r)
        {
            var malla = new Mesh { name = go.name, hideFlags = HideFlags.DontSave };
            malla.MarkDynamic();
            go.AddComponent<MeshFilter>().sharedMesh = malla;
            r = go.AddComponent<MeshRenderer>();
            r.sharedMaterial = m;
            if (como != null) { r.shadowCastingMode = como.shadowCastingMode; r.renderingLayerMask = como.renderingLayerMask; }
            return malla;
        }

        public bool Visible { set { _rPapel.enabled = _rTinta.enabled = value; } }

        public void Destruir()
        {
            Object.Destroy(_papel);
            Object.Destroy(_tinta);
            if (_go != null) Object.Destroy(_go);
        }

        /// <summary>Reconstruye la malla siguiendo la curva (de menor a mayor u). Los trazos son puntos (u, altura).</summary>
        public void Construir(List<Punto> curva, List<List<Vector2>> trazos)
        {
            Vaciar();
            for (int cara = 0; cara < 2; cara++)
            {
                int b = _v.Count;
                foreach (var p in curva)
                {
                    Vector3 n = Normal(p.tangente) * (cara == 0 ? 1f : -1f);
                    for (int s = -1; s <= 1; s += 2)
                    {
                        _v.Add(p.pos + Vector3.up * (_alto * 0.5f * s) + n * 0.0003f);
                        _n.Add(n);
                        _uv.Add(new Vector2(p.u, _alto * 0.5f * s) / _tam);
                    }
                }
                for (int i = 0; i < curva.Count - 1; i++) Cuadro(b + i * 2, cara == 1);
            }
            Volcar(_papel);

            Vaciar();
            if (curva.Count > 1)
                foreach (var trazo in trazos)
                {
                    Trazo(curva, trazo, 1f);
                    Trazo(curva, trazo, -1f); // la tinta traspasa
                }
            Volcar(_tinta);
        }

        /// <summary>Hacia quien mira el papel (la cara impresa).</summary>
        static Vector3 Normal(Vector3 t) => new Vector3(t.z, 0f, -t.x);

        void Trazo(List<Punto> curva, List<Vector2> trazo, float cara)
        {
            float u0 = curva[0].u, u1 = curva[curva.Count - 1].u;
            int k = 0, previo = -1;
            for (int i = 0; i < trazo.Count; i++)
            {
                Vector2 p = trazo[i];
                if (p.x < u0 || p.x > u1) { previo = -1; continue; }
                Vector2 a = trazo[Mathf.Max(0, i - 1)], b = trazo[Mathf.Min(trazo.Count - 1, i + 1)];
                Vector2 d = (b - a).sqrMagnitude > 1e-12f ? (b - a).normalized : Vector2.left;
                Vector2 lado = new Vector2(-d.y, d.x) * (GrosorTinta * 0.5f);
                // Tramo de la curva en el que cae
                while (k < curva.Count - 2 && curva[k + 1].u < p.x) k++;
                while (k > 0 && curva[k].u > p.x) k--;
                Punto c0 = curva[k], c1 = curva[k + 1];
                float f = Mathf.Clamp01((p.x - c0.u) / Mathf.Max(1e-6f, c1.u - c0.u));
                Vector3 pos = Vector3.Lerp(c0.pos, c1.pos, f), tan = Vector3.Lerp(c0.tangente, c1.tangente, f).normalized, n = Normal(tan) * cara;
                for (int s = -1; s <= 1; s += 2)
                {
                    Vector2 l = lado * s;
                    _v.Add(pos + tan * l.x + Vector3.up * (p.y + l.y) + n * SobreElPapel);
                    _n.Add(n);
                    _uv.Add(Vector2.zero);
                }
                int aqui = _v.Count - 2;
                if (previo >= 0) Cuadro(previo, cara < 0f);
                previo = aqui;
            }
        }

        void Cuadro(int a, bool vuelta)
        {
            // a = abajo, a+1 = arriba, a+2 y a+3 = lo mismo en el siguiente
            if (vuelta) { _t.Add(a); _t.Add(a + 2); _t.Add(a + 1); _t.Add(a + 1); _t.Add(a + 2); _t.Add(a + 3); }
            else { _t.Add(a); _t.Add(a + 1); _t.Add(a + 2); _t.Add(a + 1); _t.Add(a + 3); _t.Add(a + 2); }
        }

        void Vaciar() { _v.Clear(); _n.Clear(); _uv.Clear(); _t.Clear(); }

        void Volcar(Mesh m)
        {
            m.Clear();
            m.SetVertices(_v);
            m.SetNormals(_n);
            m.SetUVs(0, _uv);
            m.SetTriangles(_t, 0);
            m.RecalculateBounds();
        }
    }
}
