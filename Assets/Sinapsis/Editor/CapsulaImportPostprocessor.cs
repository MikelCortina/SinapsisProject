using System.Linq;
using System.IO;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace Sinapsis.EditorTools
{
    /// <summary>
    /// Todo lo que necesita un modelo de Assets/Sinapsis/Models/Capsula/ se aplica al importarlo, sin depender
    /// de su .meta: así se puede borrar el modelo y volver a meterlo (o exportarlo de nuevo desde Blender) y sigue igual.
    ///  - Sombras por las dos caras (las paredes de una sola cara también bloquean el sol).
    ///  - Materiales del proyecto (Assets/Sinapsis/Materials/Capsula/&lt;nombre&gt;.mat) asignados por nombre.
    ///  - Si el FBX llega en bruto desde Blender (sin esos materiales), se procesa con Blender
    ///    (<see cref="CapsulaBlenderPipeline"/>): orientación, huecos, ventanas, materiales por pieza y volante.
    /// </summary>
    class CapsulaImportPostprocessor : AssetPostprocessor
    {
        public const string Folder = "Assets/Sinapsis/Models/Capsula/";
        public const string MaterialsFolder = "Assets/Sinapsis/Materials/Capsula/";
        /// Materiales por pieza (los pone el procesado de Blender; en Unity se cambian por los del proyecto con el mismo nombre).
        public static readonly string[] Piezas =
            { "Paredes", "Suelo", "Techo", "Marcos", "Fondo", "Monitor", "Pantalla", "Soporte", "Poste", "OjoDeBuey", "Casco_Exterior", "Cables" };

        /// Un único material para toda la cápsula (carcasa, volante y props). Vacío: cada pieza el suyo (<see cref="CapsulaMateriales"/>).
        public const string MaterialUnico = "";

        public override uint GetVersion() => 12;

        public static bool EnCarpeta(string path) =>
            path.Replace('\\', '/').StartsWith(Folder) && path.EndsWith(".fbx", System.StringComparison.OrdinalIgnoreCase);

        /// UVs de lightmap (canal 2) para el AO horneado: sin ellas el horneado no sale bien.
        void OnPreprocessModel()
        {
            if (!EnCarpeta(assetPath)) return;
            var mi = (ModelImporter)assetImporter;
            mi.generateSecondaryUV = true;
            // Con 8 fallaba el empaquetado en los props con muchas islas (cables, palancas...) y se quedaban sin UVs de lightmap
            mi.secondaryUVMarginMethod = ModelImporterSecondaryUVMarginMethod.Manual;
            mi.secondaryUVPackMargin = 2;
        }

        void OnPostprocessModel(GameObject root)
        {
            if (!EnCarpeta(assetPath)) return;
            Material unico = null;
            if (!string.IsNullOrEmpty(MaterialUnico))
            {
                string up = MaterialsFolder + MaterialUnico + ".mat";
                context.DependsOnSourceAsset(up);
                unico = AssetDatabase.LoadAssetAtPath<Material>(up);
            }
            string ledPath = MaterialsFolder + "LED.mat";
            context.DependsOnSourceAsset(ledPath);
            var led = AssetDatabase.LoadAssetAtPath<Material>(ledPath);
            string botonPath = MaterialsFolder + MatBotonRojo + ".mat";
            context.DependsOnSourceAsset(botonPath);
            var boton = AssetDatabase.LoadAssetAtPath<Material>(botonPath);
            float largo = LargoCapsula(root);
            foreach (var r in root.GetComponentsInChildren<Renderer>(true))
            {
                r.shadowCastingMode = EsDeBombillaEncendida(r.transform) ? ShadowCastingMode.Off : ShadowCastingMode.TwoSided;
                var mats = r.sharedMaterials;
                int tubo = EsLampara(r.name) ? Indice(mats, MatTuboLed) : -1;
                if (tubo >= 0) PonerLuz(r, tubo, Indice(mats, MatFondoLed), largo);
                bool cristal = System.Array.IndexOf(BombillasEncendidas, r.name) >= 0;
                if (cristal) EncenderBombilla(r, largo);
                // Pegados a la bombilla: su foco los quemaría; los alumbran el relleno y los fluorescentes
                if (EsDeBombillaEncendida(r.transform) || System.Array.IndexOf(CablesBombilla, r.name) >= 0) r.renderingLayerMask = CapaLampara;
                {
                    for (int i = 0; i < mats.Length; i++) mats[i] = unico != null ? unico : MaterialPieza(r.name, mats[i]);
                    if (tubo >= 0 && led != null) mats[tubo] = led;
                    if (cristal && led != null) for (int i = 0; i < mats.Length; i++) mats[i] = led;
                    if (led != null && r.name.StartsWith(PilotoPalanca) && r.name.EndsWith("_Cristal")) for (int i = 0; i < mats.Length; i++) mats[i] = led;
                    if (r.name == BotonVisor && boton != null) for (int i = 0; i < mats.Length; i++) mats[i] = boton;
                    r.sharedMaterials = mats;
                }
            }
        }

        Material MaterialPieza(string objeto, Material deBlender)
        {
            string matPath = MaterialsFolder + CapsulaMateriales.Para(objeto, deBlender != null ? deBlender.name : "") + ".mat";
            context.DependsOnSourceAsset(matPath);
            var m = AssetDatabase.LoadAssetAtPath<Material>(matPath);
            return m != null ? m : deBlender;
        }

        /// Bombillas piloto de las palancas (Blender/bombillas_palancas.py): BombillaPalanca_1..3_Cristal brillan como los LEDs, sin luz propia.
        const string PilotoPalanca = "BombillaPalanca_";

        /// Botón rojo de debajo de la trampilla del visor (Blender/boton_visor.py): no lleva el material único.
        const string BotonVisor = "Visor_Boton", MatBotonRojo = "BotonRojo";

        // ------------------------------------------------------------------ LEDs de pared
        // Lámparas: group990182483 (la original) y sus copias Luz_LED_2..4. En Blender el tubo que brilla es "mat12"
        // y la caja de atrás (hacia la pared) "mat17": el tubo lleva LED.mat (emisivo) y una luz puntual delante.
        const string MatTuboLed = "mat12", MatFondoLed = "mat17";
        /// Alcance de cada LED, en fracción del largo de la cápsula en la escena.
        const float AlcanceLed = 0.45f;
        const float IntensidadLed = 2.5f;
        static readonly Color ColorLed = new Color(1f, 0.9f, 0.72f);

        static bool EsLampara(string n) => n == "group990182483" || n.StartsWith("Luz_LED");

        static int Indice(Material[] mats, string nombre)
        {
            for (int i = 0; i < mats.Length; i++)
                if (mats[i] != null && (mats[i].name == nombre || mats[i].name.StartsWith(nombre + " ") || mats[i].name.StartsWith(nombre + ".")))
                    return i;
            return -1;
        }

        // ------------------------------------------------------------------ bombillas encendidas
        // La del nicho de la cama y la del pasillo del visor. La base de la lámpara tapa la luz hacia arriba: un foco muy
        // abierto alumbra hacia abajo y un relleno débil, sin sombras, deja el techo en penumbra. Mismo blanco que los LEDs.
        static readonly string[] BombillasEncendidas = { "BombillaNicho_Cristal", "BombillaPasillo_Cristal" };
        static readonly string[] CablesBombilla = { "Cable_Lampara", "Cable_LamparaPasillo" };
        /// Capas de luz: la normal, y la de las propias lámparas (que no reciben el foco de la bombilla).
        const uint CapaNormal = 1, CapaLampara = 2;
        /// Alcance, en fracción del largo de la cápsula en la escena.
        const float AlcanceBombilla = 0.4f;
        const float IntensidadBombilla = 24f, AnguloBombilla = 165f, AnguloPlenoBombilla = 80f;
        const float IntensidadRelleno = 0.8f, AlcanceRelleno = 0.22f;
        /// Cuánto por debajo de la bombilla va el relleno, en fracción del largo.
        const float BajadaRelleno = 0.05f;

        static void EncenderBombilla(Renderer r, float largo)
        {
            var mesh = r.GetComponent<MeshFilter>()?.sharedMesh;
            var jaula = r.transform.parent != null ? r.transform.parent.GetComponent<MeshFilter>()?.sharedMesh : null;
            if (mesh == null || jaula == null) return;
            // Hacia abajo: de la base de la lámpara (su origen) hacia la punta de la jaula
            Vector3 centro = r.transform.TransformPoint(mesh.bounds.center);
            Vector3 abajo = (r.transform.parent.TransformPoint(jaula.bounds.center) - r.transform.parent.position).normalized;

            var foco = LuzBombilla(r, "Luz", LightType.Spot, centro, IntensidadBombilla, largo * AlcanceBombilla, CapaNormal);
            foco.transform.rotation = Quaternion.FromToRotation(Vector3.forward, abajo);
            foco.spotAngle = AnguloBombilla;
            foco.innerSpotAngle = AnguloPlenoBombilla;
            foco.shadows = LightShadows.Soft;

            // El modelo aún no tiene la escala de la escena
            LuzBombilla(r, "Luz_Relleno", LightType.Point, centro + abajo * (largo * BajadaRelleno / CapsulaMenu.Escala), IntensidadRelleno, largo * AlcanceRelleno, CapaNormal | CapaLampara);
        }

        static Light LuzBombilla(Renderer r, string nombre, LightType tipo, Vector3 pos, float intensidad, float alcance, uint capas)
        {
            var go = new GameObject(nombre);
            go.transform.SetParent(r.transform, false);
            go.transform.position = pos;
            var l = go.AddComponent<Light>();
            l.type = tipo;
            l.color = ColorLed;
            l.intensity = intensidad;
            l.range = alcance;
            l.shadows = LightShadows.None;
            l.lightmapBakeType = LightmapBakeType.Realtime;
            go.AddComponent<UniversalAdditionalLightData>().renderingLayers = capas;
            return l;
        }

        /// El cristal, la jaula y la clavija rodean la luz: si hicieran sombra, taparían la bombilla entera.
        public static bool EsDeBombillaEncendida(Transform t)
        {
            foreach (var n in BombillasEncendidas)
            {
                string jaula = n.Replace("_Cristal", "");
                if (t.name == jaula || (t.parent != null && t.parent.name == jaula)) return true;
            }
            return false;
        }

        /// Largo de la cápsula en la escena (la carcasa, con la escala que le pone CapsulaMenu).
        static float LargoCapsula(GameObject root)
        {
            foreach (var mf in root.GetComponentsInChildren<MeshFilter>(true))
            {
                if (mf.name != "Plane.001" || mf.sharedMesh == null) continue;
                var s = Vector3.Scale(mf.sharedMesh.bounds.size, mf.transform.lossyScale);
                return Mathf.Max(Mathf.Abs(s.x), Mathf.Abs(s.y), Mathf.Abs(s.z)) * CapsulaMenu.Escala;
            }
            return 16f;
        }

        static void PonerLuz(Renderer r, int tubo, int fondo, float largo)
        {
            var mesh = r.GetComponent<MeshFilter>()?.sharedMesh;
            if (mesh == null || tubo >= mesh.subMeshCount) return;
            var bt = mesh.GetSubMesh(tubo).bounds;
            Vector3 dir = Vector3.zero;
            if (fondo >= 0 && fondo < mesh.subMeshCount)
            {
                var d = bt.center - mesh.GetSubMesh(fondo).bounds.center; // de la pared hacia fuera
                var e = bt.extents;
                // solo el eje más corto del tubo (el que sale de la pared)
                int k = e.x <= e.y && e.x <= e.z ? 0 : (e.y <= e.z ? 1 : 2);
                dir[k] = Mathf.Sign(d[k]);
            }
            var go = new GameObject("Luz");
            go.transform.SetParent(r.transform, false);
            go.transform.localPosition = bt.center + dir * bt.size.magnitude * 0.25f;
            var l = go.AddComponent<Light>();
            l.type = LightType.Point;
            l.color = ColorLed;
            l.intensity = IntensidadLed;
            l.range = largo * AlcanceLed;
            l.shadows = LightShadows.Soft;
            l.lightmapBakeType = LightmapBakeType.Realtime;
            go.AddComponent<UniversalAdditionalLightData>().renderingLayers = CapaNormal | CapaLampara;
        }

        /// Nombre del vacío que Blender/procesar_capsula.py mete en el FBX procesado.
        public const string Marca = "CapsulaProcesada";

        /// ¿El modelo ya pasó por Blender/procesar_capsula.py? (Lleva su marca; los materiales no bastan:
        /// el .blend también los tiene, y un FBX exportado tal cual desde Blender hay que procesarlo igual.)
        public static bool EstaProcesado(string path)
        {
            var go = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            return go != null && go.GetComponentsInChildren<Transform>(true).Any(t => t.name == Marca);
        }

        static void OnPostprocessAllAssets(string[] imported, string[] deleted, string[] moved, string[] movedFrom)
        {
            foreach (var p in imported)
            {
                if (!EnCarpeta(p) || !File.Exists(p)) continue;
                if (EstaProcesado(p)) CapsulaBlenderPipeline.ModeloListo(p);
                else CapsulaBlenderPipeline.Procesar(p);
            }
        }
    }
}
