using System;
using UnityEngine;
using Clave = Sinapsis.BrazosJugador.Clave;
using Postura = Sinapsis.BrazosJugador.Postura;
using Toque = Sinapsis.BrazosJugador.Toque;

namespace Sinapsis
{
    /// <summary>
    /// Escáner de encefalogramas (pieza "Escaner"). Con una hoja en la mano, el jugador se agacha, la presenta con las dos
    /// manos en la ranura y el rodillo la va tragando mientras se desenrolla. Luego la luz la lee y avisa con <see cref="Escaneado"/>.
    /// </summary>
    public class EscanerEEG : ManejoCabina
    {
        [Header("Escáner")]
        [Tooltip("Segundos que tarda el rodillo en tragarse la hoja.")]
        public float tragar = 2.4f;
        [Tooltip("Segundos que tarda en leerla.")]
        public float leer = 3f;

        /// <summary>La hoja ya está leída. Aquí se engancha lo que venga después (la IA, el descenso...).</summary>
        public static event Action Escaneado;

        Transform _rodillo;
        Vector3 _ranura, _fuera;
        Material _luz;
        HojaEEG _hoja;
        Clave[] _derecha, _izquierda;
        Vector3 _eje0;                  // centro del rollo respecto a los ojos al empezar (ejes del cuerpo)
        Quaternion _rot0 = Quaternion.identity;
        float _metido, _leyendo = -1f, _brillo;
        bool _avisado;
        const float Presenta = 1.02f, Entra = 1.72f;
        static readonly Color LuzApagada = new Color(0.10f, 0.045f, 0.008f), LuzEncendida = new Color(4.2f, 1.9f, 0.35f);

        protected override void Start()
        {
            base.Start();
            radioMirada = Mathf.Max(radioMirada, 0.2f);
            _rodillo = transform.Find("Escaner_Rodillo");
            Bounds caja = GetComponent<Renderer>().bounds;
            Vector3 medio = _rodillo != null ? _rodillo.GetComponent<Renderer>().bounds.center : caja.center;
            _fuera = Plano(transform.forward); // la cara del escáner mira hacia su Z
            float cara = Vector3.Dot(caja.center, _fuera) + Mathf.Abs(Vector3.Dot(caja.extents, _fuera));
            _ranura = medio + Vector3.down * 0.010f;
            _ranura += _fuera * (cara - 0.008f - Vector3.Dot(_ranura, _fuera));

            var luz = transform.Find("Escaner_Luz");
            var led = GameObject.Find("BombillaPalanca_1_Cristal");
            if (luz == null || led == null) return;
            // Mismo shader emisivo que los LEDs, en ámbar, para poder encenderla
            _luz = new Material(led.GetComponent<Renderer>().sharedMaterial) { hideFlags = HideFlags.DontSave };
            _luz.color = new Color(0.55f, 0.28f, 0.07f);
            _luz.SetColor("_EmissionColor", LuzApagada);
            luz.GetComponent<Renderer>().sharedMaterial = _luz;
        }

        void OnDestroy()
        {
            if (_luz != null) Destroy(_luz);
            if (_hoja != null) _hoja.Papel.Destruir();
        }

        protected override void Mirar(out Vector3 a, out Vector3 b)
        {
            Vector3 d = Vector3.Cross(Vector3.up, _fuera) * 0.25f;
            a = _ranura - d;
            b = _ranura + d;
        }

        protected override bool Disponible => manos != null && reloj < 0f && _hoja == null && Encefalografo.Actual != null && Encefalografo.Actual.HojaEnMano != null;
        protected override string Texto => "[Clic]  Meter el encefalograma";

