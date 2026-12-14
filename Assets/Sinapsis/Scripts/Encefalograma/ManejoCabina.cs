using UnityEngine;
using UnityEngine.InputSystem;
using Clave = Sinapsis.BrazosJugador.Clave;
using Postura = Sinapsis.BrazosJugador.Postura;

namespace Sinapsis
{
    /// <summary>
    /// Base de todo lo que el jugador maneja con las manos en el proceso del encefalograma (palancas, cuchilla, escáner).
    /// Se usa con clic (o E) mirándolo de cerca: el jugador se coloca solo, los brazos hacen su coreografía y al acabar se
    /// devuelve el control. Cada pieza dice qué hay que mirar, dónde se pone el jugador y qué hacen las manos.
    ///
    /// No hay que poner nada en la escena: al darle a Play cada componente se añade a su pieza de la cápsula. Si quieres
    /// cambiar sus valores, añádelo tú a la pieza y se respeta.
    /// </summary>
    public abstract class ManejoCabina : MonoBehaviour, IInteractuable
    {
        [Header("Interacción")]
        [Tooltip("Distancia máxima (m) entre la cabeza y lo que se maneja.")]
        public float distanciaMaxima = 2.1f;
        [Tooltip("Radio (m) alrededor de la pieza en el que cuenta como que la estás mirando.")]
        public float radioMirada = 0.12f;

        protected FirstPersonPlayer jugador;
        protected Transform cabeza;
        protected BrazosJugador manos;
        protected float reloj = -1f;            // segundos desde que empezó la acción (-1 = parado)
        protected bool sujeto;                  // el jugador está colocado aquí y sin control
        CharacterController _cc;

        // Colocarse
        Vector3 _desde, _hasta, _final, _cabezaLocal;
        float _yawDesde, _pitchDesde, _agacharse, _agachado;
        // Peso del cuerpo
        Vector3 _antes, _empuje, _empujeVel;
        float _fasePasos, _pasos;
        protected Vector3 empujar;              // hacia dónde hace fuerza el cuerpo ahora (m, ejes del jugador)

        bool _cursorCapturado;
        static GUIStyle s_Estilo;
        static readonly RaycastHit[] s_Toques = new RaycastHit[16];

        // ------------------------------------------------------------------ montaje automático

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void Montar()
        {
            for (int i = 1; i <= 3; i++) Poner<PalancaCabina>("Palanca_" + i);
            Poner<PalancaCabina>("PalancaGrande");
            Poner<PanelLed>("Contador");
            Poner<Encefalografo>("EEG_Panel");
            Poner<EscanerEEG>("Escaner");
        }

        static void Poner<T>(string pieza) where T : Component
        {
            var go = GameObject.Find(pieza);
            if (go != null && go.GetComponent<T>() == null) go.AddComponent<T>();
        }

        // ------------------------------------------------------------------ lo que decide cada pieza

        /// <summary>Segmento (mundo) que hay que mirar para usarla.</summary>
        protected abstract void Mirar(out Vector3 a, out Vector3 b);
        protected abstract bool Disponible { get; }
        protected abstract string Texto { get; }
        /// <summary>Piezas que no tapan la vista porque son parte de esto.</summary>
        protected virtual bool EsMia(Transform t) => t.IsChildOf(transform) || transform.IsChildOf(t);
        protected abstract void Usar();
        /// <summary>Se llama cada frame mientras dura la acción, con el reloj ya avanzado.</summary>
        protected abstract void Paso(float dt);
        /// <summary>Se llama al final del frame, con el jugador ya en su sitio: aquí van las manos.</summary>
        protected abstract void Manos(float dt);

        // ------------------------------------------------------------------ ciclo de vida

        protected virtual void OnEnable() => Interaccion.Add(this);

        protected virtual void OnDisable()
        {
            Interaccion.Remove(this);
            if (cabeza == null) return; // cerrando la escena
            if (sujeto) Soltar();
            if (manos != null) { manos.Guardar(this); manos.Actualizar(); }
            reloj = -1f;
        }

