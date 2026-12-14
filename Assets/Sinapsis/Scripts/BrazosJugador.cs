using System.Collections.Generic;
using UnityEngine;

namespace Sinapsis
{
    /// <summary>
    /// Brazos en primera persona del jugador. Normalmente no se ven: solo aparecen cuando algo de la cabina los usa
    /// (el visor, las palancas, la cuchilla del encefalógrafo y el escáner).
    ///
    /// Quien los usa describe el movimiento de cada mano con unas pocas <see cref="Clave"/> (dónde está, hacia dónde van los
    /// dedos y la palma, y con qué postura) y cada frame llama a <see cref="Guardar"/>, <see cref="Mover"/> y
    /// <see cref="Actualizar"/>. Entre claves la mano sigue una curva suave; los dedos van un poco desfasados entre sí, el
    /// brazo se dobla solo (IK de dos huesos), el hombro acompaña y el giro de la mano se reparte por el antebrazo.
    ///
    /// Cada mano es de quien la pidió el último con <see cref="Tomar"/>; si aún se estaba moviendo, enlaza con lo nuevo sin saltos.
    ///
    /// Modelo: Assets/Sinapsis/Resources/Brazos/Brazos.fbx (Blender/exportar_brazos.py). Se crean solos al usarlos.
    /// </summary>
    public class BrazosJugador : MonoBehaviour
    {
        public const string Recurso = "Brazos/Brazos";

        /// <summary>Con qué parte de la mano se toca.</summary>
        public enum Toque { PuntaIndice, Palma }

        /// <summary>Posturas de los dedos, en el orden de la animación "Poses" del FBX (una cada 10 fotogramas, a 30 fps).</summary>
        public enum Postura { Relajada = 1, Apuntar, Pulsar, Preforma, Gafas, Pomo, Barra, Mango, Papel, Tubo, Abierta }
        const int Posturas = 12;

        /// <summary>Un momento del movimiento de la mano derecha (la izquierda lo hace en espejo).</summary>
        public readonly struct Clave
        {
            public readonly float t;            // segundos
            public readonly bool enObjeto;      // falso: la muñeca, respecto a los ojos del jugador. Verdadero: el punto de contacto, respecto al objeto
            public readonly Vector3 pos, dedos, palma;
            public readonly Postura postura;
            public readonly bool parada;        // la mano se detiene aquí

            public Clave(float t, bool enObjeto, Vector3 pos, Vector3 dedos, Vector3 palma, Postura postura, bool parada = false)
            {
                this.t = t; this.enObjeto = enObjeto; this.pos = pos; this.dedos = dedos; this.palma = palma; this.postura = postura; this.parada = parada;
            }
        }

        const float AlturaOjos = 1.743f;    // altura de los ojos en el modelo (m)
        const float GrosorPalma = 0.022f;   // de los huesos a la piel de la palma
        const float EstirarHombro = 0.24f;  // lo máximo que se adelanta el hombro
        // Cuánto tarda cada dedo respecto a la mano (s): pulgar, índice, corazón, anular, meñique
        static readonly float[] Retraso = { 0.015f, 0f, 0.025f, 0.05f, 0.075f };

        class Brazo
        {
            public float lado; // +1 derecho, -1 izquierdo
            public Transform hombro, sup, ante, mano, punta, torsion1, torsion2;
            public Transform[] dedos;
            public int[] grupo;                    // a qué dedo pertenece cada hueso (índice de Retraso)
            public Quaternion[][] posturas;        // [postura][hueso]
            public float largoSup, largoAnte;
            public Quaternion marcoSup, marcoAnte; // giro del hueso visto desde su marco (a lo largo del hueso + eje del codo)
            public Quaternion anteAMano;           // giro de la mano respecto al antebrazo sin torcer la muñeca
            public Vector3 manoAnte;               // hacia dónde sigue el antebrazo, en el espacio de la mano, con la muñeca recta
            public Quaternion marcoMano;           // marco (dedos, palma) en el espacio de la mano
            public Vector3 palmaLocal;             // centro de la palma en el espacio de la mano

            // Lo pedido en este frame
            public Clave[] claves;
            public Toque toque;
            public float t;
            public Vector3 objPos;
            public Quaternion objRot;
            public bool activo;
            public bool codoLibre;                 // el codo se aparta para no doblar la muñeca

