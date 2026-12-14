using System.Globalization;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace Sinapsis.EditorTools
{
    /// <summary>
    /// Coloca en la escena abierta el modelo de la cápsula tal como está importado en el proyecto
    /// (el .fbx procesado más reciente de Assets/Sinapsis/Models/Capsula/, sin tocar el archivo), le añade colisiones,
    /// lo escala x<see cref="Escala"/> en la escena y mete dentro un jugador
    /// en primera persona que usa la Main Camera como cabeza.
    /// </summary>
    static class CapsulaMenu
    {
        /// Escala de la cápsula en la escena. Fija (no un largo): así el televisor, el volante y el poste,
        /// que en Blender conservan su tamaño aunque la nave se reduzca, siempre miden lo mismo en el juego.
        public const float Escala = 5f;
        /// El FBX procesado (Blender/procesar_capsula.py lo deja siempre igual) llega boca abajo: se gira 180° sobre su eje largo.
        static readonly bool DarLaVuelta = true;

        [MenuItem("Sinapsis/Cápsula/Colocar cápsula y jugador")]
        static void PlaceCapsuleAndPlayerMenu() => PlaceCapsuleAndPlayer();

        /// <summary>
        /// Modelo a usar: el .fbx procesado más reciente de la carpeta de la cápsula (da igual su nombre:
        /// "Capsula.fbx", "Capsula 1.fbx"...). Uno en bruto, recién exportado y aún sin procesar, no cuenta.
        /// </summary>
        public static string FindModelPath()
        {
            var dir = CapsulaImportPostprocessor.Folder.TrimEnd('/');
            if (!AssetDatabase.IsValidFolder(dir)) return null;
            return AssetDatabase.FindAssets("t:Model", new[] { dir })
                .Select(AssetDatabase.GUIDToAssetPath)
                .Where(p => CapsulaImportPostprocessor.EnCarpeta(p) && CapsulaImportPostprocessor.EstaProcesado(p))
                .OrderByDescending(p => File.GetLastWriteTimeUtc(p))
                .FirstOrDefault();
        }

        /// Sitio de la cápsula (centro del suelo de su caja) guardado por escena: si su modelo se borra,
        /// la cápsula de la escena se queda sin malla y sin caja, y así se puede volver a poner en el mismo sitio.
        static string AnchorKey(Scene s) => "Sinapsis.CapsulaAnchor." + (string.IsNullOrEmpty(s.path) ? s.name : s.path);

        public static GameObject PlaceCapsuleAndPlayer() => PlaceCapsuleAndPlayer(null);

        public static GameObject PlaceCapsuleAndPlayer(string modelPath)
        {
            modelPath = string.IsNullOrEmpty(modelPath) ? FindModelPath() : modelPath;
            var model = modelPath != null ? AssetDatabase.LoadAssetAtPath<GameObject>(modelPath) : null;
            if (model == null)
            {
                EditorUtility.DisplayDialog("Cápsula", "No hay ningún modelo procesado en " + CapsulaImportPostprocessor.Folder +
                    "\n(si acabas de meterlo, espera a que termine de procesarse con Blender).", "OK");
                return null;
            }

            // --- Cápsula (sustituye a una anterior si existe) ---
            var old = GameObject.Find("Capsula");
            var scene = SceneManager.GetActiveScene();
            Vector3 pos = Vector3.zero;
            var kept = new System.Collections.Generic.List<Transform>();
            if (old != null)
            {
                scene = old.scene;
                if (old.GetComponentsInChildren<Renderer>().Length > 0)
                {
                    var ob = WorldBounds(old);
                    pos = new Vector3(ob.center.x, ob.min.y, ob.center.z); // mismo sitio: centro del suelo de la caja
                }
                else
                {
                    var s = EditorPrefs.GetString(AnchorKey(scene), "");
                    var parts = s.Split(';');
                    if (parts.Length == 3 && float.TryParse(parts[0], NumberStyles.Float, CultureInfo.InvariantCulture, out var x)
                        && float.TryParse(parts[1], NumberStyles.Float, CultureInfo.InvariantCulture, out var y)
                        && float.TryParse(parts[2], NumberStyles.Float, CultureInfo.InvariantCulture, out var z))
                        pos = new Vector3(x, y, z);
                    else pos = old.transform.position;
                }
                // Lo que se haya colgado de la cápsula a mano (visor, cámara exterior...) no se borra con ella
                foreach (Transform child in old.GetComponentsInChildren<Transform>(true))
                    if (child != old.transform && child.parent != null && PrefabUtility.GetOutermostPrefabInstanceRoot(child.gameObject) != old && !kept.Exists(k => child.IsChildOf(k)))
                        kept.Add(child);
                foreach (var k in kept) Undo.SetTransformParent(k, null, "Conservar objeto");
                Undo.DestroyObjectImmediate(old);
            }

            var capsule = (GameObject)PrefabUtility.InstantiatePrefab(model);
            capsule.name = "Capsula";
            Undo.RegisterCreatedObjectUndo(capsule, "Colocar cápsula");
            capsule.transform.position = pos;

            Configurar(capsule);

            // El modelo viene boca abajo: girar 180° sobre su eje largo
            Bounds b = WorldBounds(capsule);
            if (DarLaVuelta)
            {
                Vector3 axis = b.size.z >= b.size.x ? Vector3.forward : Vector3.right;
                capsule.transform.rotation = Quaternion.AngleAxis(180f, axis) * capsule.transform.rotation;
            }

            // Escala fija, sobre la que trae el modelo al importarlo (conversión de unidades de Blender)
            capsule.transform.localScale = model.transform.localScale * Escala;
            b = WorldBounds(capsule);
            // Centrar la cápsula en "pos"
            capsule.transform.position += pos - new Vector3(b.center.x, b.min.y, b.center.z);
            b = WorldBounds(capsule);
            EditorPrefs.SetString(AnchorKey(capsule.scene), string.Join(";",
                pos.x.ToString(CultureInfo.InvariantCulture), pos.y.ToString(CultureInfo.InvariantCulture), pos.z.ToString(CultureInfo.InvariantCulture)));
            Physics.SyncTransforms();

            // Suelo de la sala central: rayo hacia abajo desde el centro
            Vector3 spawn = new Vector3(b.center.x, b.min.y, b.center.z);
            var hits = Physics.RaycastAll(new Vector3(b.center.x, b.center.y, b.center.z), Vector3.down, b.size.y);
            float best = float.NegativeInfinity;
            foreach (var h in hits)
                if (h.collider.transform.IsChildOf(capsule.transform) && h.normal.y > 0.5f && h.point.y > best) { best = h.point.y; spawn = h.point; }
            spawn += Vector3.up * 0.05f;

            // --- Jugador ---
            // Si ya existe se reutiliza tal cual (sus componentes y ajustes no se tocan): solo se lleva al punto de salida.
            Vector3 lookDir = b.size.z >= b.size.x ? Vector3.forward : Vector3.right;
            // Mirando hacia la consola (el monitor)
            if (SubmeshBounds(capsule, "Monitor", out var mon) && Vector3.Dot(mon.center - spawn, lookDir) < 0f) lookDir = -lookDir;
            var player = GameObject.Find("Jugador");
            bool nuevo = player == null;
            if (nuevo)
            {
                player = new GameObject("Jugador");
                Undo.RegisterCreatedObjectUndo(player, "Crear jugador");
            }
            Undo.RecordObject(player.transform, "Colocar jugador");
            player.transform.SetPositionAndRotation(spawn, Quaternion.LookRotation(lookDir, Vector3.up));

            var cc = player.GetComponent<CharacterController>();
            if (cc == null)
            {
                cc = Undo.AddComponent<CharacterController>(player);
                cc.height = 1.8f;
                cc.radius = 0.35f;
                cc.center = new Vector3(0f, 0.9f, 0f);
                cc.stepOffset = 0.4f;
                cc.slopeLimit = 50f;
                cc.skinWidth = 0.05f;
            }

            var fp = player.GetComponent<FirstPersonPlayer>();
            var cam = fp != null && fp.head != null ? fp.head.GetComponent<Camera>() : player.GetComponentInChildren<Camera>();
            if (cam == null)
            {
                cam = Camera.main != null ? Camera.main : Object.FindAnyObjectByType<Camera>();
                if (cam == null)
                {
                    var go = new GameObject("Main Camera", typeof(Camera), typeof(AudioListener));
                    go.tag = "MainCamera";
                    Undo.RegisterCreatedObjectUndo(go, "Crear cámara");
                    cam = go.GetComponent<Camera>();
                }
                // Cámara nueva para el jugador: a la altura de los ojos
                Undo.SetTransformParent(cam.transform, player.transform, "Cámara del jugador");
                Undo.RecordObject(cam.transform, "Cámara del jugador");
                cam.transform.localPosition = new Vector3(0f, 1.65f, 0f);
                cam.transform.localRotation = Quaternion.identity;
                cam.transform.localScale = Vector3.one;
                Undo.RecordObject(cam, "Cámara del jugador");
                cam.nearClipPlane = 0.05f;
            }
            else
            {
                // Cámara que ya tenía: solo se endereza la mirada (la altura y sus ajustes se quedan)
                Undo.RecordObject(cam.transform, "Cámara del jugador");
                cam.transform.localRotation = Quaternion.identity;
            }

            if (fp == null) fp = Undo.AddComponent<FirstPersonPlayer>(player);
            if (fp.head == null) { Undo.RecordObject(fp, "Jugador"); fp.head = cam.transform; }

            EditorSceneManager.MarkSceneDirty(player.scene);
            if (nuevo)
            {
                Selection.activeGameObject = player;
                SceneView.lastActiveSceneView?.FrameSelected();
            }
            Debug.Log($"[Sinapsis] Cápsula ({modelPath}) colocada a escala {capsule.transform.localScale.x:0.##}, jugador en {spawn}. " +
                      "Play: WASD, ratón, Shift correr, Espacio saltar, Esc soltar cursor.");
            return capsule;
        }

        /// <summary>
        /// Colisiones, sombras y material de respaldo de la cápsula de la escena. Se puede repetir: reutiliza las
        /// colisiones que ya hay (solo les pone la malla actual) y añade las que falten (piezas nuevas del modelo).
        /// </summary>
        public static void Configurar(GameObject capsule)
        {
            // Los materiales los pone el importador (CapsulaImportPostprocessor): en la escena no se tocan, y se quitan
            // los materiales que se hubieran sobrescrito antes (se quedaban pegados al actualizar el modelo y lo mezclaban).
            if (PrefabUtility.IsPartOfPrefabInstance(capsule))
            {
                var root = PrefabUtility.GetOutermostPrefabInstanceRoot(capsule);
                var mods = PrefabUtility.GetPropertyModifications(root);
                if (mods != null)
                {
                    var keep = mods.Where(m => !m.propertyPath.StartsWith("m_Materials")).ToArray();
                    if (keep.Length != mods.Length)
                    {
                        Undo.RecordObject(root, "Quitar materiales sobrescritos");
                        PrefabUtility.SetPropertyModifications(root, keep);
                        Debug.Log($"[Sinapsis] Quitados {mods.Length - keep.Length} materiales sobrescritos en la cápsula de la escena.");
                    }
                }
            }
            foreach (var mf in capsule.GetComponentsInChildren<MeshFilter>(true))
            {
                if (mf.GetComponent<DecalesBorde>() != null) continue; // son pintura: ni colisión ni sombra
                var mc = mf.GetComponent<MeshCollider>();
                if (mc == null) mc = Undo.AddComponent<MeshCollider>(mf.gameObject);
                Undo.RecordObject(mc, "Colisión de la cápsula");
                mc.sharedMesh = null;            // fuerza a recalcular la colisión con la malla nueva
                mc.sharedMesh = mf.sharedMesh;
                // Estos cables cuelgan a la altura de la cabeza en el paso hacia el visor: se atraviesan, no frenan al jugador
                if (mf.name == "Cable_Soporte" || mf.name == "Cable_LamparaPasillo") mc.enabled = false;
                var mr = mf.GetComponent<MeshRenderer>();
                if (mr == null) continue;
                Undo.RecordObject(mr, "Cápsula");
                // Sombras a dos caras: las paredes de una sola cara del modelo también bloquean el sol
                mr.shadowCastingMode = CapsulaImportPostprocessor.EsDeBombillaEncendida(mr.transform)
                    ? UnityEngine.Rendering.ShadowCastingMode.Off // rodean una luz
                    : UnityEngine.Rendering.ShadowCastingMode.TwoSided;
            }
        }

        /// <summary>
        /// El modelo <paramref name="modelPath"/> acaba de cambiar (sincronización con Blender o reimportación).
        /// Si la cápsula de la escena es ese modelo, se actualiza sin recrearla: colisiones con la malla nueva,
        /// visor colgado otra vez del poste (por si se ha movido) y volante conectado a la cámara exterior.
        /// El jugador, la cámara exterior y todos sus ajustes no se tocan.
        /// Si la escena usa otro modelo (o se quedó sin él) y <paramref name="cambiarDeModelo"/>, se cambia por este
        /// (también conservando el jugador).
        /// </summary>
        public static void ActualizarEnEscena(string modelPath, bool cambiarDeModelo)
        {
            if (EditorApplication.isPlayingOrWillChangePlaymode) return;
            var capsule = GameObject.Find("Capsula");
            if (capsule == null) return; // escena sin cápsula: no se toca
            var src = PrefabUtility.GetCorrespondingObjectFromOriginalSource(capsule);
            bool mismo = src != null && AssetDatabase.GetAssetPath(src) == modelPath && !PrefabUtility.IsPrefabAssetMissing(capsule);
            if (!mismo)
            {
                if (!cambiarDeModelo && !PrefabUtility.IsPrefabAssetMissing(capsule)) return; // la escena usa otro modelo a propósito
                capsule = PlaceCapsuleAndPlayer(modelPath);
                if (capsule == null) return;
            }
            else Configurar(capsule);
            Physics.SyncTransforms();
            VisorMenu.ActualizarTrasModelo(capsule);
            EditorSceneManager.MarkSceneDirty(capsule.scene);
            Debug.Log($"[Sinapsis] Cápsula de la escena actualizada con {modelPath}" +
                      (mismo ? " (colisiones, visor y volante; jugador y cámaras intactos)." : " (cambiada de modelo; jugador conservado)."));
        }

        /// <summary>Caja en el mundo de las caras de la cápsula con un material (p. ej. "Poste").</summary>
        public static bool SubmeshBounds(GameObject root, string material, out Bounds bounds)
        {
            bounds = default;
            bool any = false;
            foreach (var mr in root.GetComponentsInChildren<MeshRenderer>())
            {
                var mf = mr.GetComponent<MeshFilter>();
                if (mf == null || mf.sharedMesh == null) continue;
                var mats = mr.sharedMaterials;
                for (int i = 0; i < mats.Length && i < mf.sharedMesh.subMeshCount; i++)
                {
                    if (mats[i] == null || mats[i].name != material) continue;
                    var lb = mf.sharedMesh.GetSubMesh(i).bounds;
                    for (int c = 0; c < 8; c++)
                    {
                        var p = mr.transform.TransformPoint(lb.center + Vector3.Scale(lb.extents, new Vector3((c & 1) == 0 ? -1 : 1, (c & 2) == 0 ? -1 : 1, (c & 4) == 0 ? -1 : 1)));
                        if (!any) { bounds = new Bounds(p, Vector3.zero); any = true; }
                        else bounds.Encapsulate(p);
                    }
                }
            }
            return any;
        }

        static Bounds WorldBounds(GameObject go)
        {
            var rs = go.GetComponentsInChildren<Renderer>();
            if (rs.Length == 0) return new Bounds(go.transform.position, Vector3.zero);
            var b = rs[0].bounds;
            for (int i = 1; i < rs.Length; i++) b.Encapsulate(rs[i].bounds);
            return b;
        }
    }
}
