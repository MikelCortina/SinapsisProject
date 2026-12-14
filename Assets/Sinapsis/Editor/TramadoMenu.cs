using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering.Universal;

namespace Sinapsis.EditorTools
{
    /// <summary>Activa o desactiva el tramado a pantalla completa (<see cref="TramadoPantalla"/>) en los renderers del proyecto.</summary>
    public static class TramadoMenu
    {
        const string Menu1 = "Sinapsis/Imagen/Tramado a pantalla completa", Menu2 = "Sinapsis/Imagen/Ajustar tramado (seleccionar material)";
        const string ShaderName = "Hidden/Sinapsis/Tramado Pantalla", MatPath = "Assets/Sinapsis/Materials/Tramado.mat";

        static IEnumerable<UniversalRendererData> Renderers() =>
            AssetDatabase.FindAssets("t:UniversalRendererData", new[] { "Assets" })
                .Select(g => AssetDatabase.LoadAssetAtPath<UniversalRendererData>(AssetDatabase.GUIDToAssetPath(g))).Where(d => d != null);

        static bool Activo() => Renderers().Any(d => d.rendererFeatures.Any(f => f is TramadoPantalla && f.isActive));

        [MenuItem(Menu1)]
        static void Alternar()
        {
            bool on = !Activo();
            Poner(on);
            Debug.Log("[Sinapsis] Tramado a pantalla completa " + (on ? "activado (se ve en la vista Game)." : "desactivado."));
        }

        [MenuItem(Menu1, true)]
        static bool AlternarValidar() { Menu.SetChecked(Menu1, Activo()); return true; }

        [MenuItem(Menu2)]
        static void Ajustar() { Selection.activeObject = Material_(); EditorGUIUtility.PingObject(Selection.activeObject); }

        static Material Material_()
        {
            var mat = AssetDatabase.LoadAssetAtPath<Material>(MatPath);
            if (mat != null) return mat;
            var shader = Shader.Find(ShaderName);
            if (shader == null) { Debug.LogError($"[Sinapsis] No se encuentra el shader '{ShaderName}'."); return null; }
            mat = new Material(shader) { name = "Tramado" };
            AssetDatabase.CreateAsset(mat, MatPath);
            return mat;
        }

        public static void Poner(bool on)
        {
            var mat = Material_();
            if (mat == null) return;
            foreach (var data in Renderers())
            {
                var f = data.rendererFeatures.OfType<TramadoPantalla>().FirstOrDefault();
                if (f == null)
                {
                    if (!on) continue;
                    f = ScriptableObject.CreateInstance<TramadoPantalla>();
                    f.name = "Sinapsis Tramado";
                    f.hideFlags |= HideFlags.HideInHierarchy;
                    AssetDatabase.AddObjectToAsset(f, data);
                    data.rendererFeatures.Add(f);
                    SincronizarMapa(data);
                }
                f.injectionPoint = FullScreenPassRendererFeature.InjectionPoint.AfterRenderingPostProcessing;
                f.fetchColorBuffer = true;
                f.requirements = ScriptableRenderPassInput.None;
                f.passMaterial = mat;
                f.passIndex = 0;
                f.SetActive(on);
                data.SetDirty();
                EditorUtility.SetDirty(f);
                EditorUtility.SetDirty(data);
            }
            AssetDatabase.SaveAssets();
        }

        // URP guarda una lista paralela con el localId de cada feature; si no cuadra, la pierde al recargar.
        static void SincronizarMapa(ScriptableRendererData data)
        {
            var campo = typeof(ScriptableRendererData).GetField("m_RendererFeatureMap", BindingFlags.Instance | BindingFlags.NonPublic);
            if (campo?.GetValue(data) is not List<long> mapa) return;
            mapa.Clear();
            foreach (var f in data.rendererFeatures)
            {
                long id = 0;
                if (f != null) AssetDatabase.TryGetGUIDAndLocalFileIdentifier(f, out _, out id);
                mapa.Add(id);
            }
        }
    }
}
