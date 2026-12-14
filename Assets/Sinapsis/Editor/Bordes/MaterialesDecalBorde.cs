using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;

namespace Sinapsis.EditorTools
{
    /// <summary>
    /// Materiales de los decales de borde. Los de serie se dibujan por código (pixelados, como los de la cápsula) la primera vez
    /// que hacen falta; luego son PNG y materiales normales que se pueden pintar o cambiar: los que ya existen no se tocan.
    /// Cualquier material con el shader "Sinapsis/Decal Borde" sale también en la ventana, esté donde esté.
    /// </summary>
    static class MaterialesDecalBorde
    {
        const string CarpetaMat = "Assets/Sinapsis/Materials/Bordes", CarpetaTex = "Assets/Sinapsis/Textures/Bordes";
        const string NombreShader = "Sinapsis/Decal Borde";
        const int An = 256, Al = 64;

        struct Receta
        {
            public string nombre; public float cantidad, suave, brillo, metal, bisel;
            public Func<int, int, float, Color> pixel; // x, y, distancia al borde 0..1 -> color, alfa = orden
        }

        public static List<Material> Buscar()
        {
            var sh = Shader.Find(NombreShader);
            return AssetDatabase.FindAssets("t:Material", new[] { "Assets" })
                .Select(g => AssetDatabase.LoadAssetAtPath<Material>(AssetDatabase.GUIDToAssetPath(g)))
                .Where(m => m != null && m.shader == sh).OrderBy(m => m.name, StringComparer.Ordinal).ToList();
        }

        public static void CrearLosQueFalten()
        {
            var sh = Shader.Find(NombreShader);
            if (sh == null) { Debug.LogError("[Sinapsis] Falta el shader " + NombreShader); return; }
            Directory.CreateDirectory(CarpetaMat);
            Directory.CreateDirectory(CarpetaTex);
            AssetDatabase.Refresh();
            foreach (var r in Recetas())
            {
                string mp = $"{CarpetaMat}/Borde_{r.nombre}.mat", tp = $"{CarpetaTex}/T_Borde_{r.nombre}.png";
                if (File.Exists(mp)) continue;
                if (!File.Exists(tp))
                {
                    var t = new Texture2D(An, Al, TextureFormat.RGBA32, false);
                    for (int y = 0; y < Al; y++)
                        for (int x = 0; x < An; x++)
                        {
                            float d = Mathf.Abs(y + 0.5f - Al / 2f) / (Al / 2f);
                            var c = r.pixel(x, y, d);
                            c.a = Mathf.Clamp01(Mathf.Max(c.a, Mathf.SmoothStep(0, 1, Mathf.InverseLerp(0.78f, 1f, d)))); // el filo de la tira no se ve nunca
                            t.SetPixel(x, y, c);
                        }
                    File.WriteAllBytes(tp, t.EncodeToPNG());
                    UnityEngine.Object.DestroyImmediate(t);
                    AssetDatabase.ImportAsset(tp);
                    var ti = (TextureImporter)AssetImporter.GetAtPath(tp);
                    ti.filterMode = FilterMode.Point;
                    ti.wrapModeU = TextureWrapMode.Repeat;
                    ti.wrapModeV = TextureWrapMode.Clamp;
                    ti.textureCompression = TextureImporterCompression.Uncompressed; // el alfa es un orden, no una transparencia
                    ti.alphaIsTransparency = false;
                    ti.SaveAndReimport();
                }
                var m = new Material(sh) { mainTexture = AssetDatabase.LoadAssetAtPath<Texture2D>(tp) };
                m.SetFloat("_Desgaste", r.cantidad);
                m.SetFloat("_Suave", r.suave);
                m.SetFloat("_Smoothness", r.brillo);
                m.SetFloat("_Metallic", r.metal);
                m.SetFloat("_Bisel", r.bisel);
                AssetDatabase.CreateAsset(m, mp);
            }
            AssetDatabase.SaveAssets();
        }

        // ---------- Dibujo ----------
        static float Azar(int x, int y, int s)
        {
            unchecked
            {
                uint h = (uint)(x * 374761393 + y * 668265263 + s * 1274126177);
                h = (h ^ (h >> 13)) * 1274126177u;
                h ^= h >> 16;
                return (h & 0xFFFFFF) / 16777215f;
            }
        }

        /// Ruido suave que se repite a lo largo (periodo An). cx, cy: píxeles por mancha.
        static float Ruido(float x, float y, int cx, int cy, int s)
        {
            int n = An / cx;
            float fx = x / cx, fy = y / cy;
            int ix = Mathf.FloorToInt(fx), iy = Mathf.FloorToInt(fy);
            float tx = Mathf.SmoothStep(0, 1, fx - ix), ty = Mathf.SmoothStep(0, 1, fy - iy);
            int a = ((ix % n) + n) % n, b = (a + 1) % n;
            return Mathf.Lerp(Mathf.Lerp(Azar(a, iy, s), Azar(b, iy, s), tx), Mathf.Lerp(Azar(a, iy + 1, s), Azar(b, iy + 1, s), tx), ty);
        }