            // De quién es, y enlace con el movimiento anterior
            public object dueno;
            public float enlace;                   // 1 = donde estaba, 0 = donde toca
            public Vector3 enlacePos;              // muñeca respecto a los ojos, en ejes del cuerpo
            public Quaternion enlaceRot;
            public Quaternion[] enlaceDedos;
        }

        Transform _cabeza, _cuerpo;
        readonly Brazo[] _b = new Brazo[2];
        Transform[] _huesos;
        Vector3[] _posBase;
        Quaternion[] _rotBase;
        Renderer[] _mallas;
        int _frame = -1;

        /// <summary>Esconde los brazos aunque se estén moviendo (p. ej. mientras se ve la cámara exterior).</summary>
        public bool Ocultos { get; set; }

        /// <summary>Lo que se mueve la mano derecha con los pasos y los giros cuando no toca nada (m, en ejes del cuerpo).</summary>
        public Vector3 Balanceo { get; set; }

        /// <summary>Los brazos del jugador; la primera vez los crea. Null si falta el modelo.</summary>
        public static BrazosJugador Crear(FirstPersonPlayer jugador, Transform cabeza)
        {
            if (jugador == null || cabeza == null) return null;
            var ya = jugador.GetComponentInChildren<BrazosJugador>(true);
            if (ya != null) return ya;
            var modelo = Resources.Load<GameObject>(Recurso);
            if (modelo == null)
            {
                Debug.LogWarning($"[Sinapsis] No encuentro los brazos (Resources/{Recurso}.fbx): el visor se usará sin manos.");
                return null;
            }
            var go = Instantiate(modelo, jugador.transform);
            go.name = "BrazosJugador";
            var b = go.AddComponent<BrazosJugador>();
            if (b.Preparar(jugador.transform, cabeza)) return b;
            Debug.LogWarning("[Sinapsis] El modelo de los brazos no tiene los huesos o las posturas esperados: el visor se usará sin manos.");
            go.SetActive(false);
            Destroy(go);
            return null;
        }