        protected virtual void Start()
        {
            jugador = FindAnyObjectByType<FirstPersonPlayer>();
            if (jugador != null) cabeza = jugador.head;
            if (cabeza == null && Camera.main != null) cabeza = Camera.main.transform;
            if (jugador != null) _cc = jugador.GetComponent<CharacterController>();
            manos = BrazosJugador.Crear(jugador, cabeza);
        }

        protected virtual void Update()
        {
            if (jugador == null || cabeza == null) return;
            var kb = Keyboard.current;
            var pad = Gamepad.current;
            // El clic que vuelve a capturar el ratón no cuenta
            bool usa = (kb != null && kb.eKey.wasPressedThisFrame) || (pad != null && pad.buttonWest.wasPressedThisFrame)
                    || (_cursorCapturado && Mouse.current != null && Mouse.current.leftButton.wasPressedThisFrame);
            _cursorCapturado = Cursor.lockState == CursorLockMode.Locked;
            if (usa && ReferenceEquals(Interaccion.Focus, this) && Interaccion.TryUse()) { reloj = 0f; Usar(); }
            else if (reloj >= 0f) { reloj += Time.deltaTime; Paso(Time.deltaTime); }
        }

        protected virtual void LateUpdate()
        {
            if (jugador == null || cabeza == null) return;
            if (sujeto) Cuerpo(Time.deltaTime);
            Manos(Time.deltaTime);
        }

        public float FocusScore()
        {
            if (jugador == null || cabeza == null || !jugador.controlsEnabled || !Disponible) return float.PositiveInfinity;
            Mirar(out var a, out var b);
            // Punto del segmento que queda más cerca de la mirada
            Vector3 ojo = cabeza.position, ab = b - a;
            float mejor = float.PositiveInfinity;
            Vector3 punto = a;
            for (int i = 0; i <= 8; i++)
            {
                Vector3 p = a + ab * (i / 8f);
                float ang = Vector3.Angle(cabeza.forward, p - ojo);
                if (ang < mejor) { mejor = ang; punto = p; }
            }
            Vector3 hacia = punto - ojo;
            float d = hacia.magnitude;
            if (d > distanciaMaxima || mejor > Mathf.Atan2(radioMirada, d) * Mathf.Rad2Deg) return float.PositiveInfinity;
            // Que no haya nada por medio
            int n = Physics.RaycastNonAlloc(ojo, hacia / d, s_Toques, Mathf.Max(0f, d - 0.2f), ~0, QueryTriggerInteraction.Ignore);
            for (int i = 0; i < n; i++)
            {
                var t = s_Toques[i].collider.transform;
                if (!t.IsChildOf(jugador.transform) && !EsMia(t)) return float.PositiveInfinity;
            }
            return mejor;
        }

        // ------------------------------------------------------------------ el jugador

        protected static float Suave(float x) { x = Mathf.Clamp01(x); return x * x * (3f - 2f * x); }
        protected static float Ease(float t) { t = Mathf.Clamp01(t); return t * t * t * (t * (t * 6f - 15f) + 10f); }
        protected static Vector3 Plano(Vector3 v) { v.y = 0f; return v.sqrMagnitude > 1e-8f ? v.normalized : Vector3.forward; }

