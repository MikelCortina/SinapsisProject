using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.Rendering.Universal;

namespace Sinapsis
{
    /// <summary>
    /// Visor de la cápsula. Está guardado dentro de un brazo telescópico escondido en la pared; solo se ve la trampilla.
    /// Clic (o E) mirando de cerca el botón rojo de debajo: aparecen los brazos del jugador y lo pulsa con el dedo. El
    /// jugador se coloca delante del monitor mientras el brazo sale de la pared, se abren las compuertas de debajo y las
    /// gafas se descuelgan por sus cables hasta la altura de los ojos; entonces las agarra con las dos manos y acerca la
    /// cara a los cristales. La imagen se funde a negro y se pasa a la cámara exterior, vista como una cinta VHS en blanco y
    /// negro. E otra vez: aparta la cara, las suelta, recupera el control y las gafas suben y se guardan solas.
    ///
    /// Piezas de la cápsula (Blender/brazo_visor.py): Visor_Brazo_1, _2 y _3 (salen a la vez que se despliegan, primero el
    /// último, que arrastra a los otros), Visor_Tapa, Visor_Puerta_A y _B (giran en su origen) y Visor_Cable (se estira
    /// hacia abajo desde su origen). Botón (Blender/boton_visor.py): Visor_Boton, que se hunde en su eje Z; sin él se usa
    /// con E mirando la trampilla. Los brazos del jugador los pone <see cref="BrazosJugador"/>. Si no hay brazo, el jugador acerca la cara al visor allí donde esté.
    ///
    /// Va en el objeto del visor. Si en la escena no hay ninguno, se añade solo al darle a Play
    /// (busca el objeto "Visor" y crea "CamaraExterior" delante de la cápsula).
    /// </summary>
    public class VisorVHS : MonoBehaviour, IInteractuable
    {
        [Header("Referencias (vacías = se buscan solas)")]
        public FirstPersonPlayer player;
        [Tooltip("Cámara de la cabeza del jugador.")]
        public Transform head;
        [Tooltip("Cámara exterior de la cápsula. Si falta, se crea delante de la cápsula.")]
        public Camera exteriorCamera;
        [Tooltip("Shader 'Sinapsis/VHS Blanco y Negro'.")]
        public Shader vhsShader;

        [Header("Interacción")]
        [Tooltip("Distancia máxima (m) entre la cabeza y el botón rojo (o la trampilla, si no hay botón) para poder ponérselo.")]
        public float interactDistance = 2.5f;
        [Tooltip("Ángulo máximo (grados) entre hacia dónde miras y la trampilla. Solo si la cápsula no tiene botón rojo.")]
        [Range(5f, 90f)] public float lookAngle = 40f;
        [Tooltip("Radio (m) alrededor del centro del botón rojo en el que cuenta como que lo estás mirando.")]
        public float buttonAimRadius = 0.16f;

        [Header("Pulsar el botón")]
        [Tooltip("Segundos que tarda en acercarse y llevar el dedo hasta el botón.")]
        public float pressReachDuration = 0.95f;
        [Tooltip("Segundos que el dedo está hundiendo el botón.")]
        public float pressHoldDuration = 0.26f;
        [Tooltip("Metros que se hunde el botón.")]
        public float pressDepth = 0.02f;
        [Tooltip("Distancia horizontal (m) entre los ojos y el botón al pulsarlo.")]
        public float pressDistance = 0.55f;

        [Header("Ponérselo y quitárselo")]
        [Tooltip("Segundos que tarda el jugador en colocarse delante del monitor.")]
        public float approachDuration = 0.9f;
        [Tooltip("Segundos que tarda el brazo en salir de la pared.")]
        public float armDuration = 1.7f;
        [Tooltip("Segundos que tardan en abrirse (y cerrarse) las compuertas de debajo del brazo.")]
        public float doorDuration = 0.45f;
        [Tooltip("Segundos que tardan las gafas en descolgarse (y en volver a subir).")]
        public float dropDuration = 1.5f;
        [Tooltip("Segundos que tarda en echar las manos a las gafas y agarrarlas.")]
        public float grabDuration = 1.15f;
        [Tooltip("Metros que acerca las gafas hacia la cara al ponérselas (los cables se inclinan).")]
        [Range(0f, 0.25f)] public float pullDistance = 0.11f;
        [Tooltip("Segundos que tarda en acercar la cara al visor (y en apartarla).")]
        public float leanDuration = 0.8f;
        [Tooltip("Segundos que tarda el brazo en recogerse. El jugador ya puede moverse.")]
        public float retractDuration = 1.5f;
        [Tooltip("Segundos de estática al entrar / salir de la cámara.")]
        public float staticDuration = 0.6f;
        [Tooltip("Distancia (m) entre los ojos y el visor antes de acercar la cara.")]
        public float standDistance = 0.7f;
        [Tooltip("Distancia extra (m) entre la parte delantera del visor y el ojo al final.")]
        public float eyeGap = 0.02f;

        [Header("Brazo")]
        [Tooltip("Monitor delante del que se para el brazo. Vacío = el de la pared del fondo (Cube.003).")]
        public Transform monitor;
        [Tooltip("Metros que sale el brazo de la pared. 0 = hasta quedar delante del monitor. Nunca sale más de lo que dan los tramos.")]
        public float armExtension = 0f;
        [Tooltip("Metros que se descuelgan las gafas. 0 = hasta la altura de los ojos del jugador.")]
        public float dropLength = 0f;
        [Tooltip("Cuánto se balancean las gafas colgadas de los cables (0 = nada).")]
        [Range(0f, 2f)] public float sway = 1f;

        [Header("Cámara exterior")]
        [Tooltip("Alto en píxeles de la imagen de la cámara (VHS ≈ 240).")]
        [Range(120, 576)] public int verticalResolution = 240;
        [Tooltip("Proporción de la imagen de la cámara (1 = cuadrada, 1,333 = 4:3). Ocupa todo el alto; los lados quedan en negro.")]
        public float feedAspect = 1f;
        [Tooltip("Margen negro alrededor de la imagen, en fracción del alto de la pantalla.")]
        [Range(0f, 0.2f)] public float feedMargin = 0f;
        [Tooltip("Redondeo de las esquinas de la imagen (fracción del alto).")]
        [Range(0f, 0.2f)] public float feedCorner = 0f;
        [Tooltip("Brillo del borde fino alrededor de la imagen (0 = sin borde).")]
        [Range(0f, 1f)] public float feedFrame = 0f;
        [Tooltip("Muestra también los textos de cámara (CAM, contador de cinta, SP). Si no, solo el punto rojo de grabación.")]
        public bool showOsdText = false;
        [Tooltip("Tamaño del punto rojo de grabación (fracción del alto de la imagen).")]
        [Range(0f, 0.1f)] public float recDotSize = 0.045f;
        public Color recDotColor = new Color(0.95f, 0.05f, 0.05f, 1f);

        static Texture2D s_Dot;

        /// <summary>Círculo blanco con borde suavizado, para el punto de grabación.</summary>
        static Texture2D DotTexture()
        {
            if (s_Dot != null) return s_Dot;
            const int n = 64;
            s_Dot = new Texture2D(n, n, TextureFormat.RGBA32, false) { hideFlags = HideFlags.DontSave, filterMode = FilterMode.Bilinear, wrapMode = TextureWrapMode.Clamp };
            var px = new Color32[n * n];
            float r = n * 0.5f - 1f;
            for (int y = 0; y < n; y++)
                for (int x = 0; x < n; x++)
                {
                    float dist = Vector2.Distance(new Vector2(x + 0.5f, y + 0.5f), new Vector2(n * 0.5f, n * 0.5f));
                    byte a = (byte)(Mathf.Clamp01(r - dist + 0.5f) * 255f);
                    px[y * n + x] = new Color32(255, 255, 255, a);
                }
            s_Dot.SetPixels32(px);
            s_Dot.Apply();
            return s_Dot;
        }

        [Header("Imagen VHS")]
        [Range(0.5f, 3f)] public float contrast = 1.7f;
        [Range(-0.5f, 0.5f)] public float brightness = 0.02f;
        [Range(0f, 1f)] public float noise = 0.14f;
        [Range(0f, 1f)] public float scanlines = 0.3f;
        [Range(0f, 0.02f)] public float jitter = 0.0025f;
        [Range(0f, 1f)] public float tracking = 0.7f;
        [Range(0f, 3f)] public float vignette = 1.1f;
        [Range(0f, 4f)] public float blur = 1.3f;
        [Tooltip("Texto de la cámara (arriba a la derecha).")]
        public string cameraLabel = "CAM-01  EXT";

