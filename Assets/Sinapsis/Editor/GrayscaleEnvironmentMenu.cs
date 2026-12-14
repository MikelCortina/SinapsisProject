using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace Sinapsis.EditorTools
{
    public static class GrayscaleEnvironmentMenu
    {
        const string Root = "Assets/Sinapsis";

        [MenuItem("Sinapsis/Crear entorno niebla gris")]
        public static void CreateScene() => CreateScene(true);

        [MenuItem("Sinapsis/Crear entorno niebla gris (vacío)")]
        public static void CreateEmptyScene() => CreateScene(false);

        [MenuItem("Sinapsis/Añadir cielo degradado a la escena actual")]
        public static void AddGradientSkyToCurrentScene()
        {
            var env = Object.FindAnyObjectByType<GrayscaleEnvironment>();
            if (env == null)
            {
                EditorUtility.DisplayDialog("Sinapsis", "No hay ningún 'GrayscaleEnvironment' en la escena abierta.", "OK");
                return;
            }
            Undo.RecordObject(env, "Añadir cielo degradado");
            if (env.skyMaterial == null) env.skyMaterial = MakeSkyMaterial();
            SkyFogInstaller.Install();
            env.useGradientSky = true;
            env.Apply();
            EditorUtility.SetDirty(env);
            EditorSceneManager.MarkSceneDirty(env.gameObject.scene);
        }

        static Material MakeSkyMaterial()
        {
            EnsureFolder(Root + "/Materials");
            var shader = Shader.Find("Sinapsis/Skybox Degradado Gris");
            if (shader == null)
            {
                Debug.LogError("[Sinapsis] No se encuentra el shader 'Sinapsis/Skybox Degradado Gris'.");
                return null;
            }
            var m = new Material(shader) { name = "NieblaGris_Cielo" };
            AssetDatabase.CreateAsset(m, AssetDatabase.GenerateUniqueAssetPath(Root + "/Materials/NieblaGris_Cielo.mat"));
            return m;
        }

        static void CreateScene(bool withGeometry)
        {
            if (!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;

            EnsureFolder(Root + "/Scenes");
            EnsureFolder(Root + "/Settings");
            EnsureFolder(Root + "/Materials");

            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);

            // --- Perfil de post-proceso: toda la imagen en escala de grises ---
            var profilePath = AssetDatabase.GenerateUniqueAssetPath(Root + "/Settings/NieblaGris_Volume.asset");
            var profile = ScriptableObject.CreateInstance<VolumeProfile>();
            AssetDatabase.CreateAsset(profile, profilePath);

            var ca = profile.Add<ColorAdjustments>(true);
            ca.saturation.Override(-100f);
            ca.postExposure.Override(0f);
            ca.contrast.Override(10f);
            AssetDatabase.AddObjectToAsset(ca, profile);

            var tm = profile.Add<Tonemapping>(true);
            tm.mode.Override(TonemappingMode.Neutral);
            AssetDatabase.AddObjectToAsset(tm, profile);

            var vig = profile.Add<Vignette>(true);
            vig.color.Override(Color.black);
            vig.intensity.Override(0.25f);
            AssetDatabase.AddObjectToAsset(vig, profile);

            EditorUtility.SetDirty(profile);

            var volumeGO = new GameObject("Global Volume (Escala de grises)");
            var volume = volumeGO.AddComponent<Volume>();
            volume.isGlobal = true;
            volume.priority = 100f;
            volume.sharedProfile = profile;

            // --- Cámara ---
            var camGO = new GameObject("Main Camera");
            camGO.tag = "MainCamera";
            var cam = camGO.AddComponent<Camera>();
            camGO.AddComponent<AudioListener>();
            cam.GetUniversalAdditionalCameraData().renderPostProcessing = true;
            cam.farClipPlane = 200f;
            camGO.transform.SetPositionAndRotation(new Vector3(0f, 2.2f, -9f), Quaternion.Euler(8f, 0f, 0f));
            VoidDustMenu.Create(camGO.transform);

            // --- Luz (blanca, sin temperatura de color) ---
            var lightGO = new GameObject("Directional Light");
            var light = lightGO.AddComponent<Light>();
            light.type = LightType.Directional;
            light.color = new Color(0.85f, 0.85f, 0.85f);
            light.intensity = 0.9f;
            light.shadows = LightShadows.Soft;
            light.useColorTemperature = false;
            lightGO.transform.rotation = Quaternion.Euler(40f, -30f, 0f);

            // --- Entorno gris ---
            var envGO = new GameObject("Entorno Niebla Gris");
            var env = envGO.AddComponent<GrayscaleEnvironment>();
            env.grayscaleVolume = volume;
            env.skyMaterial = MakeSkyMaterial();
            env.useGradientSky = env.skyMaterial != null;
            SkyFogInstaller.Install();
            env.Apply();

            if (!withGeometry)
            {
                // Vacío: cámara mirando al horizonte para ver la banda clara.
                camGO.transform.SetPositionAndRotation(Vector3.zero, Quaternion.identity);
            }
            else
            {
                // --- Geometría de ejemplo en distintos grises ---
                var floorMat = MakeMat("NieblaGris_Suelo", 0.35f);
                var darkMat = MakeMat("NieblaGris_Oscuro", 0.15f);
                var lightMat = MakeMat("NieblaGris_Claro", 0.8f);

                var floor = GameObject.CreatePrimitive(PrimitiveType.Plane);
                floor.name = "Suelo";
                floor.transform.localScale = new Vector3(20f, 1f, 20f);
                floor.GetComponent<Renderer>().sharedMaterial = floorMat;

                var rng = new System.Random(7);
                var parent = new GameObject("Columnas").transform;
                for (int i = 0; i < 40; i++)
                {
                    var col = GameObject.CreatePrimitive(i % 3 == 0 ? PrimitiveType.Cylinder : PrimitiveType.Cube);
                    col.name = "Columna_" + i;
                    col.transform.SetParent(parent);
                    float x = (float)(rng.NextDouble() * 60 - 30);
                    float z = (float)(rng.NextDouble() * 70 - 5);
                    float h = 1.5f + (float)rng.NextDouble() * 6f;
                    col.transform.position = new Vector3(x, h * 0.5f, z);
                    col.transform.localScale = new Vector3(1f, i % 3 == 0 ? h * 0.5f : h /* el cilindro mide 2 de alto */, 1f);
                    col.transform.rotation = Quaternion.Euler(0f, (float)rng.NextDouble() * 360f, 0f);
                    col.GetComponent<Renderer>().sharedMaterial = i % 2 == 0 ? darkMat : lightMat;
                }
            }

            var scenePath = AssetDatabase.GenerateUniqueAssetPath(Root + (withGeometry ? "/Scenes/NieblaGris.unity" : "/Scenes/NieblaGris_Vacio.unity"));
            EditorSceneManager.SaveScene(scene, scenePath);
            AssetDatabase.SaveAssets();
            Selection.activeObject = envGO;
            Debug.Log($"[Sinapsis] Escena creada: {scenePath}");
        }

        [MenuItem("Sinapsis/Convertir materiales seleccionados a gris")]
        public static void ConvertSelectedMaterials()
        {
            int n = 0;
            foreach (var m in Selection.GetFiltered<Material>(SelectionMode.Assets | SelectionMode.DeepAssets))
                if (GrayscaleEnvironment.DesaturateMaterial(m)) n++;
            AssetDatabase.SaveAssets();
            Debug.Log($"[Sinapsis] Materiales convertidos a gris: {n}");
        }

        [MenuItem("Sinapsis/Convertir materiales de la escena a gris")]
        public static void ConvertSceneMaterials()
        {
            var env = Object.FindAnyObjectByType<GrayscaleEnvironment>();
            if (env != null) env.ConvertSceneMaterialsToGray();
            else
            {
                int n = 0;
                foreach (var r in Object.FindObjectsByType<Renderer>(FindObjectsInactive.Include))
                    foreach (var m in r.sharedMaterials)
                        if (GrayscaleEnvironment.DesaturateMaterial(m)) n++;
                Debug.Log($"[Sinapsis] Materiales convertidos a gris: {n}");
            }
            AssetDatabase.SaveAssets();
        }

        static Material MakeMat(string name, float gray)
        {
            var shader = Shader.Find("Universal Render Pipeline/Lit") ?? Shader.Find("Standard");
            var m = new Material(shader) { name = name };
            var c = new Color(gray, gray, gray, 1f);
            if (m.HasProperty("_BaseColor")) m.SetColor("_BaseColor", c);
            if (m.HasProperty("_Color")) m.SetColor("_Color", c);
            if (m.HasProperty("_Smoothness")) m.SetFloat("_Smoothness", 0.15f);
            AssetDatabase.CreateAsset(m, AssetDatabase.GenerateUniqueAssetPath($"{Root}/Materials/{name}.mat"));
            return m;
        }

        static void EnsureFolder(string path)
        {
            if (AssetDatabase.IsValidFolder(path)) return;
            var parent = Path.GetDirectoryName(path).Replace('\\', '/');
            EnsureFolder(parent);
            AssetDatabase.CreateFolder(parent, Path.GetFileName(path));
        }
    }
}
