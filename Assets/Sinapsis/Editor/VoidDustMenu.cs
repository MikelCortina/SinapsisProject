using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Sinapsis.EditorTools
{
    /// <summary>
    /// Motas de polvo flotando alrededor de la cámara: lo único con paralaje en el vacío,
    /// para que se note que te mueves sin romper la sensación de vacío.
    /// El emisor va como hijo de la cámara, pero las partículas viven en espacio mundo:
    /// al avanzar las dejas atrás.
    /// </summary>
    public static class VoidDustMenu
    {
        const string Root = "Assets/Sinapsis";
        const string ObjectName = "Polvo flotante";

        [MenuItem("Sinapsis/Añadir polvo flotante a la cámara")]
        public static void AddToMainCamera()
        {
            var cam = Camera.main != null ? Camera.main : Object.FindAnyObjectByType<Camera>();
            if (cam == null)
            {
                EditorUtility.DisplayDialog("Sinapsis", "No hay ninguna cámara en la escena.", "OK");
                return;
            }
            var existing = cam.transform.Find(ObjectName);
            if (existing != null)
            {
                Selection.activeGameObject = existing.gameObject;
                Debug.Log("[Sinapsis] La cámara ya tiene polvo flotante; lo he seleccionado.");
                return;
            }
            var go = Create(cam.transform);
            Undo.RegisterCreatedObjectUndo(go, "Añadir polvo flotante");
            EditorSceneManager.MarkSceneDirty(go.scene);
            Selection.activeGameObject = go;
        }

        public static GameObject Create(Transform camera)
        {
            var go = new GameObject(ObjectName);
            go.transform.SetParent(camera, false);
            go.transform.localPosition = new Vector3(0f, 0f, 6f); // un poco por delante: se ve más polvo del que queda detrás

            var ps = go.AddComponent<ParticleSystem>();
            ps.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);

            var main = ps.main;
            main.loop = true;
            main.prewarm = true;
            main.playOnAwake = true;
            main.duration = 10f;
            main.startLifetime = new ParticleSystem.MinMaxCurve(10f, 18f);
            main.startSpeed = new ParticleSystem.MinMaxCurve(0f, 0.05f);
            main.startSize = new ParticleSystem.MinMaxCurve(0.015f, 0.06f);
            main.startColor = new ParticleSystem.MinMaxGradient(new Color(0.55f, 0.55f, 0.55f, 1f), new Color(0.9f, 0.9f, 0.9f, 1f));
            main.simulationSpace = ParticleSystemSimulationSpace.World;
            main.maxParticles = 600;
            main.gravityModifier = 0f;

            var emission = ps.emission;
            emission.rateOverTime = 30f; // ~400 vivas
            emission.rateOverDistance = 4f; // al moverse se repone el polvo delante

            var shape = ps.shape;
            shape.shapeType = ParticleSystemShapeType.Box;
            shape.scale = new Vector3(28f, 14f, 28f);

            // Deriva lenta y caótica, como polvo en aire quieto.
            var noise = ps.noise;
            noise.enabled = true;
            noise.strength = 0.08f;
            noise.frequency = 0.15f;
            noise.scrollSpeed = 0.05f;
            noise.damping = true;
            noise.quality = ParticleSystemNoiseQuality.Medium;

            // Aparecen y desaparecen suavemente (nunca "pop").
            var col = ps.colorOverLifetime;
            col.enabled = true;
            var grad = new Gradient();
            grad.SetKeys(
                new[] { new GradientColorKey(Color.white, 0f), new GradientColorKey(Color.white, 1f) },
                new[] { new GradientAlphaKey(0f, 0f), new GradientAlphaKey(0.7f, 0.2f), new GradientAlphaKey(0.7f, 0.8f), new GradientAlphaKey(0f, 1f) });
            col.color = grad;

            var renderer = go.GetComponent<ParticleSystemRenderer>();
            renderer.renderMode = ParticleSystemRenderMode.Billboard;
            renderer.sharedMaterial = GetOrCreateMaterial();
            renderer.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            renderer.receiveShadows = false;
            renderer.minParticleSize = 0f;
            renderer.maxParticleSize = 0.02f; // las de muy cerca no tapan la pantalla

            ps.Play();
            return go;
        }

        static Material GetOrCreateMaterial()
        {
            string matPath = Root + "/Materials/Polvo_Mota.mat";
            var mat = AssetDatabase.LoadAssetAtPath<Material>(matPath);
            if (mat != null) return mat;

            EnsureFolder(Root + "/Materials");
            var shader = Shader.Find("Universal Render Pipeline/Particles/Unlit");
            mat = new Material(shader) { name = "Polvo_Mota" };

            // Transparente, mezcla aditiva suave: brillan un poco contra el negro.
            mat.SetFloat("_Surface", 1f);
            mat.SetFloat("_Blend", 2f); // Additive
            mat.SetFloat("_SrcBlend", (float)UnityEngine.Rendering.BlendMode.SrcAlpha);
            mat.SetFloat("_DstBlend", (float)UnityEngine.Rendering.BlendMode.One);
            mat.SetFloat("_ZWrite", 0f);
            mat.EnableKeyword("_SURFACE_TYPE_TRANSPARENT");
            mat.SetOverrideTag("RenderType", "Transparent");
            mat.renderQueue = (int)UnityEngine.Rendering.RenderQueue.Transparent;
            mat.SetColor("_BaseColor", new Color(1f, 1f, 1f, 1f));
            mat.SetTexture("_BaseMap", GetOrCreateMoteTexture());

            AssetDatabase.CreateAsset(mat, matPath);
            return mat;
        }

        static Texture2D GetOrCreateMoteTexture()
        {
            string texPath = Root + "/Textures/Mota.png";
            var tex = AssetDatabase.LoadAssetAtPath<Texture2D>(texPath);
            if (tex != null) return tex;

            EnsureFolder(Root + "/Textures");
            const int size = 64;
            var t = new Texture2D(size, size, TextureFormat.RGBA32, false);
            for (int y = 0; y < size; y++)
            for (int x = 0; x < size; x++)
            {
                float dx = (x + 0.5f) / size * 2f - 1f;
                float dy = (y + 0.5f) / size * 2f - 1f;
                float r = Mathf.Sqrt(dx * dx + dy * dy);
                float a = Mathf.Clamp01(1f - r);
                a = a * a * (3f - 2f * a); // borde suave
                t.SetPixel(x, y, new Color(1f, 1f, 1f, a));
            }
            t.Apply();
            File.WriteAllBytes(texPath, t.EncodeToPNG());
            Object.DestroyImmediate(t);
            AssetDatabase.ImportAsset(texPath);

            var importer = (TextureImporter)AssetImporter.GetAtPath(texPath);
            importer.alphaIsTransparency = true;
            importer.wrapMode = TextureWrapMode.Clamp;
            importer.mipmapEnabled = true;
            importer.SaveAndReimport();
            return AssetDatabase.LoadAssetAtPath<Texture2D>(texPath);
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