        enum State { Idle, Pressing, Reaching, Dropping, Grabbing, Leaning, StaticIn, Viewing, StaticOut, Unleaning, Raising, Retracting }
        State _state = State.Idle;
        float _t;

        Vector3 _restPos;
        Quaternion _restRot;
        Vector3 _lensLocal;     // centro de los cristales, en espacio local del visor
        Quaternion _lookLocal;  // de los ejes del visor a los de quien se lo pone (Z hacia delante, Y arriba)
        Vector3 _frontLocal;    // eje local hacia el que miran los cristales
        float _frontDistLocal;  // de los cristales a la cara delantera del visor (local)
        Collider[] _colliders;  // del visor y de los tramos que se mueven

        // Jugador: de dónde sale, dónde se coloca y dónde acaba con la cara en el visor
        Vector3 _playerFrom, _playerStand, _playerEye;
        Quaternion _playerRotFrom, _playerRotTo;
        float _pitchFrom, _pitchStand;
        Vector3 _headLocal;     // sitio normal de la cabeza
        float _headLean;        // metros que sube (+) o baja (-) la cabeza para quedar a la altura de los cristales
        float _standEyeY;        // altura de los ojos de pie frente al visor
        Vector3 _restLens;      // centro de los cristales con el brazo recogido
        CharacterController _playerCC;

        // Brazo: tramos que se deslizan (vacío si la cápsula no lo tiene), compuertas y cables
        readonly Transform[] _arm = new Transform[3];
        readonly Vector3[] _armRest = new Vector3[3];
        readonly float[] _armStroke = new float[3]; // metros que sale cada tramo respecto al anterior
        readonly Transform[] _door = new Transform[2];
        readonly Quaternion[] _doorRest = new Quaternion[2];
        readonly Vector3[] _doorAxis = new Vector3[2];
        Transform _cable;
        Vector3 _cableRest;         // de dónde cuelgan las gafas, con el brazo recogido
        Quaternion _cableRestRot;
        Vector3 _cableRestScale;
        int _cableAxis;             // eje local en el que se estira
        float _cableRestLength, _cableUnit; // largo recogido (m) y metros por unidad de escala
        Renderer _lid;              // trampilla: lo que se mira para usarlo
        bool _hasArm;
        Vector3 _armDir;            // hacia dónde sale el brazo
        float _armTravel;           // metros que sale
        float _dropTravel;          // metros que se descuelgan las gafas
        float _ext, _drop;          // metros que está fuera / descolgado ahora
        float _swayPos, _swayVel;   // balanceo de las gafas (m, respecto a donde cuelgan)
        const float DoorAngle = 95f;

        // Botón rojo y manos
        BrazosJugador _hands;
        Renderer _button;           // null si la cápsula no lo tiene
        Vector3 _buttonRest;
        Vector3 _buttonOut;         // hacia fuera de la pared
        float _buttonTop;           // de su origen a la cara que se pulsa (m)
        float _pushed;              // metros que está hundido
        Vector3 _pressPos;          // dónde se coloca el jugador para pulsarlo
        float _pressDip;            // metros que baja la cabeza para llegar
        float _headDip;             // lo que le queda por recuperar al apartarse
        float _headY;               // altura de la cabeza respecto a su sitio, al inclinarse hacia las gafas
        BrazosJugador.Clave[] _pressKeys, _grabKeys, _releaseKeys;
        float _pressClock = -1f, _grabClock = -1f, _releaseClock = -1f; // relojes de cada movimiento (-1 = parado)
        float _contact;             // segundo en el que el dedo toca el botón
        float _buttonVel;
        float _pullVel, _follow = 0.2f;
        float _pull;                // metros que las manos traen las gafas hacia la cara
        Vector3 _pullDir;           // hacia el jugador
        float _eyeBack;             // de los cristales a los ojos con las gafas puestas
        float _bobPhase, _bob;      // balanceo de los pasos
        Vector3 _bobLast;
        Vector3 _kick, _kickVel;    // pequeño empujón del cuerpo al hacer fuerza (m, en ejes del jugador)
        bool _cursorWasLocked;
        const float GrabLead = 0.35f; // segundos que las manos empiezan a subir antes de que las gafas paren
        const float GrabLean = 0.55f; // cuánto se ha inclinado ya cuando agarra las gafas

        RenderTexture _rt;
        Material _mat;
        float _fade;            // 0..1 negro encima de todo
        float _static;          // 0..1 estática en la imagen VHS
        float _viewStart;
        int _savedMask;
        bool _maskSaved;
        Camera _headCam;
        GUIStyle _style;

        public bool IsWearing => _state != State.Idle;

        // ------------------------------------------------------------------ montaje automático

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void AutoInstall()
        {
            if (FindAnyObjectByType<VisorVHS>(FindObjectsInactive.Include) != null) return;
            var visor = FindVisorObject();
            if (visor == null) return;
            visor.AddComponent<VisorVHS>();
            Debug.Log($"[Sinapsis] Visor VHS añadido en Play a '{visor.name}'. Usa el menú Sinapsis/Visor para guardarlo en la escena y mover la cámara exterior.");
        }

        /// <summary>Busca el objeto del visor: por nombre o por la malla "Visor".</summary>
        public static GameObject FindVisorObject()
        {
            foreach (var mf in FindObjectsByType<MeshFilter>(FindObjectsInactive.Exclude))
                if (mf.sharedMesh != null && mf.sharedMesh.name == "Visor") return mf.gameObject;
            var go = GameObject.Find("Visor");
            if (go != null && go.GetComponentInChildren<Renderer>() != null) return go;
            return null;
        }

        /// <summary>Crea la cámara exterior delante de la cápsula, mirando hacia donde mira el jugador al empezar.</summary>
        public static Camera CreateExteriorCamera(Transform player, Transform visor)
        {
            var capsule = GameObject.Find("Capsula");
            Transform root = capsule != null ? capsule.transform : (visor != null && visor.parent != null ? visor.root : null);

            Vector3 refPos = player != null ? player.position : (visor != null ? visor.position : Vector3.zero);
            Vector3 fwd = player != null ? player.forward : Vector3.forward;
            fwd.y = 0f;
            if (fwd.sqrMagnitude < 1e-4f) fwd = Vector3.forward;
            fwd.Normalize();

            float eyeY = refPos.y + 1.65f;
            var head = player != null ? player.GetComponentInChildren<Camera>() : null;
            if (head != null) eyeY = head.transform.position.y;

            Vector3 pos;
            Vector3 dir;
            if (root != null && TryBounds(root, out var b))
            {
                // Eje largo de la cápsula, con el sentido hacia el que mira el jugador
                Vector3 axis = b.size.z >= b.size.x ? Vector3.forward : Vector3.right;
                if (Vector3.Dot(axis, fwd) < 0f) axis = -axis;
                float extent = Mathf.Abs(Vector3.Dot(b.extents, axis));
                pos = new Vector3(b.center.x, eyeY, b.center.z) + axis * (extent + 0.4f);
                dir = axis;
            }
            else
            {
                pos = new Vector3(refPos.x, eyeY, refPos.z) + fwd * 4f;
                dir = fwd;
            }

            var go = new GameObject("CamaraExterior");
            go.transform.SetPositionAndRotation(pos, Quaternion.LookRotation(dir, Vector3.up));
            if (root != null) go.transform.SetParent(root, true);
            var cam = go.AddComponent<Camera>();
            var main = head != null ? head : Camera.main;
            if (main != null) cam.CopyFrom(main);
            cam.transform.SetPositionAndRotation(pos, Quaternion.LookRotation(dir, Vector3.up));
            cam.targetTexture = null;
            cam.nearClipPlane = 0.1f;
            cam.fieldOfView = 70f;
            cam.depth = -10f;
            cam.enabled = false;
            var data = cam.GetUniversalAdditionalCameraData();
            if (main != null)
            {
                var mainData = main.GetUniversalAdditionalCameraData();
                data.renderPostProcessing = mainData.renderPostProcessing;
                data.antialiasing = mainData.antialiasing;
            }
            return cam;
        }

        static bool TryBounds(Transform root, out Bounds b)
        {
            b = default;
            var rs = root.GetComponentsInChildren<Renderer>();
            bool any = false;
            foreach (var r in rs)
            {
                if (r.GetComponentInParent<VisorVHS>() != null) continue;
                if (!any) { b = r.bounds; any = true; }
                else b.Encapsulate(r.bounds);
            }
            return any;
        }

        // ------------------------------------------------------------------ ciclo de vida

