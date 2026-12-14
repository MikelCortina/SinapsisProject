using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;
using Clave = Sinapsis.BrazosJugador.Clave;
using Postura = Sinapsis.BrazosJugador.Postura;
using Toque = Sinapsis.BrazosJugador.Toque;

namespace Sinapsis
{
    /// <summary>
    /// Máquina de encefalogramas. Al llegar lo que se pidió con la palanca grande, el rollo se desenrolla, el papel avanza
    /// y cada plumilla escribe su línea. Después hay que ir y cortarlo: la mano izquierda tira del mango de arriba de la
    /// cuchilla mientras la derecha sujeta el papel, que se queda en la mano hasta meterlo en el escáner (<see cref="EscanerEEG"/>).
    ///
    /// Piezas: EEG_Panel (donde va este componente), EEG_Aguja_1..3, EEG_Cuchilla, EEG_Cuchilla_Base, Rollo_Papel y Rollo_Tira.
    /// La tira del modelo se sustituye al jugar por una que avanza y en la que se escribe.
    /// </summary>
    public class Encefalografo : ManejoCabina
    {
        public static Encefalografo Actual { get; private set; }

        [Header("Encefalograma")]
        [Tooltip("Segundos entre pedirlo y que empiece a llegar.")]
        public float espera = 5f;
        [Tooltip("Segundos que tarda en escribirse.")]
        public float duracion = 11f;
        [Tooltip("Metros de papel de cada encefalograma.")]
        [Range(0.4f, 1.1f)] public float largoHoja = 0.64f;
        [Tooltip("Altura de las ondas (1 = normal).")]
        [Range(0f, 1.5f)] public float amplitud = 1f;

        /// <summary>Ha empezado a llegar un encefalograma.</summary>
        public static event Action Llega;
        /// <summary>El jugador lo ha cortado y lo tiene en la mano.</summary>
        public static event Action Cortado;

        enum Estado { Libre, Pedido, Escribiendo, Listo, Cortando, EnMano, Entregada }
        Estado _estado = Estado.Libre;
        float _t;
        PalancaCabina _palanca;

        /// <summary>Se puede pedir otro: no hay ninguno a medias.</summary>
        public bool Libre => _lista && _estado == Estado.Libre;
        /// <summary>La hoja que lleva el jugador en la mano, o null.</summary>
        public HojaEEG HojaEnMano => _estado == Estado.EnMano ? _hoja : null;

        // Ejes del papel en el mundo: X hacia donde avanza, Y arriba, Z hacia la pared. Origen: donde el papel deja el rollo
        Vector3 _origen;
        Quaternion _ejes;
        Vector3 Derecha => _ejes * Vector3.right;
        Vector3 Arriba => _ejes * Vector3.up;
        Vector3 Pared => _ejes * Vector3.forward;

        Transform _rollo, _cuchilla, _mango;
        Quaternion _rolloReposo, _cuchillaCerrada, _mangoReposo;
        Vector3 _eje;                       // donde gira la cuchilla
        float _radioRollo, _alto, _sCorte;
        float _angReposo, _ang, _angVel, _angMango;
        float _mangoAlto;
        readonly Transform[] _aguja = new Transform[3];
        readonly Vector3[] _agujaReposo = new Vector3[3];
        readonly float[] _sAguja = new float[3], _zAguja = new float[3], _carril = new float[3], _semilla = new float[3];

        PapelEEG _tira;
        Material _matPapel, _matTinta;
        Renderer _como;
        readonly List<List<Vector2>> _trazos = new List<List<Vector2>> { new List<Vector2>(), new List<Vector2>(), new List<Vector2>() };
        readonly List<PapelEEG.Punto> _curva = new List<PapelEEG.Punto>();
        float _avance, _avanceDesde;        // metros de papel que han salido del rollo
        float _uFin;                        // borde libre de la tira
        float _tSenal;
        bool _lista;

        HojaEEG _hoja;
        Vector3 _hojaPos0, _bordePos;
        Quaternion _hojaRot0, _bordeRot;
        float _tCorte = -1f, _rizo, _rizoVel;
        Vector3 _balanceo, _balVel, _balAntes;
        float _yawAntes, _pitchCorte;
        bool _enganchada;
        Clave[] _derecha, _izquierda;

