using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Sinapsis.EditorTools
{
    public static class InfiernoMenu
    {
        const string Folder = "Assets/Sinapsis/Infierno";
        const string MatFolder = "Assets/Sinapsis/Materials/Estructuras";

        [MenuItem("Sinapsis/Infierno/Añadir generador a la escena")]
        public static void AddToScene()
        {
            var existing = Object.FindAnyObjectByType<InfiernoGenerador>(FindObjectsInactive.Include);
            if (existing != null) { Selection.activeGameObject = existing.gameObject; return; }
            CreateAssets();

            var go = new GameObject("Infierno");
            Undo.RegisterCreatedObjectUndo(go, "Añadir infierno");
            var hell = go.AddComponent<InfiernoGenerador>();
            go.AddComponent<InfiernoViaje>();
            Setup(hell);
            hell.Regenerate();
            EditorSceneManager.MarkSceneDirty(go.scene);
            Selection.activeGameObject = go;
        }

        public static void Setup(InfiernoGenerador hell)
        {
            hell.psyches = FindAll<InfiernoPsique>(Folder + "/Psiques");
            hell.materials = FindAll<Material>(MatFolder);
            var cam = Object.FindObjectsByType<Camera>(FindObjectsInactive.Include).FirstOrDefault(c => c.name == "CamaraExterior");
            hell.anchor = cam != null ? cam.transform : null;
        }

        static T[] FindAll<T>(string folder) where T : Object =>
            !AssetDatabase.IsValidFolder(folder) ? new T[0]
            : AssetDatabase.FindAssets("t:" + typeof(T).Name, new[] { folder }).Select(AssetDatabase.GUIDToAssetPath).OrderBy(p => p)
                .Select(AssetDatabase.LoadAssetAtPath<T>).Where(a => a != null).ToArray();

        // ------------------------------------------------------------ Assets de partida

        /// <summary>Crea los bloques y psiques que falten. Los que ya existen no se tocan.</summary>
        [MenuItem("Sinapsis/Infierno/Crear los bloques y psiques que falten")]
        public static void CreateAssets()
        {
            var b = new Dictionary<InfiernoForma, InfiernoBloque>();
            foreach (InfiernoForma shape in System.Enum.GetValues(typeof(InfiernoForma)))
                b[shape] = Block(shape.ToString(), shape >= InfiernoForma.Cables ? InfiernoCara.Vientre : shape >= InfiernoForma.Casetones ? InfiernoCara.Cubierta : InfiernoCara.Fachada, shape);
            var top = Block("Liso_Cubierta", InfiernoCara.Cubierta, InfiernoForma.Liso);
            var bottom = Block("Liso_Vientre", InfiernoCara.Vientre, InfiernoForma.Liso);

            InfiernoPsique.BlockWeight W(InfiernoForma s, float w) => new InfiernoPsique.BlockWeight { block = b[s], weight = w };
            InfiernoPsique.BlockWeight Plain(InfiernoBloque k, float w) => new InfiernoPsique.BlockWeight { block = k, weight = w };
            InfiernoPsique.ArchetypeWeight A(InfiernoArquetipo a, float w) => new InfiernoPsique.ArchetypeWeight { archetype = a, weight = w };

            Psyche("Sin_Senal", p =>
            {
                p.label = "Sin señal"; p.code = "S00"; p.regionWeight = 1f;
                p.archetypes = new[] { A(InfiernoArquetipo.Torre, 2), A(InfiernoArquetipo.Monolito, 2), A(InfiernoArquetipo.Muro, 1), A(InfiernoArquetipo.Losas, 2), A(InfiernoArquetipo.Pila, 1), A(InfiernoArquetipo.Marco, 1), A(InfiernoArquetipo.Pozo, 1), A(InfiernoArquetipo.Zigurat, 1) };
                p.blocks = new[]
                {
                    W(InfiernoForma.Liso, 5), W(InfiernoForma.Ventanas, 1), W(InfiernoForma.Nicho, 1), W(InfiernoForma.Aletas, 1.5f), W(InfiernoForma.Cornisa, 1.5f), W(InfiernoForma.Tuberias, 0.6f), W(InfiernoForma.Contrafuerte, 1), W(InfiernoForma.Rendija, 1), W(InfiernoForma.Cajas, 0.5f), W(InfiernoForma.Escalera, 0.3f),
                    Plain(top, 12), W(InfiernoForma.Casetones, 3), W(InfiernoForma.Caseta, 1), W(InfiernoForma.Chimeneas, 0.5f), W(InfiernoForma.Mastil, 0.25f),
                    Plain(bottom, 10), W(InfiernoForma.Cables, 1), W(InfiernoForma.Pilotes, 1.5f), W(InfiernoForma.Escalones, 1),
                };
            });
            // Ansiedad: estrecho, alto, apretado, nada se repite igual, cables por todas partes.
            Psyche("Sujeto_04_Ansiedad", p =>
            {
                p.label = "Sujeto 04 - Ansiedad leve"; p.code = "S04"; p.regionWeight = 1f;
                p.density = 1.5f; p.widthScale = 0.65f; p.heightScale = 1.1f; p.repetition = 0.55f; p.decay = 0.2f; p.bridgeChance = 0.45f; p.cableChance = 0.7f;
                p.archetypes = new[] { A(InfiernoArquetipo.Torre, 3), A(InfiernoArquetipo.Pila, 3), A(InfiernoArquetipo.Pozo, 2), A(InfiernoArquetipo.Monolito, 1), A(InfiernoArquetipo.Losas, 1) };
                p.blocks = new[]
                {
                    W(InfiernoForma.Liso, 2), W(InfiernoForma.Rendija, 3), W(InfiernoForma.Aletas, 2), W(InfiernoForma.Tuberias, 2), W(InfiernoForma.Cajas, 2), W(InfiernoForma.Escalera, 1), W(InfiernoForma.Nicho, 1),
                    Plain(top, 6), W(InfiernoForma.Caseta, 2), W(InfiernoForma.Chimeneas, 1.5f), W(InfiernoForma.Mastil, 1),
                    Plain(bottom, 4), W(InfiernoForma.Cables, 4), W(InfiernoForma.Pilotes, 2),
                };
            });
            // Insomnio: muros enormes e intactos, la misma ventana una y otra vez.
            Psyche("Sujeto_12_Insomnio", p =>
            {
                p.label = "Sujeto 12 - Privación de sueño"; p.code = "S12"; p.regionWeight = 1f;
                p.density = 0.8f; p.widthScale = 1.35f; p.heightScale = 0.95f; p.repetition = 0.995f; p.decay = 0f; p.bridgeChance = 0.15f; p.cableChance = 0.05f;
                p.archetypes = new[] { A(InfiernoArquetipo.Muro, 4), A(InfiernoArquetipo.Marco, 2), A(InfiernoArquetipo.Monolito, 2), A(InfiernoArquetipo.Zigurat, 1), A(InfiernoArquetipo.Torre, 1) };
                p.blocks = new[]
                {
                    W(InfiernoForma.Liso, 1), W(InfiernoForma.Ventanas, 4), W(InfiernoForma.Nicho, 2), W(InfiernoForma.Cornisa, 2), W(InfiernoForma.Aletas, 1),
                    Plain(top, 1), W(InfiernoForma.Casetones, 1),
                    Plain(bottom, 1),
                };
            });
            AssetDatabase.SaveAssets();
        }

        static InfiernoBloque Block(string name, InfiernoCara face, InfiernoForma shape) =>
            GetOrCreate<InfiernoBloque>($"{Folder}/Bloques/{face}_{name.Replace("_" + face, "")}.asset", b => { b.face = face; b.shape = shape; });

        static void Psyche(string name, System.Action<InfiernoPsique> setup) => GetOrCreate($"{Folder}/Psiques/{name}.asset", setup);

        static T GetOrCreate<T>(string path, System.Action<T> setup) where T : ScriptableObject
        {
            var asset = AssetDatabase.LoadAssetAtPath<T>(path);
            if (asset != null) return asset;
            EnsureFolder(Path.GetDirectoryName(path).Replace('\\', '/'));
            asset = ScriptableObject.CreateInstance<T>();
            setup(asset);
            AssetDatabase.CreateAsset(asset, path);
            return asset;
        }

        static void EnsureFolder(string path)
        {
            if (AssetDatabase.IsValidFolder(path)) return;
            var parent = Path.GetDirectoryName(path).Replace('\\', '/');
            EnsureFolder(parent);
            AssetDatabase.CreateFolder(parent, Path.GetFileName(path));
        }
    }

    [CustomEditor(typeof(InfiernoGenerador))]
    public class InfiernoGeneradorEditor : Editor
    {
        public override void OnInspectorGUI()
        {
            DrawDefaultInspector();
            var hell = (InfiernoGenerador)target;
            EditorGUILayout.Space();
            using (new EditorGUILayout.HorizontalScope())
            {
                if (GUILayout.Button(hell.IsGenerated ? "Actualizar" : "Vista previa")) hell.Regenerate();
                if (GUILayout.Button("Otra semilla"))
                {
                    Undo.RecordObject(hell, "Otra semilla");
                    hell.seed = Random.Range(1, 1000000);
                    EditorUtility.SetDirty(hell);
                    hell.Regenerate();
                }
                using (new EditorGUI.DisabledScope(!hell.IsGenerated))
                    if (GUILayout.Button("Quitar")) hell.Clear();
            }
            if (hell.IsGenerated) EditorGUILayout.HelpBox(hell.Stats(), MessageType.None);
            else if (!Application.isPlaying) EditorGUILayout.HelpBox("En Play se genera solo. La vista previa no se guarda en la escena y desaparece al recompilar.", MessageType.None);
        }
    }

    [CustomEditor(typeof(InfiernoViaje))]
    public class InfiernoViajeEditor : Editor
    {
        public override bool RequiresConstantRepaint() => Application.isPlaying && ((InfiernoViaje)target).Travelling;

        public override void OnInspectorGUI()
        {
            DrawDefaultInspector();
            var trip = (InfiernoViaje)target;
            using (new EditorGUI.DisabledScope(!Application.isPlaying))
            using (new EditorGUILayout.HorizontalScope())
            {
                if (GUILayout.Button("Viajar al destino")) trip.GoTo(new Unity.Mathematics.double3(trip.destination));
                if (GUILayout.Button("Parar")) trip.Stop();
            }
            if (trip.Travelling) EditorGUILayout.HelpBox($"Faltan {trip.Remaining:0} m a {trip.CurrentSpeed:0.0} m/s", MessageType.None);
        }
    }
}