        /// <summary>Le quita el control y decide dónde se va a colocar.</summary>
        /// <param name="delante">Lo que va a manejar (mundo).</param>
        /// <param name="fuera">Hacia dónde está el jugador respecto a ello (mundo, se aplana).</param>
        /// <param name="distancia">Metros en horizontal entre los ojos y ello.</param>
        /// <param name="lado">Metros que queda a la derecha del jugador.</param>
        /// <param name="agacharse">Metros que baja la cabeza (negativo = se pone de puntillas).</param>
        protected void Colocarse(Vector3 delante, Vector3 fuera, float distancia, float lado, float agacharse)
        {
            fuera = Plano(fuera);
            Vector3 derecha = Vector3.Cross(Vector3.up, -fuera);
            var p = jugador.transform;
            jugador.controlsEnabled = false;
            if (_cc != null) _cc.enabled = false; // para poder moverlo a mano
            sujeto = true;
            _desde = _antes = p.position;
            _yawDesde = p.eulerAngles.y;
            _pitchDesde = jugador.Pitch;
            _cabezaLocal = cabeza.localPosition;
            _agacharse = agacharse;
            _agachado = 0f;
            _empuje = _empujeVel = empujar = Vector3.zero;
            _hasta = delante + fuera * distancia - derecha * lado;
            _hasta.y = _desde.y;
            _hasta.y = Suelo(_hasta);
            for (int i = 0; i < 8 && !Cabe(_hasta); i++) { _hasta += fuera * 0.05f; _hasta.y = _desde.y; _hasta.y = Suelo(_hasta); }
            // Al acabar da un paso atrás hasta donde cabe de sobra: si no, al recuperar el control el suelo o la mesa lo empujarían
            _final = _hasta;
            for (int i = 0; i < 12 && !Cabe(_final, 0.02f, 0.03f); i++) { _final += fuera * 0.03f; _final.y = _desde.y; _final.y = Suelo(_final); }
            if (manos != null) { manos.Tomar(this, true); manos.Tomar(this, false); }
        }

        /// <summary>Altura del jugador de pie en ese punto.</summary>
        float Suelo(Vector3 en)
        {
            if (_cc == null) return en.y;
            float pies = _cc.center.y - _cc.height * 0.5f - _cc.skinWidth, mejor = float.NegativeInfinity;
            foreach (var h in Physics.RaycastAll(en + Vector3.up * (pies + 1f), Vector3.down, 3f, ~0, QueryTriggerInteraction.Ignore))
                if (!h.collider.transform.IsChildOf(jugador.transform) && h.normal.y > 0.5f) mejor = Mathf.Max(mejor, h.point.y);
            return float.IsNegativeInfinity(mejor) || Mathf.Abs(mejor - pies - en.y) > 0.5f ? en.y : mejor - pies;
        }

        bool Cabe(Vector3 en, float pies = 0.2f, float holgura = -0.035f)
        {
            if (_cc == null) return true;
            float medio = Mathf.Max(0f, _cc.height * 0.5f - _cc.radius), r = _cc.radius + holgura;
            Vector3 c = en + _cc.center;
            return !Physics.CheckCapsule(c + Vector3.down * (medio - pies - holgura), c + Vector3.up * (medio - Mathf.Max(0f, holgura)), r, ~0, QueryTriggerInteraction.Ignore);
        }

        /// <summary>k = tiempo 0..1 hasta estar en el sitio: la mirada va por delante, luego los pies.</summary>
        protected void Acercarse(float k, Vector3 mirada)
        {
            float anda = Ease(k), mira = Suave(k / 0.75f);
            var p = jugador.transform;
            p.position = Vector3.Lerp(_desde, _hasta, anda);
            _agachado = Ease((k - 0.1f) / 0.9f);
            Vector3 a = mirada - (_hasta + Vector3.up * (_cabezaLocal.y * p.lossyScale.y - _agacharse));
            float yaw = Mathf.Atan2(a.x, a.z) * Mathf.Rad2Deg, pitch = Mathf.Atan2(-a.y, new Vector2(a.x, a.z).magnitude) * Mathf.Rad2Deg;
            p.rotation = Quaternion.Euler(0f, Mathf.LerpAngle(_yawDesde, yaw, mira), 0f);
            jugador.Pitch = Mathf.Lerp(_pitchDesde, pitch, mira);
        }

        /// <summary>k = 0..1: se vuelve a poner de pie y da un paso atrás. La mirada se queda donde está.</summary>
        protected void Levantarse(float k)
        {
            _agachado = 1f - Ease(k);
            if (sujeto) jugador.transform.position = Vector3.Lerp(_hasta, _final, Ease(k));
        }

        /// <summary>Devuelve el control.</summary>
        protected void Soltar()
        {
            if (!sujeto) return;
            sujeto = false;
            cabeza.localPosition = _cabezaLocal;
            if (_cc != null) _cc.enabled = true;
            jugador.controlsEnabled = true;
        }

