using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Sinapsis.EditorTools
{
    /// <summary>
    /// Instala en la escena abierta el visor VHS: añade <see cref="VisorVHS"/> al visor y crea la
    /// "CamaraExterior" delante de la cápsula (luego se puede mover a mano). No guarda la escena.
    /// "Recolocar todo" además vuelve a poner la cápsula, el jugador, el visor colgado del poste y la cámara.
    /// </summary>
    static class VisorMenu
    {
        const string ShaderPath = "Assets/Sinapsis/Shaders/VHSBlancoNegro.shader";

        [MenuItem("Sinapsis/Visor/Instalar visor VHS en la escena")]
        static void InstallMenu() => Install(false);

        [MenuItem("Sinapsis/Cápsula/Recolocar todo (cápsula, jugador, visor y cámara)")]
        static void RelocateAll()
        {
            var capsule = CapsulaMenu.PlaceCapsuleAndPlayer();
            if (capsule == null) return;

            // El visor, colgado del brazo de la pared (o del poste del techo) y con los cristales hacia la cabina
            var visor = VisorVHS.FindVisorObject();
            if (visor == null)
                Debug.LogWarning("[Sinapsis] No hay visor en la escena: arrastra Assets/Sinapsis/Models/Visor/Visor.fbx y vuelve a usar este menú.");
            else if (!Enganche(capsule, out var poste))
                Debug.LogWarning("[Sinapsis] La cápsula no tiene 'Visor_Enganche' ni caras con el material 'Poste': el visor se queda donde estaba.");
            else
                HangVisor(visor, poste, capsule);

            // Cámara exterior nueva, delante de la cápsula
            var oldCam = GameObject.Find("CamaraExterior");
            if (oldCam != null) Undo.DestroyObjectImmediate(oldCam);
            var oldCable = GameObject.Find("CableVisor");
            if (oldCable != null) Undo.DestroyObjectImmediate(oldCable);
            if (visor != null)
            {
                var comp = visor.GetComponent<VisorVHS>();
                if (comp != null) { Undo.RecordObject(comp, "Visor"); comp.exteriorCamera = null; }
            }
            Install(true);
        }

        /// <summary>
        /// Tras cambiar el modelo de la cápsula: vuelve a colgar el visor del poste y se asegura de que el volante
        /// (que puede ser un objeto nuevo) tiene su VolanteCamara conectada. No crea ni borra cámaras ni toca al jugador.
        /// </summary>
        public static void ActualizarTrasModelo(GameObject capsule)
        {
            var visor = VisorVHS.FindVisorObject();
            if (visor == null) return;
            if (Enganche(capsule, out var poste)) HangVisor(visor, poste, capsule);
            if (visor.GetComponent<VisorVHS>() != null) Install(true); // solo reconecta: la cámara exterior existente se conserva
        }

        /// <summary>
        /// De dónde cuelga el visor: los cables recogidos dentro del brazo de la pared ("Visor_Cable") o, en modelos
        /// antiguos, el objeto "Visor_Enganche" o las caras con el material "Poste".
        /// </summary>
        static bool Enganche(GameObject capsule, out Bounds bounds)
        {
            foreach (var r in capsule.GetComponentsInChildren<MeshRenderer>())
                if (r.name == "Visor_Cable") { bounds = r.bounds; return true; }
            foreach (var r in capsule.GetComponentsInChildren<MeshRenderer>())
                if (r.name == "Visor_Enganche") { bounds = r.bounds; return true; }
            return CapsulaMenu.SubmeshBounds(capsule, "Poste", out bounds);
        }

        /// <summary>
        /// Al recargar los scripts: si la cápsula ya trae el brazo con los cables y el visor no está guardado dentro
        /// (modelo actualizado con Unity en segundo plano, por ejemplo), lo guarda. Si ya está en su sitio no toca nada.
        /// </summary>
        [InitializeOnLoadMethod]
        static void GuardarSiHaceFalta() => EditorApplication.delayCall += () =>
        {
            if (EditorApplication.isPlayingOrWillChangePlaymode) return;
            var capsule = GameObject.Find("Capsula");
            var visor = VisorVHS.FindVisorObject();
            var cable = GameObject.Find("Visor_Cable");
            if (capsule == null || visor == null || cable == null || visor.GetComponent<VisorVHS>() == null) return;
            var mr = visor.GetComponent<MeshRenderer>();
            if (mr == null || !Enganche(capsule, out var b)) return;
            var top = new Vector3(mr.bounds.center.x, mr.bounds.max.y, mr.bounds.center.z);
            if ((top - new Vector3(b.center.x, b.min.y, b.center.z)).magnitude < 0.01f) return;
            HangVisor(visor, b, capsule);
            EditorSceneManager.MarkSceneDirty(visor.scene);
        };

        /// <summary>Pone el visor justo debajo del enganche, con su parte de arriba tocándolo.</summary>
        static void HangVisor(GameObject visor, Bounds poste, GameObject capsule)
        {
            var mf = visor.GetComponent<MeshFilter>();
            var mr = visor.GetComponent<MeshRenderer>();
            if (mf == null || mf.sharedMesh == null || mr == null) return;
            Undo.RecordObject(visor.transform, "Colgar visor");
            if (visor.transform.parent != null) Undo.SetTransformParent(visor.transform, null, "Colgar visor");

            // Girar en horizontal para que los cristales miren hacia el centro de la cabina
            var mesh = mf.sharedMesh;
            Bounds lens = mesh.bounds;
            var mats = mr.sharedMaterials;
            for (int i = 0; i < mesh.subMeshCount && i < mats.Length; i++)
                if (mats[i] != null && mats[i].name.ToLowerInvariant().Contains("cristal")) { lens = mesh.GetSubMesh(i).bounds; break; }
            Vector3 front = visor.transform.TransformDirection(lens.center - mesh.bounds.center);
            front.y = 0f;
            Bounds cb = CapsuleBounds(capsule);
            Vector3 toCabin = cb.center - poste.center;
            toCabin.y = 0f;
            if (front.sqrMagnitude > 1e-8f && toCabin.sqrMagnitude > 1e-6f)
            {
                // Al eje largo de la cápsula, hacia la cabina
                Vector3 axis = Mathf.Abs(toCabin.x) > Mathf.Abs(toCabin.z) ? new Vector3(Mathf.Sign(toCabin.x), 0, 0) : new Vector3(0, 0, Mathf.Sign(toCabin.z));
                visor.transform.rotation = Quaternion.FromToRotation(front.normalized, axis) * visor.transform.rotation;
            }

            // Bajar/subir y centrar: la parte de arriba del visor toca la base del poste
            Physics.SyncTransforms();
            Bounds vb = mr.bounds;
            Vector3 top = new Vector3(vb.center.x, vb.max.y, vb.center.z);
            Vector3 target = new Vector3(poste.center.x, poste.min.y, poste.center.z);
            visor.transform.position += target - top;
            Debug.Log($"[Sinapsis] Visor colgado en {target}.");
        }

        static Bounds CapsuleBounds(GameObject capsule)
        {
            var rs = capsule.GetComponentsInChildren<Renderer>();
            var b = rs.Length > 0 ? rs[0].bounds : new Bounds(capsule.transform.position, Vector3.zero);
            foreach (var r in rs) b.Encapsulate(r.bounds);
            return b;
        }

        static void Install(bool quiet)
        {
            var visor = !quiet && Selection.activeGameObject != null && Selection.activeGameObject.GetComponent<MeshRenderer>() != null
                        && Selection.activeGameObject.name.ToLowerInvariant().Contains("visor")
                        && !Selection.activeGameObject.name.StartsWith("Visor_") // piezas del brazo, no el visor
                ? Selection.activeGameObject
                : VisorVHS.FindVisorObject();
            if (visor == null)
            {
                EditorUtility.DisplayDialog("Visor VHS", "No encuentro el visor en la escena (un objeto con la malla 'Visor'). Selecciónalo y vuelve a probar.", "OK");
                return;
            }

            var comp = visor.GetComponent<VisorVHS>();
            if (comp == null) comp = Undo.AddComponent<VisorVHS>(visor);
            Undo.RecordObject(comp, "Visor VHS");

            var player = Object.FindAnyObjectByType<FirstPersonPlayer>();
            comp.player = player;
            comp.head = player != null ? player.head : (Camera.main != null ? Camera.main.transform : null);
            comp.vhsShader = AssetDatabase.LoadAssetAtPath<Shader>(ShaderPath);

            if (comp.exteriorCamera == null)
            {
                var existing = GameObject.Find("CamaraExterior");
                comp.exteriorCamera = existing != null ? existing.GetComponent<Camera>() : null;
                if (comp.exteriorCamera == null)
                {
                    comp.exteriorCamera = VisorVHS.CreateExteriorCamera(player != null ? player.transform : null, visor.transform);
                    Undo.RegisterCreatedObjectUndo(comp.exteriorCamera.gameObject, "Cámara exterior");
                }
            }

            // Volante (hijo "Volante" de la cápsula): gira la cámara exterior
            bool wheelFound = false;
            foreach (var mf in Object.FindObjectsByType<MeshFilter>(FindObjectsInactive.Exclude))
            {
                if (mf.name != "Volante") continue;
                var wheel = mf.GetComponent<VolanteCamara>();
                if (wheel == null) wheel = Undo.AddComponent<VolanteCamara>(mf.gameObject);
                Undo.RecordObject(wheel, "Volante");
                wheel.player = player;
                wheel.head = comp.head;
                wheel.exteriorCamera = comp.exteriorCamera;
                EditorUtility.SetDirty(wheel);
                wheelFound = true;
                break;
            }
            if (!wheelFound) Debug.LogWarning("[Sinapsis] No hay ningún objeto 'Volante' en la cápsula: la cámara exterior no se podrá girar.");

            EditorUtility.SetDirty(comp);
            EditorSceneManager.MarkSceneDirty(visor.scene);
            if (!quiet)
            {
                Selection.activeGameObject = comp.exteriorCamera.gameObject;
                SceneView.lastActiveSceneView?.FrameSelected();
            }
            Debug.Log($"[Sinapsis] Visor VHS instalado en '{visor.name}'. Cámara exterior: '{comp.exteriorCamera.name}'. Guarda la escena.");
        }
    }
}