        bool Preparar(Transform cuerpo, Transform cabeza)
        {
            _cuerpo = cuerpo;
            _cabeza = cabeza;
            // En su postura original para medir: los ejes del modelo coinciden con los del mundo
            transform.SetPositionAndRotation(Vector3.zero, Quaternion.identity);

            _mallas = GetComponentsInChildren<Renderer>(true);
            foreach (var r in _mallas)
            {
                r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off; // unos brazos sueltos darían una sombra rara
                if (r is SkinnedMeshRenderer s) s.updateWhenOffscreen = true;
                r.enabled = false;
            }

            var todos = new Dictionary<string, Transform>();
            foreach (var t in GetComponentsInChildren<Transform>(true)) todos[t.name] = t;
            for (int i = 0; i < 2; i++)
            {
                string l = i == 0 ? ".R" : ".L";
                var b = _b[i] = new Brazo { lado = i == 0 ? 1f : -1f };
                if (!todos.TryGetValue("shoulder" + l, out b.hombro) || !todos.TryGetValue("upper_arm" + l, out b.sup) ||
                    !todos.TryGetValue("forearm" + l, out b.ante) || !todos.TryGetValue("hand" + l, out b.mano) ||
                    !todos.TryGetValue("forearm_t1" + l, out b.torsion1) || !todos.TryGetValue("forearm_t2" + l, out b.torsion2) ||
                    !todos.TryGetValue("f_index.03" + l + "_end", out b.punta) || !todos.TryGetValue("f_middle.01" + l, out var nudillo) ||
                    !todos.TryGetValue("f_index.01" + l, out var indice) || !todos.TryGetValue("f_pinky.01" + l, out var menique)) return false;

                Vector3 s = b.sup.position, c = b.ante.position, m = b.mano.position;
                b.largoSup = (c - s).magnitude;
                b.largoAnte = (m - c).magnitude;
                Vector3 eje = Vector3.Cross(c - s, m - c);
                b.marcoSup = Quaternion.Inverse(Quaternion.LookRotation(c - s, eje)) * b.sup.rotation;
                b.marcoAnte = Quaternion.Inverse(Quaternion.LookRotation(m - c, eje)) * b.ante.rotation;
                b.anteAMano = Quaternion.Inverse(b.ante.rotation) * b.mano.rotation;
                b.manoAnte = Quaternion.Inverse(b.mano.rotation) * (m - c).normalized;

                Vector3 dedos = nudillo.position - m;
                Vector3 palma = Vector3.Cross(indice.position - m, menique.position - m).normalized * -b.lado;
                b.marcoMano = Quaternion.Inverse(b.mano.rotation) * Quaternion.LookRotation(dedos, palma);
                b.palmaLocal = b.mano.InverseTransformPoint(m + dedos * 0.8f + palma * GrosorPalma);

                var lista = new List<Transform>();
                var grupo = new List<int>();
                foreach (var t in b.mano.GetComponentsInChildren<Transform>(true))
                {
                    if (t == b.mano || t.name.EndsWith("_end")) continue;
                    lista.Add(t);
                    grupo.Add(t.name.StartsWith("thumb") ? 0 : t.name.StartsWith("f_index") || t.name.StartsWith("palm.01") ? 1
                            : t.name.StartsWith("f_middle") || t.name.StartsWith("palm.02") ? 2 : t.name.StartsWith("f_ring") || t.name.StartsWith("palm.03") ? 3 : 4);
                }
                b.dedos = lista.ToArray();
                b.grupo = grupo.ToArray();
            }

            _huesos = GetComponentsInChildren<Transform>(true);
            _posBase = new Vector3[_huesos.Length];
            _rotBase = new Quaternion[_huesos.Length];
            for (int i = 0; i < _huesos.Length; i++) { _posBase[i] = _huesos[i].localPosition; _rotBase[i] = _huesos[i].localRotation; }

            // Posturas de los dedos: se leen una vez de la animación y después ya no hace falta
            var anim = GetComponentInChildren<Animation>(true);
            AnimationClip clip = anim != null ? anim.clip : null;
            if (clip == null && anim != null) foreach (AnimationState st in anim) { clip = st.clip; break; }
            if (clip == null || clip.length < (Posturas - 1) * 10f / 30f - 0.01f) return false;
            foreach (var b in _b) b.posturas = new Quaternion[Posturas][];
            for (int p = 0; p < Posturas; p++)
            {
                clip.SampleAnimation(anim.gameObject, p * 10f / 30f);
                foreach (var b in _b) b.posturas[p] = System.Array.ConvertAll(b.dedos, d => d.localRotation);
            }
            Destroy(anim);
            Restaurar();
            return true;
        }

        void Restaurar()
        {
            foreach (var b in _b) b.hombro.localScale = Vector3.one;
            for (int i = 1; i < _huesos.Length; i++) _huesos[i].SetLocalPositionAndRotation(_posBase[i], _rotBase[i]); // 0 = este objeto
        }

        /// <summary>Lleva una mano por su movimiento. Antes de la primera clave no se ve; después de la última se queda en ella.</summary>
        /// <param name="derecha">Mano derecha, o izquierda (en espejo).</param>
        /// <param name="toque">Con qué toca el objeto: la punta del índice o la palma.</param>
        /// <param name="claves">El movimiento, ordenado por tiempo.</param>
        /// <param name="t">Segundos desde que empezó.</param>
        /// <param name="objPos">Origen del objeto (mundo).</param>
        /// <param name="objRot">Ejes del objeto (mundo).</param>
        /// <param name="codoLibre">El codo se aparta para que la muñeca vaya recta; si no, siempre hacia abajo.</param>
        /// <param name="quien">Quién la mueve. Si la mano es ahora de otro, no hace nada.</param>
        public void Mover(object quien, bool derecha, Toque toque, Clave[] claves, float t, Vector3 objPos, Quaternion objRot, bool codoLibre = true)
        {
            var b = _b[derecha ? 0 : 1];
            if (!ReferenceEquals(b.dueno, quien)) return;
            b.activo = claves != null && claves.Length > 1 && t >= claves[0].t;
            b.claves = claves;
            b.toque = toque;
            b.t = t;
            b.objPos = objPos;
            b.objRot = objRot;
            b.codoLibre = codoLibre;
        }