        void Start()
        {
            if (player == null) player = FindAnyObjectByType<FirstPersonPlayer>();
            if (head == null && player != null) head = player.head;
            if (head == null && Camera.main != null) head = Camera.main.transform;
            if (head != null) _headCam = head.GetComponent<Camera>();

            if (exteriorCamera == null)
            {
                var existing = GameObject.Find("CamaraExterior");
                if (existing != null) exteriorCamera = existing.GetComponent<Camera>();
                if (exteriorCamera == null) exteriorCamera = CreateExteriorCamera(player != null ? player.transform : null, transform);
            }
            exteriorCamera.enabled = false;

            if (vhsShader == null) vhsShader = Shader.Find("Sinapsis/VHS Blanco y Negro");
            if (vhsShader != null) _mat = new Material(vhsShader) { hideFlags = HideFlags.DontSave };
            else Debug.LogWarning("[Sinapsis] No encuentro el shader 'Sinapsis/VHS Blanco y Negro'.");

            _playerCC = player != null ? player.GetComponent<CharacterController>() : null;
            FindLens();
            Stow(transform);
            FindArm();
            StoreRest();
            FindColliders();
            FindButton();
            _lookLocal = Quaternion.Inverse(transform.rotation) * Quaternion.LookRotation(-Flat(transform.TransformDirection(_frontLocal)), Vector3.up);
            _hands = BrazosJugador.Crear(player, head);
            _contact = pressReachDuration;
            BuildKeys();
        }

        void FindButton()
        {
            _button = FindRenderer("Visor_Boton");
            if (_button == null) return;
            var t = _button.transform;
            Vector3 c = _button.localBounds.center, e = _button.localBounds.extents;
            float side = c.z < 0f ? -1f : 1f;
            _buttonRest = t.position;
            _buttonOut = (t.forward * side).normalized;
            _buttonTop = (Mathf.Abs(c.z) + e.z) * Mathf.Abs(t.lossyScale.z);
        }

        /// <summary>
        /// Guarda las gafas en su sitio dentro del brazo: la parte de arriba, en el extremo de los cables recogidos.
        /// No las gira. Devuelve falso si la cápsula no tiene ese brazo.
        /// </summary>
        public static bool Stow(Transform visor)
        {
            var cable = FindRenderer("Visor_Cable");
            var mr = visor != null ? visor.GetComponent<Renderer>() : null;
            if (cable == null || mr == null) return false;
            Bounds c = cable.bounds, v = mr.bounds;
            Vector3 move = new Vector3(c.center.x, c.min.y, c.center.z) - new Vector3(v.center.x, v.max.y, v.center.z);
            if (move.sqrMagnitude > 1e-8f) visor.position += move;
            return true;
        }

        /// <summary>Busca las piezas del brazo y calcula cuánto puede y tiene que salir.</summary>
        void FindArm()
        {
            _hasArm = false;
            _armDir = Vector3.zero;
            _armTravel = 0f;
            var r = new[] { FindRenderer("Visor_Brazo_1"), FindRenderer("Visor_Brazo_2"), FindRenderer("Visor_Brazo_3") };
            var doors = new[] { FindRenderer("Visor_Puerta_A"), FindRenderer("Visor_Puerta_B") };
            var cable = FindRenderer("Visor_Cable");
            _lid = FindRenderer("Visor_Tapa");
            if (r[0] == null || r[1] == null || r[2] == null || doors[0] == null || doors[1] == null || cable == null || _lid == null)
            {
                Debug.LogWarning("[Sinapsis] La cápsula no tiene el brazo del visor (Visor_Brazo_1.._3, Visor_Tapa, Visor_Puerta_A/_B y Visor_Cable): el visor no saldrá de la pared.");
                _lid = null;
                return;
            }

            // Hacia fuera de la pared: donde está la trampilla
            Vector3 dir = _lid.bounds.center - r[2].bounds.center;
            dir = Mathf.Abs(dir.x) >= Mathf.Abs(dir.z) ? new Vector3(Mathf.Sign(dir.x), 0f, 0f) : new Vector3(0f, 0f, Mathf.Sign(dir.z));

            float dist = armExtension;
            if (dist <= 0f)
            {
                if (monitor == null) { var m = GameObject.Find("Cube.003"); if (m != null) monitor = m.transform; }
                var mr = monitor != null ? monitor.GetComponentInChildren<Renderer>() : null;
                Vector3 target;
                if (mr != null) target = mr.bounds.center;
                else
                {
                    var capsule = GameObject.Find("Capsula");
                    if (capsule == null || !TryBounds(capsule.transform, out var b)) return;
                    target = b.center;
                    Debug.LogWarning("[Sinapsis] No encuentro el monitor del visor (Cube.003): el brazo sale hasta el centro del pasillo.");
                }
                dist = Vector3.Dot(target - transform.TransformPoint(_lensLocal), dir);
            }

            // Cada tramo sale de dentro del anterior (el primero, de la pared) y siempre se queda un trozo metido
            float total = 0f;
            for (int i = 0; i < 3; i++) total += _armStroke[i] = Stroke(r[Mathf.Max(0, i - 1)].bounds, r[i].bounds, dir);
            dist = Mathf.Min(dist, total);
            if (dist <= 0.01f) return;
            for (int i = 0; i < 3; i++) { _armStroke[i] *= dist / total; _arm[i] = r[i].transform; }

            for (int i = 0; i < 2; i++)
            {
                // Cada hoja cae hacia abajo girando en su bisagra (su origen), que va a lo largo del brazo
                _door[i] = doors[i].transform;
                Vector3 leaf = doors[i].bounds.center - _door[i].position;
                leaf -= dir * Vector3.Dot(leaf, dir);
                leaf.y = 0f;
                _doorAxis[i] = Vector3.Cross(leaf.normalized, Vector3.down);
            }

            _cable = cable.transform;
            Vector3 size = cable.GetComponent<MeshFilter>().sharedMesh.bounds.size;
            Vector3 up = Abs(Quaternion.Inverse(_cable.rotation) * Vector3.up);
            _cableAxis = up.x > up.y && up.x > up.z ? 0 : up.y > up.z ? 1 : 2;
            _cableUnit = size[_cableAxis] * Mathf.Abs(_cable.lossyScale[_cableAxis] / _cable.localScale[_cableAxis]);
            _cableRestLength = _cableUnit * Mathf.Abs(_cable.localScale[_cableAxis]);

            _armDir = dir;
            _armTravel = dist;
            _hasArm = true;
        }

        static Renderer FindRenderer(string name)
        {
            var go = GameObject.Find(name);
            return go != null ? go.GetComponent<Renderer>() : null;
        }

        /// <summary>Lo que puede salir un tramo del anterior dejando dentro al menos un 8 % de su largo.</summary>
        static float Stroke(Bounds outer, Bounds inner, Vector3 dir)
        {
            float outerEnd = Vector3.Dot(outer.center, dir) + Mathf.Abs(Vector3.Dot(outer.extents, dir));
            float half = Mathf.Abs(Vector3.Dot(inner.extents, dir));
            float innerStart = Vector3.Dot(inner.center, dir) - half;
            return Mathf.Max(0f, outerEnd - innerStart - half * 2f * 0.08f);
        }

        void FindColliders()
        {
            var list = new System.Collections.Generic.List<Collider>(GetComponentsInChildren<Collider>());
            if (_hasArm) foreach (var a in _arm) list.AddRange(a.GetComponentsInChildren<Collider>()); // con compuertas, tapa y cables
            _colliders = list.ToArray();
        }

        void StoreRest()
        {
            _restPos = transform.position;
            _restRot = transform.rotation;
            if (!_hasArm) return;
            for (int i = 0; i < 3; i++) _armRest[i] = _arm[i].position;
            for (int i = 0; i < 2; i++) _doorRest[i] = _door[i].rotation;
            _cableRest = _cable.position;
            _cableRestRot = _cable.rotation;
            _cableRestScale = _cable.localScale;
        }