        // Momentos del corte (s): cierra el puño, empieza a tirar, corta, suelta el mango, acaba
        const float Agarra = 1.02f, Tira0 = 1.22f, Corta = 1.72f, Suelta = 1.95f, Fin = 2.70f;
        /// <summary>Cómo queda el rollo en la mano: hacia los dedos, y cuánto sobresale más por arriba que por abajo (m).</summary>
        public const float HaciaDedos = 0.030f, Sube = 0.05f;
        const float Abierta = 27f, GiroMango = 58f, CurvaLibre = 0.30f, AltoSenal = 0.075f, MangoRadio = 0.012f;

        void Awake() => Actual = this;

        protected override void Start()
        {
            base.Start();
            distanciaMaxima = Mathf.Max(distanciaMaxima, 2.3f);
            radioMirada = Mathf.Max(radioMirada, 0.17f);
            _lista = Preparar();
            if (!_lista) Debug.LogWarning("[Sinapsis] A la máquina de encefalogramas le faltan piezas (Rollo_Papel, Rollo_Tira, EEG_Aguja_1..3, EEG_Cuchilla, EEG_Cuchilla_Base): no funcionará.");
        }

        bool Preparar()
        {
            GameObject rollo = GameObject.Find("Rollo_Papel"), tira = GameObject.Find("Rollo_Tira"), cuchilla = GameObject.Find("EEG_Cuchilla"), soporte = GameObject.Find("EEG_Cuchilla_Base");
            if (rollo == null || tira == null || cuchilla == null || soporte == null) return false;
            for (int i = 0; i < 3; i++)
            {
                var a = GameObject.Find("EEG_Aguja_" + (i + 1));
                if (a == null) return false;
                _aguja[i] = a.transform;
            }
            _rollo = rollo.transform;
            _cuchilla = cuchilla.transform;
            _como = tira.GetComponent<Renderer>();

            // En la malla de la tira: X negativa = derecha, Z = arriba
            var t = tira.transform;
            Bounds b = _como.localBounds;
            Vector3 arriba = t.TransformVector(Vector3.forward * b.size.z), derecha = t.TransformVector(Vector3.left * b.size.x);
            _ejes = Quaternion.LookRotation(Vector3.Cross(derecha, arriba), arriba);
            _alto = arriba.magnitude;
            Vector3 enPapel = t.TransformPoint(new Vector3(0f, b.center.y, b.center.z));
            _origen = enPapel + Derecha * Vector3.Dot(_rollo.position - enPapel, Derecha);
            _radioRollo = Mathf.Max(0.02f, Vector3.Dot(_origen - _rollo.position, Pared));

            // El marco, las agujas y la cuchilla cuelgan del rollo en el modelo: para que gire solo el rollo, se sueltan
            foreach (var hijo in new[] { transform, _aguja[0], _aguja[1], _aguja[2], soporte.transform }) hijo.SetParent(_rollo.parent, true);
            _rolloReposo = _rollo.rotation;
            for (int i = 0; i < 3; i++)
            {
                // La punta está casi al final del brazo que sale hacia la derecha del raíl
                Bounds m = _aguja[i].GetComponent<Renderer>().localBounds;
                _agujaReposo[i] = _aguja[i].position;
                float punta = _aguja[i].TransformVector(new Vector3(m.min.x, 0f, 0f)).magnitude * 0.84f;
                _sAguja[i] = Vector3.Dot(_aguja[i].position - _origen, Derecha) + punta;
                _carril[i] = _alto * 0.285f * (1 - i);
                _semilla[i] = 17.3f + i * 31.7f;
            }

            _eje = _cuchilla.position;
            _sCorte = Vector3.Dot(_eje - _origen, Derecha) + 0.004f;
            // Cerrada = a lo largo del papel. Se abre separando la punta de la pared
            Vector3 punta0 = _cuchilla.TransformVector(Vector3.back);
            _angReposo = _ang = Vector3.SignedAngle(-Arriba, Vector3.ProjectOnPlane(punta0, Derecha), EjeAbrir);
            _cuchillaCerrada = Quaternion.AngleAxis(-_angReposo, EjeAbrir) * _cuchilla.rotation;
            SepararMango(soporte);

            _matPapel = new Material(_como.sharedMaterial) { hideFlags = HideFlags.DontSave };
            if (_matPapel.HasProperty("_UsarUV")) _matPapel.SetFloat("_UsarUV", 1f);
            if (_matPapel.HasProperty("_Oxido")) _matPapel.SetFloat("_Oxido", _matPapel.GetFloat("_Oxido") * 0.75f); // que se lean los trazos
            var led = GameObject.Find("BombillaPalanca_1_Cristal");
            _matTinta = led != null ? new Material(led.GetComponent<Renderer>().sharedMaterial) : new Material(Shader.Find("Universal Render Pipeline/Lit"));
            _matTinta.hideFlags = HideFlags.DontSave;
            _matTinta.color = new Color(0.018f, 0.018f, 0.028f);
            _matTinta.SetColor("_EmissionColor", Color.black);
            if (_matTinta.HasProperty("_Smoothness")) _matTinta.SetFloat("_Smoothness", 0.1f);
            _como.enabled = false;
            foreach (var c in tira.GetComponents<Collider>()) c.enabled = false;
            _tira = new PapelEEG("EEG_Tira", _matPapel, _matTinta, _como, _alto);

            // Queda a ras de la cuchilla, con el final del encefalograma anterior aún bajo las agujas
            _uFin = _sCorte;
            _tSenal = 100f;
            for (float a = -(_sCorte - _sAguja[0]) - 0.02f; a < 0f; a += 0.0025f) Escribir(a, 0.0025f);
            ColocarAgujas();
            Tira();
            return true;
        }