        /// <summary>Manos fuera: los brazos dejan de verse (salvo los que se muevan después en este mismo frame).</summary>
        public void Guardar(object quien)
        {
            foreach (var b in _b) if (ReferenceEquals(b.dueno, quien)) b.activo = false;
        }

        /// <summary>Se queda con una mano. Si se estaba viendo, el movimiento nuevo arranca desde donde esté.</summary>
        public void Tomar(object quien, bool derecha)
        {
            var b = _b[derecha ? 0 : 1];
            if (b.activo && !Ocultos)
            {
                Quaternion aCuerpo = Quaternion.Inverse(transform.rotation);
                b.enlacePos = aCuerpo * (b.mano.position - _cabeza.position);
                b.enlaceRot = aCuerpo * b.mano.rotation;
                b.enlaceDedos = System.Array.ConvertAll(b.dedos, d => d.localRotation);
                b.enlace = 1f;
            }
            else b.enlace = 0f;
            b.dueno = quien;
            b.activo = false;
        }

        /// <summary>Centro de la palma (en la piel) y sus ejes: Z hacia donde van los dedos, Y hacia donde mira la palma. Tras <see cref="Actualizar"/>.</summary>
        public void Palma(bool derecha, out Vector3 pos, out Quaternion ejes)
        {
            var b = _b[derecha ? 0 : 1];
            pos = b.mano.TransformPoint(b.palmaLocal);
            ejes = b.mano.rotation * b.marcoMano;
        }

        /// <summary>Dónde está la yema del índice (mundo), tras <see cref="Actualizar"/>.</summary>
        public Vector3 PuntaIndice(bool derecha) => _b[derecha ? 0 : 1].punta.position;

        /// <summary>Coloca los brazos. Hay que llamarlo cuando el jugador y el objeto ya estén en su sitio en este frame.</summary>
        public void Actualizar()
        {
            bool ver = !Ocultos && (_b[0].activo || _b[1].activo);
            foreach (var r in _mallas) if (r.enabled != ver) r.enabled = ver;
            if (_frame != Time.frameCount)
            {
                _frame = Time.frameCount;
                foreach (var b in _b) b.enlace = Mathf.Max(0f, b.enlace - Time.deltaTime / 0.3f);
            }
            if (!ver) return;
            Restaurar();
            // El tronco va debajo de la cabeza y gira con el jugador, pero no se inclina al mirar arriba o abajo
            Quaternion giro = Quaternion.Euler(0f, _cuerpo.eulerAngles.y, 0f);
            transform.SetPositionAndRotation(_cabeza.position - giro * new Vector3(0f, AlturaOjos, 0f), giro);
            foreach (var b in _b)
                if (b.activo) Doblar(b);
                else b.hombro.localScale = Vector3.zero; // el otro brazo no se dibuja
        }

        static float Suave(float x) { x = Mathf.Clamp01(x); return x * x * (3f - 2f * x); }

        static int Tramo(Clave[] c, float t)
        {
            int i = 0;
            while (i < c.Length - 2 && t >= c[i + 1].t) i++;
            return i;
        }

        void Dedos(Brazo b)
        {
            for (int i = 0; i < b.dedos.Length; i++)
            {
                float t = b.t - Retraso[b.grupo[i]];
                int k = Tramo(b.claves, t);
                Clave a = b.claves[k], c = b.claves[k + 1];
                b.dedos[i].localRotation = Quaternion.Slerp(b.posturas[(int)a.postura][i], b.posturas[(int)c.postura][i], Suave((t - a.t) / (c.t - a.t)));
            }
        }

        /// <summary>Sitio y giro de la muñeca en una clave, en el mundo y ahora mismo.</summary>
        void Clavada(Brazo b, in Clave c, Vector3 contactoLocal, out Vector3 pos, out Quaternion rot)
        {
            var espejo = new Vector3(b.lado, 1f, 1f);
            Quaternion ejes = c.enObjeto ? b.objRot : transform.rotation;
            rot = Quaternion.LookRotation(ejes * Vector3.Scale(c.dedos, espejo), ejes * Vector3.Scale(c.palma, espejo)) * Quaternion.Inverse(b.marcoMano);
            Vector3 p = ejes * Vector3.Scale(c.pos, espejo);
            pos = c.enObjeto ? b.objPos + p - rot * contactoLocal : _cabeza.position + p;
        }