        /// <summary>Pasos, respiración y el empujón del cuerpo al hacer fuerza.</summary>
        void Cuerpo(float dt)
        {
            if (dt <= 0f) return;
            Vector3 d = jugador.transform.position - _antes;
            _antes = jugador.transform.position;
            d.y = 0f;
            _fasePasos += d.magnitude * 4.6f;
            _pasos = Mathf.Lerp(_pasos, Mathf.Clamp01(d.magnitude / dt / 0.8f), 1f - Mathf.Exp(-10f * dt));
            for (float queda = Mathf.Min(dt, 0.1f); queda > 0f; queda -= 0.01f)
            {
                float h = Mathf.Min(queda, 0.01f);
                _empujeVel += ((empujar - _empuje) * 150f - _empujeVel * 17f) * h;
                _empuje += _empujeVel * h;
            }
            cabeza.localPosition = _cabezaLocal + Vector3.up * (Mathf.Sin(Time.time * 1.7f) * 0.0025f - _agacharse * _agachado)
                                 + Vector3.down * (Mathf.Abs(Mathf.Sin(_fasePasos)) * 0.016f * _pasos) + Vector3.right * (Mathf.Sin(_fasePasos) * 0.008f * _pasos) + _empuje;
        }

        // ------------------------------------------------------------------ las manos

        protected static Vector3 V(float x, float y, float z) => new Vector3(x, y, z);

        // La mano colgando, fuera de la vista, y subiendo floja
        protected static Clave Colgando(float t) => new Clave(t, false, V(0.29f, -0.72f, 0.04f), V(-0.08f, -0.75f, 0.8f), V(-0.85f, -0.4f, -0.3f), Postura.Relajada);
        protected static Clave Subiendo(float t) => new Clave(t, false, V(0.28f, -0.38f, 0.21f), V(-0.10f, -0.20f, 1f), V(-0.75f, -0.75f, 0f), Postura.Relajada);
        protected static Clave Bajando(float t) => new Clave(t, false, V(0.29f, -0.42f, 0.18f), V(-0.04f, -0.35f, 1f), V(-0.8f, -0.6f, 0f), Postura.Relajada);
        protected static Clave Fuera(float t) => new Clave(t, false, V(0.30f, -0.82f, -0.04f), V(0f, -0.9f, 0.7f), V(-0.9f, -0.3f, -0.3f), Postura.Relajada);

        /// <summary>Inclinación de una barra respecto a los nudillos (los dedos no son igual de largos).</summary>
        protected const float SesgoBarra = 0.28f;

        /// <summary>Dónde va la palma para agarrar algo de este radio centrado en el origen del objeto.</summary>
        protected static Vector3 Agarre(Vector3 dedos, Vector3 palma, float radio, float haciaDedos)
        {
            Quaternion q = Quaternion.LookRotation(dedos, palma);
            return q * new Vector3(0f, -radio, -haciaDedos);
        }

        // ------------------------------------------------------------------ dibujo

        protected virtual void OnGUI()
        {
            if (Event.current.type == EventType.Repaint && ReferenceEquals(Interaccion.Focus, this)) Rotulo(Texto, 0.85f);
        }

        static void Rotulo(string texto, float alfa)
        {
            if (s_Estilo == null) s_Estilo = new GUIStyle(GUI.skin.label) { fontStyle = FontStyle.Bold, alignment = TextAnchor.MiddleCenter };
            s_Estilo.fontSize = Mathf.Max(10, Mathf.RoundToInt(Screen.height * 0.025f));
            var r = new Rect(0, Screen.height * 0.62f, Screen.width, Screen.height * 0.08f);
            var c = GUI.color;
            GUI.color = new Color(0f, 0f, 0f, alfa * 0.8f);
            GUI.Label(new Rect(r.x + 2, r.y + 2, r.width, r.height), texto, s_Estilo);
            GUI.color = new Color(0.92f, 0.92f, 0.92f, alfa);
            GUI.Label(r, texto, s_Estilo);
            GUI.color = c;
        }
    }
}