        void OnDestroy()
        {
            if (Actual == this) Actual = null;
            if (_tira != null) _tira.Destruir();
            if (_hoja != null) _hoja.Papel.Destruir();
            if (_matPapel != null) Destroy(_matPapel);
            if (_matTinta != null) Destroy(_matTinta);
        }

        /// <summary>Girando alrededor de él, la punta de la cuchilla se separa de la pared.</summary>
        Vector3 EjeAbrir => Vector3.Cross(-Arriba, -Pared);

        /// <summary>
        /// El mango (la punta que sobresale por arriba) está en la misma malla que el soporte: se separa para que pueda girar.
        /// Las mallas del modelo no se pueden leer desde aquí, pero sí sus datos en la gráfica.
        /// </summary>
        void SepararMango(GameObject soporte)
        {
            Transform t = soporte.transform;
            var mf = soporte.GetComponent<MeshFilter>();
            var r = soporte.GetComponent<Renderer>();
            Mesh m = mf.sharedMesh;
            float ejeZ = t.InverseTransformPoint(_eje).z, techo = r.localBounds.max.z, corte = Mathf.Lerp(ejeZ, techo, 0.22f);
            _mangoAlto = (techo - ejeZ) * Mathf.Abs(t.lossyScale.z);
            if (_mangoAlto < 0.06f) { _mangoAlto = 0.12f; return; }
            try
            {
                if (m.GetVertexAttributeFormat(VertexAttribute.Position) != VertexAttributeFormat.Float32) return;
                int paso = m.GetVertexBufferStride(0), donde = m.GetVertexAttributeOffset(VertexAttribute.Position);
                var bytes = new byte[m.vertexCount * paso];
                using (var vb = m.GetVertexBuffer(0)) vb.GetData(bytes);
                var v = new Vector3[m.vertexCount];
                for (int i = 0; i < v.Length; i++)
                    v[i] = new Vector3(BitConverter.ToSingle(bytes, i * paso + donde), BitConverter.ToSingle(bytes, i * paso + donde + 4), BitConverter.ToSingle(bytes, i * paso + donde + 8));
                bool corto = m.indexFormat == IndexFormat.UInt16;
                byte[] ib;
                using (var b = m.GetIndexBuffer()) { ib = new byte[b.count * b.stride]; b.GetData(ib); }
                int Ind(int i) => corto ? BitConverter.ToUInt16(ib, i * 2) : BitConverter.ToInt32(ib, i * 4);

                var fijos = new List<Vector3>[m.subMeshCount];
                var mango = new List<Vector3>();
                for (int s = 0; s < m.subMeshCount; s++)
                {
                    fijos[s] = new List<Vector3>();
                    int i0 = (int)m.GetIndexStart(s), n = (int)m.GetIndexCount(s), bv = (int)m.GetBaseVertex(s);
                    for (int i = i0; i < i0 + n; i += 3)
                    {
                        Vector3 a = v[Ind(i) + bv], b = v[Ind(i + 1) + bv], c = v[Ind(i + 2) + bv];
                        var lista = Mathf.Max(a.z, Mathf.Max(b.z, c.z)) > corte ? mango : fijos[s];
                        lista.Add(a); lista.Add(b); lista.Add(c);
                    }
                }
                if (mango.Count == 0) return;
                // Una espiga hasta el eje, para que al inclinarse no se vea hueco
                Vector3 lo = Vector3.positiveInfinity, hi = Vector3.negativeInfinity;
                foreach (var p in mango) if (p.z < corte) { lo = Vector3.Min(lo, p); hi = Vector3.Max(hi, p); }
                if (hi.x > lo.x)
                {
                    lo.z = ejeZ; hi.z = corte;
                    Caja(mango, lo, hi);
                }
                mf.sharedMesh = Malla("EEG_Cuchilla_Soporte", fijos);
                var go = new GameObject("EEG_Cuchilla_Mango");
                go.transform.SetParent(t, false);
                go.AddComponent<MeshFilter>().sharedMesh = Malla("EEG_Cuchilla_Mango", new[] { mango });
                var mr = go.AddComponent<MeshRenderer>();
                mr.sharedMaterial = r.sharedMaterials[0];
                mr.shadowCastingMode = r.shadowCastingMode;
                mr.renderingLayerMask = r.renderingLayerMask;
                _mango = go.transform;
                _mangoReposo = _mango.rotation;
            }
            catch (Exception e) { Debug.LogWarning("[Sinapsis] No he podido separar el mango de la cuchilla: " + e.Message); }
        }

