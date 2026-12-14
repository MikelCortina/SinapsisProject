using UnityEditor;
using UnityEngine;

namespace Sinapsis.EditorTools
{
    [CustomEditor(typeof(DecalesBorde)), CanEditMultipleObjects]
    class DecalesBordeInspector : Editor
    {
        [InitializeOnLoadMethod]
        static void Iniciar() => Undo.undoRedoPerformed += () =>
        {
            foreach (var d in FindObjectsByType<DecalesBorde>(FindObjectsInactive.Exclude)) d.Montar();
        };

        public override void OnInspectorGUI()
        {
            serializedObject.Update();
            EditorGUI.BeginChangeCheck();
            EditorGUILayout.PropertyField(serializedObject.FindProperty("ancho"));
            EditorGUILayout.PropertyField(serializedObject.FindProperty("largo"));
            EditorGUILayout.PropertyField(serializedObject.FindProperty("adaptar"));
            EditorGUILayout.PropertyField(serializedObject.FindProperty("origen"));
            if (EditorGUI.EndChangeCheck())
            {
                serializedObject.ApplyModifiedProperties();
                foreach (DecalesBorde d in targets) { Undo.RecordObject(d, "Ajustar decales de borde"); ConstructorDecalBorde.Rehacer(d); }
                serializedObject.Update();
            }
            if (targets.Length == 1)
            {
                var d = (DecalesBorde)target;
                EditorGUILayout.LabelField($"{d.bordes.Length} bordes, {d.Triangulos} triángulos", EditorStyles.miniLabel);
                if (GUILayout.Button("Editar qué bordes lo llevan")) BordesVentana.Editar(d);
            }
            EditorGUILayout.HelpBox("El color, la cantidad de desgaste y el brillo se cambian en el material, aquí debajo.", MessageType.None);
        }
    }
}
