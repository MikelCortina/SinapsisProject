using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Unity.Mathematics;
using UnityEngine;
using UnityEngine.Rendering;

namespace Sinapsis
{
    /// <summary>Datos de una estructura, para el mapa, el escáner o la IA.</summary>
    public struct InfiernoEstructura
    {
        /// <summary>Identificador estable, p. ej. "S04-7F3A21".</summary>
        public string id;
        public string psyche;
        public InfiernoArquetipo archetype;
        /// <summary>Coordenadas del infierno (m) del centro de la estructura.</summary>
        public double3 position;
        public Vector3 size;
    }

    /// <summary>
    /// Infierno infinito por bloques. El vacío se reparte en sectores; cada sector decide por sus coordenadas
    /// si tiene una megaestructura y cuál. La masa se monta con celdas y cada cara visible se viste con un
    /// <see cref="InfiernoBloque"/>, según la <see cref="InfiernoPsique"/> dueña de esa región.
    ///
    /// Misma semilla + mismo nivel + mismas coordenadas = siempre lo mismo. Las mallas se calculan en otros hilos,
    /// se crean al acercarse y se borran al alejarse; nada se guarda en la escena.
    /// </summary>
    [ExecuteAlways, DisallowMultipleComponent]
    public class InfiernoGenerador : MonoBehaviour
    {
        [Header("Mundo")]
        public int seed = 1;
        [Tooltip("Nivel del infierno. Cada nivel es otro mundo con la misma semilla, más gastado cuanto más abajo.")]
        [Min(0)] public int level = 0;
        [Tooltip("Probabilidad media de que un sector (800 x 1200 x 800 m) tenga estructura.")]
        [Range(0f, 1f)] public float density = 0.2f;
        [Tooltip("Probabilidad de que una vertical entera sea una columna sin principio ni fin.")]
        [Range(0f, 0.3f)] public float infiniteChance = 0.04f;
        [Tooltip("Desgaste que se suma por nivel.")]
        [Range(0f, 0.2f)] public float decayPerLevel = 0.06f;
        [Tooltip("Tamaño (en sectores) de la región que ocupa cada psique.")]
        [Min(1)] public int regionSize = 6;
        [Tooltip("Lado de cada celda (m).")]
        [Min(1f)] public float blockSize = 20f;

        [Header("Mentes y materiales")]
        public InfiernoPsique[] psyches;
        public Material[] materials;

        [Header("Cápsula")]
        [Tooltip("Punto de la escena que está en las coordenadas (cápsula o cámara exterior). Vacío = origen de la escena.")]
        public Transform anchor;
        [Tooltip("Coordenadas del infierno (m) en las que empieza la cápsula.")]
        public Vector3 startCoordinates;
        [Tooltip("Radio (m) siempre libre alrededor de la cápsula y de su ruta.")]
        [Min(0f)] public float clearRadius = 60f;

        [Header("Distancias")]
        [Tooltip("Hasta dónde (m) se generan estructuras.")]
        [Min(200f)] public float viewDistance = 5000f;
        [Tooltip("Hasta dónde (m) llevan bloques. Más lejos, solo la masa. Conviene que sea mayor que el fin de las siluetas de la niebla.")]
        [Min(0f)] public float detailDistance = 1000f;
        [Tooltip("Segundos que tarda en formarse una estructura nueva en la lejanía (solo en Play).")]
        [Min(0f)] public float emergeTime = 10f;

        [Header("Rendimiento")]
        [Range(1, 16)] public int maxJobs = 4;
        [Range(1, 16)] public int uploadsPerFrame = 2;

        class Sector
        {
            public HellPlan plan; // null = vacío
            public GameObject go;
            public Mesh mesh;
            public MeshRenderer renderer;
            public bool detail, wantDetail, dirty = true, building;
            public int request; // sube cada vez que lo que se está calculando deja de valer
            public float emerge = 1f, distance;
        }