        static void Caja(List<Vector3> l, Vector3 a, Vector3 b)
        {
            Vector3 P(int i) => new Vector3((i & 1) == 0 ? a.x : b.x, (i & 2) == 0 ? a.y : b.y, (i & 4) == 0 ? a.z : b.z);
            foreach (int i in new[] { 0, 2, 1, 1, 2, 3, 4, 5, 6, 5, 7, 6, 0, 1, 4, 1, 5, 4, 2, 6, 3, 3, 6, 7, 0, 4, 2, 2, 4, 6, 1, 3, 5, 3, 7, 5 }) l.Add(P(i));
        }

        static Mesh Malla(string nombre, List<Vector3>[] partes)
        {
            var m = new Mesh { name = nombre, hideFlags = HideFlags.DontSave };
            var v = new List<Vector3>();
            foreach (var p in partes) v.AddRange(p);
            m.SetVertices(v);
            m.subMeshCount = partes.Length;
            int n = 0;
            for (int s = 0; s < partes.Length; s++)
            {
                var t = new int[partes[s].Count];
                for (int i = 0; i < t.Length; i++) t[i] = n + i;
                m.SetTriangles(t, s);
                n += t.Length;
            }
            m.RecalculateNormals();
            m.RecalculateBounds();
            return m;
        }

        // ------------------------------------------------------------------ pedir y escribir

        /// <summary>La palanca grande ha llegado abajo.</summary>
        public void Pedir(PalancaCabina palanca)
        {
            if (!Libre) return;
            _palanca = palanca;
            _estado = Estado.Pedido;
            _t = 0f;
            Led("REQUEST", "SENT");
        }

        static void Led(string a, string b, bool parpadea = false) { if (PanelLed.Actual != null) PanelLed.Actual.Escribir(a, b, parpadea); }

        protected override void Update()
        {
            base.Update();
            if (!_lista) return;
            float dt = Time.deltaTime;
            if (_estado == Estado.Pedido)
            {
                _t += dt;
                if (_t >= espera)
                {
                    _estado = Estado.Escribiendo;
                    _t = 0f;
                    _avanceDesde = _avance;
                    if (_palanca != null) _palanca.SubirSola();
                    Led("EEG", "INPUT", true);
                    Llega?.Invoke();
                }
            }
            else if (_estado == Estado.Escribiendo)
            {
                // Arranca y frena poco a poco
                _t += dt;
                const float rampa = 0.5f;
                float T = Mathf.Max(2f, duracion), v = largoHoja / (T - rampa), x = Mathf.Min(_t, T);
                float a = x < rampa ? v * x * x / (2f * rampa) : x > T - rampa ? largoHoja - v * (T - x) * (T - x) / (2f * rampa) : v * (x - rampa * 0.5f);
                AvanzarHasta(_avanceDesde + a);
                if (_t >= T) { _estado = Estado.Listo; Led("CUT", "PAPER", true); }
            }
            Cuchilla(dt);
            if (_estado == Estado.Escribiendo || _estado == Estado.Listo || _estado == Estado.Cortando) Tira(); // quieta no hace falta rehacerla
        }

