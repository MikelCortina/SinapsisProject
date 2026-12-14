using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering.Universal;

namespace Sinapsis.EditorTools
{
    public static class GlareBloomMenu
    {
        /// <summary>
        /// Añade Bloom al Volume de escala de grises: el resplandor de la franja se derrama por encima
        /// de los bordes de las siluetas y se come cables y aristas finas.
        /// </summary>
        [MenuItem("Sinapsis/Añadir resplandor (Bloom)")]
        public static void AddBloom()
        {
            var env = Object.FindAnyObjectByType<GrayscaleEnvironment>();
            var profile = env != null && env.grayscaleVolume != null ? env.grayscaleVolume.sharedProfile : null;
            if (profile == null)
            {
                EditorUtility.DisplayDialog("Sinapsis", "No encuentro el Volume de escala de grises del Entorno Niebla Gris (campo Grayscale Volume).", "OK");
                return;
            }

            if (profile.TryGet(out Bloom existing))
            {
                Selection.activeObject = env.grayscaleVolume.gameObject;
                Debug.Log("[Sinapsis] El Volume ya tiene Bloom; lo he seleccionado para que lo ajustes.");
                return;
            }

            Undo.RecordObject(profile, "Añadir Bloom");
            var bloom = profile.Add<Bloom>(true);
            bloom.threshold.Override(0.75f);   // solo la franja y lo más claro de la niebla
            bloom.intensity.Override(1.2f);
            bloom.scatter.Override(0.85f);     // halo amplio, que invade las siluetas
            bloom.tint.Override(Color.white);  // siempre gris
            bloom.highQualityFiltering.Override(true);
            if (AssetDatabase.Contains(profile)) AssetDatabase.AddObjectToAsset(bloom, profile);
            EditorUtility.SetDirty(profile);
            AssetDatabase.SaveAssets();

            Selection.activeObject = env.grayscaleVolume.gameObject;
            EditorSceneManager.MarkSceneDirty(env.gameObject.scene);
            Debug.Log("[Sinapsis] Bloom añadido al Volume de escala de grises.");
        }
    }
}