        struct Result { public int epoch, request; public Vector3Int key; public bool detail; public HellMeshData data; public Exception error; }

        readonly Dictionary<Vector3Int, Sector> _sectors = new Dictionary<Vector3Int, Sector>();
        readonly List<Vector3Int> _toRemove = new List<Vector3Int>();
        readonly List<Sector> _pending = new List<Sector>();
        readonly List<Sector> _emerging = new List<Sector>();
        readonly ConcurrentQueue<Result> _results = new ConcurrentQueue<Result>();
        HellWorld _world;
        Transform _root;
        double3 _position, _refreshedAt;
        Vector3Int _base; // sector que está en el origen de _root (para no perder precisión lejos)
        int _epoch, _running;

        public bool IsGenerated => _world != null;

        /// <summary>Coordenadas actuales de la cápsula. Al cambiarlas se desplaza el infierno, no la cápsula.</summary>
        public double3 Position
        {
            get => _position;
            set { _position = value; if (_world != null) PlaceRoot(); }
        }

        Vector3 AnchorPoint => anchor != null ? anchor.position : Vector3.zero;
        /// <summary>De un punto de la escena a coordenadas del infierno, y al revés.</summary>
        public double3 SceneToHell(Vector3 p) => _position + new double3(p - AnchorPoint);
        public Vector3 HellToScene(double3 p) => AnchorPoint + (Vector3)(float3)(p - _position);

        void OnEnable() { if (Application.isPlaying) Regenerate(); }

        // También al recompilar, cerrar la escena o entrar en Play: la vista previa no deja restos.
        void OnDisable() => Clear();

        /// <summary>Empieza de cero en las coordenadas iniciales, generando todo lo visible de una vez.</summary>
        public void Regenerate() => Build(new double3(startCoordinates));

        /// <summary>Cambia de nivel y coloca la cápsula en esas coordenadas.</summary>
        public void SetLevel(int newLevel, double3 coordinates)
        {
            level = Mathf.Max(0, newLevel);
            Build(coordinates);
        }

        void Build(double3 position)
        {
            Clear();
            _position = position;
            _world = CreateWorld();
            if (_world == null) return;
            _world.routes = new[] { new HellRoute { a = _position, b = _position } };

            _root = new GameObject("Infierno (generado)").transform;
            _root.gameObject.hideFlags = Application.isPlaying ? HideFlags.None : HideFlags.DontSave | HideFlags.NotEditable;
            _base = _world.SectorAt(_position);
            PlaceRoot();
            Refresh();

            // Primera carga: todo a la vez, en todos los núcleos.
            var todo = _pending.ToArray();
            var data = new HellMeshData[todo.Length];
            var world = _world;
            Parallel.For(0, todo.Length, i => data[i] = HellMesher.Build(world, todo[i].plan, todo[i].wantDetail));
            for (int i = 0; i < todo.Length; i++) Apply(todo[i], data[i], todo[i].wantDetail, false);
            _pending.Clear();
        }

        public void Clear()
        {
            _epoch++; _running = 0; // los hilos en marcha terminan solos y su resultado se descarta
            foreach (var s in _sectors.Values) Release(s);
            _sectors.Clear(); _pending.Clear(); _emerging.Clear();
            if (_root != null) Kill(_root.gameObject);
            _root = null; _world = null;
        }

        static void Kill(UnityEngine.Object o)
        {
            if (o == null) return;
            if (Application.isPlaying) Destroy(o); else DestroyImmediate(o);
        }

        static void Release(Sector s) { Kill(s.mesh); Kill(s.go); s.mesh = null; s.go = null; }

        // ------------------------------------------------------------ Mundo