        /// <summary>
        /// Mide el visor en su malla: centro de los cristales (material "Cristal"), hacia qué eje local
        /// miran, y cuánto sobresale la parte delantera.
        /// </summary>
        void FindLens()
        {
            var mf = GetComponent<MeshFilter>();
            var mr = GetComponent<MeshRenderer>();
            _lensLocal = Vector3.zero;
            _frontLocal = Vector3.forward;
            _frontDistLocal = 0.1f;
            if (mf == null || mf.sharedMesh == null) return;
            var mesh = mf.sharedMesh;
            Bounds mb = mesh.bounds;
            Bounds lb = mb;
            if (mr != null)
            {
                var mats = mr.sharedMaterials;
                for (int i = 0; i < mesh.subMeshCount && i < mats.Length; i++)
                    if (mats[i] != null && mats[i].name.ToLowerInvariant().Contains("cristal"))
                    {
                        lb = mesh.GetSubMesh(i).bounds;
                        break;
                    }
            }
            _lensLocal = lb.center;

            // Eje "arriba" del visor = el eje local que apunta más hacia arriba en el mundo
            Vector3 upLocal = BestAxis(Vector3.up, Vector3.zero);
            // Eje "delante" = hacia donde están desplazados los cristales respecto al centro del visor
            Vector3 d = lb.center - mb.center;
            d -= Vector3.Scale(d, Abs(upLocal));
            Vector3 front = Mathf.Abs(d.x) >= Mathf.Abs(d.y) && Mathf.Abs(d.x) >= Mathf.Abs(d.z) ? new Vector3(Mathf.Sign(d.x), 0, 0)
                          : Mathf.Abs(d.y) >= Mathf.Abs(d.z) ? new Vector3(0, Mathf.Sign(d.y), 0)
                          : new Vector3(0, 0, Mathf.Sign(d.z));
            if (d.sqrMagnitude < 1e-8f) front = BestAxis(Flat(-transform.forward), upLocal); // sin datos: se adivina
            _frontLocal = front;
            _frontDistLocal = Mathf.Abs(Vector3.Dot(mb.center + Vector3.Scale(mb.extents, front) - lb.center, front));
                    }

        static Vector3 Abs(Vector3 v) => new Vector3(Mathf.Abs(v.x), Mathf.Abs(v.y), Mathf.Abs(v.z));
        static Vector3 Flat(Vector3 v) { v.y = 0f; return v.sqrMagnitude > 1e-6f ? v.normalized : Vector3.forward; }

        void OnDestroy()
        {
            if (_rt != null) { _rt.Release(); Destroy(_rt); }
            if (_mat != null) Destroy(_mat);
        }

        void Update()
        {
            if (head == null || exteriorCamera == null) return;
            var kb = Keyboard.current;
            var pad = Gamepad.current;
            bool pressed = (kb != null && kb.eKey.wasPressedThisFrame) || (pad != null && pad.buttonWest.wasPressedThisFrame);
            // El clic que vuelve a capturar el ratón no cuenta como pulsar el botón
            bool clicked = _cursorWasLocked && Mouse.current != null && Mouse.current.leftButton.wasPressedThisFrame;
            _cursorWasLocked = Cursor.lockState == CursorLockMode.Locked;
            float dt = Time.deltaTime;

            switch (_state)
            {
                case State.Idle:
                    if ((pressed || (clicked && _button != null)) && ReferenceEquals(Interaccion.Focus, this) && Interaccion.TryUse())
                    {
                        if (_button != null && player != null) BeginPress();
                        else BeginPutOn();
                    }
                    break;

                case State.Pressing:
                {
                    // Se acerca, estira el dedo y hunde el botón
                    _t += dt;
                    PressPlayer(_t / (_contact * 0.86f));
                    if (_t >= _contact + Mathf.Max(0.01f, pressHoldDuration)) EndPress();
                    break;
                }

                case State.Reaching:
                {
                    // El jugador se coloca y, cuando ya va de camino, el brazo empieza a salir
                    _t += dt;
                    float walk = Mathf.Max(0.01f, approachDuration);
                    float armStart = walk * 0.4f;
                    float arm = Mathf.Max(0.01f, armDuration);
                    Pose(Smooth((_t - armStart) / arm), 0f, 0f, dt);
                    PlacePlayer(Smooth(_t / walk));
                    if (_t >= walk && (!_hasArm || _t >= armStart + arm)) { _state = _hasArm ? State.Dropping : State.Grabbing; _t = 0f; _swayVel = 0.3f; }
                    break;
                }

                case State.Dropping:
                {
                    // Se abren las compuertas y las gafas bajan por los cables; el jugador las sigue con la mirada
                    _t += dt;
                    float door = Mathf.Max(0.01f, doorDuration);
                    float fall = Mathf.Max(0.01f, dropDuration);
                    Pose(1f, _t / door, Unroll((_t - door * 0.8f) / fall), dt);
                    PlacePlayer(1f);
                    if (_grabClock < 0f && _t >= door * 0.8f + fall - GrabLead) _grabClock = 0f; // las manos ya van subiendo
                    if (_t >= door * 0.8f + fall) { _state = State.Grabbing; _t = 0f; }
                    break;
                }

                case State.Grabbing:
                    // Se inclina hacia las gafas y las coge por los lados
                    _t += dt / Mathf.Max(0.2f, grabDuration - GrabLead);
                    if (_grabClock < 0f) _grabClock = _hasArm ? 0f : GrabLead;
                    // Al tocarlas las empuja un pelín antes de tirar de ellas
                    _pull = -0.007f * Mathf.Sin(Mathf.PI * Mathf.InverseLerp(0.78f, 1f, _t));
                    Pose(1f, 1f, 1f, dt);
                    LeanPlayer(GrabLean * Ease(_t / 0.95f));
                    if (_t >= 1f) { _state = State.Leaning; _t = 0f; }
                    break;

                case State.Leaning:
                    _t += dt / Mathf.Max(0.01f, leanDuration);
                    _pull = pullDistance * Ease(_t / 0.9f); // las manos traen las gafas mientras la cara va hacia ellas
                    Pose(1f, 1f, 1f, dt);
                    LeanPlayer(Mathf.Lerp(GrabLean, 1f, Ease(_t)));
                    _fade = Smooth(Mathf.InverseLerp(0.55f, 0.95f, _t));
                    if (_t >= 1f) EnterCamera();
                    break;

                case State.StaticIn:
                    _t += dt / Mathf.Max(0.01f, staticDuration);
                    _fade = 1f - Mathf.Clamp01(_t * 4f);
                    _static = 1f - Smooth(_t);
                    if (_t >= 1f) { _state = State.Viewing; _static = 0f; _fade = 0f; }
                    break;

                case State.Viewing:
                    if (pressed && Interaccion.TryUse()) { _state = State.StaticOut; _t = 0f; }
                    break;

                case State.StaticOut:
                    _t += dt / Mathf.Max(0.01f, staticDuration * 0.7f);
                    _static = Smooth(Mathf.Clamp01(_t * 1.5f));
                    _fade = Mathf.InverseLerp(0.6f, 1f, _t);
                    if (_t >= 1f) ExitCamera();
                    break;

                case State.Unleaning:
                    _t += dt / Mathf.Max(0.01f, leanDuration);
                    if (_releaseClock < 0f) { _releaseClock = 0f; _grabClock = -1f; }
                    if (_t < 0.36f) _pull = pullDistance * (1f - 0.55f * Smooth(_t / 0.36f)); // las devuelve un poco y las suelta: se columpian solas
                    Pose(1f, 1f, 1f, dt);
                    LeanPlayer(1f - Ease(_t));
                    _fade = 1f - Smooth(Mathf.InverseLerp(0.05f, 0.5f, _t));
                    if (_t >= 1f) { ReleasePlayer(); _fade = 0f; _state = _hasArm ? State.Raising : State.Retracting; _t = 0f; _swayVel += 0.08f; }
                    break;

                case State.Raising:
                {
                    // El jugador ya se mueve: las gafas suben y las compuertas se cierran tras ellas
                    _t += dt;
                    float door = Mathf.Max(0.01f, doorDuration);
                    float rise = Mathf.Max(0.01f, dropDuration);
                    Pose(1f, 1f - (_t - rise) / door, 1f - Smooth(_t / rise), dt);
                    if (_t >= rise + door) { _state = State.Retracting; _t = 0f; }
                    break;
                }

                case State.Retracting:
                    _t += dt / Mathf.Max(0.01f, retractDuration);
                    Pose(1f - Smooth(_t), 0f, 0f, dt);
                    if (_t >= 1f || !_hasArm) Finish();
                    break;
            }
            if (_state != State.Idle && _state != State.Pressing && _headDip > 0f)
                _headDip = Mathf.MoveTowards(_headDip, 0f, dt * Mathf.Max(0.01f, _pressDip) / 0.6f);
        }

        /// <summary>Las manos van al final, cuando el jugador, la cabeza y las gafas ya están donde toca en este frame.</summary>
        void LateUpdate()
        {
            if (_state == State.Idle || player == null || head == null) return;
            Body(Time.deltaTime);
            Hands(Time.deltaTime);
        }

        static float Ease(float t) { t = Mathf.Clamp01(t); return t * t * t * (t * (t * 6f - 15f) + 10f); }

        // ------------------------------------------------------------------ manos

