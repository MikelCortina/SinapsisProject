using System;
using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;

namespace Sinapsis.EditorTools
{
    /// <summary>
    /// Sinapsis > Decales de bordes: con la ventana abierta se eligen bordes de cualquier malla en la vista Scene
    /// (clic, doble clic para la tira entera, arrastrar un recuadro) y se les pone un decal de desgaste, óxido, mugre...
    /// </summary>
    public class BordesVentana : EditorWindow
    {
        public enum Coge { Borde, Tira, Cara, Pieza }
        static readonly GUIContent[] NombresCoge =
        {
            new GUIContent("Borde", "Un solo borde. Doble clic: la tira entera"),
            new GUIContent("Tira", "El borde y los que lo continúan"),
            new GUIContent("Cara", "Todos los bordes de la cara que hay bajo el ratón"),
            new GUIContent("Pieza", "Todos los bordes del trozo suelto de malla")
        };

        [Serializable] class Grupo { public MeshFilter mf; public List<DecalesBorde.Segmento> bordes = new List<DecalesBorde.Segmento>(); }

        // La selección que se guarda (deshacer, recompilar, reimportar) son posiciones; los índices se sacan de ahí
        [SerializeField] List<Grupo> guardada = new List<Grupo>();
        readonly Dictionary<MeshFilter, HashSet<int>> sel = new Dictionary<MeshFilter, HashSet<int>>();

        [SerializeField] bool activo = true;
        [SerializeField] Coge coge;
        [SerializeField] float anguloMin = 30f, giroMax = 40f, ancho = 0.05f, largo = 1f;
        [SerializeField] TipoBorde tipos = TipoBorde.Todos;
        [SerializeField] bool adaptar = true, soloVisibles = true;
        [SerializeField] Material material;
        [SerializeField] DecalesBorde editando;
        List<Material> materiales = new List<Material>();
        Vector2 scroll;

        MeshFilter sobreMf;
        List<int> sobre = new List<int>();
        Vector2 inicio;
        bool recuadro;
        static readonly int Hash = "SinapsisBordes".GetHashCode();

        [MenuItem("Sinapsis/Decales de bordes...", priority = 20)]
        static void Abrir() => GetWindow<BordesVentana>("Decales de bordes").activo = true;

        public static void Editar(DecalesBorde d)
        {
            var w = GetWindow<BordesVentana>("Decales de bordes");
            Undo.RecordObject(w, "Editar decal de borde");
            w.activo = true;
            w.editando = d;
            w.ancho = d.ancho; w.largo = d.largo; w.adaptar = d.adaptar;
            w.material = d.GetComponent<MeshRenderer>().sharedMaterial;
            w.guardada = new List<Grupo> { new Grupo { mf = d.origen, bordes = d.bordes.ToList() } };
            w.Cargar();
        }

        void OnEnable()
        {
            minSize = new Vector2(290, 320);
            SceneView.duringSceneGui += EnEscena;
            Undo.undoRedoPerformed += Cargar;
            EditorApplication.projectChanged += MallasCambiadas;
            materiales = MaterialesDecalBorde.Buscar();
            if (materiales.Count == 0) EditorApplication.update += CrearMateriales;
            else if (material == null) material = materiales.FirstOrDefault(m => m.name == "Borde_Metal") ?? materiales[0];
            MallaBordes.Olvidar();
            Cargar();
        }

        void OnDisable()
        {
            SceneView.duringSceneGui -= EnEscena;
            Undo.undoRedoPerformed -= Cargar;
            EditorApplication.projectChanged -= MallasCambiadas;
            SceneView.RepaintAll();
        }

        void OnFocus() => materiales = MaterialesDecalBorde.Buscar();

        void CrearMateriales()
        {
            EditorApplication.update -= CrearMateriales; // solo una vez
            if (this == null) return;
            MaterialesDecalBorde.CrearLosQueFalten();
            materiales = MaterialesDecalBorde.Buscar();
            if (material == null) material = materiales.FirstOrDefault(m => m.name == "Borde_Metal") ?? materiales.FirstOrDefault();
            Repaint();
        }

