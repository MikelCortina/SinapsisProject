using System.Collections.Generic;
using UnityEngine;

namespace Sinapsis
{
    /// <summary>
    /// Zona de la escena con su propio ambiente. Dentro, el ambiente es el del perfil; en la franja
    /// de transición (Blend Distance) se mezcla suavemente con lo que haya fuera.
    /// Las zonas de mayor prioridad se aplican encima de las de menor.
    /// </summary>
    [ExecuteAlways]
    public class AmbientZone : MonoBehaviour
    {
        public enum ZoneShape { Box, Sphere }

        public AmbientProfile profile;
        public ZoneShape shape = ZoneShape.Box;
        [Tooltip("Tamaño de la caja (m), multiplicado por la escala del objeto.")]
        public Vector3 size = new Vector3(200f, 200f, 200f);
        [Tooltip("Radio de la esfera (m), multiplicado por la mayor escala del objeto.")]
        [Min(0f)] public float radius = 100f;
        [Tooltip("Distancia (m) fuera de la zona a lo largo de la cual el ambiente pasa del exterior al de la zona.")]
        [Min(0f)] public float blendDistance = 80f;
        [Tooltip("Las zonas con más prioridad se mezclan encima de las de menos.")]
        public float priority = 0f;
        [Range(0f, 1f)] public float weight = 1f;

        static readonly List<AmbientZone> s_Zones = new List<AmbientZone>();
        public static IReadOnlyList<AmbientZone> All => s_Zones;

        void OnEnable() { if (!s_Zones.Contains(this)) s_Zones.Add(this); }
        void OnDisable() => s_Zones.Remove(this);

        /// <summary>Distancia (m) desde el punto al borde de la zona; 0 dentro.</summary>
        public float DistanceOutside(Vector3 worldPoint)
        {
            if (shape == ZoneShape.Sphere)
            {
                Vector3 s = transform.lossyScale;
                float r = radius * Mathf.Max(Mathf.Abs(s.x), Mathf.Abs(s.y), Mathf.Abs(s.z));
                return Mathf.Max(0f, Vector3.Distance(worldPoint, transform.position) - r);
            }

            // Caja orientada: se mide en espacio local sin escala para que la distancia sea en metros.
            Vector3 half = Vector3.Scale(size, Abs(transform.lossyScale)) * 0.5f;
            Vector3 local = Quaternion.Inverse(transform.rotation) * (worldPoint - transform.position);
            Vector3 q = Abs(local) - half;
            return Vector3.Max(q, Vector3.zero).magnitude;
        }

        /// <summary>Peso de la zona en ese punto (0..1), con transición suave.</summary>
        public float WeightAt(Vector3 worldPoint)
        {
            if (profile == null || weight <= 0f) return 0f;
            float d = DistanceOutside(worldPoint);
            float w = blendDistance > 0f ? 1f - Mathf.Clamp01(d / blendDistance) : (d <= 0f ? 1f : 0f);
            w = w * w * (3f - 2f * w);
            return w * weight;
        }

        static Vector3 Abs(Vector3 v) => new Vector3(Mathf.Abs(v.x), Mathf.Abs(v.y), Mathf.Abs(v.z));

        void OnDrawGizmos() => DrawGizmo(0.35f);
        void OnDrawGizmosSelected() => DrawGizmo(1f);

        void DrawGizmo(float alpha)
        {
            Gizmos.color = new Color(0.85f, 0.85f, 0.85f, alpha);
            if (shape == ZoneShape.Sphere)
            {
                Vector3 s = transform.lossyScale;
                float r = radius * Mathf.Max(Mathf.Abs(s.x), Mathf.Abs(s.y), Mathf.Abs(s.z));
                Gizmos.DrawWireSphere(transform.position, r);
                if (blendDistance > 0f)
                {
                    Gizmos.color = new Color(0.85f, 0.85f, 0.85f, alpha * 0.35f);
                    Gizmos.DrawWireSphere(transform.position, r + blendDistance);
                }
                return;
            }

            Gizmos.matrix = Matrix4x4.TRS(transform.position, transform.rotation, Vector3.one);
            Vector3 box = Vector3.Scale(size, Abs(transform.lossyScale));
            Gizmos.DrawWireCube(Vector3.zero, box);
            if (blendDistance > 0f)
            {
                Gizmos.color = new Color(0.85f, 0.85f, 0.85f, alpha * 0.35f);
                Gizmos.DrawWireCube(Vector3.zero, box + Vector3.one * (blendDistance * 2f));
            }
            Gizmos.matrix = Matrix4x4.identity;
        }
    }
}