        void AvanzarHasta(float avance)
        {
            while (_avance < avance - 1e-6f)
            {
                float paso = Mathf.Min(0.0025f, avance - _avance);
                _avance += paso;
                Escribir(_avance, paso);
            }
            ColocarAgujas();
            _rollo.rotation = Quaternion.AngleAxis(_avance / _radioRollo * Mathf.Rad2Deg, Arriba) * _rolloReposo;
        }

        /// <summary>Las tres plumillas marcan el papel donde están ahora. El tiempo de la señal va con el papel.</summary>
        void Escribir(float avance, float paso)
        {
            _tSenal += paso * 16f;
            for (int i = 0; i < 3; i++)
            {
                _zAguja[i] = _carril[i] + Senal(i, _tSenal);
                var l = _trazos[i];
                var p = new Vector2(_sAguja[i] - avance, _zAguja[i]);
                if (l.Count > 0 && (l[l.Count - 1] - p).sqrMagnitude < 2.5e-6f) continue;
                l.Add(p);
            }
        }

        /// <summary>Onda de una derivación: dos ritmos que crecen y menguan, ruido, y de vez en cuando un brote de puntas.</summary>
        float Senal(int i, float t)
        {
            float s = _semilla[i];
            float calma = 0.35f + 0.65f * Mathf.PerlinNoise(t * 0.35f, s);
            float y = Mathf.Sin(t * (9.2f + i * 1.3f) + s) * 0.42f * calma
                    + Mathf.Sin(t * (15.5f - i * 1.7f) + s * 2f) * 0.22f * Mathf.PerlinNoise(t * 0.6f, s + 9f)
                    + (Mathf.PerlinNoise(t * 4.5f, s + 20f) - 0.5f) * 0.55f;
            float brote = Mathf.Clamp01((Mathf.PerlinNoise(t * 0.45f + s, 3.3f) - 0.54f) * 7f);
            float f = Mathf.Repeat(t * 1.55f + i * 0.13f, 1f);
            float punta = f < 0.10f ? f / 0.10f : f < 0.24f ? 1f - (f - 0.10f) / 0.14f * 1.75f : f < 0.5f ? -0.75f * (1f - (f - 0.24f) / 0.26f) : 0f;
            return Mathf.Clamp(Mathf.Lerp(y, punta, brote * 0.85f), -1f, 1f) * AltoSenal * amplitud;
        }

        void ColocarAgujas() { for (int i = 0; i < 3; i++) _aguja[i].position = _agujaReposo[i] + Arriba * _zAguja[i]; }

        /// <summary>Forma de la tira: recta hasta la cuchilla y, pasada esta, se riza un poco hacia fuera.</summary>
        void Tira()
        {
            _curva.Clear();
            float u0 = -_avance, uc = Mathf.Min(_sCorte - _avance, _uFin), extra = _uFin - uc;
            _curva.Add(new PapelEEG.Punto { u = u0, pos = new Vector3(u0, 0f, 0f), tangente = Vector3.right });
            _curva.Add(new PapelEEG.Punto { u = uc, pos = new Vector3(uc, 0f, 0f), tangente = Vector3.right });
            if (extra > 1e-4f)
                for (int i = 1; i <= 24; i++)
                {
                    float e = extra * i / 24f, f = Curvatura * e;
                    _curva.Add(new PapelEEG.Punto { u = uc + e, pos = Pasada(uc, e), tangente = new Vector3(Mathf.Cos(f), 0f, -Mathf.Sin(f)) });
                }
            _tira.transform.SetPositionAndRotation(_origen + Derecha * _avance, _ejes);
            _tira.Construir(_curva, _trazos);
        }

