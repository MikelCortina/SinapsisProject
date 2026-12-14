using System;
using Unity.Mathematics;
using UnityEngine;

namespace Sinapsis
{
    /// <summary>
    /// Lleva la cápsula por el infierno en línea recta hasta unas coordenadas, despacio y sin tirones.
    /// La cápsula no se mueve en la escena: es el infierno el que pasa a su alrededor, así el interior,
    /// el jugador y las luces horneadas se quedan quietos. El mapa analógico solo tiene que llamar a <see cref="GoTo"/>.
    /// </summary>
    [RequireComponent(typeof(InfiernoGenerador))]
    public class InfiernoViaje : MonoBehaviour
    {
        [Tooltip("Velocidad de crucero (m/s).")]
        [Min(0.1f)] public float speed = 25f;
        [Tooltip("Aceleración y frenada (m/s²).")]
        [Min(0.01f)] public float acceleration = 2f;
        [Tooltip("Coordenadas para probar en Play (botón Viajar al destino).")]
        public Vector3 destination = new Vector3(0f, 0f, 5000f);

        public bool Travelling { get; private set; }
        public float CurrentSpeed { get; private set; }
        /// <summary>Metros que faltan.</summary>
        public double Remaining => Travelling ? math.distance(Hell.Position, _target) : 0.0;
        public event Action Arrived;

        InfiernoGenerador _hell;
        InfiernoGenerador Hell => _hell != null ? _hell : _hell = GetComponent<InfiernoGenerador>();
        double3 _target;

        /// <summary>Pone rumbo a unas coordenadas del infierno. Lo que haya en medio se abre para dejar paso.</summary>
        public void GoTo(double3 coordinates)
        {
            _target = coordinates;
            Hell.SetRoute(Hell.Position, coordinates);
            Travelling = true;
        }

        /// <summary>Corta los motores: la cápsula se queda donde esté.</summary>
        public void Stop() { Travelling = false; CurrentSpeed = 0f; }

        void Update()
        {
            if (!Travelling) return;
            double3 to = _target - Hell.Position;
            float dist = (float)math.length(to);
            // Nunca más rápido de lo que permite frenar a tiempo.
            float limit = Mathf.Min(speed, Mathf.Sqrt(2f * acceleration * dist) + 0.05f);
            CurrentSpeed = Mathf.Min(limit, CurrentSpeed + acceleration * Time.deltaTime);
            float step = CurrentSpeed * Time.deltaTime;
            if (step >= dist)
            {
                Hell.Position = _target;
                Stop();
                Arrived?.Invoke();
            }
            else Hell.Position += to / dist * step;
        }
    }
}
