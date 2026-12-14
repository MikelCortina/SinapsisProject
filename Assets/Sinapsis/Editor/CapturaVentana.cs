using System;
using System.IO;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEngine.SceneManagement;
using Object = UnityEngine.Object;

namespace Sinapsis.EditorTools
{
    /// <summary>
    /// Capturas desde donde está la cámara de la vista Scene, pero con la imagen del juego: dibuja con una cámara temporal
    /// copiada de la del jugador (postprocesado, niebla, tramado) o de la exterior del visor (VHS), sin gizmos ni rejilla.
    /// No toca la escena. Se guardan como PNG en la carpeta Capturas del proyecto.
    /// </summary>
    public class CapturaVentana : EditorWindow
    {
        public enum Aspecto { Jugador, VisorVHS }

        const string MenuCapturar = "Sinapsis/Capturas/Capturar vista Scene _F12";
        const string Pref = "Sinapsis.Captura.";
        static readonly string[] NombresAspecto = { "Jugador (tramado)", "Visor (VHS)" };
        static readonly string[] NombresAlto = { "1920 × 1080", "2560 × 1440", "3840 × 2160" };
        static readonly int[] Altos = { 1080, 1440, 2160 };

        static Aspecto AspectoActual
        {
            get => (Aspecto)EditorPrefs.GetInt(Pref + "Aspecto", 0);
            set => EditorPrefs.SetInt(Pref + "Aspecto", (int)value);
        }
        static int Alto
        {
            get => EditorPrefs.GetInt(Pref + "Alto", 1080);
            set => EditorPrefs.SetInt(Pref + "Alto", value);
        }
        static bool FovDelJuego
        {
            get => EditorPrefs.GetBool(Pref + "FovJuego", false);
            set => EditorPrefs.SetBool(Pref + "FovJuego", value);
        }

        static string Carpeta => Path.Combine(Directory.GetParent(Application.dataPath).FullName, "Capturas");

        [MenuItem(MenuCapturar, priority = 0)]
        static void CapturarMenu() => Capturar();

        [MenuItem("Sinapsis/Capturas/Opciones...", priority = 1)]
        static void Abrir() => GetWindow<CapturaVentana>("Capturas").minSize = new Vector2(300, 150);

        [MenuItem("Sinapsis/Capturas/Abrir carpeta", priority = 2)]
        static void AbrirCarpeta()
        {
            Directory.CreateDirectory(Carpeta);
            EditorUtility.OpenWithDefaultApp(Carpeta);
        }

        void OnGUI()
        {
            EditorGUILayout.Space();
            EditorGUI.BeginChangeCheck();
            int aspecto = EditorGUILayout.Popup(new GUIContent("Aspecto", "Jugador: como se ve dentro de la cápsula. Visor: como se ve el exterior con el visor puesto."), (int)AspectoActual, NombresAspecto);
            int alto = EditorGUILayout.IntPopup("Resolución", Alto, NombresAlto, Altos);
            bool fov = EditorGUILayout.Toggle(new GUIContent("Usar FOV del juego", "Activado: mismo campo de visión que la cámara del juego. Desactivado: el de la vista Scene."), FovDelJuego);
            if (EditorGUI.EndChangeCheck())
            {
                AspectoActual = (Aspecto)aspecto;
                Alto = alto;
                FovDelJuego = fov;
            }
            if (AspectoActual == Aspecto.VisorVHS)
                EditorGUILayout.HelpBox("Se guarda solo la imagen del visor, sin las bandas negras de los lados.", MessageType.None);
            EditorGUILayout.Space();
            if (GUILayout.Button("Capturar vista Scene (F12)", GUILayout.Height(30))) Capturar();
            if (GUILayout.Button("Abrir carpeta")) AbrirCarpeta();
        }

        static void Capturar()
        {
            var vista = SceneView.lastActiveSceneView;
            if (vista == null) { Debug.LogWarning("[Sinapsis] Abre una vista Scene para hacer la captura."); return; }

            string nombre = SceneManager.GetActiveScene().name;
            if (string.IsNullOrEmpty(nombre)) nombre = "SinTitulo";
            string ruta = Path.Combine(Carpeta, $"{nombre}_{DateTime.Now:yyyy-MM-dd_HH-mm-ss-fff}.png");

            var v = vista.camera;
            var png = Render(v.transform.position, v.transform.rotation, v.fieldOfView, v.orthographic, v.orthographicSize,
                AspectoActual, Alto, FovDelJuego);
            if (png == null) return;

            Directory.CreateDirectory(Carpeta);
            File.WriteAllBytes(ruta, png);
            vista.ShowNotification(new GUIContent("Captura guardada"), 1.0);
            Debug.Log("[Sinapsis] Captura guardada en " + ruta);
        }