        void BeginPress()
        {
            _state = State.Pressing;
            if (_hands != null) { _hands.Tomar(this, true); _hands.Tomar(this, false); }
            _t = _pushed = _buttonVel = _headDip = _headY = _pull = 0f;
            _pressClock = 0f;
            _grabClock = _releaseClock = -1f;
            _kick = _kickVel = Vector3.zero;
            _bobLast = player.transform.position;
            _buttonRest = _button.transform.position;
            _headLocal = head.localPosition;
            player.controlsEnabled = false;
            if (_playerCC != null) _playerCC.enabled = false;
            var p = player.transform;
            _playerFrom = p.position;
            _playerRotFrom = p.rotation;
            _pitchFrom = player.Pitch;

            // Delante del botón, por el lado por el que viene pero sin ponerse muy de lado
            Vector3 top = _buttonRest + _buttonOut * _buttonTop;
            Vector3 wall = Flat(_buttonOut);
            Vector3 from = Flat(_playerFrom - top);
            from = Vector3.RotateTowards(wall, from, 25f * Mathf.Deg2Rad, 0f);
            _playerRotTo = Quaternion.LookRotation(-from, Vector3.up);
            _pressPos = top + from * pressDistance - _playerRotTo * Vector3.right * 0.05f; // el botón, hacia la mano derecha
            _pressPos.y = _playerFrom.y;
            _pressPos.y = GroundedY(_pressPos);

            // Se agacha lo justo para que el brazo llegue
            float eyeY = _pressPos.y + _headLocal.y * p.lossyScale.y;
            _pressDip = Mathf.Clamp(eyeY - top.y - 0.6f, 0f, 0.5f);
            _pitchStand = Mathf.Atan2(eyeY - _pressDip - top.y - 0.08f, pressDistance) * Mathf.Rad2Deg;
            BuildKeys();
        }

        /// <summary>Coreografía de las manos. El objeto es el botón (origen en su cara, Z hacia dentro) o las gafas (origen en su centro, Z hacia delante).</summary>
        void BuildKeys()
        {
            const BrazosJugador.Postura Suelta = BrazosJugador.Postura.Relajada, Apunta = BrazosJugador.Postura.Apuntar, Aprieta = BrazosJugador.Postura.Pulsar,
                                        Abre = BrazosJugador.Postura.Abierta, Coge = BrazosJugador.Postura.Gafas;
            Vector3 V(float x, float y, float z) => new Vector3(x, y, z);
            BrazosJugador.Clave Cuerpo(float t, Vector3 p, Vector3 d, Vector3 palma, BrazosJugador.Postura q) => new BrazosJugador.Clave(t, false, p, d, palma, q);
            BrazosJugador.Clave Objeto(float t, Vector3 p, Vector3 d, Vector3 palma, BrazosJugador.Postura q, bool parada = false) => new BrazosJugador.Clave(t, true, p, d, palma, q, parada);

            // Pulsar: la mano sube floja, con la muñeca caída; apunta, frena, aprieta con el cuerpo y se retira
            float c = _contact = Mathf.Max(0.3f, pressReachDuration), h = Mathf.Max(0.12f, pressHoldDuration), e = c + h, z = pressDepth;
            _pressKeys = new[]
            {
                Cuerpo(0f,           V(0.29f, -0.66f, 0.06f), V(-0.10f, -0.75f, 0.8f), V(-0.8f, -0.5f, -0.3f), Suelta),
                Cuerpo(c * 0.36f,    V(0.27f, -0.38f, 0.21f), V(-0.12f, -0.30f, 1f),   V(-0.7f, -0.8f, -0.1f), Suelta),
                Objeto(c * 0.70f,    V(0.020f, -0.040f, -0.085f), V(-0.45f, 0.28f, 1f), V(-0.60f, -1f, 0f), Apunta),
                Objeto(c * 0.88f,    V(0.010f, -0.010f, -0.026f), V(-0.55f, 0.36f, 1f), V(-0.62f, -1f, 0f), Apunta),
                Objeto(c,            V(0f, 0f, 0f),              V(-0.56f, 0.36f, 1f), V(-0.62f, -1f, 0f), Apunta),
                Objeto(c + h * 0.36f, V(0f, 0.001f, z),          V(-0.56f, 0.47f, 1f), V(-0.62f, -1f, 0f), Aprieta, true),
                Objeto(c + h * 0.75f, V(0f, 0.001f, z * 0.96f),  V(-0.56f, 0.49f, 1f), V(-0.62f, -1f, 0f), Aprieta),
                Objeto(e + 0.10f,    V(0.012f, -0.012f, -0.050f), V(-0.42f, 0.26f, 1f), V(-0.60f, -1f, 0f), Apunta),
                Cuerpo(e + 0.36f,    V(0.27f, -0.37f, 0.22f), V(-0.05f, -0.15f, 1f),   V(-0.7f, -0.8f, 0f), Suelta),
                Cuerpo(e + 0.72f,    V(0.30f, -0.80f, -0.04f), V(0f, -0.9f, 0.7f),     V(-0.9f, -0.3f, -0.3f), Suelta),
            };

            // Coger las gafas: suben por fuera, se abren al llegar, tocan los lados y cierran los dedos por delante
            float g = Mathf.Max(0.3f, grabDuration);
            Vector3 dedos = V(-0.12f, 0.5f, 1f), palmaG = V(-1f, 0f, 0.12f), agarre = V(0.129f, -0.012f, -0.012f);
            _grabKeys = new[]
            {
                Cuerpo(0f,        V(0.29f, -0.68f, 0.05f), V(-0.05f, -0.75f, 0.8f), V(-0.9f, -0.3f, -0.3f), Suelta),
                Cuerpo(g * 0.30f, V(0.28f, -0.37f, 0.22f), V(0.02f, -0.12f, 1f),    V(-0.9f, -0.5f, 0f),    Suelta),
                Objeto(g * 0.58f, V(0.205f, -0.075f, -0.085f), V(0.05f, 0.38f, 1f), V(-1f, -0.25f, 0.1f),   Abre),
                Objeto(g * 0.77f, V(0.147f, -0.018f, -0.020f), V(-0.05f, 0.50f, 1f), palmaG, Abre),
                Objeto(g * 0.85f, agarre, dedos, palmaG, Abre, true),
                Objeto(g * 0.97f, agarre, dedos, palmaG, Coge, true),
            };

            // Soltarlas: abre los dedos, separa las manos y las deja caer
            float u = Mathf.Max(0.3f, leanDuration);
            _releaseKeys = new[]
            {
                Objeto(0f,         agarre, dedos, palmaG, Coge, true),
                Objeto(u * 0.26f,  agarre, dedos, palmaG, Coge, true),
                Objeto(u * 0.42f,  agarre + V(0.008f, 0f, -0.006f), dedos, palmaG, Abre),
                Objeto(u * 0.60f,  V(0.180f, -0.040f, -0.07f), V(0.04f, 0.35f, 1f), V(-1f, -0.2f, 0.1f), Abre),
                Cuerpo(u * 1.05f,  V(0.28f, -0.36f, 0.24f), V(0.05f, 0f, 1f),       V(-0.9f, -0.6f, 0f),    Suelta),
                Cuerpo(u * 1.05f + 0.42f,  V(0.30f, -0.80f, -0.04f), V(0f, -0.9f, 0.7f),    V(-0.9f, -0.3f, -0.3f), Suelta),
            };
        }

        /// <summary>k = tiempo 0..1: la mirada va por delante, luego los pies.</summary>
        void PressPlayer(float k)
        {
            var p = player.transform;
            float move = Ease(k), look = Smooth(k / 0.75f);
            p.SetPositionAndRotation(Vector3.Lerp(_playerFrom, _pressPos, move), Quaternion.Slerp(_playerRotFrom, _playerRotTo, look));
            player.Pitch = Mathf.Lerp(_pitchFrom, _pitchStand, look);
            _headDip = _pressDip * move;
        }

        /// <summary>Botón pulsado: arranca el brazo del visor. La cabeza y la mano se recogen por el camino.</summary>
        void EndPress()
        {
            head.localPosition = _headLocal; // BeginPutOn mide con la cabeza en su sitio
            BeginPutOn();
        }

        bool PlayerHeld => _state != State.Idle && _state != State.Raising && _state != State.Retracting;