        static Color Paleta(float v, int x, int y, params Color[] p)
        {
            float f = Mathf.Clamp01(v) * (p.Length - 1) + (Azar(x, y, 91) - 0.5f) * 0.7f; // salto entre colores con grano
            return p[Mathf.Clamp(Mathf.RoundToInt(f), 0, p.Length - 1)];
        }

        static Color C(int hex) => new Color32((byte)(hex >> 16), (byte)(hex >> 8), (byte)hex, 255);

        static IEnumerable<Receta> Recetas()
        {
            // Pintura saltada: metal claro en el filo, con esquirlas
            yield return new Receta { nombre = "Metal", cantidad = 0.42f, suave = 0, brillo = 0.6f, metal = 0.35f, bisel = 0.8f, pixel = (x, y, d) =>
            {
                float grande = Ruido(x, y, 32, 16, 1), chico = Ruido(x, y, 8, 6, 2), fino = Azar(x, y, 3);
                float raya = Ruido(x, y, 32, 1, 4);
                var c = Paleta(0.35f + raya * 0.6f - d * 0.35f, x, y, C(0x55544F), C(0x7B7A74), C(0xA3A29A), C(0xC9C8BE), C(0xE4E3DA));
                c.a = 0.06f + d * 0.95f + (grande - 0.5f) * 0.75f + (chico - 0.5f) * 0.45f + (fino - 0.5f) * 0.06f;
                return c;
            }};
            // Óxido que sale del filo: marrón oscuro en el centro, naranja fuera
            yield return new Receta { nombre = "Oxido", cantidad = 0.5f, suave = 0.12f, brillo = 0.15f, metal = 0, bisel = 0.5f, pixel = (x, y, d) =>
            {
                float grande = Ruido(x, y, 64, 20, 11), medio = Ruido(x, y, 16, 10, 12), chico = Ruido(x, y, 4, 4, 13);
                float a = d * 0.85f + (grande - 0.5f) * 0.6f + (medio - 0.5f) * 0.45f + (chico - 0.5f) * 0.2f;
                var c = Paleta(a * 1.3f + (chico - 0.5f) * 0.5f, x, y, C(0x2E1C14), C(0x4A2A1B), C(0x74401F), C(0x9A5427), C(0xB87646));
                c.a = a + 0.05f;
                return c;
            }};
            // Mugre para rincones: oscura y con degradado tramado
            yield return new Receta { nombre = "Mugre", cantidad = 0.62f, suave = 0.45f, brillo = 0.1f, metal = 0, bisel = 0, pixel = (x, y, d) =>
            {
                float grande = Ruido(x, y, 64, 32, 21), medio = Ruido(x, y, 16, 16, 22);
                var c = Paleta(medio, x, y, C(0x14110D), C(0x1E1913), C(0x2A231A));
                c.a = Mathf.Pow(d, 0.8f) * 0.8f + (grande - 0.4f) * 0.4f + (medio - 0.5f) * 0.2f;
                return c;
            }};
            // Cordón de soldadura: escamas seguidas y halo quemado
            yield return new Receta { nombre = "Soldadura", cantidad = 0.5f, suave = 0.05f, brillo = 0.45f, metal = 0.3f, bisel = 1, pixel = (x, y, d) =>
            {
                float ancho = 0.3f + (Ruido(x, y, 8, 64, 31) - 0.5f) * 0.08f;
                if (d < ancho)
                {
                    float k = Mathf.Repeat(x + d * d * 40f, 8f) / 8f; // arco de cada escama
                    var c = Paleta(0.25f + k * 0.75f - d * 0.8f, x, y, C(0x35322E), C(0x5A5650), C(0x86827A), C(0xB5B1A7));
                    c.a = 0.02f;
                    return c;
                }
                var h = Paleta(Ruido(x, y, 16, 8, 32), x, y, C(0x1E1A18), C(0x2E2622), C(0x3D2F26));
                h.a = 0.3f + (d - ancho) * 0.7f + (Ruido(x, y, 16, 8, 33) - 0.5f) * 0.3f + (Azar(x, y, 34) - 0.5f) * 0.15f;
                return h;
            }};
            // Junta de goma: banda lisa y oscura
            yield return new Receta { nombre = "Junta", cantidad = 0.5f, suave = 0, brillo = 0.35f, metal = 0, bisel = 1, pixel = (x, y, d) =>
            {
                var c = d > 0.3f ? C(0x100F0E) : Paleta(0.6f - d + (Ruido(x, y, 32, 8, 41) - 0.5f) * 0.6f, x, y, C(0x191816), C(0x24221F), C(0x33302C));
                c.a = d < 0.42f ? 0.02f : 1f;
                return c;
            }};
        }
    }
}
