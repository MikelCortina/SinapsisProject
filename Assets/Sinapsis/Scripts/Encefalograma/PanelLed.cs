using System.Collections.Generic;
using UnityEngine;

namespace Sinapsis
{
    /// <summary>Pantalla de puntos LED del panel de las palancas (pieza "Contador"): dos líneas de siete letras.</summary>
    public class PanelLed : MonoBehaviour
    {
        public static PanelLed Actual { get; private set; }

        [ColorUsage(false, true)] public Color color = new Color(3.2f, 0.75f, 0.10f);
        [Tooltip("Segundos que tarda en salir cada letra.")]
        public float porLetra = 0.045f;

        const int Ancho = 46, Alto = 18, Px = 8;
        string _a = "", _b = "";
        bool _parpadea;
        float _t;
        int _dibujado = -1;
        Texture2D _tex;
        Material _mat;
        Color32[] _pix;

        // Fuente de 5x7: cada letra son 7 filas de 5 bits
        static readonly Dictionary<char, byte[]> Fuente = new Dictionary<char, byte[]>
        {
            ['A'] = new byte[] { 14, 17, 17, 31, 17, 17, 17 }, ['B'] = new byte[] { 30, 17, 17, 30, 17, 17, 30 }, ['C'] = new byte[] { 14, 17, 16, 16, 16, 17, 14 },
            ['D'] = new byte[] { 30, 17, 17, 17, 17, 17, 30 }, ['E'] = new byte[] { 31, 16, 16, 30, 16, 16, 31 }, ['F'] = new byte[] { 31, 16, 16, 30, 16, 16, 16 },
            ['G'] = new byte[] { 14, 17, 16, 23, 17, 17, 15 }, ['H'] = new byte[] { 17, 17, 17, 31, 17, 17, 17 }, ['I'] = new byte[] { 14, 4, 4, 4, 4, 4, 14 },
            ['J'] = new byte[] { 7, 2, 2, 2, 2, 18, 12 }, ['K'] = new byte[] { 17, 18, 20, 24, 20, 18, 17 }, ['L'] = new byte[] { 16, 16, 16, 16, 16, 16, 31 },
            ['M'] = new byte[] { 17, 27, 21, 21, 17, 17, 17 }, ['N'] = new byte[] { 17, 25, 21, 19, 17, 17, 17 }, ['O'] = new byte[] { 14, 17, 17, 17, 17, 17, 14 },
            ['P'] = new byte[] { 30, 17, 17, 30, 16, 16, 16 }, ['Q'] = new byte[] { 14, 17, 17, 17, 21, 18, 13 }, ['R'] = new byte[] { 30, 17, 17, 30, 20, 18, 17 },
            ['S'] = new byte[] { 15, 16, 16, 14, 1, 1, 30 }, ['T'] = new byte[] { 31, 4, 4, 4, 4, 4, 4 }, ['U'] = new byte[] { 17, 17, 17, 17, 17, 17, 14 },
            ['V'] = new byte[] { 17, 17, 17, 17, 17, 10, 4 }, ['W'] = new byte[] { 17, 17, 17, 21, 21, 27, 17 }, ['X'] = new byte[] { 17, 17, 10, 4, 10, 17, 17 },
            ['Y'] = new byte[] { 17, 17, 10, 4, 4, 4, 4 }, ['Z'] = new byte[] { 31, 1, 2, 4, 8, 16, 31 },
        };