        /// <summary>Peso del cuerpo: pasos al moverse y un empujoncito al apretar el botón o coger las gafas.</summary>
        void Body(float dt)
        {
            if (!PlayerHeld || dt <= 0f) return;
            Vector3 d = player.transform.position - _bobLast;
            _bobLast = player.transform.position;
            d.y = 0f;
            float speed = d.magnitude / dt;
            _bobPhase += d.magnitude * 4.6f; // un paso cada ~0,7 m
            _bob = Mathf.Lerp(_bob, Mathf.Clamp01(speed / 0.8f), 1f - Mathf.Exp(-10f * dt));

            Vector3 want = Vector3.zero;
            if (_state == State.Pressing && _t > _contact - 0.05f) want = new Vector3(0.004f, -0.006f, 0.022f); // se apoya en el dedo
            for (float left = Mathf.Min(dt, 0.1f); left > 0f; left -= 0.01f)
            {
                float h = Mathf.Min(left, 0.01f);
                _kickVel += ((want - _kick) * 170f - _kickVel * 19f) * h;
                _kick += _kickVel * h;
            }
            float breath = Mathf.Sin(Time.time * 1.7f) * 0.0025f;
            float lean = _state == State.Leaning ? 1f - Ease(_t) : _state == State.Unleaning ? Ease(_t) : 1f; // con la cara en las gafas, quieta
            if (_state == State.StaticIn || _state == State.Viewing || _state == State.StaticOut) lean = 0f;
            float dip = _pressDip > 0f ? _pressDip * (_state == State.Pressing ? _headDip / _pressDip : Smooth(_headDip / _pressDip)) : 0f;
            head.localPosition = _headLocal + Vector3.up * (_headY - dip)
                               + (Vector3.down * (Mathf.Abs(Mathf.Sin(_bobPhase)) * 0.016f * _bob) + Vector3.right * (Mathf.Sin(_bobPhase) * 0.008f * _bob)
                               + Vector3.up * breath + _kick) * lean;
        }

        /// <summary>Mueve las manos por su coreografía; el botón se hunde lo que lo empuje el dedo.</summary>
        void Hands(float dt)
        {
            float before = _pressClock;
            if (_pressClock >= 0f) _pressClock = _state == State.Pressing ? _t : _pressClock + dt;
            if (_grabClock >= 0f) _grabClock += dt;
            if (_releaseClock >= 0f) _releaseClock += dt;
            if (_pressKeys != null && _pressClock > _pressKeys[_pressKeys.Length - 1].t) _pressClock = -1f;
            if (_releaseKeys != null && _releaseClock > _releaseKeys[_releaseKeys.Length - 1].t + 0.1f) _releaseClock = -1f;

            if (_hands != null)
            {
                _hands.Ocultos = _state == State.StaticIn || _state == State.Viewing || _state == State.StaticOut;
                _hands.Guardar(this);
                if (_pressClock >= 0f && _button != null)
                {
                    Vector3 top = _buttonRest + _buttonOut * _buttonTop;
                    _hands.Mover(this, true, BrazosJugador.Toque.PuntaIndice, _pressKeys, _pressClock, top, Quaternion.LookRotation(-_buttonOut, Vector3.up), false);
                }
                var keys = _grabClock >= 0f ? _grabKeys : _releaseKeys;
                float clock = _grabClock >= 0f ? _grabClock : _releaseClock;
                if (clock >= 0f)
                {
                    Quaternion look = transform.rotation * _lookLocal;
                    Vector3 centre = transform.TransformPoint(GetComponent<MeshFilter>().sharedMesh.bounds.center);
                    _hands.Mover(this, true, BrazosJugador.Toque.Palma, keys, clock, centre, look, false);
                    _hands.Mover(this, false, BrazosJugador.Toque.Palma, keys, clock - 0.07f, centre, look, false); // la izquierda, un pelín después
                }
                _hands.Actualizar();
            }

            if (_button == null) return;
            // Lo que el dedo tiene hundido el botón; al soltarlo vuelve con su muelle
            float finger = 0f;
            if (_pressClock >= 0f)
                finger = _hands != null ? Vector3.Dot(_buttonRest + _buttonOut * _buttonTop - _hands.PuntaIndice(true), _buttonOut)
                                        : _state == State.Pressing && _t > _contact ? pressDepth : 0f;
            finger = _pressClock > _contact * 0.9f ? Mathf.Clamp(finger, 0f, pressDepth) : 0f;
            _buttonVel += (-_pushed * 2600f - _buttonVel * 55f) * Mathf.Min(dt, 0.02f);
            _pushed += _buttonVel * Mathf.Min(dt, 0.02f);
            if (_pushed < finger) { _pushed = finger; _buttonVel = 0f; }
            _button.transform.position = _buttonRest - _buttonOut * _pushed;
        }

        static float Smooth(float t) { t = Mathf.Clamp01(t); return t * t * (3f - 2f * t); }

        /// <summary>Bajada de las gafas: suave, y al final los cables ceden un poco y recuperan.</summary>
        static float Unroll(float t) => Smooth(t / 0.8f) + (t > 0.8f && t < 1f ? 0.035f * Mathf.Sin((t - 0.8f) / 0.2f * Mathf.PI) : 0f);

        void OnEnable() => Interaccion.Add(this);

        /// <summary>Lo que hay que mirar para usarlo: el botón rojo, o la trampilla si no hay (las gafas están detrás, dentro de la pared).</summary>
        Vector3 FocusPoint() => _button != null ? _button.bounds.center : _lid != null ? _lid.bounds.center : transform.TransformPoint(_lensLocal);


        /// <summary>Ángulo con el que miras el visor, si está a mano y libre (si no, infinito).</summary>
        public float FocusScore()
        {
            if (_state != State.Idle || head == null || Interaccion.ManosLlenas || !InRange()) return float.PositiveInfinity;
            if (player != null && !player.controlsEnabled) return float.PositiveInfinity;
            return Vector3.Angle(head.forward, FocusPoint() - head.position);
        }

        bool InRange()
        {
            Vector3 to = FocusPoint() - head.position;
            if (to.magnitude > interactDistance) return false;
            float angle = Vector3.Angle(head.forward, to);
            if (_button == null) return angle <= lookAngle;
            // El botón hay que apuntarlo de verdad, y que no haya nada por medio
            if (angle > Mathf.Atan2(buttonAimRadius, to.magnitude) * Mathf.Rad2Deg) return false;
            int n = Physics.RaycastNonAlloc(head.position, to.normalized, s_Hits, Mathf.Max(0f, to.magnitude - 0.15f), ~0, QueryTriggerInteraction.Ignore);
            for (int i = 0; i < n; i++)
            {
                var t = s_Hits[i].collider.transform;
                if (!t.name.StartsWith("Visor_Boton") && (player == null || !t.IsChildOf(player.transform))) return false;
            }
            return true;
        }

        static readonly RaycastHit[] s_Hits = new RaycastHit[16];

        // ------------------------------------------------------------------ ponerse / quitarse

        void BeginPutOn()
        {
            _state = State.Reaching;
            _t = _ext = _drop = 0f;
            _swayPos = _swayVel = 0f;
            StoreRest();
            SetColliders(false);

            // Los ojos acaban justo delante de los cristales, mirando hacia ellos, con el brazo ya fuera
            Vector3 front = Flat(transform.TransformDirection(_frontLocal));
            Vector3 lens = transform.TransformPoint(_lensLocal) + _armDir * _armTravel;
            float frontDist = transform.TransformVector(_frontLocal * _frontDistLocal).magnitude;
            float near = _headCam != null ? _headCam.nearClipPlane : 0.05f;
            Vector3 eye = lens + front * (frontDist + near + eyeGap);

            _headLocal = head.localPosition;
            _headY = _pull = 0f;
            _pullDir = front;
            _eyeBack = frontDist + near + eyeGap;
            if (player == null) return;
            if (_pressClock < 0f)
            {
                _bobLast = player.transform.position;
                if (_hands != null) { _hands.Tomar(this, true); _hands.Tomar(this, false); }
            }
            player.controlsEnabled = false;
            if (_playerCC != null) _playerCC.enabled = false; // para poder mover al jugador a mano
            var p = player.transform;
            _playerFrom = p.position;
            _playerRotFrom = p.rotation;
            _playerRotTo = Quaternion.LookRotation(-front, Vector3.up);
            _pitchFrom = player.Pitch;

            // La cabeza está en el eje del jugador: sus pies van debajo de donde tienen que quedar los ojos
            _playerEye = new Vector3(eye.x, _playerFrom.y, eye.z);
            _playerStand = _playerEye + front * Mathf.Max(0f, standDistance);
            _playerStand.y = _playerEye.y = GroundedY(_playerStand);
            float eyeY = _standEyeY = _playerStand.y + (head.position.y - _playerFrom.y);
            _restLens = transform.TransformPoint(_lensLocal);
            // Las gafas bajan hasta los ojos; la cabeza solo pone lo que falte
            _dropTravel = !_hasArm ? 0f : dropLength > 0f ? dropLength : Mathf.Max(0.1f, _restLens.y - eyeY);
            _headLean = lens.y - _dropTravel - eyeY;
            _pitchStand = Mathf.Atan2(-_headLean, Mathf.Max(0.1f, frontDist + near + eyeGap + standDistance)) * Mathf.Rad2Deg;
        }

