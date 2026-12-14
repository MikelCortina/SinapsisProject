using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering.Universal;

namespace Sinapsis.EditorTools
{
    /// <summary>
    /// Cambia el SSAO (sombras de esquina que desaparecen en el borde de la pantalla) por oclusión ambiental horneada
    /// en lightmaps: estable, no depende de lo que se ve. La luz direccional y las luces en tiempo real no cambian;
    /// el AO oscurece la luz ambiental (la que ilumina el interior oscuro) en rincones y uniones.
    /// </summary>
    static class AOHorneadoMenu
    {
        const string LightingPath = "Assets/Sinapsis/Settings/NieblaGris_Lighting.lighting";

        /// Piezas que se mueven en juego: no se hornean (si no, su sombra se quedaría pegada en la pared).
        static readonly string[] Moviles =
            { "Volante", "Palanca", "Aguja", "Cuchilla", "Contador", "Numero", "Visor", "Jugador", "Player", "Polvo" };

        [MenuItem("Sinapsis/Iluminación/Hornear AO (quitar SSAO)")]
        static void Hornear()
        {
            if (EditorApplication.isPlayingOrWillChangePlaymode) { Debug.LogWarning("[Sinapsis] Sal de Play antes de hornear."); return; }
            // El horneado necesita la escena guardada.
            if (!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;
            var scene = EditorSceneManager.GetActiveScene();
            if (string.IsNullOrEmpty(scene.path)) { Debug.LogWarning("[Sinapsis] Guarda la escena antes de hornear."); return; }

            QuitarSSAO();
            AsegurarUVsLightmap();
            ConfigurarLighting();
            int n = MarcarEstaticos();

            EditorSceneManager.MarkSceneDirty(scene);
            EditorSceneManager.SaveScene(scene);
            Debug.Log($"[Sinapsis] SSAO quitado, {n} objetos marcados para GI. Horneando AO… (barra de progreso abajo a la derecha)");
            Lightmapping.bakeCompleted -= AlTerminar;
            Lightmapping.bakeCompleted += AlTerminar;
            Lightmapping.BakeAsync();
        }

        static void AlTerminar()
        {
            Lightmapping.bakeCompleted -= AlTerminar;
            var scene = EditorSceneManager.GetActiveScene();
            EditorSceneManager.SaveScene(scene);
            Debug.Log("[Sinapsis] AO horneado y escena guardada.");
        }

        [MenuItem("Sinapsis/Iluminación/Volver a poner SSAO")]
        static void VolverSSAO() => SetSSAO(true);

        static void QuitarSSAO() => SetSSAO(false);

        static void SetSSAO(bool activo)
        {
            foreach (var guid in AssetDatabase.FindAssets("t:UniversalRendererData", new[] { "Assets" }))
            {
                var data = AssetDatabase.LoadAssetAtPath<UniversalRendererData>(AssetDatabase.GUIDToAssetPath(guid));
                if (data == null) continue;
                foreach (var f in data.rendererFeatures.Where(f => f != null && f.GetType().Name == "ScreenSpaceAmbientOcclusion"))
                {
                    f.SetActive(activo);
                    EditorUtility.SetDirty(f);
                    EditorUtility.SetDirty(data);
                }
            }
            AssetDatabase.SaveAssets();
            Debug.Log($"[Sinapsis] SSAO {(activo ? "activado" : "desactivado")} en los renderers URP.");
        }

        static void AsegurarUVsLightmap()
        {
            foreach (var guid in AssetDatabase.FindAssets("t:Model", new[] { CapsulaImportPostprocessor.Folder.TrimEnd('/') }))
            {
                var path = AssetDatabase.GUIDToAssetPath(guid);
                if (AssetImporter.GetAtPath(path) is ModelImporter mi && !mi.generateSecondaryUV)
                {
                    mi.generateSecondaryUV = true;
                    mi.SaveAndReimport();
                }
            }
        }

        static void ConfigurarLighting()
        {
            if (!Lightmapping.TryGetLightingSettings(out var ls) || ls == null || string.IsNullOrEmpty(AssetDatabase.GetAssetPath(ls)))
            {
                ls = AssetDatabase.LoadAssetAtPath<LightingSettings>(LightingPath);
                if (ls == null)
                {
                    ls = new LightingSettings { name = "NieblaGris_Lighting" };
                    AssetDatabase.CreateAsset(ls, AssetDatabase.GenerateUniqueAssetPath(LightingPath));
                }
                Lightmapping.lightingSettings = ls;
            }

            ls.bakedGI = true;
            ls.realtimeGI = false;
            ls.lightmapper = LightingSettings.Lightmapper.ProgressiveGPU;
            ls.directionalityMode = LightmapsMode.NonDirectional;
            ls.lightmapResolution = 20f;   // téxeles por metro
            ls.lightmapPadding = 4;
            ls.lightmapMaxSize = 2048;
            ls.lightmapCompression = LightmapCompression.NormalQuality;
            ls.maxBounces = 2;
            ls.directSampleCount = 32;
            ls.indirectSampleCount = 256;
            ls.environmentSampleCount = 256;
            ls.filteringMode = LightingSettings.FilterMode.Auto;
            // Oclusión ambiental horneada
            ls.ao = true;
            ls.aoMaxDistance = 1.2f;       // metros: ancho de la sombra de rincón
            ls.aoExponentIndirect = 1f;    // fuerza sobre la luz ambiental
            ls.aoExponentDirect = 0f;      // no toca la luz directa
            EditorUtility.SetDirty(ls);
            AssetDatabase.SaveAssets();
        }

        static int MarcarEstaticos()
        {
            int n = 0;
            var capsula = GameObject.Find("Capsula");
            if (capsula == null) { Debug.LogWarning("[Sinapsis] No hay objeto 'Capsula' en la escena."); return 0; }
            foreach (var mr in capsula.GetComponentsInChildren<MeshRenderer>(true))
            {
                if (EsMovil(mr.transform, capsula.transform)) continue;
                var go = mr.gameObject;
                var flags = GameObjectUtility.GetStaticEditorFlags(go);
                if ((flags & StaticEditorFlags.ContributeGI) == 0)
                {
                    Undo.RecordObject(go, "Marcar para GI");
                    GameObjectUtility.SetStaticEditorFlags(go, flags | StaticEditorFlags.ContributeGI);
                }
                mr.receiveGI = ReceiveGI.Lightmaps;
                n++;
            }
            return n;
        }

        static bool EsMovil(Transform t, Transform raiz)
        {
            for (; t != null && t != raiz.parent; t = t.parent)
            {
                if (Moviles.Any(m => t.name.IndexOf(m, System.StringComparison.OrdinalIgnoreCase) >= 0)) return true;
                if (t.GetComponent<Rigidbody>() != null || t.GetComponent<Animator>() != null) return true;
            }
            return false;
        }
    }
}
