using UnityEngine;
using Clave = Sinapsis.BrazosJugador.Clave;
using Postura = Sinapsis.BrazosJugador.Postura;
using Toque = Sinapsis.BrazosJugador.Toque;

namespace Sinapsis
{
    /// <summary>
    /// Palancas del panel. Las tres pequeñas (Palanca_1..3) suben y bajan, y encienden o apagan la bombilla que tienen al
    /// lado. La grande (PalancaGrande) se baja para pedir un encefalograma y sube sola cuando empieza a llegar.
    /// </summary>
    public class PalancaCabina : ManejoCabina
    {
        [Header("Palanca")]
        [Tooltip("Marcado: la luz está encendida con la palanca arriba. Sin marcar: al revés.")]
        public bool luzArriba = true;
        [Tooltip("Grados por debajo de la horizontal cuando está abajo.")]
        [Range(20f, 80f)] public float anguloAbajo = 55f;

        /// <summary>¿Está subida?</summary>
        public bool Arriba { get; private set; } = true;
        /// <summary>¿Está encendida su luz? (solo las pequeñas)</summary>
        public bool Encendida => Arriba == luzArriba;
        public bool EsGrande { get; private set; }

        Transform _base;
        Quaternion _reposo;
        float _angArriba, _ang, _angDesde, _vel;
        float _largo, _radio;               // del eje al centro del pomo, y radio de lo que se agarra (m)
        Clave[] _claves;
        float _contacto, _agarra, _fin, _suelta;
        bool _moviendo, _subeSola;
        Renderer _bombilla;
        Material _luz;
        Color _emision, _base0;
        float _brillo = 1f;

        protected override void Start()
        {
            base.Start();
            EsGrande = name.StartsWith("PalancaGrande");
            if (EsGrande) anguloAbajo = Mathf.Max(anguloAbajo, 68f);
            _base = transform.parent;
            _reposo = transform.localRotation;
            // La palanca sale por su -Z; el panel mira hacia -Z de la base y "arriba" es +Y
            Vector3 palo = _base.InverseTransformDirection(-transform.forward);
            _angArriba = _ang = Mathf.Atan2(palo.y, -palo.z) * Mathf.Rad2Deg;
            float e = Mathf.Abs(transform.lossyScale.z);
            Bounds b = GetComponent<Renderer>().localBounds;
            _radio = (EsGrande ? b.extents.y : b.extents.x) * e;
            _largo = -b.min.z * e - _radio;
            if (EsGrande) return;
            var go = GameObject.Find("BombillaPalanca_" + name.Substring(name.LastIndexOf('_') + 1) + "_Cristal");
            if (go == null) return;
            _bombilla = go.GetComponent<Renderer>();
            _luz = _bombilla.material;
            _emision = _luz.HasProperty("_EmissionColor") ? _luz.GetColor("_EmissionColor") : Color.black;
            _base0 = _luz.color;
            Alumbrar(Encendida ? 1f : 0f);
        }

        void OnDestroy() { if (_luz != null) Destroy(_luz); }

        Vector3 Pomo => transform.position - transform.forward * _largo;

        protected override void Mirar(out Vector3 a, out Vector3 b) { a = transform.position; b = Pomo; }
        protected override bool Disponible => (reloj < 0f || (!sujeto && reloj > _suelta + 0.45f)) && !_subeSola && !Interaccion.ManosLlenas
                                              && (!EsGrande || (Arriba && Encefalografo.Actual != null && Encefalografo.Actual.Libre));
        protected override string Texto => EsGrande ? "[Clic]  Pedir un encefalograma" : Arriba ? "[Clic]  Bajar la palanca" : "[Clic]  Subir la palanca";

        protected override void Usar()
        {
            _contacto = EsGrande ? 0.82f : 0.62f;
            _agarra = _contacto + (EsGrande ? 0.17f : 0.12f);
            _fin = _agarra + (EsGrande ? 0.75f : 0.30f);
            _suelta = _fin + (EsGrande ? 0.16f : 0.07f);
            _moviendo = false;
            _angDesde = _ang;

            // A la altura del eje, con el pomo hacia la mano derecha
            Vector3 medio = transform.position - _base.forward * (_largo * 0.6f);
            Colocarse(medio, -_base.forward, EsGrande ? 0.50f : 0.52f, 0.13f, 0f);

            // Ejes del objeto: el origen en el pomo, Z hacia el panel, Y hacia arriba. La mano lo coge por delante y por encima
            Vector3 dedos = EsGrande ? V(-SesgoBarra, 0.35f, 1f) : V(-0.12f, 0.42f, 1f);
            Vector3 palma = EsGrande ? V(0f, -1f, 0.35f) : V(-0.10f, -1f, 0.45f);
            Vector3 toca = Agarre(dedos, palma, _radio, 0.018f);
            Postura coge = EsGrande ? Postura.Barra : Postura.Pomo;
            float c = _contacto, s = _suelta;
            _claves = new[]
            {
                Colgando(0f),
                Subiendo(c * 0.42f),
                new Clave(c * 0.80f, true, toca + V(0.015f, 0.035f, -0.075f), dedos + V(0f, 0.12f, 0f), palma, Postura.Preforma),
                new Clave(c,         true, toca, dedos, palma, Postura.Preforma, true),
                new Clave(_agarra,   true, toca, dedos, palma, coge, true),
                new Clave(s,         true, toca, dedos, palma, coge, true),
                new Clave(s + 0.14f, true, toca + V(0.010f, 0.025f, -0.060f), dedos, palma, Postura.Preforma),
                Bajando(s + 0.42f),
                Fuera(s + 0.80f),
            };
        }

