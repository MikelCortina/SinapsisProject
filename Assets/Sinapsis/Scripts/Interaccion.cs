using System.Collections.Generic;
using UnityEngine;

namespace Sinapsis
{
    /// <summary>Algo de la cabina que se usa con E (visor, volante...).</summary>
    public interface IInteractuable
    {
        /// <summary>Cuánto lo está mirando el jugador (menos = mejor). Infinito = no se puede usar ahora.</summary>
        float FocusScore();
    }

    /// <summary>
    /// Decide qué objeto tiene el foco cuando hay varios a mano (el que más miras) y que una misma
    /// pulsación de E solo la use uno.
    /// </summary>
    public static class Interaccion
    {
        static readonly List<IInteractuable> s_All = new List<IInteractuable>();
        static int s_FocusFrame = -1;
        static IInteractuable s_Focus;
        static int s_UsedFrame = -1;

        /// <summary>El jugador lleva algo en las manos: no puede usar lo que las necesite (visor, palancas...).</summary>
        public static bool ManosLlenas { get; set; }

        public static void Add(IInteractuable i) { if (!s_All.Contains(i)) s_All.Add(i); }
        public static void Remove(IInteractuable i) => s_All.Remove(i);

        /// <summary>El interactuable con mejor puntuación en este frame (o null).</summary>
        public static IInteractuable Focus
        {
            get
            {
                if (s_FocusFrame == Time.frameCount) return s_Focus;
                s_FocusFrame = Time.frameCount;
                s_Focus = null;
                float best = float.PositiveInfinity;
                foreach (var i in s_All)
                {
                    float s = i.FocusScore();
                    if (s < best) { best = s; s_Focus = i; }
                }
                return s_Focus;
            }
        }

        /// <summary>Reclama la pulsación de este frame. Devuelve false si otro ya la ha usado.</summary>
        public static bool TryUse()
        {
            if (s_UsedFrame == Time.frameCount) return false;
            s_UsedFrame = Time.frameCount;
            return true;
        }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        static void Reset() { s_All.Clear(); s_Focus = null; s_FocusFrame = s_UsedFrame = -1; ManosLlenas = false; }
    }
}