        // ---------- Selección ----------
        void MallasCambiadas() { MallaBordes.Olvidar(); Cargar(); }

        void Cargar()
        {
            sel.Clear();
            sobre = new List<int>(); sobreMf = null;
            foreach (var g in guardada)
            {
                var m = MallaBordes.De(g.mf);
                if (m == null) continue;
                var s = new HashSet<int>();
                foreach (var b in g.bordes) { int i = m.Buscar(b.a, b.b); if (i >= 0) s.Add(i); }
                if (s.Count > 0) sel[g.mf] = s;
            }
            Repaint();
            SceneView.RepaintAll();
        }

        void Cambiar(Action cambio)
        {
            Undo.RecordObject(this, "Seleccionar bordes");
            cambio();
            guardada = sel.Where(k => k.Key != null && k.Value.Count > 0)
                .Select(k => new Grupo { mf = k.Key, bordes = Segmentos(MallaBordes.De(k.Key), k.Value) }).ToList();
            EditorUtility.SetDirty(this);
            Repaint();
            SceneView.RepaintAll();
        }

        static List<DecalesBorde.Segmento> Segmentos(MallaBordes m, IEnumerable<int> bordes) => bordes
            .Select(i => new DecalesBorde.Segmento { a = m.ALocal(m.pos[m.aristas[i].a]), b = m.ALocal(m.pos[m.aristas[i].b]) }).ToList();

        void Aplicar(MeshFilter mf, IEnumerable<int> bordes, bool quitar)
        {
            if (!sel.TryGetValue(mf, out var s)) sel[mf] = s = new HashSet<int>();
            if (quitar) s.ExceptWith(bordes); else s.UnionWith(bordes);
        }

        int Cuantos => sel.Sum(k => k.Value.Count);

        // ---------- Ventana ----------
        void OnGUI()
        {
            scroll = EditorGUILayout.BeginScrollView(scroll);
            EditorGUI.BeginChangeCheck();
            var fondo = GUI.backgroundColor;
            if (activo) GUI.backgroundColor = new Color(1f, 0.75f, 0.35f);
            activo = GUILayout.Toggle(activo, activo ? "Eligiendo bordes en la vista Scene (Esc para parar)" : "Elegir bordes en la vista Scene", "Button", GUILayout.Height(26));
            GUI.backgroundColor = fondo;
            EditorGUILayout.Space(4);

            EditorGUILayout.LabelField("Qué coge cada clic", EditorStyles.boldLabel);
            coge = (Coge)GUILayout.Toolbar((int)coge, NombresCoge);
            anguloMin = EditorGUILayout.Slider(new GUIContent("Ángulo mínimo", "Solo cuentan como borde las esquinas que doblan al menos estos grados. Bájalo si un borde no se deja elegir"), anguloMin, 1, 120);
            giroMax = EditorGUILayout.Slider(new GUIContent("Giro de la tira", "Una tira sigue por el siguiente borde si no gira más que esto. Con más de 90 rodea también las esquinas rectas"), giroMax, 5, 120);
            tipos = (TipoBorde)EditorGUILayout.EnumFlagsField(new GUIContent("Tipo", "Salientes: cantos (desgaste). Entrantes: rincones (mugre). Abiertos: donde la malla se acaba"), tipos);
            soloVisibles = EditorGUILayout.Toggle(new GUIContent("Recuadro: solo visibles", "Al arrastrar un recuadro no coge los bordes tapados"), soloVisibles);
            if (EditorGUI.EndChangeCheck()) { sobre = new List<int>(); SceneView.RepaintAll(); }

            using (new EditorGUILayout.HorizontalScope())
            {
                using (new EditorGUI.DisabledScope(!MallasElegidas().Any()))
                    if (GUILayout.Button(new GUIContent("Todos los del objeto", "Todos los bordes que pasan el filtro de los objetos seleccionados en la jerarquía (y sus hijos)"))) TodosLosDelObjeto();
                using (new EditorGUI.DisabledScope(Cuantos == 0))
                    if (GUILayout.Button("Soltar todos")) Cambiar(() => sel.Clear());
            }
            EditorGUILayout.LabelField("Mayús: añadir   Ctrl: quitar   Doble clic: tira   Arrastrar: recuadro", EditorStyles.miniLabel);

            EditorGUILayout.Space(6);
            EditorGUILayout.LabelField("Decal", EditorStyles.boldLabel);
            DibujarMateriales();
            material = (Material)EditorGUILayout.ObjectField("Material", material, typeof(Material), false);
            ancho = EditorGUILayout.Slider(new GUIContent("Ancho (m)", "Lo que ocupa en cada cara, a cada lado del borde"), ancho, 0.002f, 0.5f);
            largo = EditorGUILayout.Slider(new GUIContent("Largo", "Estira la textura a lo largo del borde"), largo, 0.25f, 4f);
            adaptar = EditorGUILayout.Toggle(new GUIContent("Adaptar a lo pequeño", "Estrecha la tira donde la cara es más estrecha que ella"), adaptar);

            EditorGUILayout.Space(6);
            if (editando != null)
                EditorGUILayout.HelpBox($"Editando «{editando.name}» de «{(editando.origen != null ? editando.origen.name : "?")}».", MessageType.None);
            using (new EditorGUI.DisabledScope(Cuantos == 0 || material == null))
                if (GUILayout.Button(editando != null ? $"Guardar cambios ({Cuantos} bordes)" : $"Poner decales en {Cuantos} bordes", GUILayout.Height(30))) Poner();
            if (editando != null && GUILayout.Button("Dejar de editar"))
                Cambiar(() => { editando = null; sel.Clear(); });

            EditorGUILayout.Space(8);
            if (GUILayout.Button(new GUIContent("Reajustar los de la escena a sus mallas", "Después de cambiar un modelo en Blender: recalcula todas las tiras sobre la malla nueva"))) ReajustarTodos();
            EditorGUILayout.EndScrollView();
        }