        protected override void Paso(float dt)
        {
            Vector3 mira = Vector3.Lerp(transform.position, Pomo, 0.45f);
            if (reloj < _fin + 0.02f) Acercarse(reloj / (_contacto * 0.9f), mira);

            float u = Mathf.InverseLerp(_agarra, _fin, reloj);
            if (u > 0f && !_moviendo) { _moviendo = true; Arriba = !Arriba; }
            if (u > 0f && u <= 1f && reloj < _suelta)
            {
                // Al principio cuesta; en cuanto cede, va sola hasta el tope
                float k = EsGrande ? Mathf.Lerp(Ease(u), u * u * u, 0.45f) : Mathf.Lerp(Suave(u), u * u * u, 0.5f);
                _ang = Mathf.Lerp(_angDesde, Arriba ? _angArriba : -anguloAbajo, k);
                float fuerza = Mathf.Sin(Mathf.PI * Mathf.Min(1f, u * 1.1f)) * (EsGrande ? 1f : 0.3f) * (Arriba ? -0.5f : 1f);
                empujar = new Vector3(0.006f, -0.040f, 0.018f) * fuerza;
                if (EsGrande && u >= 1f) Pedir();
            }
            else empujar = Vector3.zero;

            if (sujeto && reloj > _suelta) Levantarse((reloj - _suelta) / 0.40f);
            if (sujeto && reloj > _suelta + 0.42f) Soltar();
            if (reloj > _claves[_claves.Length - 1].t + 0.1f) reloj = -1f;
        }

        void Pedir() { if (Encefalografo.Actual != null) Encefalografo.Actual.Pedir(this); }

        /// <summary>La grande vuelve arriba de golpe, como soltada por un electroimán.</summary>
        public void SubirSola()
        {
            if (Arriba) return;
            Arriba = true;
            _subeSola = true;
            _vel = 0f;
        }

        protected override void Update()
        {
            base.Update();
            float dt = Mathf.Min(Time.deltaTime, 0.05f);
            if (_subeSola)
            {
                // Un muelle la levanta y rebota un par de veces en el tope
                _vel += 900f * dt;
                _ang += _vel * dt;
                if (_ang >= _angArriba)
                {
                    _ang = _angArriba;
                    _vel = -_vel * 0.28f;
                    if (Mathf.Abs(_vel) < 25f) _subeSola = false;
                }
            }
            transform.localRotation = _reposo * Quaternion.AngleAxis(_ang - _angArriba, Vector3.right);

            if (_luz == null) return;
            // El contacto salta al pasar por el centro; el filamento tarda un poco más en apagarse que en encenderse
            bool arriba = reloj >= 0f && _moviendo ? _ang > 0f : Arriba;
            float quiere = arriba == luzArriba ? 1f : 0f;
            _brillo = Mathf.Lerp(_brillo, quiere, 1f - Mathf.Exp(-(quiere > _brillo ? 28f : 11f) * dt));
            Alumbrar(_brillo);
        }

        void Alumbrar(float k)
        {
            _brillo = k;
            if (_luz.HasProperty("_EmissionColor")) _luz.SetColor("_EmissionColor", _emision * (k * k));
            _luz.color = Color.Lerp(_base0 * new Color(0.16f, 0.14f, 0.11f, 1f), _base0, k);
        }

        protected override void Manos(float dt)
        {
            if (manos == null) return;
            if (reloj < 0f) { if (_claves != null) { _claves = null; manos.Guardar(this); manos.Actualizar(); } return; }
            // La muñeca acompaña el giro de la palanca, pero no del todo
            Quaternion ejes = _base.rotation * Quaternion.AngleAxis(-_ang * (EsGrande ? 0.42f : 0.45f), Vector3.right);
            manos.Guardar(this);
            manos.Mover(this, true, Toque.Palma, _claves, reloj, Pomo, ejes);
            manos.Actualizar();
        }
    }
}