        static Vector4 V4(Quaternion q) => new Vector4(q.x, q.y, q.z, q.w);

        /// <summary>Curva de Hermite que pasa por las claves, con la velocidad de cada una sacada de sus vecinas.</summary>
        void Muneca(Brazo b, Vector3 contactoLocal, out Vector3 pos, out Quaternion rot)
        {
            var c = b.claves;
            int k = Tramo(c, b.t), n = c.Length;
            System.Span<Vector3> p = stackalloc Vector3[4];
            System.Span<Vector4> q = stackalloc Vector4[4];
            System.Span<float> t = stackalloc float[4];
            for (int j = 0; j < 4; j++)
            {
                int i = Mathf.Clamp(k - 1 + j, 0, n - 1);
                Clavada(b, c[i], contactoLocal, out p[j], out var r);
                q[j] = V4(r);
                t[j] = c[i].t;
                if (j > 0 && Vector4.Dot(q[j], q[j - 1]) < 0f) q[j] = -q[j];
            }
            float h = t[2] - t[1], u = Mathf.Clamp01((b.t - t[1]) / h);
            bool quieta1 = k == 0 || c[k].parada, quieta2 = k + 2 >= n || c[k + 1].parada;
            Vector3 v1 = quieta1 ? Vector3.zero : Velocidad(p[0], p[1], p[2], t[1] - t[0], h);
            Vector3 v2 = quieta2 ? Vector3.zero : Velocidad(p[1], p[2], p[3], h, t[3] - t[2]);
            Vector4 w1 = quieta1 ? Vector4.zero : (q[2] - q[0]) / (t[2] - t[0]);
            Vector4 w2 = quieta2 ? Vector4.zero : (q[3] - q[1]) / (t[3] - t[1]);
            float u2 = u * u, u3 = u2 * u, a0 = 2f * u3 - 3f * u2 + 1f, a1 = -2f * u3 + 3f * u2, b0 = (u3 - 2f * u2 + u) * h, b1 = (u3 - u2) * h;
            pos = p[1] * a0 + p[2] * a1 + v1 * b0 + v2 * b1;
            Vector4 m = (q[1] * a0 + q[2] * a1 + w1 * b0 + w2 * b1).normalized;
            rot = new Quaternion(m.x, m.y, m.z, m.w);
        }

        /// <summary>Velocidad al pasar por b: entre la de llegada y la de salida, sin pasarse de la más lenta (así no rebota al frenar).</summary>
        static Vector3 Velocidad(Vector3 a, Vector3 b, Vector3 c, float h1, float h2)
        {
            Vector3 d1 = (b - a) / h1, d2 = (c - b) / h2;
            Vector3 v = (d1 * h2 + d2 * h1) / (h1 + h2);
            return Vector3.ClampMagnitude(v, 2f * Mathf.Min(d1.magnitude, d2.magnitude));
        }

        /// <summary>
        /// Gira el codo alrededor de la línea hombro-muñeca para que la muñeca quede lo menos doblada posible, sin alejarlo
        /// mucho de su sitio. Es una media ponderada de varios ángulos, no el mejor de ellos, para que nunca dé saltos.
        /// </summary>
        static Vector3 Codo(Brazo b, Vector3 s, Vector3 dir, float x, float y, Vector3 fin, Quaternion giro, Vector3 polo)
        {
            Vector3 recto = giro * b.manoAnte; // hacia dónde debería ir el antebrazo para no doblar la muñeca
            float suma = 0f, media = 0f;
            for (int a = -30; a <= 80; a += 10)
            {
                Vector3 p = Quaternion.AngleAxis(a * -b.lado, dir) * polo; // + = hacia fuera
                float dobla = Vector3.Angle(fin - (s + dir * x + p * y), recto) / 16f, lejos = a / 42f;
                float w = Mathf.Exp(-(dobla * dobla + lejos * lejos));
                suma += w;
                media += w * a;
            }
            return suma > 1e-9f ? Quaternion.AngleAxis(media / suma * -b.lado, dir) * polo : polo;
        }

