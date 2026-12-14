using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Sinapsis.EditorTools
{
    public static class MegastructureMenu
    {
        const string MatFolder = "Assets/Sinapsis/Materials/Estructuras";

        [MenuItem("Sinapsis/Estructuras/Generar megaestructuras de prueba")]
        public static void CreateField()
        {
            var go = new GameObject("Megaestructuras (prueba)");
            Undo.RegisterCreatedObjectUndo(go, "Generar megaestructuras");
            var field = go.AddComponent<MegastructureField>();
            field.seed = Random.Range(1, 100000);
            field.materials = new[]
            {
                GetOrCreateMat("Hormigon_Oscuro", 0.18f),
                GetOrCreateMat("Hormigon_Medio", 0.32f),
                GetOrCreateMat("Hormigon_Claro", 0.5f),
            };
            field.Generate();

            // Las estructuras llegan a ~2 km: la cámara tiene que dibujar hasta ahí.
            var cam = Camera.main;
            if (cam != null && cam.farClipPlane < 5000f)
            {
                Undo.RecordObject(cam, "Distancia de dibujo");
                cam.farClipPlane = 5000f;
                Debug.Log("[Sinapsis] Main Camera → Far subido a 5000 m para ver las megaestructuras lejanas.");
            }

            EditorSceneManager.MarkSceneDirty(go.scene);
            Selection.activeGameObject = go;
        }

        [MenuItem("Sinapsis/Estructuras/Regenerar con otra semilla")]
        public static void Regenerate()
        {
            var field = Selection.activeGameObject != null ? Selection.activeGameObject.GetComponentInParent<MegastructureField>() : null;
            if (field == null) field = Object.FindAnyObjectByType<MegastructureField>();
            if (field == null)
            {
                EditorUtility.DisplayDialog("Sinapsis", "No hay ningún campo de megaestructuras en la escena.", "OK");
                return;
            }
            Undo.RegisterFullObjectHierarchyUndo(field.gameObject, "Regenerar megaestructuras");
            field.seed = Random.Range(1, 100000);
            field.Generate();
            EditorSceneManager.MarkSceneDirty(field.gameObject.scene);
        }

        static Material GetOrCreateMat(string name, float gray)
        {
            string path = $"{MatFolder}/{name}.mat";
            var m = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (m != null) return m;
            EnsureFolder(MatFolder);
            m = new Material(Shader.Find("Universal Render Pipeline/Lit")) { name = name };
            m.SetColor("_BaseColor", new Color(gray, gray, gray, 1f));
            m.SetFloat("_Smoothness", 0.05f);
            m.SetFloat("_Metallic", 0f);
            AssetDatabase.CreateAsset(m, path);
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

    [CustomEditor(typeof(MegastructureField))]
    public class MegastructureFieldEditor : Editor
    {
        public override void OnInspectorGUI()
        {
            DrawDefaultInspector();
            var field = (MegastructureField)target;
            EditorGUILayout.Space();
            using (new EditorGUILayout.HorizontalScope())
            {
                if (GUILayout.Button("Generar"))
                {
                    Undo.RegisterFullObjectHierarchyUndo(field.gameObject, "Generar megaestructuras");
                    field.Generate();
                    EditorSceneManager.MarkSceneDirty(field.gameObject.scene);
                }
                if (GUILayout.Button("Otra semilla"))
                {
                    Undo.RegisterFullObjectHierarchyUndo(field.gameObject, "Regenerar megaestructuras");
                    field.seed = Random.Range(1, 100000);
                    field.Generate();
                    EditorSceneManager.MarkSceneDirty(field.gameObject.scene);
                }
                if (GUILayout.Button("Borrar"))
                {
                    Undo.RegisterFullObjectHierarchyUndo(field.gameObject, "Borrar megaestructuras");
                    field.Clear();
                    EditorSceneManager.MarkSceneDirty(field.gameObject.scene);
                }
            }
        }
    }
}