        HellWorld CreateWorld()
        {
            var valid = psyches == null ? new InfiernoPsique[0] : psyches.Where(p => p != null && p.regionWeight > 0f).ToArray();
            if (valid.Length == 0)
            {
                Debug.LogWarning("[Sinapsis] El infierno no tiene ninguna psique asignada: no hay nada que generar.", this);
                return null;
            }
            var cache = new Dictionary<InfiernoBloque, HellBlock>();
            return new HellWorld
            {
                seed = HellRng.Hash((uint)seed, level, 0, 0, 1),
                blockSize = blockSize, density = density, infiniteChance = infiniteChance, clearRadius = clearRadius, regionSize = regionSize,
                psyches = valid.Select(p =>
                {
                    var q = new HellWorld.Psyche
                    {
                        label = p.label, code = p.code, regionWeight = p.regionWeight, density = p.density,
                        widthScale = p.widthScale, heightScale = p.heightScale, repetition = p.repetition,
                        decay = Mathf.Clamp01(p.decay + level * decayPerLevel), bridgeChance = p.bridgeChance, cableChance = p.cableChance,
                        archetypes = p.archetypes.ToArray(),
                    };
                    for (int f = 0; f < 3; f++)
                    {
                        var list = p.blocks.Where(b => b.block != null && b.weight > 0f && (int)b.block.face == f).ToArray();
                        q.blocks[f] = list.Select(b => Snapshot(b.block, cache)).ToArray();
                        q.weights[f] = list.Select(b => b.weight).ToArray();
                    }
                    return q;
                }).ToArray(),
            };
        }

        static HellBlock Snapshot(InfiernoBloque src, Dictionary<InfiernoBloque, HellBlock> cache)
        {
            if (cache.TryGetValue(src, out var b)) return b;
            b = new HellBlock { face = src.face, shape = src.shape, tall = HellMesher.IsTall(src.shape) };
            cache[src] = b;
            if (src.model == null) return b;

            var v = new List<Vector3>(); var n = new List<Vector3>(); var t = new List<int>();
            foreach (var mf in src.model.GetComponentsInChildren<MeshFilter>())
            {
                var mesh = mf.sharedMesh;
                if (mesh == null) continue;
                var mv = mesh.isReadable ? mesh.vertices : null;
                var mn = mesh.isReadable ? mesh.normals : null;
                if (mv == null || mn.Length != mv.Length)
                {
                    Debug.LogWarning($"[Sinapsis] El modelo del bloque '{src.name}' necesita Read/Write y normales en su importación. Uso la forma por código.", src);
                    return b;
                }
                // Con la rotación y escala del FBX incluidas (Blender exporta girado).
                Matrix4x4 m = mf.transform.localToWorldMatrix, nm = m.inverse.transpose;
                bool flip = m.determinant < 0f;
                int i0 = v.Count;
                for (int i = 0; i < mv.Length; i++)
                {
                    v.Add(m.MultiplyPoint3x4(mv[i]) / src.modelSize + new Vector3(0.5f, 0.5f, 0f));
                    n.Add(nm.MultiplyVector(mn[i]).normalized);
                }
                var mt = mesh.triangles;
                for (int i = 0; i < mt.Length; i += 3)
                {
                    t.Add(i0 + mt[i]); t.Add(i0 + mt[i + (flip ? 2 : 1)]); t.Add(i0 + mt[i + (flip ? 1 : 2)]);
                }
            }
            if (t.Count > 0) { b.verts = v.ToArray(); b.normals = n.ToArray(); b.tris = t.ToArray(); b.tall = src.longModel; }
            return b;
        }

        // ------------------------------------------------------------ Ruta

        /// <summary>
        /// Reserva un paso recto entre dos puntos: las estructuras que lo crucen se abren en túnel.
        /// La ruta anterior se conserva para que nada se cierre a la vista justo detrás de la cápsula.
        /// </summary>
        public void SetRoute(double3 from, double3 to)
        {
            if (_world == null) return;
            var route = new HellRoute { a = from, b = to };
            var old = _world.routes;
            _world.routes = new[] { old[old.Length - 1], route };
            foreach (var s in _sectors.Values)
                if (s.plan != null && _world.RouteTouches(s.plan.sector, route)) { s.dirty = true; s.request++; s.building = false; }
            Refresh();
        }