        static IEnumerable<MeshFilter> MallasElegidas() => Selection.gameObjects.SelectMany(g => g.GetComponentsInChildren<MeshFilter>())
            .Where(m => m.sharedMesh != null && m.gameObject.scene.IsValid() && m.GetComponent<DecalesBorde>() == null).Distinct();

        void TodosLosDelObjeto() => Cambiar(() =>
        {
            foreach (var mf in MallasElegidas())
            {
                var m = MallaBordes.De(mf);
                if (m != null) Aplicar(mf, Enumerable.Range(0, m.aristas.Count).Where(i => m.Pasa(i, anguloMin, tipos)), false);
            }
        });

        void DibujarMateriales()
        {
            materiales.RemoveAll(m => m == null);
            int porFila = Mathf.Max(1, (int)((position.width - 20) / 92));
            for (int i = 0; i < materiales.Count; i += porFila)
                using (new EditorGUILayout.HorizontalScope())
                {
                    for (int k = i; k < Mathf.Min(i + porFila, materiales.Count); k++)
                    {
                        var m = materiales[k];
                        var r = GUILayoutUtility.GetRect(88, 44, GUILayout.ExpandWidth(false));
                        if (GUI.Button(r, GUIContent.none)) material = m;
                        if (material == m) EditorGUI.DrawRect(r, new Color(1f, 0.6f, 0.1f, 0.9f));
                        if (m.mainTexture != null) GUI.DrawTextureWithTexCoords(new Rect(r.x + 3, r.y + 3, r.width - 6, 22), m.mainTexture, new Rect(0, 0.2f, 0.5f, 0.6f), false);
                        GUI.Label(new Rect(r.x, r.y + 25, r.width, 18), m.name.Replace("Borde_", "").Replace('_', ' '), material == m ? EditorStyles.miniBoldLabel : EditorStyles.miniLabel);
                    }
                }
        }

