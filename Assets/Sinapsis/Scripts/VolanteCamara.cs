using UnityEngine;
using UnityEngine.InputSystem;

namespace Sinapsis
{
    /// <summary>
    /// Volante de la cabina: mirándolo, E para agarrarlo; ratón (o A/D) para girarlo; E otra vez para soltarlo.
    /// Al girarlo, la cámara exterior de la cápsula gira solo en horizontal (eje Y), con un motor lento.
    ///
    /// Va en el objeto "Volante" (hijo de la cápsula). Si no está puesto, se añade solo al darle a Play.
    /// </summary>
    public class VolanteCamara : MonoBehaviour, IInteractuable
    {
        [Header("Referencias (vacías = se buscan solas)")]
        public FirstPersonPlayer player;
        public Transform head;
        [Tooltip("Cámara exterior que mueve el volante. Vacío = la del visor (CamaraExterior).")]
        public Camera exteriorCamera;

        [Header("Interacción")]
        public float interactDistance = 2.2f;
        [Range(5f, 90f)] public float lookAngle = 35f;
        [Tooltip("Grosor del rayo de la mirada (m). El volante solo se agarra si ese rayo lo toca antes que otra cosa.")]
        public float lookRadius = 0.06f;

        [Header("Volante")]
        [Tooltip("Grados que gira el volante por cada píxel de ratón.")]
        public float mouseSensitivity = 0.35f;
        [Tooltip("Grados por segundo que gira con A/D o el stick.")]
        public float keySpeed = 120f;
        [Tooltip("Giro máximo del volante a cada lado (grados). 0 = sin límite.")]
        public float maxWheelAngle = 270f;
        [Tooltip("Invierte el sentido del giro del volante (si en tu modelo gira al revés).")]
        public bool invertWheelVisual = false;

        [Header("Cámara exterior")]
        [Tooltip("Grados que gira la cámara por cada grado de volante.")]
        public float cameraPerWheel = 0.5f;
        [Tooltip("Velocidad máxima del motor de la cámara (grados por segundo). Más bajo = más pesado.")]
        public float cameraSpeed = 30f;

        public bool IsGrabbed { get; private set; }
        public float WheelAngle => _wheel;
        public float CameraYaw => _yaw;

        float _wheel, _yaw;
        Quaternion _restLocal;
        Vector3 _axisLocal;
        Quaternion _camBaseLocal;
        bool _ready;
        GUIStyle _style;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void AutoInstall()
        {
            if (FindAnyObjectByType<VolanteCamara>(FindObjectsInactive.Include) != null) return;
            foreach (var mf in FindObjectsByType<MeshFilter>(FindObjectsInactive.Exclude))
                if (mf.name == "Volante" || (mf.sharedMesh != null && mf.sharedMesh.name == "Volante"))
                {
                    mf.gameObject.AddComponent<VolanteCamara>();
                    return;
                }
        }

        void OnEnable() => Interaccion.Add(this);
        void OnDisable()
        {
            Interaccion.Remove(this);
            if (IsGrabbed) Release();
        }

        void Start()
        {
            if (player == null) player = FindAnyObjectByType<FirstPersonPlayer>();
            if (head == null && player != null) head = player.head;
            if (head == null && Camera.main != null) head = Camera.main.transform;

            _restLocal = transform.localRotation;
            // Eje de giro: el eje local del volante que más apunta hacia el jugador (hacia la cabina)
            Vector3 toPlayer = head != null ? head.position - transform.position : -transform.forward;
            toPlayer.y = 0f;
            if (toPlayer.sqrMagnitude < 1e-4f) toPlayer = -transform.forward;
            Vector3[] axes = { Vector3.right, Vector3.left, Vector3.up, Vector3.down, Vector3.forward, Vector3.back };
            float best = float.NegativeInfinity;
            foreach (var a in axes)
            {
                float d = Vector3.Dot(transform.rotation * a, toPlayer.normalized);
                if (d > best) { best = d; _axisLocal = a; }
            }
        }

        /// <summary>La cámara exterior puede crearla el visor en su Start: se busca cuando hace falta.</summary>
        bool ResolveCamera()
        {
            if (_ready) return exteriorCamera != null;
            if (exteriorCamera == null)
            {
                var visor = FindAnyObjectByType<VisorVHS>();
                if (visor != null) exteriorCamera = visor.exteriorCamera;
                if (exteriorCamera == null)
                {
                    var go = GameObject.Find("CamaraExterior");
                    if (go != null) exteriorCamera = go.GetComponent<Camera>();
                }
            }
            if (exteriorCamera == null) return false;
            _camBaseLocal = exteriorCamera.transform.localRotation;
            _ready = true;
            return true;
        }