        /// <summary>Punto del papel a e metros pasada la cuchilla, en ejes de la tira.</summary>
        Vector3 Pasada(float uc, float e)
        {
            float k = Curvatura, f = k * e;
            return new Vector3(uc + Mathf.Sin(f) / k, 0f, -(1f - Mathf.Cos(f)) / k);
        }

        float Curvatura => CurvaLibre * (1f + 0.10f * Mathf.Sin(Time.time * 2.1f) + (_estado == Estado.Escribiendo ? 0.06f * Mathf.Sin(Time.time * 13f) : 0f));

        /// <summary>Borde libre del papel: X hacia fuera, Y arriba, Z hacia la pared.</summary>
        void Borde(out Vector3 pos, out Quaternion rot)
        {
            float uc = _sCorte - _avance, e = _uFin - uc, f = Curvatura * e;
            pos = _origen + Derecha * _avance + _ejes * Pasada(uc, e);
            rot = _ejes * Quaternion.LookRotation(new Vector3(Mathf.Sin(f), 0f, Mathf.Cos(f)), Vector3.up);
        }

        // ------------------------------------------------------------------ cortar

        Vector3 Mango => _eje + Arriba * (_mangoAlto * 0.66f);

        protected override void Mirar(out Vector3 a, out Vector3 b) { a = Mango; b = _eje - Arriba * _alto; }
        protected override bool Disponible => _lista && _estado == Estado.Listo && !Interaccion.ManosLlenas;
        protected override string Texto => "[Clic]  Cortar el papel";
        protected override bool EsMia(Transform t) => t.name.StartsWith("EEG_") || t.name.StartsWith("Rollo_") || transform.IsChildOf(t);

        protected override void Usar()
        {
            _estado = Estado.Cortando;
            _tCorte = -1f;
            Colocarse(_origen + Derecha * (_sCorte + largoHoja * 0.45f), -Pared, 0.56f, 0f, -0.15f);

            // Izquierda (se describe como si fuera la derecha y se hace en espejo): puño alrededor del mango, con el pulgar hacia arriba
            Vector3 d = V(-0.35f, SesgoBarra, 1f), p = V(-1f, 0f, -0.35f), toca = Agarre(d, p, MangoRadio, 0.012f);
            _izquierda = new[]
            {
                Colgando(0f),
                Subiendo(0.42f),
                new Clave(0.78f,   true, toca + V(0.050f, -0.03f, -0.060f), d + V(0f, 0.25f, 0f), p, Postura.Preforma),
                new Clave(Agarra,  true, toca, d, p, Postura.Preforma, true),
                new Clave(Agarra + 0.14f, true, toca, d, p, Postura.Mango, true),
                new Clave(Suelta,  true, toca, d, p, Postura.Mango, true),
                new Clave(Suelta + 0.15f, true, toca + V(0.045f, -0.01f, -0.045f), d, p, Postura.Preforma),
                Bajando(Suelta + 0.50f),
                Fuera(Suelta + 0.90f),
            };
            // Derecha: el papel por su borde, los dedos por detrás y el pulgar por delante; al cortar se lo lleva y lo deja a la vista
            Vector3 dh = V(-1f, 0.12f, 0.24f), ph = V(-0.15f, -0.24f, -1f), borde = V(0.006f, -0.01f, 0.021f);
            _derecha = new[]
            {
                Colgando(0f),
                Subiendo(0.34f),
                new Clave(0.60f, true, borde + V(0.13f, -0.05f, -0.03f), V(-0.6f, 0.25f, 0.7f), V(-0.7f, -0.2f, -0.7f), Postura.Preforma),
                new Clave(0.86f, true, borde, dh, ph, Postura.Papel, true),
                new Clave(Corta, true, borde, dh, ph, Postura.Papel, true),
                new Clave(Corta + 0.45f, false, V(0.30f, -0.27f, 0.36f), V(-0.85f, 0.25f, 0.5f), V(-0.45f, 0.05f, -0.9f), Postura.Papel),
                new Clave(Corta + 0.88f, false, V(0.26f, -0.34f, 0.36f), V(-0.34f, 0.17f, 0.92f), V(-0.91f, 0.19f, -0.37f), Postura.Tubo, true),
            };
        }