        // ---------- Poner ----------
        void Poner()
        {
            if (Cuantos > 5000 && !EditorUtility.DisplayDialog("Decales de bordes", $"Son {Cuantos} bordes: tardará y la escena pesará mucho más. Con un ángulo mínimo mayor o eligiendo solo las piezas que se ven salen muchos menos.", "Ponerlos igualmente", "Cancelar")) return;
            Undo.IncrementCurrentGroup();
            int grupo = Undo.GetCurrentGroup();
            Undo.SetCurrentGroupName("Poner decales de borde");
            var nuevos = new List<GameObject>();
            foreach (var k in sel.Where(x => x.Key != null && x.Value.Count > 0).ToList())
            {
                var mf = k.Key;
                DecalesBorde d;
                if (editando != null && editando.origen == mf) { d = editando; Undo.RecordObject(d, "Decales de borde"); }
                else
                {
                    var go = new GameObject(GameObjectUtility.GetUniqueNameForSibling(mf.transform, material.name.Replace("Borde_", "Bordes ")));
                    go.transform.SetParent(mf.transform, false);
                    d = go.AddComponent<DecalesBorde>();
                    d.origen = mf;
                    Undo.RegisterCreatedObjectUndo(go, "Decales de borde");
                }
                d.ancho = ancho; d.largo = largo; d.adaptar = adaptar;
                d.bordes = Segmentos(MallaBordes.De(mf), k.Value).ToArray();
                var r = d.GetComponent<MeshRenderer>();
                Undo.RecordObject(r, "Decales de borde");
                r.sharedMaterial = material;
                r.shadowCastingMode = ShadowCastingMode.Off;
                // Las mismas luces que la pieza de debajo
                var ro = mf.GetComponent<MeshRenderer>();
                if (ro != null)
                {
                    r.renderingLayerMask = ro.renderingLayerMask;
                    r.lightProbeUsage = ro.lightProbeUsage;
                    r.reflectionProbeUsage = ro.reflectionProbeUsage;
                    r.probeAnchor = ro.probeAnchor;
                }
                d.gameObject.layer = mf.gameObject.layer;
                ConstructorDecalBorde.Rehacer(d);
                EditorSceneManager.MarkSceneDirty(d.gameObject.scene);
                nuevos.Add(d.gameObject);
            }
            Cambiar(() => { editando = null; sel.Clear(); }); // sin las líneas encima se ve cómo ha quedado
            Selection.objects = nuevos.ToArray();
            Undo.CollapseUndoOperations(grupo);
        }

        static void ReajustarTodos()
        {
            MallaBordes.Olvidar();
            int n = 0;
            foreach (var d in FindObjectsByType<DecalesBorde>(FindObjectsInactive.Include))
            {
                Undo.RecordObject(d, "Reajustar decales de borde");
                int perdidos = ConstructorDecalBorde.Rehacer(d);
                n++;
                if (perdidos > 0)
                    Debug.LogWarning($"[Sinapsis] «{d.name}» ({(d.origen != null ? d.origen.name : "sin objeto")}): {perdidos} de {d.bordes.Length} bordes ya no están en la malla. " +
                                     "Pulsa «Editar qué bordes lo llevan» en su inspector para elegirlos otra vez.", d);
                EditorSceneManager.MarkSceneDirty(d.gameObject.scene);
            }
            Debug.Log($"[Sinapsis] {n} decales de borde reajustados.");
        }

