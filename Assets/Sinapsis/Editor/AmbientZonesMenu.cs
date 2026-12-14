using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Sinapsis.EditorTools
{
    public static class AmbientZonesMenu
    {
        const string Folder = "Assets/Sinapsis/Ambientes";

        [MenuItem("Sinapsis/Zonas/Crear perfiles de ejemplo (Vacío y Niebla luminosa)")]
        public static void CreateExampleProfiles()
        {
            var v = CreateProfile("Vacio", AmbientSettings.Void);
            CreateProfile("NieblaLuminosa", AmbientSettings.LuminousFog);
            Selection.activeObject = v;
        }

        [MenuItem("Sinapsis/Zonas/Crear perfil desde ajustes actuales")]
        public static void CreateFromCurrent()
        {
            var env = FindEnv();
            if (env == null) return;
            var sky = env.skyMaterial;
            var settings = env.baseProfile != null ? env.Current : env.LegacySettings(sky);
            var profile = CreateProfile("Ambiente", settings);
            if (env.baseProfile == null)
            {
                Undo.RecordObject(env, "Asignar perfil base");
                env.baseProfile = profile;
                EditorUtility.SetDirty(env);
                EditorSceneManager.MarkSceneDirty(env.gameObject.scene);
                Debug.Log($"[Sinapsis] Perfil creado y asignado como base: {AssetDatabase.GetAssetPath(profile)}");
            }
            Selection.activeObject = profile;
        }

        [MenuItem("Sinapsis/Zonas/Añadir zona de ambiente")]
        public static void AddZone()
        {
            var go = new GameObject("Zona de ambiente");
            var sv = SceneView.lastActiveSceneView;
            if (sv != null) go.transform.position = sv.pivot;
            var zone = go.AddComponent<AmbientZone>();
            zone.profile = Selection.activeObject as AmbientProfile;
            Undo.RegisterCreatedObjectUndo(go, "Añadir zona de ambiente");
            EditorSceneManager.MarkSceneDirty(go.scene);
            Selection.activeGameObject = go;
        }

        /// <summary>
        /// Recorrido de prueba en la escena abierta: base = Vacío; delante (Z+) una zona de Niebla luminosa
        /// con una transición larga. Caminando hacia delante el vacío se llena de niebla.
        /// </summary>
        [MenuItem("Sinapsis/Zonas/Montar recorrido de ejemplo (Vacío → Niebla luminosa)")]
        public static void SetupExampleRoute()
        {
            var env = FindEnv();
            if (env == null) return;

            var voidProfile = LoadOrCreate("Vacio", AmbientSettings.Void);
            var fogProfile = LoadOrCreate("NieblaLuminosa", AmbientSettings.LuminousFog);

            Undo.RecordObject(env, "Recorrido de ejemplo");
            if (env.baseProfile == null) env.baseProfile = voidProfile;
            EditorUtility.SetDirty(env);

            var go = new GameObject("Zona - Niebla luminosa");
            go.transform.position = new Vector3(0f, 0f, 600f);
            var zone = go.AddComponent<AmbientZone>();
            zone.profile = fogProfile;
            zone.shape = AmbientZone.ZoneShape.Box;
            zone.size = new Vector3(2000f, 1000f, 600f);
            zone.blendDistance = 250f; // de Z = 50 a Z = 300 se pasa del vacío a la niebla
            Undo.RegisterCreatedObjectUndo(go, "Recorrido de ejemplo");

            EditorSceneManager.MarkSceneDirty(env.gameObject.scene);
            Selection.activeGameObject = go;
            Debug.Log("[Sinapsis] Recorrido montado: base Vacío; la niebla luminosa empieza a mezclarse en Z = 50 y es completa en Z = 300.");
        }

        static GrayscaleEnvironment FindEnv()
        {
            var env = Object.FindAnyObjectByType<GrayscaleEnvironment>();
            if (env == null)
                EditorUtility.DisplayDialog("Sinapsis", "No hay ningún 'Entorno Niebla Gris' (GrayscaleEnvironment) en la escena abierta.", "OK");
            return env;
        }

        static AmbientProfile LoadOrCreate(string name, AmbientSettings settings)
        {
            var existing = AssetDatabase.LoadAssetAtPath<AmbientProfile>($"{Folder}/{name}.asset");
            return existing != null ? existing : CreateProfile(name, settings);
        }

        static AmbientProfile CreateProfile(string name, AmbientSettings settings)
        {
            EnsureFolder(Folder);
            var p = ScriptableObject.CreateInstance<AmbientProfile>();
            p.settings = settings;
            AssetDatabase.CreateAsset(p, AssetDatabase.GenerateUniqueAssetPath($"{Folder}/{name}.asset"));
            AssetDatabase.SaveAssets();
            return p;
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