        protected override void Paso(float dt)
        {
            if (_estado != Estado.Cortando) return;
            if (reloj < Corta)
            {
                Acercarse(reloj / 0.85f, _origen + Derecha * (_sCorte + largoHoja * 0.46f) + Arriba * 0.20f);
                _pitchCorte = jugador.Pitch;
            }
            else
            {
                Levantarse((reloj - Corta - 0.1f) / 0.7f);
                jugador.Pitch = Mathf.Lerp(_pitchCorte, 6f, Ease((reloj - Corta - 0.05f) / 0.85f)); // baja la mirada a lo que se lleva
            }

            // Tira del mango: aguanta, y de golpe corta
            float u = Mathf.InverseLerp(Tira0, Corta, reloj);
            if (reloj < Suelta) _angMango = GiroMango * Mathf.Lerp(Suave(u), u * u * u, 0.6f);
            empujar = u > 0f && u < 1f ? new Vector3(-0.010f, -0.030f, -0.012f) * Mathf.Sin(Mathf.PI * u) : Vector3.zero;
            if (u >= 1f && _tCorte < 0f) Cortar();
            if (reloj > Fin)
            {
                Soltar();
                _estado = Estado.EnMano;
                _balAntes = jugador.transform.position;
                _yawAntes = jugador.transform.eulerAngles.y;
                Led("SCAN", "EEG", true);
                Cortado?.Invoke();
            }
        }

        void Cortar()
        {
            _tCorte = 0f;
            _rizo = 0f;
            _rizoVel = 0.8f;
            _enganchada = false;
            Borde(out _hojaPos0, out _hojaRot0);
            _bordePos = _hojaPos0;
            _bordeRot = _hojaRot0;
            float uc = _sCorte - _avance;
            // Los trazos que caen en la hoja se van con ella; el resto se queda en la máquina
            var suyos = new List<List<Vector2>>();
            foreach (var l in _trazos)
            {
                suyos.Add(l.FindAll(q => q.x > uc - 0.004f));
                l.RemoveAll(q => q.x > uc + 0.004f);
            }
            _hoja = new HojaEEG(new PapelEEG("EEG_Hoja", _matPapel, _matTinta, _como, _alto), suyos, _uFin, _uFin - uc, Curvatura);
            _uFin = uc;
            Interaccion.ManosLlenas = true;
        }

        /// <summary>La cuchilla se levanta para dejar pasar el papel y vuelve sola cuando se suelta el mango.</summary>
        void Cuchilla(float dt)
        {
            dt = Mathf.Min(dt, 0.04f);
            if (_estado == Estado.Cortando && reloj > Tira0 && reloj < Suelta)
            {
                _ang = Mathf.Lerp(Abierta, -0.5f, _angMango / GiroMango);
                _angVel = 0f;
            }
            else
            {
                bool pasaPapel = _estado == Estado.Escribiendo || _estado == Estado.Listo || (_estado == Estado.Cortando && _tCorte < 0f);
                _angVel += (((pasaPapel ? Abierta : _angReposo) - _ang) * 90f - _angVel * 9f) * dt;
                _ang += _angVel * dt;
                _angMango = Mathf.Lerp(_angMango, 0f, 1f - Mathf.Exp(-9f * dt));
            }
            _cuchilla.rotation = Quaternion.AngleAxis(_ang, EjeAbrir) * _cuchillaCerrada;
            if (_mango == null) return;
            Vector3 b = _mango.parent.position;
            _mango.SetPositionAndRotation(_eje + GiroDelMango * (b - _eje), GiroDelMango * _mangoReposo);
        }

        /// <summary>El mango se vence hacia el jugador mientras la hoja, al otro lado del eje, se cierra contra la pared.</summary>
        Quaternion GiroDelMango => Quaternion.AngleAxis(_angMango, Vector3.Cross(Arriba, -Pared));

        // ------------------------------------------------------------------ manos y hoja