        // ---------- Vista Scene ----------
        void EnEscena(SceneView vista)
        {
            if (!activo) return;
            var e = Event.current;
            int id = GUIUtility.GetControlID(Hash, FocusType.Passive);
            vista.wantsMouseMove = true;

            switch (e.GetTypeForControl(id))
            {
                case EventType.Layout:
                    HandleUtility.AddDefaultControl(id);
                    break;
                case EventType.MouseMove:
                    Apuntar(vista.camera, e.mousePosition, coge);
                    vista.Repaint();
                    break;
                case EventType.MouseDown when e.button == 0 && !e.alt && HandleUtility.nearestControl == id:
                    GUIUtility.hotControl = id;
                    inicio = e.mousePosition;
                    recuadro = false;
                    Apuntar(vista.camera, e.mousePosition, e.clickCount == 2 && coge == Coge.Borde ? Coge.Tira : coge);
                    e.Use();
                    break;
                case EventType.MouseDrag when GUIUtility.hotControl == id:
                    if ((e.mousePosition - inicio).magnitude > 6) recuadro = true;
                    e.Use();
                    vista.Repaint();
                    break;
                case EventType.MouseUp when GUIUtility.hotControl == id && e.button == 0:
                    GUIUtility.hotControl = 0;
                    bool quitar = e.control || e.command, sumar = e.shift || quitar;
                    if (recuadro)
                    {
                        var dentro = EnRecuadro(vista.camera, Rectangulo(inicio, e.mousePosition));
                        Cambiar(() => { if (!sumar) sel.Clear(); foreach (var k in dentro) Aplicar(k.mf, k.bordes, quitar); });
                    }
                    else if (sobre.Count > 0 || (!sumar && Cuantos > 0))
                        Cambiar(() => { if (!sumar) sel.Clear(); if (sobre.Count > 0) Aplicar(sobreMf, sobre, quitar); });
                    recuadro = false;
                    e.Use();
                    break;
                case EventType.KeyDown when e.keyCode == KeyCode.Escape:
                    activo = false;
                    sobre = new List<int>();
                    e.Use();
                    Repaint();
                    vista.Repaint();
                    break;
                case EventType.Repaint:
                    Dibujar(vista.camera, e.mousePosition);
                    break;
            }
        }

        static Rect Rectangulo(Vector2 a, Vector2 b) => Rect.MinMaxRect(Mathf.Min(a.x, b.x), Mathf.Min(a.y, b.y), Mathf.Max(a.x, b.x), Mathf.Max(a.y, b.y));

        /// Pasa puntos de la malla a píxeles de la vista sin llamar a Unity por cada uno.
        struct Proyector
        {
            Matrix4x4 m;
            Vector2 tam, desfase;

            public Proyector(Camera c, Matrix4x4 aMundo)
            {
                m = c.projectionMatrix * c.worldToCameraMatrix;
                tam = new Vector2(c.pixelWidth, c.pixelHeight) / EditorGUIUtility.pixelsPerPoint;
                desfase = Vector2.zero;
                var p = c.transform.position + c.transform.forward * (c.nearClipPlane + 1f);
                desfase = HandleUtility.WorldToGUIPoint(p) - A2D(Clip(p));
                m *= aMundo;
            }
            public Vector4 Clip(Vector3 p) => m * new Vector4(p.x, p.y, p.z, 1);
            public Vector2 A2D(Vector4 c) => new Vector2((c.x / c.w * 0.5f + 0.5f) * tam.x, (0.5f - c.y / c.w * 0.5f) * tam.y) + desfase;

            /// Distancia en pantalla del ratón al segmento y en qué punto del segmento (0..1, en 3D) cae.
            public float Distancia(Vector3 a, Vector3 b, Vector2 raton, out float t)
            {
                const float wMin = 0.01f;
                t = 0;
                Vector4 ca = Clip(a), cb = Clip(b);
                float t0 = 0, t1 = 1;
                if (ca.w < wMin && cb.w < wMin) return float.MaxValue;
                if (ca.w < wMin) { t0 = (wMin - ca.w) / (cb.w - ca.w); ca = Vector4.Lerp(ca, cb, t0); }
                else if (cb.w < wMin) { t1 = (wMin - ca.w) / (cb.w - ca.w); cb = Vector4.Lerp(ca, cb, t1); }
                Vector2 pa = A2D(ca), pb = A2D(cb), d = pb - pa;
                float s = d.sqrMagnitude < 1e-6f ? 0 : Mathf.Clamp01(Vector2.Dot(raton - pa, d) / d.sqrMagnitude);
                t = Mathf.Lerp(t0, t1, s * ca.w / ((1 - s) * cb.w + s * ca.w)); // deshace la perspectiva
                return Vector2.Distance(raton, pa + d * s);
            }
        }