        public float FocusScore()
        {
            if (IsGrabbed || head == null) return float.PositiveInfinity;
            if (player != null && !player.controlsEnabled) return float.PositiveInfinity;
            Vector3 to = GetComponent<Renderer>() is Renderer r ? r.bounds.center - head.position : transform.position - head.position;
            if (to.magnitude > interactDistance) return float.PositiveInfinity;
            float angle = Vector3.Angle(head.forward, to);
            if (angle > lookAngle) return float.PositiveInfinity;
            // Solo si lo que miras de verdad es el volante (no un panel u otra cosa cerca)
            return LookingAtWheel() ? angle : float.PositiveInfinity;
        }

        static readonly RaycastHit[] s_Hits = new RaycastHit[16];

        /// <summary>El rayo de la mirada (un poco grueso, para no colarse entre los radios) toca primero el volante.</summary>
        bool LookingAtWheel()
        {
            if (GetComponentInChildren<Collider>() == null) return true; // sin collider no se puede comprobar
            int n = Physics.SphereCastNonAlloc(head.position, lookRadius, head.forward, s_Hits, interactDistance,
                                               ~0, QueryTriggerInteraction.Ignore);
            float nearest = float.PositiveInfinity;
            bool wheel = false;
            for (int i = 0; i < n; i++)
            {
                var c = s_Hits[i].collider;
                if (player != null && c.transform.IsChildOf(player.transform)) continue; // el propio jugador
                float d = s_Hits[i].distance;
                if (d <= 0f) continue; // ya estaba dentro al empezar el rayo
                if (d < nearest) { nearest = d; wheel = c.transform.IsChildOf(transform); }
            }
            return wheel;
        }

        void Update()
        {
            var kb = Keyboard.current;
            var mouse = Mouse.current;
            var pad = Gamepad.current;
            bool pressed = (kb != null && kb.eKey.wasPressedThisFrame) || (pad != null && pad.buttonWest.wasPressedThisFrame);
            float dt = Time.deltaTime;

            if (!IsGrabbed)
            {
                if (pressed && ReferenceEquals(Interaccion.Focus, this) && Interaccion.TryUse()) Grab();
            }
            else
            {
                bool release = (pressed && Interaccion.TryUse()) || (mouse != null && mouse.rightButton.wasPressedThisFrame);
                if (release) Release();
                else
                {
                    float input = 0f;
                    if (mouse != null && Cursor.lockState == CursorLockMode.Locked) input += mouse.delta.ReadValue().x * mouseSensitivity;
                    if (kb != null)
                    {
                        if (kb.dKey.isPressed || kb.rightArrowKey.isPressed) input += keySpeed * dt;
                        if (kb.aKey.isPressed || kb.leftArrowKey.isPressed) input -= keySpeed * dt;
                    }
                    if (pad != null) input += (pad.leftStick.ReadValue().x + pad.rightStick.ReadValue().x) * keySpeed * dt;
                    _wheel += input;
                    if (maxWheelAngle > 0f) _wheel = Mathf.Clamp(_wheel, -maxWheelAngle, maxWheelAngle);
                }
            }

            // Volante: gira sobre su eje (positivo = horario visto desde la cabina)
            float vis = invertWheelVisual ? _wheel : -_wheel;
            transform.localRotation = _restLocal * Quaternion.AngleAxis(vis, _axisLocal);

            // Cámara: el motor sigue al volante poco a poco, solo en horizontal
            if (ResolveCamera())
            {
                _yaw = Mathf.MoveTowards(_yaw, _wheel * cameraPerWheel, cameraSpeed * dt);
                var cam = exteriorCamera.transform;
                Quaternion parentRot = cam.parent != null ? cam.parent.rotation : Quaternion.identity;
                Quaternion baseWorld = parentRot * _camBaseLocal;
                cam.rotation = Quaternion.AngleAxis(_yaw, Vector3.up) * baseWorld;
            }
        }

        void Grab()
        {
            IsGrabbed = true;
            if (player != null) player.controlsEnabled = false;
        }

        void Release()
        {
            IsGrabbed = false;
            if (player != null) player.controlsEnabled = true;
        }

        void OnGUI()
        {
            if (Event.current.type != EventType.Repaint) return;
            if (_style == null) _style = new GUIStyle(GUI.skin.label) { fontStyle = FontStyle.Bold, alignment = TextAnchor.MiddleCenter };
            string text = null;
            float alpha = 0.85f;
            if (IsGrabbed) { text = "Ratón / A-D: girar      [E] Soltar"; alpha = 0.6f; }
            else if (ReferenceEquals(Interaccion.Focus, this)) text = "[E]  Agarrar volante";
            if (text == null) return;
            _style.fontSize = Mathf.Max(10, Mathf.RoundToInt(Screen.height * 0.025f));
            var rect = new Rect(0, Screen.height * 0.62f, Screen.width, Screen.height * 0.08f);
            var c = GUI.color;
            GUI.color = new Color(0f, 0f, 0f, alpha * 0.8f);
            GUI.Label(new Rect(rect.x + 2, rect.y + 2, rect.width, rect.height), text, _style);
            GUI.color = new Color(0.92f, 0.92f, 0.92f, alpha);
            GUI.Label(rect, text, _style);
            GUI.color = c;
        }
    }
}
