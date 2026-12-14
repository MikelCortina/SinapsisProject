using System.Collections.Generic;
using UnityEditor;
using UnityEngine;

namespace Sinapsis.EditorTools
{
    /// <summary>
    /// Sinapsis > Cápsula > Óxido: cantidad de óxido de toda la cápsula a la vez o material por material.
    /// Solo cambia la propiedad _Oxido de los materiales (0 limpio, 0.5 como salió de las texturas, 1 comido). Se puede deshacer.
    /// </summary>
    public class OxidoVentana : EditorWindow
    {
        const string Carpeta = "Assets/Sinapsis/Materials/Capsula";
        static readonly int Oxido = Shader.PropertyToID("_Oxido"), Mapa = Shader.PropertyToID("_OxidoMap");
        readonly List<Material> mats = new List<Material>();
        Vector2 scroll;

        [MenuItem("Sinapsis/Cápsula/Óxido...", priority = 60)]
        static void Abrir() => GetWindow<OxidoVentana>("Óxido");

        void OnEnable() => Buscar();
        void OnFocus() => Buscar();

        void Buscar()
        {
            mats.Clear();
            foreach (var g in AssetDatabase.FindAssets("t:Material", new[] { Carpeta }))
            {
                var m = AssetDatabase.LoadAssetAtPath<Material>(AssetDatabase.GUIDToAssetPath(g));
                if (m != null && m.HasProperty(Mapa) && m.GetTexture(Mapa) != null) mats.Add(m);
            }
            mats.Sort((a, b) => string.CompareOrdinal(a.name, b.name));
        }

        void OnGUI()
        {
            mats.RemoveAll(m => m == null);
            if (mats.Count == 0) { EditorGUILayout.HelpBox("No hay materiales con capa de óxido en " + Carpeta, MessageType.Info); return; }
            EditorGUILayout.LabelField("0 = limpio     0.5 = normal     1 = comido", EditorStyles.miniLabel);

            float v = mats[0].GetFloat(Oxido);
            EditorGUI.showMixedValue = mats.Exists(m => !Mathf.Approximately(m.GetFloat(Oxido), v));
            EditorGUI.BeginChangeCheck();
            v = EditorGUILayout.Slider("Toda la cápsula", v, 0, 1);
            if (EditorGUI.EndChangeCheck()) Poner(mats, v);
            EditorGUI.showMixedValue = false;
            if (GUILayout.Button("Volver al normal (0.5)")) Poner(mats, 0.5f);

            EditorGUILayout.Space();
            scroll = EditorGUILayout.BeginScrollView(scroll);
            foreach (var m in mats)
            {
                EditorGUI.BeginChangeCheck();
                float x = EditorGUILayout.Slider(new GUIContent(m.name.Replace('_', ' ')), m.GetFloat(Oxido), 0, 1);
                if (EditorGUI.EndChangeCheck()) Poner(new List<Material> { m }, x);
            }
            EditorGUILayout.EndScrollView();
        }

        public static void Poner(List<Material> lista, float v)
        {
            Undo.RecordObjects(lista.ToArray(), "Cambiar óxido");
            foreach (var m in lista) { m.SetFloat(Oxido, v); EditorUtility.SetDirty(m); }
            SceneView.RepaintAll();
        }
    }
}