        protected override void Manos(float dt)
        {
            if (manos == null) return;
            if (_estado != Estado.Cortando && _estado != Estado.EnMano) return;

            manos.Guardar(this);
            // El puño acompaña al mango solo en parte: el resto lo hace la muñeca
            if (reloj < _izquierda[_izquierda.Length - 1].t)
                manos.Mover(this, false, Toque.Palma, _izquierda, reloj, _eje + GiroDelMango * (Mango - _eje), Quaternion.Slerp(Quaternion.identity, GiroDelMango, 0.6f) * _ejes);

            Vector3 borde = _hojaPos0;
            Quaternion bordeRot = _hojaRot0;
            if (_tCorte < 0f) Borde(out borde, out bordeRot);
            else if (_enganchada) { borde = _bordePos; bordeRot = _bordeRot; }
            manos.Balanceo = _estado == Estado.EnMano ? Balancear(dt) : Vector3.zero;
            manos.Mover(this, true, Toque.Palma, _derecha, reloj, borde, bordeRot);
            manos.Actualizar();

            if (_hoja == null) return;
            // Recién cortada se riza con su propio muelle mientras la mano se la lleva
            _tCorte += dt;
            for (float queda = Mathf.Min(dt, 0.1f); queda > 0f; queda -= 0.01f)
            {
                float h = Mathf.Min(queda, 0.01f);
                _rizoVel += ((1f - _rizo) * 30f - _rizoVel * 8.5f) * h;
                _rizo += _rizoVel * h;
            }
            // Dentro del puño: el borde apoya en la palma y el resto da vueltas delante de ella
            manos.Palma(true, out var palma, out var ejes);
            Vector3 f = ejes * Vector3.forward, n = ejes * Vector3.up, alto = (Vector3.Cross(n, f) + SesgoBarra * f).normalized;
            Vector3 pos = palma + Vector3.ProjectOnPlane(f, alto).normalized * HaciaDedos + alto * Sube;
            if (!_enganchada)
            {
                // A partir del corte la hoja va pegada a la mano
                _enganchada = true;
                _hojaPos0 = Quaternion.Inverse(ejes) * (_hojaPos0 - palma);
                _hojaRot0 = Quaternion.Inverse(ejes) * _hojaRot0;
            }
            float w = Suave((_tCorte - 0.12f) / 0.48f);
            _hoja.transform.SetPositionAndRotation(Vector3.Lerp(palma + ejes * _hojaPos0, pos, w), Quaternion.Slerp(ejes * _hojaRot0, Quaternion.LookRotation(-n, alto), w));
            _hoja.Papel.Visible = !manos.Ocultos;
            _hoja.Forma(0f, 0f, Mathf.Clamp(_rizo, 0f, 1.12f));
        }

        /// <summary>Al andar y al girar, la mano que lleva la hoja se queda un poco atrás.</summary>
        Vector3 Balancear(float dt)
        {
            if (dt <= 0f) return _balanceo;
            Transform p = jugador.transform;
            Vector3 v = Quaternion.Inverse(Quaternion.Euler(0f, p.eulerAngles.y, 0f)) * ((p.position - _balAntes) / dt);
            float giro = Mathf.DeltaAngle(_yawAntes, p.eulerAngles.y) / dt;
            _balAntes = p.position;
            _yawAntes = p.eulerAngles.y;
            float anda = Mathf.Clamp01(new Vector2(v.x, v.z).magnitude / 3.5f), fase = Time.time * 4.25f;
            Vector3 quiere = new Vector3(Mathf.Clamp(-giro * 0.00022f, -0.05f, 0.05f) - Mathf.Clamp(v.x, -4f, 4f) * 0.006f + Mathf.Sin(fase) * 0.010f * anda,
                                         -Mathf.Abs(Mathf.Sin(fase)) * 0.016f * anda, -Mathf.Clamp(v.z, -4f, 4f) * 0.006f);
            for (float queda = Mathf.Min(dt, 0.1f); queda > 0f; queda -= 0.01f)
            {
                float h = Mathf.Min(queda, 0.01f);
                _balVel += ((quiere - _balanceo) * 130f - _balVel * 16f) * h;
                _balanceo += _balVel * h;
            }
            return _balanceo;
        }

        // ------------------------------------------------------------------ escáner

        /// <summary>El escáner se queda con la hoja. A partir de aquí la mueve él.</summary>
        public HojaEEG Entregar()
        {
            if (_estado != Estado.EnMano) return null;
            var h = _hoja;
            _hoja = null;
            _estado = Estado.Entregada;
            reloj = -1f;
            if (manos != null) manos.Balanceo = Vector3.zero;
            return h;
        }

        /// <summary>Escaneado: se puede pedir otro.</summary>
        public void Liberar()
        {
            if (_estado != Estado.Entregada) return;
            _estado = Estado.Libre;
            Led("READY", "");
        }
    }
}