        /// <summary>Altura del jugador de pie en ese punto del suelo (por si ha pulsado E saltando o desde otro nivel).</summary>
        float GroundedY(Vector3 at)
        {
            if (_playerCC == null) return at.y;
            float feet = _playerCC.center.y - _playerCC.height * 0.5f - _playerCC.skinWidth;
            float best = float.NegativeInfinity;
            foreach (var h in Physics.RaycastAll(at + Vector3.up * (feet + 1f), Vector3.down, 3f, ~0, QueryTriggerInteraction.Ignore))
                if (!h.collider.transform.IsChildOf(player.transform) && h.normal.y > 0.5f) best = Mathf.Max(best, h.point.y);
            return float.IsNegativeInfinity(best) ? at.y : best - feet;
        }

        /// <summary>k = 0: donde estaba; k = 1: de pie delante del monitor. Todo el rato sigue con la mirada a las gafas.</summary>
        void PlacePlayer(float k)
        {
            if (player == null) return;
            var p = player.transform;
            p.position = Vector3.Lerp(_playerFrom, _playerStand, k);
            Vector3 to = _restLens + _armDir * _ext + Vector3.down * _drop - (p.position + Vector3.up * (_standEyeY - _playerStand.y));
            Vector3 flat = new Vector3(to.x, 0f, to.z);
            Quaternion look = flat.sqrMagnitude > 1e-4f ? Quaternion.LookRotation(flat, Vector3.up) : _playerRotTo;
            p.rotation = Quaternion.Slerp(_playerRotFrom, look, k);
            player.Pitch = Mathf.Lerp(_pitchFrom, Mathf.Atan2(-to.y, Mathf.Max(0.1f, flat.magnitude)) * Mathf.Rad2Deg, k);
        }

        /// <summary>k = 0: de pie frente al visor; k = 1: con los ojos en los cristales.</summary>
        void LeanPlayer(float k)
        {
            if (player == null) return;
            // Los ojos van a donde estén ahora las gafas (las manos las acercan); la altura, un poco antes que la distancia
            Vector3 eye = transform.TransformPoint(_lensLocal) + _pullDir * _eyeBack;
            Vector3 to = new Vector3(eye.x, _playerStand.y, eye.z);
            player.transform.SetPositionAndRotation(Vector3.Lerp(_playerStand, to, k), _playerRotTo);
            player.Pitch = Mathf.Lerp(_pitchStand, 0f, k);
            _headY = (eye.y - _standEyeY) * Smooth(k / 0.8f);
            head.localPosition = _headLocal + Vector3.up * _headY;
        }

        void ReleasePlayer()
        {
            if (head != null) head.localPosition = _headLocal;
            if (_playerCC != null) _playerCC.enabled = true;
            if (player != null) player.controlsEnabled = true;
        }

        /// <summary>Eje local (±X, ±Y, ±Z) del visor más alineado con una dirección del mundo.</summary>
        Vector3 BestAxis(Vector3 worldDir, Vector3 exclude)
        {
            Vector3[] axes = { Vector3.right, Vector3.left, Vector3.up, Vector3.down, Vector3.forward, Vector3.back };
            Vector3 best = Vector3.forward;
            float bestDot = float.NegativeInfinity;
            foreach (var a in axes)
            {
                if (exclude != Vector3.zero && Mathf.Abs(Vector3.Dot(a, exclude)) > 0.5f) continue;
                float d = Vector3.Dot(transform.rotation * a, worldDir);
                if (d > bestDot) { bestDot = d; best = a; }
            }
            return best;
        }

        /// <summary>
        /// Coloca todo el mecanismo: brazo (0 recogido, 1 fuera), compuertas (0 cerradas, 1 abiertas) y gafas (0 dentro,
        /// 1 descolgadas). El último tramo sale primero y, al llegar a su tope, arrastra al anterior, y este al primero.
        /// </summary>
        void Pose(float arm, float doors, float drop, float dt)
        {
            if (!_hasArm) return;
            _ext = _armTravel * arm;
            _arm[2].position = _armRest[2] + _armDir * _ext;
            _arm[1].position = _armRest[1] + _armDir * Mathf.Max(0f, _ext - _armStroke[2]);
            _arm[0].position = _armRest[0] + _armDir * Mathf.Max(0f, _ext - _armStroke[2] - _armStroke[1]);
            for (int i = 0; i < 2; i++) _door[i].rotation = Quaternion.AngleAxis(DoorAngle * Smooth(doors), _doorAxis[i]) * _doorRest[i];

            _drop = _dropTravel * drop;
            Sway(dt);
            if (_state == State.Unleaning && _t >= 0.36f || _state == State.Raising || _state == State.Retracting)
            {
                _pullVel += (-30f * _pull - 2.4f * _pullVel) * Mathf.Min(dt, 0.03f);
                _pull += _pullVel * Mathf.Min(dt, 0.03f);
            }
            else _pullVel = 0f;
            float pull = _pull * Smooth(Mathf.InverseLerp(0.3f, 0.9f, drop));
            float angle = Mathf.Clamp(Mathf.Atan2(_swayPos * sway, Mathf.Max(0.2f, _drop)) * Mathf.Rad2Deg, -8f, 8f);
            angle *= Smooth(Mathf.InverseLerp(0.3f, 0.9f, drop));          // dentro del brazo no hay sitio para balancearse
            if (_state == State.Grabbing) angle *= 1f - Smooth(_t / 0.8f);  // al agarrarlas se quedan quietas
            else if (_state == State.Leaning || _state == State.Unleaning) angle = 0f;

            // Cables y gafas giran juntos alrededor del punto del que cuelgan
            Quaternion q = Quaternion.AngleAxis(angle, Vector3.Cross(Vector3.down, _armDir));
            Vector3 scale = _cableRestScale;
            scale[_cableAxis] = Mathf.Sign(scale[_cableAxis]) * (_cableRestLength + _drop) / _cableUnit;
            _cable.localScale = scale;
            _cable.rotation = q * _cableRestRot;
            Vector3 hook = _cableRest + _armDir * _ext;
            if (Mathf.Abs(pull) > 1e-5f && _drop > 0.05f)
            {
                // Tirando de ellas hacia la cara: los cables se inclinan y las gafas casi no
                bool held = _state == State.Unleaning && _t < 0.36f || _state == State.Leaning || _state == State.Grabbing;
                _follow = Mathf.MoveTowards(_follow, held ? 0.2f : 0.8f, dt * 1.5f); // sujetas no giran con los cables; sueltas, sí
                float tilt = Mathf.Asin(Mathf.Clamp(pull / (_drop + _cableRestLength), -0.6f, 0.6f)) * Mathf.Rad2Deg;
                Vector3 axis = Vector3.Cross(Vector3.down, _pullDir);
                Quaternion qc = Quaternion.AngleAxis(tilt, axis) * q, qg = Quaternion.AngleAxis(tilt * _follow, axis) * q;
                _cable.rotation = qc * _cableRestRot;
                Vector3 end = Vector3.down * _cableRestLength;
                transform.SetPositionAndRotation(hook + qc * (end + Vector3.down * _drop) + qg * (_restPos - _cableRest - end), qg * _restRot);
                return;
            }
            transform.SetPositionAndRotation(hook + q * (_restPos - _cableRest + Vector3.down * _drop), q * _restRot);
        }

        /// <summary>Péndulo amortiguado: se mueve con los empujones que recibe (_swayVel).</summary>
        void Sway(float dt)
        {
            const float w = 5f, damping = 0.16f;
            for (float left = Mathf.Min(dt, 0.1f); left > 0f; left -= 0.01f)
            {
                float h = Mathf.Min(left, 0.01f);
                _swayVel += (-w * w * _swayPos - 2f * damping * w * _swayVel) * h;
                _swayPos += _swayVel * h;
            }
        }

        void EnterCamera()
        {
            _state = State.StaticIn;
            _t = 0f;
            _fade = 1f;
            _static = 1f;
            _viewStart = Time.time;
            EnsureRT();
            exteriorCamera.targetTexture = _rt;
            exteriorCamera.enabled = true;
            // La cámara del jugador deja de dibujar la escena (la tapa la imagen VHS)
            if (_headCam != null && !_maskSaved) { _savedMask = _headCam.cullingMask; _maskSaved = true; _headCam.cullingMask = 0; }
        }

        void ExitCamera()
        {
            exteriorCamera.enabled = false;
            exteriorCamera.targetTexture = null;
            RestoreHeadCamera();
            _state = State.Unleaning;
            _t = 0f;
            _fade = 1f;
            _static = 0f;
            _swayPos = _swayVel = 0f;
        }