        protected override void Usar()
        {
            // El centro del rollo y los ejes de la mano ahora mismo, para salir de ahí
            manos.Palma(true, out var palma, out var ejes);
            _hoja = Encefalografo.Actual.Entregar();
            Quaternion inv = Quaternion.Inverse(Quaternion.Euler(0f, jugador.transform.eulerAngles.y, 0f));
            Vector3 f = ejes * Vector3.forward, n = ejes * Vector3.up, alto = (Vector3.Cross(n, f) + SesgoBarra * f).normalized;
            float r = _hoja.Radio(_hoja.Largo);
            f = Vector3.ProjectOnPlane(f, alto).normalized;
            _eje0 = inv * (palma + f * Encefalografo.HaciaDedos + n * r + alto * Encefalografo.Sube - cabeza.position);
            _rot0 = inv * Quaternion.LookRotation(f, -n); // X = contrario del pulgar, Y = por fuera de la palma, Z = dedos
            _metido = 0f;
            _avisado = false;

            Colocarse(_ranura, _fuera, 0.50f, 0f, 0.42f);

            // Ejes del objeto: el centro del rollo, X a lo largo de él, Y arriba, Z hacia la ranura.
            // Las manos lo cogen casi en la prolongación del antebrazo, con los pulgares por el lado del jugador
            const float baja = 0.10f, dentro = 0.12f;
            Vector3 d = V(-SesgoBarra, 0f, 1f), p = V(0f, -1f, 0f), toca = Agarre(d, p, r, Encefalografo.HaciaDedos) + V(Encefalografo.Sube, 0f, 0f);
            Vector3 d2 = V(-SesgoBarra - dentro, baja, 1f), p2 = V(0f, -1f, baja), punta = Agarre(d2, p2, r, Encefalografo.HaciaDedos) + V(0.180f, 0f, 0f);
            float deja = Deja;
            // La derecha lo trae y lo pone horizontal; cuando la izquierda ya lo tiene, se corre hasta su extremo
            _derecha = new[]
            {
                new Clave(0f,    true, toca, d, p, Postura.Tubo, true),
                new Clave(1.20f, true, toca, d, p, Postura.Tubo, true),
                new Clave(1.40f, true, Vector3.Lerp(toca, punta, 0.55f) + V(0f, 0.012f, -0.012f), d2, p2, Postura.Preforma),
                new Clave(1.58f, true, punta, d2, p2, Postura.Tubo, true),
                new Clave(deja,  true, punta, d2, p2, Postura.Tubo, true),
                new Clave(deja + 0.24f, true, punta + V(0.030f, 0.030f, -0.050f), d2, p2, Postura.Preforma),
                new Clave(deja + 0.62f, true, punta + V(0.045f, 0.010f, -0.085f), d2, p2, Postura.Relajada),
                Bajando(deja + 1.05f),
                Fuera(deja + 1.45f),
            };
            // La izquierda espera abierta por debajo y por fuera, y entra cuando el rollo ya está casi horizontal
            _izquierda = new[]
            {
                Colgando(0f),
                new Clave(0.48f, false, V(0.30f, -0.50f, 0.14f), V(-0.10f, -0.15f, 1f), V(-0.65f, -0.8f, 0f), Postura.Relajada),
                new Clave(0.86f, true, punta + V(0.050f, -0.015f, -0.110f), d2 + V(0.12f, 0f, 0f), p2 + V(-0.35f, 0f, 0f), Postura.Preforma),
                new Clave(1.12f, true, punta, d2, p2, Postura.Preforma, true),
                new Clave(1.26f, true, punta, d2, p2, Postura.Tubo, true),
                new Clave(deja + 0.06f, true, punta, d2, p2, Postura.Tubo, true),
                new Clave(deja + 0.30f, true, punta + V(0.034f, 0.034f, -0.055f), d2, p2, Postura.Preforma),
                new Clave(deja + 0.70f, true, punta + V(0.050f, 0.012f, -0.090f), d2, p2, Postura.Relajada),
                Bajando(deja + 1.14f),
                Fuera(deja + 1.52f),
            };
        }

        /// <summary>Cuándo sueltan las manos: el rodillo ya tira solo del último trozo.</summary>
        float Deja => Entra + tragar * 0.50f;

        protected override void Paso(float dt)
        {
            float deja = Deja;
            if (reloj < Entra) Acercarse(reloj / 0.95f, _ranura + Vector3.up * 0.05f);
            else if (reloj > deja + 0.60f) Levantarse((reloj - deja - 0.60f) / 0.70f);
            empujar = reloj > 1.45f && reloj < Entra + 0.15f ? new Vector3(0f, -0.004f, 0.016f) : Vector3.zero;

            if (reloj > Entra && _hoja != null)
            {
                if (!_avisado) { _avisado = true; if (PanelLed.Actual != null) PanelLed.Actual.Escribir("READING", "EEG", true); }
                float antes = _metido, u = Mathf.Clamp01((reloj - Entra) / Mathf.Max(0.5f, tragar));
                _metido = _hoja.Largo * (u * u * (1.6f - 0.6f * u)); // el rodillo lo muerde despacio y luego tira
                if (_rodillo != null) _rodillo.localRotation *= Quaternion.AngleAxis((_metido - antes) / 0.015f * Mathf.Rad2Deg, Vector3.right);
                if (u >= 1f)
                {
                    _hoja.Papel.Destruir();
                    _hoja = null;
                    Interaccion.ManosLlenas = false;
                    _leyendo = 0f;
                }
            }
            if (reloj > deja + 1.32f && sujeto) Soltar();
            if (reloj > deja + 1.6f && _hoja == null) reloj = -1f;
        }

