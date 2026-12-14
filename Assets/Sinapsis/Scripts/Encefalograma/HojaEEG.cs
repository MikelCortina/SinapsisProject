using System.Collections.Generic;
using UnityEngine;

namespace Sinapsis
{
    /// <summary>
    /// Encefalograma ya cortado. El papel viene de un rollo y quiere volver a enrollarse: al cortarlo se riza sobre sí mismo
    /// y así se lleva en la mano; al meterlo en el escáner se va desenrollando.
    /// Ejes: origen en el borde que queda por fuera del rizo, X hacia fuera de la hoja, Y a lo alto del papel, Z por detrás de lo impreso.
    /// </summary>
    public class HojaEEG
    {
        public readonly float Largo;
        public readonly PapelEEG Papel;
        public Transform transform => Papel.transform;

        readonly List<List<Vector2>> _trazos;
        readonly float _uFin, _curvaInicial;
        readonly List<PapelEEG.Punto> _curva = new List<PapelEEG.Punto>();
        const float RadioInterior = 0.033f, Separacion = 0.0032f;
        const int Tramos = 110;

        /// <param name="uFin">Posición en el rollo del borde derecho.</param>
        /// <param name="curvaInicial">Curvatura (1/m) que tenía al cortarla.</param>
        public HojaEEG(PapelEEG papel, List<List<Vector2>> trazos, float uFin, float largo, float curvaInicial)
        {
            Papel = papel; _trazos = trazos; _uFin = uFin; Largo = largo; _curvaInicial = curvaInicial;
        }

        /// <summary>Radio del rizo cuando queda esta cantidad de papel por enrollar.</summary>
        public float Radio(float queda) => Mathf.Sqrt(RadioInterior * RadioInterior + Mathf.Max(0f, queda) * Separacion / Mathf.PI);

        /// <param name="desde">Metros que ya no se dibujan por el borde (metidos en el escáner).</param>
        /// <param name="plano">Metros planos desde ahí hasta donde empieza el rizo.</param>
        /// <param name="rizo">0 = como salió de la máquina, 1 = enrollada.</param>
        public void Forma(float desde, float plano, float rizo)
        {
            _curva.Clear();
            float total = Largo - desde;
            if (total <= 0.002f) { Papel.Visible = false; return; }
            float paso = total / Tramos, ang = 0f;
            Vector3 p = Vector3.zero;
            for (int i = 0; i <= Tramos; i++)
            {
                float d = i * paso;
                // La tangente se guarda en el sentido en que crece u (hacia el borde)
                _curva.Add(new PapelEEG.Punto { u = _uFin - desde - d, pos = p, tangente = new Vector3(Mathf.Cos(ang), 0f, Mathf.Sin(ang)) });
                // Se enrolla desde el extremo suelto hacia la mano
                float w = Mathf.Clamp01((rizo * 1.35f - 1f + d / total) / 0.35f);
                float k = Mathf.Lerp(_curvaInicial, 1f / Radio(total - d), w * w * (3f - 2f * w)) * Mathf.Max(1f, rizo);
                if (plano > 0f) k *= Mathf.Clamp01((d - plano) / 0.015f);
                float medio = ang + k * paso * 0.5f;
                p += new Vector3(-Mathf.Cos(medio), 0f, -Mathf.Sin(medio)) * paso;
                ang += k * paso;
            }
            _curva.Reverse(); // de menor a mayor u, como la tira
            Papel.Construir(_curva, _trazos);
        }
    }
}