        static Ray AMedido(Matrix4x4 inv, Ray r) => new Ray(inv.MultiplyPoint3x4(r.origin), inv.MultiplyVector(r.direction).normalized);

        static bool DeFrente(MallaBordes m, int arista, Vector3 dir)
        {
            foreach (var t in m.aristas[arista].tris) if (Vector3.Dot(m.tris[t].n, dir) < 0) return true;
            return false;
        }

        /// <summary>Busca el borde, tira, cara o pieza bajo el ratón.</summary>
        void Apuntar(Camera cam, Vector2 raton, Coge modo)
        {
            var antes = sobreMf;
            sobre = new List<int>();
            var decales = FindObjectsByType<DecalesBorde>(FindObjectsInactive.Exclude).Select(d => d.gameObject).ToArray();
            var go = HandleUtility.PickGameObject(raton, false, decales);
            var mf = go != null ? go.GetComponent<MeshFilter>() : null;
            if (Probar(cam, raton, modo, mf)) return;
            if (antes != null && antes != mf && Probar(cam, raton, modo, antes)) return; // justo por fuera de la silueta vale el objeto de antes
            if (mf != null) sobreMf = mf;
        }

        bool Probar(Camera cam, Vector2 raton, Coge modo, MeshFilter mf)
        {
            var m = MallaBordes.De(mf);
            if (m == null) return false;
            var aMundo = m.AMundo(mf);
            var inv = aMundo.inverse;
            if (modo == Coge.Cara || modo == Coge.Pieza)
            {
                int tri = m.Rayo(AMedido(inv, HandleUtility.GUIPointToWorldRay(raton)), float.MaxValue, out _);
                if (tri < 0) return false;
                int pieza = m.pieza[m.tris[tri].a];
                sobreMf = mf;
                sobre = (modo == Coge.Cara ? m.BordesDeCara(tri, anguloMin) : Enumerable.Range(0, m.aristas.Count).Where(i => m.pieza[m.aristas[i].a] == pieza))
                    .Where(i => m.Pasa(i, anguloMin, tipos)).ToList();
                return sobre.Count > 0;
            }
            var pr = new Proyector(cam, aMundo);
            var cerca = new List<(float d, int i, float t)>();
            for (int i = 0; i < m.aristas.Count; i++)
            {
                if (!m.Pasa(i, anguloMin, tipos)) continue;
                float d = pr.Distancia(m.pos[m.aristas[i].a], m.pos[m.aristas[i].b], raton, out float t);
                if (d < 16f) cerca.Add((d, i, t));
            }
            foreach (var (_, i, t) in cerca.OrderBy(x => x.d).Take(16))
            {
                var p = aMundo.MultiplyPoint3x4(Vector3.Lerp(m.pos[m.aristas[i].a], m.pos[m.aristas[i].b], t));
                if (!Visible(p, i, m, inv)) continue;
                sobreMf = mf;
                sobre = modo == Coge.Tira ? m.Tira(i, k => m.Pasa(k, anguloMin, tipos), giroMax, out bool _).Select(x => x.arista).ToList() : new List<int> { i };
                return true;
            }
            return false;
        }

        static bool Visible(Vector3 pMundo, int arista, MallaBordes m, Matrix4x4 inv)
        {
            var r = HandleUtility.GUIPointToWorldRay(HandleUtility.WorldToGUIPoint(pMundo));
            float dist = Vector3.Dot(pMundo - r.origin, r.direction);
            if (dist <= 0) return false;
            var q = AMedido(inv, r);
            return DeFrente(m, arista, q.direction) && m.Rayo(q, dist * 0.998f - 0.002f, out _) < 0;
        }