        // ------------------------------------------------------------ Consultas

        /// <summary>Estructuras a menos de radius metros de unas coordenadas, de cerca a lejos (aunque no estén generadas).</summary>
        public List<InfiernoEstructura> FindStructures(double3 center, float radius)
        {
            var world = _world ?? CreateWorld();
            var list = new List<InfiernoEstructura>();
            if (world == null) return list;
            Vector3Int a = world.SectorAt(center - radius), b = world.SectorAt(center + radius);
            for (int x = a.x; x <= b.x; x++)
                for (int y = a.y; y <= b.y; y++)
                    for (int z = a.z; z <= b.z; z++)
                    {
                        var plan = world.GetPlan(new Vector3Int(x, y, z));
                        if (plan == null) continue;
                        double3 p = world.SectorOrigin(plan.sector) + new double3(plan.Center * world.blockSize);
                        if (math.distance(p, center) > radius) continue;
                        list.Add(new InfiernoEstructura
                        {
                            id = Id(world, plan), psyche = world.psyches[plan.psyche].label, archetype = plan.archetype,
                            position = p, size = (Vector3)(plan.max - plan.min) * world.blockSize,
                        });
                    }
            return list.OrderBy(e => math.distance(e.position, center)).ToList();
        }

        static string Id(HellWorld w, HellPlan p) => $"{w.psyches[p.psyche].code}-{p.seed >> 40:X6}";

        // ------------------------------------------------------------ Carga y descarga

        float DistanceTo(Vector3Int s)
        {
            double3 lo = _world.SectorOrigin(s), hi = lo + new double3(_world.SectorSize);
            return (float)math.distance(_position, math.clamp(_position, lo, hi));
        }

        void Refresh()
        {
            _refreshedAt = _position;
            Vector3 size = _world.SectorSize;
            var c = _world.SectorAt(_position);
            int rx = Mathf.CeilToInt(viewDistance / size.x), ry = Mathf.CeilToInt(viewDistance / size.y), rz = Mathf.CeilToInt(viewDistance / size.z);
            for (int x = c.x - rx; x <= c.x + rx; x++)
                for (int y = c.y - ry; y <= c.y + ry; y++)
                    for (int z = c.z - rz; z <= c.z + rz; z++)
                    {
                        var k = new Vector3Int(x, y, z);
                        if (_sectors.ContainsKey(k) || DistanceTo(k) > viewDistance) continue;
                        _sectors.Add(k, new Sector { plan = _world.GetPlan(k) });
                    }

            _toRemove.Clear(); _pending.Clear();
            foreach (var kv in _sectors)
            {
                var s = kv.Value;
                s.distance = DistanceTo(kv.Key);
                // Con margen, para que nada parpadee justo en el límite.
                if (s.distance > viewDistance * 1.08f) { _toRemove.Add(kv.Key); continue; }
                if (s.plan == null) continue;
                bool want = s.distance <= detailDistance * (s.wantDetail ? 1.15f : 1f);
                if (want != s.wantDetail) { s.wantDetail = want; s.request++; s.building = false; }
                if (!s.building && (s.dirty || s.detail != s.wantDetail)) _pending.Add(s);
            }
            foreach (var k in _toRemove) { var s = _sectors[k]; Release(s); _emerging.Remove(s); _sectors.Remove(k); }
            _pending.Sort((p, q) => q.distance.CompareTo(p.distance)); // el más cercano, al final
        }

