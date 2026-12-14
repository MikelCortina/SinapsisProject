using System.Collections.Generic;
using UnityEditor;
using UnityEngine;

namespace Sinapsis.EditorTools
{
    /// <summary>
    /// Inspector de Entorno Niebla Gris: atenúa los campos que en ese momento no tienen efecto
    /// (por haber un perfil asignado, por el modo de niebla o por el tipo de niebla).
    /// </summary>
    [CustomEditor(typeof(GrayscaleEnvironment))]
    public class GrayscaleEnvironmentEditor : Editor
    {
        // Campos que, con perfil base, salen del perfil y no del componente.
        static readonly HashSet<string> ProfileDriven = new HashSet<string>
        {
            "fogGray", "fogDensity", "fogStart", "fogEnd", "fogMaxOpacity",
            "silhouetteAmount", "silhouetteTone", "silhouetteLift", "silhouetteStart", "silhouetteEnd",
            "haloInFront", "glowOcclusion", "ambientGray", "fogMatchesSkyHorizon",
            "glareAmount", "glareWidth", "glareStart", "glareEnd",
        };

        static readonly HashSet<string> SkyFogOnly = new HashSet<string>
        {
            "silhouetteAmount", "silhouetteTone", "silhouetteLift", "silhouetteStart", "silhouetteEnd",
            "haloInFront", "glowOcclusion", "fogMaxOpacity",
            "glareAmount", "glareWidth", "glareStart", "glareEnd",
        };

        public override void OnInspectorGUI()
        {
            serializedObject.Update();
            var env = (GrayscaleEnvironment)target;
            bool hasProfile = env.baseProfile != null;
            bool linear = env.fogMode == FogMode.Linear;
            bool skyFog = env.fogColorSource == GrayscaleEnvironment.FogColorSource.Cielo;

            if (hasProfile)
                EditorGUILayout.HelpBox(
                    $"El ambiente sale del perfil '{env.baseProfile.name}' (y de las Zonas de ambiente). " +
                    "Los campos atenuados se ignoran: edítalos en el perfil. Fog Mode y Fog Color Source sí se usan siempre.",
                    MessageType.Info);

            var it = serializedObject.GetIterator();
            bool enter = true;
            while (it.NextVisible(enter))
            {
                enter = false;
                string n = it.name;
                bool active = true;
                string why = null;

                if (n == "m_Script") active = false;
                else if (hasProfile && ProfileDriven.Contains(n)) { active = false; why = "lo controla el perfil"; }
                else if (n == "fogDensity" && linear) { active = false; why = "solo en modo Exponential"; }
                else if ((n == "fogStart" || n == "fogEnd") && !linear) { active = false; why = "solo en modo Linear"; }
                else if (!skyFog && SkyFogOnly.Contains(n)) { active = false; why = "solo con niebla de Cielo"; }
                else if (n == "fogMatchesSkyHorizon" && skyFog) { active = false; why = "solo con niebla GrisPlano"; }

                using (new EditorGUI.DisabledScope(!active))
                {
                    var label = new GUIContent(it.displayName, why != null ? $"(Sin efecto ahora: {why}) {it.tooltip}" : it.tooltip);
                    EditorGUILayout.PropertyField(it, label, true);
                }

                if (n == "baseProfile" && hasProfile)
                {
                    using (new EditorGUILayout.HorizontalScope())
                    {
                        GUILayout.FlexibleSpace();
                        if (GUILayout.Button("Seleccionar perfil", GUILayout.Width(140))) Selection.activeObject = env.baseProfile;
                    }
                }
            }

            serializedObject.ApplyModifiedProperties();
        }
    }

    /// <summary>
    /// Inspector de Perfil de ambiente: muestra solo los campos de niebla que valen para el modo
    /// de niebla de la escena abierta, y avisa si el perfil no se está usando.
    /// </summary>
    [CustomEditor(typeof(AmbientProfile))]
    public class AmbientProfileEditor : Editor
    {
        static readonly HashSet<string> SkyFogOnly = new HashSet<string>
        {
            "silhouetteAmount", "silhouetteTone", "silhouetteLift", "silhouetteStart", "silhouetteEnd",
            "haloInFront", "glowOcclusion", "fogMaxOpacity",
            "glareAmount", "glareWidth", "glareStart", "glareEnd",
        };

        public override void OnInspectorGUI()
        {
            serializedObject.Update();
            var profile = (AmbientProfile)target;
            var env = Object.FindAnyObjectByType<GrayscaleEnvironment>();

            FogMode mode = env != null ? env.fogMode : FogMode.ExponentialSquared;
            bool linear = mode == FogMode.Linear;
            bool skyFog = env == null || env.fogColorSource == GrayscaleEnvironment.FogColorSource.Cielo;

            if (env == null)
            {
                EditorGUILayout.HelpBox("No hay ningún Entorno Niebla Gris en la escena abierta: se muestran los campos para niebla exponencial.", MessageType.None);
            }
            else
            {
                string modeName = linear ? "Linear (usa Fog Start / Fog End)" : $"{mode} (usa Fog Density)";
                EditorGUILayout.HelpBox($"Modo de niebla de la escena: {modeName}. Se cambia en Entorno Niebla Gris → Fog Mode.", MessageType.Info);

                bool used = env.baseProfile == profile;
                if (!used)
                    foreach (var z in AmbientZone.All)
                        if (z != null && z.profile == profile) { used = true; break; }
                if (!used)
                    EditorGUILayout.HelpBox("Este perfil no lo usa ni el Entorno Niebla Gris (Base Profile) ni ninguna zona de la escena abierta: sus cambios no se verán.", MessageType.Warning);

                if (!skyFog)
                    EditorGUILayout.HelpBox("La escena usa niebla GrisPlano: siluetas, luz del horizonte y Fog Max Opacity no tienen efecto.", MessageType.None);
            }

            var settings = serializedObject.FindProperty("settings");
            var it = settings.Copy();
            var end = settings.GetEndProperty();
            bool enter = true;
            while (it.NextVisible(enter) && !SerializedProperty.EqualContents(it, end))
            {
                enter = false;
                string n = it.name;
                if (n == "fogDensity" && linear) continue;
                if ((n == "fogStart" || n == "fogEnd") && !linear) continue;

                using (new EditorGUI.DisabledScope(!skyFog && SkyFogOnly.Contains(n)))
                    EditorGUILayout.PropertyField(it, true);
            }

            serializedObject.ApplyModifiedProperties();
        }
    }
}