        List<(MeshFilter mf, List<int> bordes)> EnRecuadro(Camera cam, Rect rect)
        {
            var mallas = HandleUtility.PickRectObjects(rect, false).Select(g => g.GetComponent<MeshFilter>())
                .Where(x => MallaBordes.De(x) != null).Distinct()
                .Select(x => { var m = MallaBordes.De(x); var a = m.AMundo(x); return (mf: x, m, a, inv: a.inverse); }).ToList();
            var res = new List<(MeshFilter, List<int>)>();
            foreach (var x in mallas)
            {
                var pr = new Proyector(cam, x.a);
                var l = new List<int>();
                for (int i = 0; i < x.m.aristas.Count; i++)
                {
                    if (!x.m.Pasa(i, anguloMin, tipos)) continue;
                    var medio = (x.m.pos[x.m.aristas[i].a] + x.m.pos[x.m.aristas[i].b]) / 2;
                    var c = pr.Clip(medio);
                    if (c.w < 0.01f || !rect.Contains(pr.A2D(c))) continue;
                    if (soloVisibles)
                    {
                        var p = x.a.MultiplyPoint3x4(medio);
                        if (!Visible(p, i, x.m, x.inv)) continue;
                        var r = HandleUtility.GUIPointToWorldRay(HandleUtility.WorldToGUIPoint(p));
                        float max = Vector3.Dot(p - r.origin, r.direction) * 0.998f - 0.002f;
                        if (mallas.Any(o => o.mf != x.mf && o.m.Rayo(AMedido(o.inv, r), max, out _) >= 0)) continue;
                    }
                    l.Add(i);
                }
                if (l.Count > 0) res.Add((x.mf, l));
            }
            return res;
        }

        // ---------- Dibujo ----------
        void Dibujar(Camera cam, Vector2 raton)
        {
            var naranja = new Color(1f, 0.55f, 0.05f);
            foreach (var k in sel) if (k.Key != null) Lineas(cam, k.Key, k.Value, naranja, 3f, true);
            if (sobreMf != null && !recuadro && sobre.Count > 0)
                Lineas(cam, sobreMf, sobre, Event.current.control ? new Color(1f, 0.2f, 0.2f) : new Color(0.3f, 0.95f, 1f), 4f, false);
            if (!recuadro) return;
            Handles.BeginGUI();
            var r = Rectangulo(inicio, raton);
            EditorGUI.DrawRect(r, new Color(1f, 0.6f, 0.1f, 0.12f));
            Handles.color = naranja;
            Handles.DrawAAPolyLine(2f, new Vector3(r.xMin, r.yMin), new Vector3(r.xMax, r.yMin), new Vector3(r.xMax, r.yMax), new Vector3(r.xMin, r.yMax), new Vector3(r.xMin, r.yMin));
            Handles.EndGUI();
        }

        static void Lineas(Camera cam, MeshFilter mf, ICollection<int> bordes, Color color, float grosor, bool tapadas)
        {
            var m = MallaBordes.De(mf);
            if (m == null) return;
            var a = m.AMundo(mf);
            var ojo = cam.transform.position;
            var atras = cam.transform.forward * -0.005f;
            Vector3 P(int v) { var p = a.MultiplyPoint3x4(m.pos[v]); return cam.orthographic ? p + atras : Vector3.Lerp(p, ojo, 0.004f); }
            var pts = new List<Vector3>(bordes.Count * 2);
            foreach (int i in bordes) if (i < m.aristas.Count) { pts.Add(P(m.aristas[i].a)); pts.Add(P(m.aristas[i].b)); }
            var antes = Handles.zTest;
            if (tapadas)
            {
                Handles.zTest = CompareFunction.Greater;
                Handles.color = new Color(color.r, color.g, color.b, 0.15f);
                Handles.DrawLines(pts.ToArray());
            }
            Handles.zTest = CompareFunction.LessEqual;
            Handles.color = color;
            if (bordes.Count > 3000) Handles.DrawLines(pts.ToArray()); // muchísimas: finas, que no se arrastre la vista
            else for (int i = 0; i < pts.Count; i += 2) Handles.DrawLine(pts[i], pts[i + 1], grosor);
            Handles.zTest = antes;
        }
    }
}