        void Update()
        {
            if (!Application.isPlaying || _world == null) return;
            PlaceRoot();
            if (math.distance(_position, _refreshedAt) > blockSize * 2f) Refresh();

            while (_running < maxJobs && _pending.Count > 0)
            {
                var s = _pending[_pending.Count - 1];
                _pending.RemoveAt(_pending.Count - 1);
                Launch(s);
            }

            for (int i = 0; i < uploadsPerFrame && _results.TryDequeue(out var r);)
            {
                if (r.epoch != _epoch) continue;
                _running--;
                if (r.error != null) Debug.LogException(r.error, this);
                if (!_sectors.TryGetValue(r.key, out var s) || s.request != r.request || !s.building) continue;
                s.building = false;
                if (r.data == null) { s.dirty = false; s.detail = r.detail; continue; }
                Apply(s, r.data, r.detail, emergeTime > 0f);
                i++;
            }

            for (int i = _emerging.Count - 1; i >= 0; i--)
            {
                var s = _emerging[i];
                s.emerge = Mathf.Min(1f, s.emerge + Time.deltaTime / Mathf.Max(emergeTime, 0.01f));
                SetScale(s);
                if (s.emerge >= 1f) _emerging.RemoveAt(i);
            }
        }

        void Launch(Sector s)
        {
            var world = _world; var plan = s.plan; var queue = _results;
            var r = new Result { epoch = _epoch, request = s.request, key = plan.sector, detail = s.wantDetail };
            s.building = true;
            _running++;
            Task.Run(() =>
            {
                try { r.data = HellMesher.Build(world, plan, r.detail); }
                catch (Exception e) { r.error = e; }
                queue.Enqueue(r);
            });
        }

        void Apply(Sector s, HellMeshData data, bool detail, bool emerge)
        {
            string id = Id(_world, s.plan);
            if (s.go == null)
            {
                s.go = new GameObject($"{id} {s.plan.archetype}");
                s.go.hideFlags = _root.gameObject.hideFlags;
                s.go.transform.SetParent(_root, false);
                s.go.AddComponent<MeshFilter>();
                s.renderer = s.go.AddComponent<MeshRenderer>();
                if (materials != null && materials.Length > 0) s.renderer.sharedMaterial = materials[(int)((s.plan.seed >> 8) % (ulong)materials.Length)];
                s.renderer.lightProbeUsage = LightProbeUsage.Off;
                s.renderer.reflectionProbeUsage = ReflectionProbeUsage.Off;
                PlaceSector(s);
                if (emerge) { s.emerge = 0f; _emerging.Add(s); SetScale(s); }
            }
            Kill(s.mesh);
            s.mesh = data.ToMesh(id);
            s.go.GetComponent<MeshFilter>().sharedMesh = s.mesh;
            s.renderer.shadowCastingMode = detail ? ShadowCastingMode.On : ShadowCastingMode.Off;
            s.detail = detail; s.dirty = false; s.building = false;
        }

        // A lo lejos solo se ve la silueta: engorda desde una línea, sin aparecer de golpe.
        static void SetScale(Sector s)
        {
            float k = Mathf.Lerp(0.001f, 1f, Mathf.SmoothStep(0f, 1f, s.emerge));
            s.go.transform.localScale = new Vector3(k, 1f, k);
        }

        void PlaceSector(Sector s)
        {
            s.go.transform.localPosition = Vector3.Scale(s.plan.sector - _base, _world.SectorSize) + s.plan.Center * _world.blockSize;
        }

        void PlaceRoot()
        {
            var here = _world.SectorAt(_position);
            if ((here - _base).sqrMagnitude > 16)
            {
                _base = here;
                foreach (var s in _sectors.Values) if (s.go != null) PlaceSector(s);
            }
            _root.position = AnchorPoint + (Vector3)(float3)(_world.SectorOrigin(_base) - _position);
        }

        /// <summary>Resumen para el inspector.</summary>
        public string Stats()
        {
            int n = 0, near = 0; long tris = 0;
            foreach (var s in _sectors.Values)
                if (s.mesh != null) { n++; if (s.detail) near++; tris += s.mesh.GetIndexCount(0) / 3; }
            return $"{n} estructuras ({near} con bloques), {tris / 1000} k triángulos. Coordenadas: {_position.x:0}, {_position.y:0}, {_position.z:0}";
        }
    }
}