        protected override void Update()
        {
            base.Update();
            float quiere = _hoja != null && _metido > 0f ? 0.45f : 0f;
            if (_leyendo >= 0f)
            {
                _leyendo += Time.deltaTime;
                // Tres pasadas de la luz, con un parpadeo de tubo viejo
                quiere = 0.35f + 0.65f * Mathf.Abs(Mathf.Sin(_leyendo / Mathf.Max(0.1f, leer) * Mathf.PI * 3f)) - (Mathf.PerlinNoise(_leyendo * 14f, 2f) > 0.68f ? 0.3f : 0f);
                if (_leyendo >= leer)
                {
                    _leyendo = -1f;
                    if (Encefalografo.Actual != null) Encefalografo.Actual.Liberar();
                    Escaneado?.Invoke();
                }
            }
            _brillo = Mathf.Lerp(_brillo, quiere, 1f - Mathf.Exp(-18f * Time.deltaTime));
            if (_luz != null) _luz.SetColor("_EmissionColor", Color.Lerp(LuzApagada, LuzEncendida, _brillo));
        }

        protected override void Manos(float dt)
        {
            if (manos == null) return;
            if (reloj < 0f)
            {
                if (_derecha == null) return;
                _derecha = _izquierda = null;
                manos.Guardar(this);
                manos.Actualizar();
                return;
            }

            // El rollo va de la mano a la ranura; a partir de ahí se queda delante y adelgaza
            float largo = _hoja != null ? _hoja.Largo : 0f, queda = Mathf.Max(0f, largo - _metido);
            float r = _hoja != null ? _hoja.Radio(queda) : 0.034f;
            float hueco = Mathf.Lerp(0.105f, 0.060f, largo > 0f ? _metido / largo : 1f);
            Quaternion cuerpo = Quaternion.Euler(0f, jugador.transform.eulerAngles.y, 0f);
            float w = Ease((reloj - 0.10f) / (Presenta - 0.10f)), llega = Suave((reloj - 1.45f) / (Entra - 1.45f));
            Vector3 centro = _ranura + _fuera * (hueco + 0.07f * (1f - llega)) + Vector3.up * r;
            Vector3 pos = Vector3.Lerp(cabeza.position + cuerpo * _eje0, centro, w) + Vector3.up * (Mathf.Sin(Mathf.PI * w) * 0.04f);
            Quaternion ejes = Quaternion.Slerp(cuerpo * _rot0, Quaternion.LookRotation(-_fuera, Vector3.up), w);

            // El motor se nota en las manos mientras muerde
            if (reloj > Entra && reloj < Deja) pos += new Vector3(Mathf.PerlinNoise(reloj * 23f, 1f) - 0.5f, Mathf.PerlinNoise(reloj * 27f, 5f) - 0.5f, 0f) * 0.0025f;

            manos.Guardar(this);
            if (reloj < _derecha[_derecha.Length - 1].t) manos.Mover(this, true, Toque.Palma, _derecha, reloj, pos, ejes);
            if (reloj < _izquierda[_izquierda.Length - 1].t) manos.Mover(this, false, Toque.Palma, _izquierda, reloj, pos, ejes);
            manos.Actualizar();
            if (_hoja == null) return;

            // La hoja gira dentro de la mano hasta presentar el borde a la ranura, y ese borde se aplana
            Quaternion hoja = ejes * Quaternion.AngleAxis(180f * Ease((reloj - 0.25f) / 0.75f), Vector3.right) * Quaternion.LookRotation(Vector3.up, Vector3.left);
            float dentro = Mathf.Min(_metido, 0.03f);
            float plano = Mathf.Min((hueco + 0.004f) * Suave((reloj - 0.75f) / 0.4f) + dentro, queda + dentro);
            _hoja.transform.SetPositionAndRotation(pos - hoja * new Vector3(-plano, 0f, -r), hoja); // del centro del rollo al borde
            _hoja.Forma(_metido - dentro, plano, 1f);
        }
    }
}