        /// <summary>Todo en su sitio exacto y listo para volver a usarse.</summary>
        void Finish()
        {
            _state = State.Idle;
            _t = _ext = _drop = _swayPos = _swayVel = 0f;
            _fade = _static = 0f;
            transform.SetPositionAndRotation(_restPos, _restRot);
            if (_hasArm)
            {
                for (int i = 0; i < 3; i++) _arm[i].position = _armRest[i];
                for (int i = 0; i < 2; i++) _door[i].rotation = _doorRest[i];
                _cable.rotation = _cableRestRot;
                _cable.localScale = _cableRestScale;
            }
            SetColliders(true);
            _pushed = _buttonVel = _headDip = _headY = _pull = 0f;
            _pressClock = _grabClock = _releaseClock = -1f;
            if (_button != null) _button.transform.position = _buttonRest;
            if (_hands != null) { _hands.Guardar(this); _hands.Ocultos = false; _hands.Actualizar(); }
        }

        /// <summary>Devuelve la cámara del jugador a la normal (lo que ve, y que vuelva a pintar en pantalla).</summary>
        void RestoreHeadCamera()
        {
            if (_headCam != null && _maskSaved) _headCam.cullingMask = _savedMask;
            _maskSaved = false;
        }

        void OnDisable()
        {
            Interaccion.Remove(this);
            // Si se desactiva con el visor puesto, que no se quede la cámara exterior ni el jugador bloqueado
            if (_state == State.Idle) return;
            if (_hasArm && (_cable == null || _arm[0] == null || _door[0] == null)) return; // se está cerrando la escena
            if (exteriorCamera != null) { exteriorCamera.enabled = false; exteriorCamera.targetTexture = null; }
            RestoreHeadCamera();
            if (_state != State.Retracting && _state != State.Raising)
            {
                if (player != null) player.transform.position = _state == State.Pressing || _state == State.Reaching || _state == State.Dropping ? player.transform.position : _playerStand;
                ReleasePlayer();
            }
            Finish();
        }

        void SetColliders(bool on)
        {
            if (_colliders == null) return;
            foreach (var c in _colliders) if (c != null) c.enabled = on;
        }

        void EnsureRT()
        {
            int h = Mathf.Max(64, verticalResolution);
            int w = Mathf.Max(64, Mathf.RoundToInt(h * Mathf.Max(0.5f, feedAspect)));
            if (_rt != null && _rt.width == w && _rt.height == h) return;
            if (_rt != null) { exteriorCamera.targetTexture = null; _rt.Release(); Destroy(_rt); }
            _rt = new RenderTexture(w, h, 24, RenderTextureFormat.ARGB32)
            {
                name = "VisorVHS",
                filterMode = FilterMode.Bilinear,
                wrapMode = TextureWrapMode.Clamp,
                hideFlags = HideFlags.DontSave,
            };
            _rt.Create();
        }

        // ------------------------------------------------------------------ dibujo

        void OnGUI()
        {
            if (Event.current.type != EventType.Repaint) return;
            GUI.depth = -1000;
            var full = new Rect(0, 0, Screen.width, Screen.height);
            if (_style == null) _style = new GUIStyle(GUI.skin.label) { fontStyle = FontStyle.Bold };
            _style.fontSize = Mathf.Max(12, Mathf.RoundToInt(Screen.height * 0.042f));

            bool showFeed = _state == State.StaticIn || _state == State.Viewing || _state == State.StaticOut;
            if (showFeed && _rt != null)
            {
                // Fondo negro y la imagen 4:3 centrada (como el visor de una cámara antigua)
                var bg = GUI.color;
                GUI.color = Color.black;
                GUI.DrawTexture(full, Texture2D.whiteTexture);
                GUI.color = bg;
                var feed = FeedRect();
                if (_mat != null)
                {
                    _mat.SetFloat("_Contrast", contrast);
                    _mat.SetFloat("_Brightness", brightness);
                    _mat.SetFloat("_Noise", noise);
                    _mat.SetFloat("_Scanlines", scanlines);
                    _mat.SetFloat("_Jitter", jitter);
                    _mat.SetFloat("_Tracking", tracking);
                    _mat.SetFloat("_Vignette", vignette);
                    _mat.SetFloat("_Blur", blur);
                    _mat.SetFloat("_Static", _static);
                    _mat.SetFloat("_Aspect", feed.width / Mathf.Max(1f, feed.height));
                    _mat.SetFloat("_Corner", feedCorner);
                    _mat.SetFloat("_Frame", feedFrame);
                    _mat.SetFloat("_FramePx", 1f / Mathf.Max(1f, feed.height));
                    Graphics.DrawTexture(feed, _rt, _mat);
                }
                else GUI.DrawTexture(feed, _rt);
                DrawOsd(feed);
            }

            if (_fade > 0.001f)
            {
                var c = GUI.color;
                GUI.color = new Color(0f, 0f, 0f, _fade);
                GUI.DrawTexture(full, Texture2D.whiteTexture);
                GUI.color = c;
            }

            if (_state == State.Idle && head != null && ReferenceEquals(Interaccion.Focus, this))
                Label(new Rect(0, Screen.height * 0.62f, Screen.width, Screen.height * 0.08f), _button != null ? "[Clic]  Pulsar el botón" : "[E]  Ponerse el visor", TextAnchor.MiddleCenter, 0.85f, 0.6f);
            else if (_state == State.Viewing)
            {
                var f = FeedRect();
                Label(new Rect(f.x, f.yMax - f.height * 0.13f, f.width, f.height * 0.07f), "[E]  QUITAR VISOR", TextAnchor.LowerCenter, 0.5f, 0.45f);
            }
        }

        /// <summary>Rectángulo de la imagen de la cámara: la mayor caja con la proporción pedida, centrada, con margen.</summary>
        Rect FeedRect()
        {
            float a = Mathf.Max(0.5f, feedAspect);
            float pad = Screen.height * feedMargin;
            float h = Screen.height - pad * 2f;
            float w = h * a;
            if (w > Screen.width - pad * 2f) { w = Screen.width - pad * 2f; h = w / a; }
            return new Rect((Screen.width - w) * 0.5f, (Screen.height - h) * 0.5f, w, h);
        }

        void DrawOsd(Rect f)
        {
            float m = f.height * 0.06f;
            float lineH = f.height * 0.07f;
            float halfW = f.width * 0.5f;
            float t = Time.time - _viewStart;
            bool blink = Mathf.Repeat(Time.time, 1f) < 0.6f;

            // Punto rojo de grabación (es lo único con color: lo pinta la cámara encima de la imagen)
            if (blink)
            {
                float d = f.height * recDotSize;
                float off = f.height * 0.058f;
                var c = GUI.color;
                GUI.color = recDotColor;
                GUI.DrawTexture(new Rect(f.x + off, f.y + off, d, d), DotTexture());
                GUI.color = c;
            }
            if (!showOsdText) return;

            Label(new Rect(f.x + m + f.height * recDotSize * 1.3f, f.y + m, halfW, lineH), "REC", TextAnchor.UpperLeft, 0.9f, 1f);
            Label(new Rect(f.x + halfW - m, f.y + m, halfW, lineH), cameraLabel, TextAnchor.UpperRight, 0.9f, 1f);
            int frames = Mathf.FloorToInt(t * 25f);
            string tc = $"{frames / 90000 % 24:00}:{frames / 1500 % 60:00}:{frames / 25 % 60:00}:{frames % 25:00}";
            Label(new Rect(f.x + m, f.yMax - m - lineH, halfW, lineH), tc, TextAnchor.LowerLeft, 0.9f, 1f);
            Label(new Rect(f.x + halfW - m, f.yMax - m - lineH, halfW, lineH), "SP  ►", TextAnchor.LowerRight, 0.9f, 1f);
        }

        void Label(Rect r, string text, TextAnchor anchor, float alpha, float scale)
        {
            int size = _style.fontSize;
            _style.fontSize = Mathf.Max(10, Mathf.RoundToInt(size * scale));
            _style.alignment = anchor;
            var c = GUI.color;
            // Sombra + texto, con un leve temblor horizontal de cinta
            float jx = (Mathf.PerlinNoise(Time.time * 7f, r.y) - 0.5f) * 2f;
            GUI.color = new Color(0f, 0f, 0f, alpha * 0.8f);
            GUI.Label(new Rect(r.x + 2 + jx, r.y + 2, r.width, r.height), text, _style);
            GUI.color = new Color(0.92f, 0.92f, 0.92f, alpha);
            GUI.Label(new Rect(r.x + jx, r.y, r.width, r.height), text, _style);
            GUI.color = c;
            _style.fontSize = size;
        }
    }
}