        void Awake()
        {
            Actual = this;
            // Material sacado de los LEDs de la cápsula: así el shader emisivo también está en la versión compilada
            var led = GameObject.Find("BombillaPalanca_1_Cristal");
            Material origen = led != null ? led.GetComponent<Renderer>().sharedMaterial : null;
            _mat = origen != null ? new Material(origen) : new Material(Shader.Find("Universal Render Pipeline/Lit"));
            _mat.hideFlags = HideFlags.DontSave;
            _tex = new Texture2D(Ancho * Px, Alto * Px, TextureFormat.RGBA32, true) { filterMode = FilterMode.Bilinear, wrapMode = TextureWrapMode.Clamp, hideFlags = HideFlags.DontSave };
            _pix = new Color32[_tex.width * _tex.height];
            _mat.color = Color.black;
            _mat.SetTexture("_BaseMap", null);
            _mat.SetTexture("_EmissionMap", _tex);
            _mat.SetColor("_EmissionColor", color);
            _mat.EnableKeyword("_EMISSION");
            if (_mat.HasProperty("_Smoothness")) _mat.SetFloat("_Smoothness", 0.35f);

            // Un pelo por delante del cristal de la pieza, que mira hacia su -Z
            Bounds b = GetComponent<Renderer>().localBounds;
            var q = GameObject.CreatePrimitive(PrimitiveType.Quad);
            q.name = "Contador_LED";
            Destroy(q.GetComponent<Collider>());
            q.transform.SetParent(transform, false);
            q.transform.localPosition = new Vector3(b.center.x, b.center.y, b.min.z * 0.985f);
            q.transform.localScale = new Vector3(b.size.x * 0.845f, b.size.y * 0.645f, 1f);
            var r = q.GetComponent<Renderer>();
            r.sharedMaterial = _mat;
            r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            r.renderingLayerMask = GetComponent<Renderer>().renderingLayerMask;
            Escribir("READY", "");
        }

        void OnDestroy()
        {
            if (Actual == this) Actual = null;
            if (_tex != null) Destroy(_tex);
            if (_mat != null) Destroy(_mat);
        }

        /// <summary>Escribe dos líneas (mayúsculas, hasta siete letras), letra a letra.</summary>
        public void Escribir(string arriba, string abajo, bool parpadea = false)
        {
            _a = arriba; _b = abajo; _parpadea = parpadea; _t = 0f; _dibujado = -1;
        }

        void Update()
        {
            _t += Time.deltaTime;
            int total = _a.Length + _b.Length, n = Mathf.Min(total, Mathf.FloorToInt(_t / Mathf.Max(0.005f, porLetra)));
            if (n == total && _parpadea && Mathf.Repeat(_t, 1f) > 0.6f) n = 0;
            if (n != _dibujado) Dibujar(n);
            _mat.SetColor("_EmissionColor", color * (0.94f + 0.06f * Mathf.Sin(Time.time * 37f)));
        }

        void Dibujar(int n)
        {
            _dibujado = n;
            var on = new bool[Ancho * Alto];
            Linea(on, _a, _b.Length == 0 ? 5 : 1, n);
            Linea(on, _b, 10, n - _a.Length);
            for (int y = 0; y < _tex.height; y++)
                for (int x = 0; x < _tex.width; x++)
                {
                    float dx = x % Px - (Px - 1) * 0.5f, dy = y % Px - (Px - 1) * 0.5f;
                    float punto = Mathf.Clamp01(Px * 0.46f - Mathf.Sqrt(dx * dx + dy * dy));
                    byte v = (byte)(255f * punto * (on[(Alto - 1 - y / Px) * Ancho + x / Px] ? 1f : 0.018f));
                    _pix[y * _tex.width + x] = new Color32(v, v, v, 255);
                }
            _tex.SetPixels32(_pix);
            _tex.Apply(true);
        }

        static void Linea(bool[] on, string s, int fila, int n)
        {
            int x0 = (Ancho - (s.Length * 6 - 1)) / 2;
            for (int i = 0; i < s.Length && i < n; i++)
                if (Fuente.TryGetValue(s[i], out var g))
                    for (int y = 0; y < 7; y++)
                        for (int x = 0; x < 5; x++)
                            if ((g[y] >> (4 - x) & 1) != 0)
                            {
                                int px = x0 + i * 6 + x;
                                if (px >= 0 && px < Ancho) on[(fila + y) * Ancho + px] = true;
                            }
        }
    }
}