        /// <summary>Imagen PNG de la escena desde ese punto con el aspecto del juego, o null si falta la cámara de la que copiarlo.</summary>
        public static byte[] Render(Vector3 pos, Quaternion rot, float fov, bool orto, float tamOrto, Aspecto aspecto, int alto, bool fovDelJuego)
        {
            bool vhs = aspecto == Aspecto.VisorVHS;
            var visor = vhs ? Object.FindAnyObjectByType<VisorVHS>(FindObjectsInactive.Include) : null;
            var origen = vhs ? (visor != null ? visor.exteriorCamera : null) : Camera.main;
            if (origen == null)
            {
                Debug.LogWarning(vhs ? "[Sinapsis] No hay visor con cámara exterior en la escena: no se puede capturar con su imagen."
                                     : "[Sinapsis] No hay ninguna cámara activa con la etiqueta MainCamera: no se puede copiar la imagen del juego.");
                return null;
            }

            // El visor graba a baja resolución y luego se amplía a la pantalla
            int h = vhs ? Mathf.Max(64, visor.verticalResolution) : alto;
            int w = vhs ? Mathf.Max(64, Mathf.RoundToInt(h * Mathf.Max(0.5f, visor.feedAspect))) : alto * 16 / 9;

            var go = new GameObject("Captura") { hideFlags = HideFlags.HideAndDontSave };
            RenderTexture rt = null, final = null;
            Material mat = null;
            var entorno = Object.FindAnyObjectByType<GrayscaleEnvironment>();
            var zonaAntes = entorno != null ? entorno.zoneTarget : null;
            bool asincrono = ShaderUtil.allowAsyncCompilation;
            try
            {
                ShaderUtil.allowAsyncCompilation = false; // que ningún material salga a medio compilar
                go.tag = origen.tag; // el tramado solo se aplica a la MainCamera
                var cam = go.AddComponent<Camera>();
                cam.enabled = false;
                cam.CopyFrom(origen);
                cam.enabled = false;
                EditorUtility.CopySerialized(origen.GetUniversalAdditionalCameraData(), cam.GetUniversalAdditionalCameraData());
                // En Play, con el visor puesto, la cámara del jugador no dibuja nada
                if (cam.cullingMask == 0) cam.cullingMask = ~0;
                go.transform.SetPositionAndRotation(pos, rot);
                cam.orthographic = orto;
                if (orto) cam.orthographicSize = tamOrto;
                else if (!fovDelJuego) cam.fieldOfView = fov;

                // El ambiente (niebla, cielo) es el de la zona donde está la captura, como si el jugador estuviera ahí
                if (entorno != null) { entorno.zoneTarget = go.transform; entorno.Apply(); }

                rt = new RenderTexture(w, h, 24, RenderTextureFormat.ARGB32) { filterMode = FilterMode.Bilinear, wrapMode = TextureWrapMode.Clamp };
                cam.targetTexture = rt;
                cam.aspect = (float)w / h;
                cam.Render();
                cam.targetTexture = null;
                if (!vhs) return Png(rt);

                var shader = Shader.Find("Sinapsis/VHS Blanco y Negro");
                if (shader == null) { Debug.LogError("[Sinapsis] No se encuentra el shader del visor VHS."); return null; }
                mat = new Material(shader) { hideFlags = HideFlags.HideAndDontSave };
                int fw = Mathf.RoundToInt(alto * (float)w / h);
                mat.SetFloat("_Contrast", visor.contrast);
                mat.SetFloat("_Brightness", visor.brightness);
                mat.SetFloat("_Noise", visor.noise);
                mat.SetFloat("_Scanlines", visor.scanlines);
                mat.SetFloat("_Jitter", visor.jitter);
                mat.SetFloat("_Tracking", visor.tracking);
                mat.SetFloat("_Vignette", visor.vignette);
                mat.SetFloat("_Blur", visor.blur);
                mat.SetFloat("_Static", 0f);
                mat.SetFloat("_Aspect", (float)fw / alto);
                mat.SetFloat("_Corner", visor.feedCorner);
                mat.SetFloat("_Frame", visor.feedFrame);
                mat.SetFloat("_FramePx", 1f / alto);

                final = new RenderTexture(fw, alto, 0, RenderTextureFormat.ARGB32);
                using (var cmd = new CommandBuffer { name = "Captura VHS" })
                {
                    cmd.SetRenderTarget(final);
                    cmd.SetGlobalVector("_ScreenParams", new Vector4(fw, alto, 1f + 1f / fw, 1f + 1f / alto));
                    cmd.Blit(rt, final, mat);
                    Graphics.ExecuteCommandBuffer(cmd);
                }
                return Png(final);
            }
            finally
            {
                ShaderUtil.allowAsyncCompilation = asincrono;
                if (entorno != null) { entorno.zoneTarget = zonaAntes; entorno.Apply(); }
                Object.DestroyImmediate(go);
                if (mat != null) Object.DestroyImmediate(mat);
                if (rt != null) { rt.Release(); Object.DestroyImmediate(rt); }
                if (final != null) { final.Release(); Object.DestroyImmediate(final); }
            }
        }

        static byte[] Png(RenderTexture rt)
        {
            var tex = new Texture2D(rt.width, rt.height, TextureFormat.RGB24, false);
            var antes = RenderTexture.active;
            RenderTexture.active = rt;
            tex.ReadPixels(new Rect(0, 0, rt.width, rt.height), 0, 0);
            tex.Apply();
            RenderTexture.active = antes;
            var png = tex.EncodeToPNG();
            Object.DestroyImmediate(tex);
            return png;
        }
    }
}
