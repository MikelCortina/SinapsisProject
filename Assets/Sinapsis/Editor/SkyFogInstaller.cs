using System.Collections.Generic;
using System.IO;
using System.Reflection;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering.Universal;

namespace Sinapsis.EditorTools
{
    /// <summary>
    /// Añade a los renderers URP del proyecto la pasada "Sinapsis Niebla Cielo"
    /// (Full Screen Pass antes de los transparentes) que hace la niebla con el gris del cielo.
    /// </summary>
    public static class SkyFogInstaller
    {
        const string ShaderName = "Hidden/Sinapsis/Niebla Cielo";
        const string FeatureName = "Sinapsis Niebla Cielo";
        const string MatPath = "Assets/Sinapsis/Materials/NieblaCielo.mat";

        [MenuItem("Sinapsis/Instalar niebla de cielo en el renderer")]
        public static void InstallMenu()
        {
            int added = Install();
            Debug.Log(added > 0
                ? $"[Sinapsis] Niebla de cielo añadida a {added} renderer(s)."
                : "[Sinapsis] La niebla de cielo ya estaba instalada en todos los renderers.");
        }

        /// <summary>Devuelve cuántos renderers se han modificado.</summary>
        public static int Install()
        {
            var shader = Shader.Find(ShaderName);
            if (shader == null)
            {
                Debug.LogError($"[Sinapsis] No se encuentra el shader '{ShaderName}'.");
                return 0;
            }

            var mat = AssetDatabase.LoadAssetAtPath<Material>(MatPath);
            if (mat == null)
            {
                EnsureFolder(Path.GetDirectoryName(MatPath).Replace('\\', '/'));
                mat = new Material(shader) { name = "NieblaCielo" };
                AssetDatabase.CreateAsset(mat, MatPath);
            }

            int added = 0;
            foreach (var guid in AssetDatabase.FindAssets("t:UniversalRendererData"))
            {
                var path = AssetDatabase.GUIDToAssetPath(guid);
                if (!path.StartsWith("Assets/")) continue;
                var data = AssetDatabase.LoadAssetAtPath<UniversalRendererData>(path);
                if (data == null || HasFeature(data)) continue;

                var feature = ScriptableObject.CreateInstance<FullScreenPassRendererFeature>();
                feature.name = FeatureName;
                feature.hideFlags |= HideFlags.HideInHierarchy;
                feature.injectionPoint = FullScreenPassRendererFeature.InjectionPoint.BeforeRenderingTransparents;
                feature.fetchColorBuffer = true;
                feature.requirements = ScriptableRenderPassInput.Depth;
                feature.passMaterial = mat;
                feature.passIndex = 0;

                Undo.RegisterCompleteObjectUndo(data, "Instalar niebla de cielo");
                AssetDatabase.AddObjectToAsset(feature, data);
                data.rendererFeatures.Add(feature);
                SyncFeatureMap(data);
                data.SetDirty();
                EditorUtility.SetDirty(data);
                added++;
            }

            AssetDatabase.SaveAssets();
            return added;
        }

        static bool HasFeature(ScriptableRendererData data)
        {
            foreach (var f in data.rendererFeatures)
                if (f is FullScreenPassRendererFeature fs && fs.passMaterial != null && fs.passMaterial.shader != null
                    && fs.passMaterial.shader.name == ShaderName)
                    return true;
            return false;
        }

        // URP guarda una lista paralela con el localId de cada feature; si no cuadra, la pierde al recargar.
        static void SyncFeatureMap(ScriptableRendererData data)
        {
            var field = typeof(ScriptableRendererData).GetField("m_RendererFeatureMap", BindingFlags.Instance | BindingFlags.NonPublic);
            if (field?.GetValue(data) is not List<long> map) return;
            map.Clear();
            foreach (var f in data.rendererFeatures)
            {
                long id = 0;
                if (f != null) AssetDatabase.TryGetGUIDAndLocalFileIdentifier(f, out _, out id);
                map.Add(id);
            }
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