        void Doblar(Brazo b)
        {
            Dedos(b);
            float enlace = 0f;
            if (b.enlace > 0f)
            {
                enlace = Suave(b.enlace);
                for (int i = 0; i < b.dedos.Length; i++) b.dedos[i].localRotation = Quaternion.Slerp(b.dedos[i].localRotation, b.enlaceDedos[i], enlace);
            }
            Vector3 toca = b.toque == Toque.PuntaIndice ? b.mano.InverseTransformPoint(b.punta.position) : b.palmaLocal;
            Muneca(b, Vector3.Scale(toca, b.mano.lossyScale), out var muneca, out var giro);

            // Pulso: un temblor casi imperceptible para que nunca esté clavada (salvo cuando toca algo)
            int k = Tramo(b.claves, b.t);
            float suelto = (b.claves[k].enObjeto ? 0f : 0.5f) + (b.claves[k + 1].enObjeto ? 0f : 0.5f);
            float n = Time.time * 1.3f + b.lado * 10f;
            muneca += new Vector3(Mathf.PerlinNoise(n, 0f) - 0.5f, Mathf.PerlinNoise(n, 5f) - 0.5f, Mathf.PerlinNoise(n, 9f) - 0.5f) * (0.008f * suelto);
            if (b.lado > 0f) muneca += transform.rotation * Balanceo * suelto;
            if (enlace > 0f)
            {
                muneca = Vector3.Lerp(muneca, _cabeza.position + transform.rotation * b.enlacePos, enlace);
                giro = Quaternion.Slerp(giro, transform.rotation * b.enlaceRot, enlace);
            }

            // El brazo nunca llega a estirarse del todo: en el último tramo el hombro se va adelantando
            Quaternion cuerpo = transform.rotation;
            Vector3 s = b.sup.position, hacia = muneca - s, dir = hacia.normalized;
            float total = b.largoSup + b.largoAnte, blando = total * 0.84f, tope = total * 0.985f, d = hacia.magnitude;
            float dobla = d <= blando ? d : blando + (tope - blando) * (1f - Mathf.Exp(-(d - blando) / (tope - blando)));
            if (d > dobla) { b.hombro.position += dir * Mathf.Min(d - dobla, EstirarHombro); s = b.sup.position; }
            d = Mathf.Clamp((muneca - s).magnitude, Mathf.Abs(b.largoSup - b.largoAnte) * 1.02f + 0.001f, total * 0.995f);
            dir = (muneca - s).normalized;

            // Codo: hacia abajo; cuanto más cerca está la mano de la cara, más se abre hacia fuera
            float cerca = Mathf.InverseLerp(0.5f, 0.25f, d);
            Vector3 polo = Vector3.ProjectOnPlane(cuerpo * new Vector3(Mathf.Lerp(0.35f, 0.75f, cerca) * b.lado, -1f, -0.25f), dir).normalized;
            float x = (d * d + b.largoSup * b.largoSup - b.largoAnte * b.largoAnte) / (2f * d);
            float y = Mathf.Sqrt(Mathf.Max(0f, b.largoSup * b.largoSup - x * x));
            Vector3 fin = s + dir * d;
            if (b.codoLibre) polo = Codo(b, s, dir, x, y, fin, giro, polo);
            Vector3 codo = s + dir * x + polo * y;
            Vector3 eje = Vector3.Cross(codo - s, fin - codo);
            b.sup.rotation = Quaternion.LookRotation(codo - s, eje) * b.marcoSup;
            b.ante.rotation = Quaternion.LookRotation(fin - codo, eje) * b.marcoAnte;

            // El giro de la mano sobre el eje del antebrazo se reparte: nada en el codo, la mitad a medio camino, todo en la muñeca
            Vector3 largo = (fin - codo).normalized;
            Quaternion extra = giro * Quaternion.Inverse(b.ante.rotation * b.anteAMano);
            float torsion = Mathf.DeltaAngle(0f, 2f * Mathf.Atan2(Vector3.Dot(new Vector3(extra.x, extra.y, extra.z), largo), extra.w) * Mathf.Rad2Deg);
            b.ante.rotation = Quaternion.AngleAxis(torsion * 0.15f, largo) * b.ante.rotation;
            b.torsion1.rotation = Quaternion.AngleAxis(torsion * 0.4f, largo) * b.torsion1.rotation;
            b.torsion2.rotation = Quaternion.AngleAxis(torsion * 0.85f, largo) * b.torsion2.rotation;
            b.mano.rotation = giro;
        }
    }
}
