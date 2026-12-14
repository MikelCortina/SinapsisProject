using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace Sinapsis
{
    /// <summary>
    /// Entorno con niebla gris que solo admite colores en escala de grises.
    ///
    /// Cómo lo garantiza:
    ///  1. Fuerza la niebla, la luz ambiental, el fondo de la cámara y el color de todas las luces
    ///     a su equivalente en gris (cada frame, también en el Editor).
    ///  2. Mantiene un Volume global con Color Adjustments → Saturación -100, de modo que cualquier
    ///     textura o material de color que se cuele se ve en gris en la imagen final.
    ///  3. Botón "Convertir materiales de la escena a gris" (menú contextual del componente) para
    ///     desaturar también los colores guardados en los materiales.
    /// </summary>
    [ExecuteAlways]
    [DisallowMultipleComponent]
    public class GrayscaleEnvironment : MonoBehaviour
    {
        [Header("Niebla")]
        [Tooltip("Tono de gris de la niebla (0 = negro, 1 = blanco).")]
        [Range(0f, 1f)] public float fogGray = 0.55f;
        public FogMode fogMode = FogMode.ExponentialSquared;
        [Tooltip("Densidad para los modos Exponential / ExponentialSquared.")]
        [Range(0f, 0.3f)] public float fogDensity = 0.045f;
        [Tooltip("Distancias para el modo Linear.")]
        public float fogStart = 2f;
        public float fogEnd = 40f;

        public enum FogColorSource { Cielo, GrisPlano }
        [Tooltip("Cielo: la niebla toma el gris del cielo en la dirección en que miras (las siluetas lejanas se funden con lo que tienen detrás). Requiere el renderer feature 'Sinapsis Niebla Cielo' (menú Sinapsis). GrisPlano: niebla de Unity de un solo gris (fogGray).")]
        public FogColorSource fogColorSource = FogColorSource.Cielo;
        [Tooltip("Opacidad máxima de la niebla de cielo (1 = a lo lejos todo desaparece en el cielo).")]
        [Range(0f, 1f)] public float fogMaxOpacity = 1f;

        [Header("Siluetas (solo niebla de Cielo)")]
        [Tooltip("Cuánto pierden los objetos lejanos su propio sombreado y pasan a ser una silueta antes de disolverse en la niebla. 0 = desactivado.")]
        [Range(0f, 1f)] public float silhouetteAmount = 1f;
        [Tooltip("Tono de la silueta respecto al cielo de detrás: 0 = masa negra, 1 = igual que el cielo (se funde enseguida), >1 = fantasma más claro que el cielo.")]
        [Range(0f, 2f)] public float silhouetteTone = 0.3f;
        [Tooltip("Gris que se suma al tono de la silueta. Súbelo para fantasmas claros también donde el cielo es negro.")]
        [Range(0f, 0.5f)] public float silhouetteLift = 0f;
        [Tooltip("Distancia (m) hasta la que las estructuras conservan su sombreado sin nada de silueta.")]
        [Min(0f)] public float silhouetteStart = 20f;
        [Tooltip("Distancia (m) a la que la silueta es completa (según Silhouette Amount).")]
        [Min(0f)] public float silhouetteEnd = 80f;

        [Header("Luz del horizonte tras las estructuras")]
        [Tooltip("Parte del halo del horizonte que queda DELANTE de los objetos (luz dispersada cerca). 0 = las estructuras tapan toda la luz; 1 = el halo se ve a través de ellas.")]
        [Range(0f, 1f)] public float haloInFront = 0.25f;
        [Tooltip("Cuánto tarda la franja de luz en reaparecer sobre un objeto según se hunde en la niebla. Más alto = la franja solo se ve cuando el objeto ya casi ha desaparecido.")]
        [Range(1f, 32f)] public float glowOcclusion = 8f;

        [Header("Deslumbramiento")]
        [Tooltip("Cuánto se come la luz del horizonte a las estructuras lejanas. 0 = nada, 1 = las disuelve en el cielo; por encima de 1 se las come antes y la luz brilla más que el cielo (más Bloom).")]
        [Range(0f, 4f)] public float glareAmount = 0.7f;
        [Tooltip("Cuánto se extiende el deslumbramiento por encima y por debajo de la franja.")]
        [Range(0.005f, 1f)] public float glareWidth = 0.06f;
        [Tooltip("Distancia (m) a partir de la cual la luz empieza a comerse las estructuras.")]
        [Min(0f)] public float glareStart = 300f;
        [Tooltip("Distancia (m) a la que el deslumbramiento es completo.")]
        [Min(0f)] public float glareEnd = 1500f;

        [Header("Ambiente")]
        [Range(0f, 1f)] public float ambientGray = 0.45f;

        [Header("Cielo (vacío)")]
        [Tooltip("Usa el skybox degradado (negro arriba/abajo, claro en el horizonte). Si está desactivado, el fondo es un gris liso igual a la niebla.")]
        public bool useGradientSky = true;
        [Tooltip("Material con el shader 'Sinapsis/Skybox Degradado Gris'. Sus grises, ancho de banda y fundido se editan en el propio material.")]
        public Material skyMaterial;
        [Tooltip("Solo con niebla GrisPlano: la niebla toma el gris del horizonte, para que las estructuras lejanas se fundan con la banda clara en vez de recortarse como siluetas grises.")]
        public bool fogMatchesSkyHorizon = false;

        [Header("Solo escala de grises")]
        [Tooltip("Pasa a gris el color de todas las luces de la escena.")]
        public bool forceLightsGray = true;
        [Tooltip("Volume global cuya saturación se fuerza a -100 (desatura toda la imagen).")]
        public Volume grayscaleVolume;

        [Header("Zonas de ambiente")]
        [Tooltip("Si tiene un perfil, el ambiente (cielo, niebla, siluetas, luz del horizonte, gris ambiente) sale de este perfil mezclado con las Zonas de ambiente de la escena, y se ignoran los valores de arriba y los del material del cielo. Vacío = se usan los valores de arriba.")]
        public AmbientProfile baseProfile;
        [Tooltip("Punto desde el que se evalúan las zonas (el jugador). Vacío = la cámara principal.")]
        public Transform zoneTarget;

        /// <summary>Convierte cualquier color a su gris equivalente (luminancia perceptual), conservando el alfa.</summary>
        public static Color ToGray(Color c)
        {
            float g = c.grayscale;
            return new Color(g, g, g, c.a);
        }

        /// <summary>Gris HDR: conserva la intensidad de colores con valores &gt; 1 (emisión).</summary>
        public static Color ToGrayHDR(Color c)
        {
            float g = 0.2126f * c.r + 0.7152f * c.g + 0.0722f * c.b;
            return new Color(g, g, g, c.a);
        }

        public static bool IsGray(Color c, float tolerance = 0.002f)
        {
            return Mathf.Abs(c.r - c.g) <= tolerance && Mathf.Abs(c.g - c.b) <= tolerance;
        }

        void OnEnable()
        {
            Apply();
#if UNITY_EDITOR
            // Fuera de Play, Update solo corre cuando cambia la escena: así los cambios en perfiles,
            // zonas o la posición de la cámara se ven al momento.
            UnityEditor.EditorApplication.update -= EditorTick;
            UnityEditor.EditorApplication.update += EditorTick;
#endif
        }

#if UNITY_EDITOR
        void EditorTick()
        {
            if (this == null) { UnityEditor.EditorApplication.update -= EditorTick; return; }
            if (Application.isPlaying || !isActiveAndEnabled) return;
            var before = Current;
            ApplyAmbient();
            if (!before.Equals(Current)) UnityEditor.SceneView.RepaintAll(); // solo si algo ha cambiado
        }
#endif
        void OnValidate() => Apply();
        float _nextFullCheck;

        void Update()
        {
            // El ambiente (zonas) se evalúa cada frame; el barrido de luces y cámaras, 2 veces por segundo en juego.
            ApplyAmbient();
            if (Application.isPlaying && Time.unscaledTime < _nextFullCheck) return;
            _nextFullCheck = Time.unscaledTime + 0.5f;
            ApplyScene();
        }

        const string SkyShaderName = "Sinapsis/Skybox Degradado Gris";
        Material _runtimeSky;

        /// <summary>Si falta el material del cielo, lo busca en el proyecto o lo crea (escenas antiguas sin cielo).</summary>
        void ResolveSkyMaterial()
        {
            if (!useGradientSky || skyMaterial != null) return;
#if UNITY_EDITOR
            if (!Application.isPlaying)
            {
                foreach (var guid in UnityEditor.AssetDatabase.FindAssets("t:Material"))
                {
                    var m = UnityEditor.AssetDatabase.LoadAssetAtPath<Material>(UnityEditor.AssetDatabase.GUIDToAssetPath(guid));
                    if (m != null && m.shader != null && m.shader.name == SkyShaderName) { skyMaterial = m; break; }
                }
                if (skyMaterial == null)
                {
                    var shader = Shader.Find(SkyShaderName);
                    if (shader == null) return;
                    if (!UnityEditor.AssetDatabase.IsValidFolder("Assets/Sinapsis/Materials"))
                    {
                        if (!UnityEditor.AssetDatabase.IsValidFolder("Assets/Sinapsis"))
                            UnityEditor.AssetDatabase.CreateFolder("Assets", "Sinapsis");
                        UnityEditor.AssetDatabase.CreateFolder("Assets/Sinapsis", "Materials");
                    }
                    skyMaterial = new Material(shader) { name = "NieblaGris_Cielo" };
                    UnityEditor.AssetDatabase.CreateAsset(skyMaterial, "Assets/Sinapsis/Materials/NieblaGris_Cielo.mat");
                }
                UnityEditor.EditorUtility.SetDirty(this);
                if (gameObject.scene.IsValid())
                    UnityEditor.SceneManagement.EditorSceneManager.MarkSceneDirty(gameObject.scene);
                return;
            }
#endif
            if (_runtimeSky == null)
            {
                var s = Shader.Find(SkyShaderName);
                if (s != null) _runtimeSky = new Material(s) { hideFlags = HideFlags.DontSave };
            }
        }

#if UNITY_EDITOR
        void DelayedResolve()
        {
            if (this == null) return;
            ResolveSkyMaterial();
            if (skyMaterial != null) Apply();
        }
#endif

        Material CurrentSky()
        {
            if (useGradientSky && skyMaterial == null)
            {
#if UNITY_EDITOR
                // Crear assets dentro de OnValidate no está permitido: se aplaza al siguiente tick del Editor.
                if (!Application.isPlaying)
                {
                    UnityEditor.EditorApplication.delayCall -= DelayedResolve;
                    UnityEditor.EditorApplication.delayCall += DelayedResolve;
                }
                else
#endif
                    ResolveSkyMaterial();
            }
            return skyMaterial != null ? skyMaterial : _runtimeSky;
        }

        // ---------------------------------------------------------------- Ajustes de ambiente

        /// <summary>Ajustes sin perfiles: los campos de este componente + los valores del material del cielo.</summary>
        public AmbientSettings LegacySettings(Material sky)
        {
            var d = AmbientSettings.Void;
            var s = new AmbientSettings
            {
                horizon = F(sky, "_Horizon", d.horizon), zenith = F(sky, "_Zenith", d.zenith), nadir = F(sky, "_Nadir", d.nadir),
                coreWidth = F(sky, "_CoreWidth", d.coreWidth), haloAmount = F(sky, "_HaloAmount", d.haloAmount),
                haloUp = F(sky, "_HaloUp", d.haloUp), haloDown = F(sky, "_HaloDown", d.haloDown), horizonOffset = F(sky, "_HorizonOffset", 0f),
                noiseAmount = F(sky, "_NoiseAmount", d.noiseAmount), noiseScale = F(sky, "_NoiseScale", d.noiseScale),
                noiseSpeed = F(sky, "_NoiseSpeed", d.noiseSpeed), noiseStretch = F(sky, "_NoiseStretch", d.noiseStretch),
                exposure = F(sky, "_Exposure", 1f), dither = F(sky, "_Dither", 2f),
                fogDensity = fogDensity, fogStart = fogStart, fogEnd = fogEnd, fogMaxOpacity = fogMaxOpacity, fogGray = fogGray,
                silhouetteAmount = silhouetteAmount, silhouetteTone = silhouetteTone, silhouetteLift = silhouetteLift,
                silhouetteStart = silhouetteStart, silhouetteEnd = silhouetteEnd,
                haloInFront = haloInFront, glowOcclusion = glowOcclusion,
                glareAmount = glareAmount, glareWidth = glareWidth, glareStart = glareStart, glareEnd = glareEnd,
                ambientGray = ambientGray,
            };
            if (fogMatchesSkyHorizon && useGradientSky && sky != null) s.fogGray = s.horizon;
            return s;
        }

        static readonly List<AmbientZone> s_SortedZones = new List<AmbientZone>();

        /// <summary>Punto desde el que se evalúan las zonas (el jugador / la cámara).</summary>
        public Vector3 ZonePoint()
        {
            if (zoneTarget != null) return zoneTarget.position;
            var cam = Camera.main;
            return cam != null ? cam.transform.position : transform.position;
        }

        /// <summary>Ambiente resultante: perfil base mezclado con las zonas según dónde está el punto de referencia.</summary>
        public AmbientSettings Evaluate(Material sky)
        {
            if (baseProfile == null) return LegacySettings(sky);

            var result = baseProfile.settings;
            Vector3 p = ZonePoint();
            s_SortedZones.Clear();
            s_SortedZones.AddRange(AmbientZone.All);
            s_SortedZones.Sort((a, b) => a.priority.CompareTo(b.priority));
            foreach (var z in s_SortedZones)
            {
                float w = z.WeightAt(p);
                if (w > 0f) result = AmbientSettings.Lerp(result, z.profile.settings, w);
            }
            return result;
        }

        /// <summary>Último ambiente aplicado (para depurar o para otros scripts, p. ej. audio).</summary>
        public AmbientSettings Current { get; private set; }

        // ---------------------------------------------------------------- Aplicar

        public void Apply()
        {
            ApplyAmbient();
            ApplyScene();
        }

        /// <summary>Niebla, cielo, siluetas y luz ambiente (barato: se hace cada frame).</summary>
        void ApplyAmbient()
        {
            Material sky = CurrentSky();
            bool gradient = useGradientSky && sky != null;
            var s = Evaluate(sky);
            Current = s;

            bool skyFog = fogColorSource == FogColorSource.Cielo;
            RenderSettings.fog = !skyFog; // con niebla de cielo, la hace la pasada a pantalla completa
            RenderSettings.fogColor = new Color(s.fogGray, s.fogGray, s.fogGray, 1f);
            RenderSettings.fogMode = fogMode;
            RenderSettings.fogDensity = s.fogDensity;
            RenderSettings.fogStartDistance = s.fogStart;
            RenderSettings.fogEndDistance = Mathf.Max(s.fogEnd, s.fogStart + 0.01f);

            RenderSettings.ambientMode = AmbientMode.Flat;
            RenderSettings.ambientLight = new Color(s.ambientGray, s.ambientGray, s.ambientGray, 1f);

            SetGlobals(s, gradient, skyFog);
            // Con perfiles, el skybox usa los valores mezclados en vez de los de su material.
            Shader.SetGlobalFloat(IdSkyFromGlobals, gradient && baseProfile != null ? 1f : 0f);

            if (gradient) RenderSettings.skybox = sky;
            else if (sky != null && RenderSettings.skybox == sky) RenderSettings.skybox = null;
        }

        /// <summary>Cámaras, luces y Volume (más caro: buscar objetos).</summary>
        void ApplyScene()
        {
            Material sky = skyMaterial != null ? skyMaterial : _runtimeSky;
            bool gradient = useGradientSky && sky != null;
            Color bg = new Color(Current.fogGray, Current.fogGray, Current.fogGray, 1f);
            foreach (var cam in Camera.allCameras)
            {
                cam.clearFlags = gradient ? CameraClearFlags.Skybox : CameraClearFlags.SolidColor;
                cam.backgroundColor = bg;
            }

            if (forceLightsGray)
            {
                foreach (var light in FindObjectsByType<Light>(FindObjectsInactive.Include))
                {
                    if (!IsGray(light.color)) light.color = ToGray(light.color);
                    light.useColorTemperature = false; // la temperatura de color tiñe la luz
                }
            }

            EnforceVolume();
        }

        static readonly int IdSkyA = Shader.PropertyToID("_SinapsisSkyA");
        static readonly int IdSkyB = Shader.PropertyToID("_SinapsisSkyB");
        static readonly int IdSkyC = Shader.PropertyToID("_SinapsisSkyC");
        static readonly int IdSkyD = Shader.PropertyToID("_SinapsisSkyD");
        static readonly int IdSkyFromGlobals = Shader.PropertyToID("_SinapsisSkyFromGlobals");
        static readonly int IdFogA = Shader.PropertyToID("_SinapsisFogA");
        static readonly int IdFogB = Shader.PropertyToID("_SinapsisFogB");
        static readonly int IdFogC = Shader.PropertyToID("_SinapsisFogC");
        static readonly int IdFogD = Shader.PropertyToID("_SinapsisFogD");
        static readonly int IdFogE = Shader.PropertyToID("_SinapsisFogE");
        static readonly int IdFogF = Shader.PropertyToID("_SinapsisFogF");

        static float F(Material m, string p, float fallback) => m != null && m.HasProperty(p) ? m.GetFloat(p) : fallback;

        /// <summary>Pasa a los shaders (niebla de cielo y, con perfiles, skybox) los valores del ambiente.</summary>
        void SetGlobals(in AmbientSettings s, bool gradient, bool enabled)
        {
            if (gradient)
            {
                Shader.SetGlobalVector(IdSkyA, new Vector4(s.horizon, s.zenith, s.nadir, s.coreWidth));
                Shader.SetGlobalVector(IdSkyB, new Vector4(s.haloAmount, s.haloUp, s.haloDown, s.horizonOffset));
                Shader.SetGlobalVector(IdSkyC, new Vector4(s.noiseAmount, s.noiseScale, s.noiseSpeed, s.noiseStretch));
                Shader.SetGlobalVector(IdSkyD, new Vector4(s.exposure, s.dither, 0f, 0f));
            }
            else
            {
                // Sin cielo degradado el fondo es gris liso: la niebla usa ese mismo gris.
                Shader.SetGlobalVector(IdSkyA, new Vector4(s.fogGray, s.fogGray, s.fogGray, 0.035f));
                Shader.SetGlobalVector(IdSkyB, new Vector4(0f, 1f, 1f, 0f));
                Shader.SetGlobalVector(IdSkyC, new Vector4(0f, 1f, 0f, 1f));
                Shader.SetGlobalVector(IdSkyD, new Vector4(1f, 0f, 0f, 0f));
            }

            float mode = fogMode == FogMode.Linear ? 1f : fogMode == FogMode.Exponential ? 2f : 3f;
            Shader.SetGlobalVector(IdFogA, new Vector4(mode, s.fogDensity, s.fogStart, Mathf.Max(s.fogEnd, s.fogStart + 0.01f)));
            Shader.SetGlobalVector(IdFogB, new Vector4(enabled && isActiveAndEnabled ? 1f : 0f, s.fogMaxOpacity, 0f, 0f));
            Shader.SetGlobalVector(IdFogC, new Vector4(s.silhouetteAmount, s.silhouetteTone, 0f, s.silhouetteLift));
            Shader.SetGlobalVector(IdFogD, new Vector4(s.haloInFront, s.glowOcclusion, 0f, 0f));
            Shader.SetGlobalVector(IdFogE, new Vector4(s.silhouetteStart, Mathf.Max(s.silhouetteEnd, s.silhouetteStart + 0.01f), 0f, 0f));
            Shader.SetGlobalVector(IdFogF, new Vector4(s.glareAmount, s.glareWidth, s.glareStart, Mathf.Max(s.glareEnd, s.glareStart + 0.01f)));
        }

        void OnDisable()
        {
#if UNITY_EDITOR
            UnityEditor.EditorApplication.update -= EditorTick;
#endif
            // Que la pasada de niebla no se quede activa sin este componente, y el cielo vuelva a su material.
            Shader.SetGlobalVector(IdFogB, Vector4.zero);
            Shader.SetGlobalFloat(IdSkyFromGlobals, 0f);
        }

        void EnforceVolume()
        {
            if (grayscaleVolume == null) return;
            grayscaleVolume.isGlobal = true;
            grayscaleVolume.weight = 1f;

            var profile = grayscaleVolume.sharedProfile;
            if (profile == null) return;

            if (profile.TryGet(out ColorAdjustments ca))
            {
                ca.active = true;
                ca.saturation.overrideState = true;
                ca.saturation.value = -100f;
                // Filtro de color: solo se permite gris.
                if (!IsGray(ca.colorFilter.value)) ca.colorFilter.value = ToGrayHDR(ca.colorFilter.value);
            }
        }

        /// <summary>Desatura los colores de todos los materiales usados en la escena (modifica los assets).</summary>
        [ContextMenu("Convertir materiales de la escena a gris")]
        public void ConvertSceneMaterialsToGray()
        {
            int changed = 0;
            foreach (var r in FindObjectsByType<Renderer>(FindObjectsInactive.Include))
                foreach (var m in r.sharedMaterials)
                    if (DesaturateMaterial(m)) changed++;
            Debug.Log($"[Sinapsis] Materiales convertidos a gris: {changed}");
        }

        static readonly string[] ColorProps = { "_BaseColor", "_Color", "_EmissionColor", "_SpecColor" };

        public static bool DesaturateMaterial(Material m)
        {
            if (m == null) return false;
            bool changed = false;
            foreach (var p in ColorProps)
            {
                if (!m.HasProperty(p)) continue;
                Color c = m.GetColor(p);
                if (IsGray(c)) continue;
                m.SetColor(p, p == "_EmissionColor" ? ToGrayHDR(c) : ToGray(c));
                changed = true;
            }
#if UNITY_EDITOR
            if (changed) UnityEditor.EditorUtility.SetDirty(m);
#endif
            return changed;
        }
    }
}
