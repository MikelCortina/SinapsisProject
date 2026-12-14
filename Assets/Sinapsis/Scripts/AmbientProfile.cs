using System;
using UnityEngine;

namespace Sinapsis
{
    /// <summary>
    /// Todos los valores de ambiente que se pueden mezclar entre zonas: cielo, niebla, siluetas
    /// y luz del horizonte. Solo grises (floats), así que ninguna mezcla puede producir color.
    /// </summary>
    [Serializable]
    public struct AmbientSettings
    {
        [Header("Cielo")]
        [Range(0f, 1f)] public float horizon;
        [Range(0f, 0.5f)] public float zenith;
        [Range(0f, 0.5f)] public float nadir;
        [Range(0.002f, 0.3f)] public float coreWidth;
        [Range(0f, 1f)] public float haloAmount;
        [Range(0.01f, 2f)] public float haloUp;
        [Range(0.01f, 2f)] public float haloDown;
        [Range(-0.5f, 0.5f)] public float horizonOffset;
        [Range(0f, 1f)] public float noiseAmount;
        [Range(0.2f, 10f)] public float noiseScale;
        [Range(0f, 0.2f)] public float noiseSpeed;
        [Range(1f, 8f)] public float noiseStretch;
        [Range(0f, 4f)] public float exposure;
        [Tooltip("Grano / anti-bandas.")]
        [Range(0f, 6f)] public float dither;

        [Header("Niebla")]
        [Tooltip("Modos Exponential / ExponentialSquared (el modo se elige en Entorno Niebla Gris).")]
        [Range(0f, 0.3f)] public float fogDensity;
        [Tooltip("Modo Linear: distancia (m) donde empieza la niebla.")]
        [Min(0f)] public float fogStart;
        [Tooltip("Modo Linear: distancia (m) donde ya es total.")]
        [Min(0f)] public float fogEnd;
        [Range(0f, 1f)] public float fogMaxOpacity;
        [Tooltip("Gris de la niebla en modo GrisPlano y del fondo si no hay cielo degradado.")]
        [Range(0f, 1f)] public float fogGray;

        [Header("Siluetas")]
        [Range(0f, 1f)] public float silhouetteAmount;
        [Range(0f, 2f)] public float silhouetteTone;
        [Range(0f, 0.5f)] public float silhouetteLift;
        [Min(0f)] public float silhouetteStart;
        [Min(0f)] public float silhouetteEnd;

        [Header("Luz del horizonte tras las estructuras")]
        [Range(0f, 1f)] public float haloInFront;
        [Range(1f, 32f)] public float glowOcclusion;

        [Header("Deslumbramiento")]
        [Tooltip("Cuánto se come la luz del horizonte a las estructuras lejanas. 0 = nada, 1 = las disuelve en el cielo; por encima de 1 se las come antes y la luz brilla más que el cielo (más Bloom).")]
        [Range(0f, 4f)] public float glareAmount;
        [Tooltip("Cuánto se extiende el deslumbramiento por encima y por debajo de la franja.")]
        [Range(0.005f, 1f)] public float glareWidth;
        [Tooltip("Distancia (m) a partir de la cual la luz empieza a comerse las estructuras.")]
        [Min(0f)] public float glareStart;
        [Tooltip("Distancia (m) a la que el deslumbramiento es completo.")]
        [Min(0f)] public float glareEnd;

        [Header("Ambiente")]
        [Range(0f, 1f)] public float ambientGray;

        /// <summary>Vacío: negro con una franja fina de luz en el horizonte.</summary>
        public static AmbientSettings Void => new AmbientSettings
        {
            horizon = 0.7f, zenith = 0.03f, nadir = 0.005f,
            coreWidth = 0.035f, haloAmount = 0.45f, haloUp = 0.30f, haloDown = 0.12f, horizonOffset = 0f,
            noiseAmount = 0.35f, noiseScale = 1.6f, noiseSpeed = 0.008f, noiseStretch = 3f,
            exposure = 1f, dither = 2f,
            fogDensity = 0.02f, fogStart = 60f, fogEnd = 300f, fogMaxOpacity = 1f, fogGray = 0.55f,
            silhouetteAmount = 1f, silhouetteTone = 0.3f, silhouetteLift = 0f, silhouetteStart = 40f, silhouetteEnd = 200f,
            haloInFront = 0.25f, glowOcclusion = 8f,
            glareAmount = 0.7f, glareWidth = 0.06f, glareStart = 300f, glareEnd = 1500f,
            ambientGray = 0.45f,
        };

        /// <summary>Niebla luminosa: la franja es el núcleo de una niebla clara de la que surgen las estructuras.</summary>
        public static AmbientSettings LuminousFog => new AmbientSettings
        {
            horizon = 0.85f, zenith = 0.18f, nadir = 0.12f,
            coreWidth = 0.02f, haloAmount = 0.7f, haloUp = 0.8f, haloDown = 0.5f, horizonOffset = 0f,
            noiseAmount = 0.25f, noiseScale = 1.6f, noiseSpeed = 0.008f, noiseStretch = 3f,
            exposure = 1f, dither = 2f,
            fogDensity = 0.012f, fogStart = 10f, fogEnd = 200f, fogMaxOpacity = 1f, fogGray = 0.6f,
            silhouetteAmount = 0.6f, silhouetteTone = 0.7f, silhouetteLift = 0.02f, silhouetteStart = 10f, silhouetteEnd = 120f,
            haloInFront = 0.7f, glowOcclusion = 4f,
            glareAmount = 0.5f, glareWidth = 0.15f, glareStart = 150f, glareEnd = 800f,
            ambientGray = 0.5f,
        };

        public static AmbientSettings Lerp(in AmbientSettings a, in AmbientSettings b, float t)
        {
            t = Mathf.Clamp01(t);
            float L(float x, float y) => x + (y - x) * t;
            return new AmbientSettings
            {
                horizon = L(a.horizon, b.horizon), zenith = L(a.zenith, b.zenith), nadir = L(a.nadir, b.nadir),
                coreWidth = L(a.coreWidth, b.coreWidth), haloAmount = L(a.haloAmount, b.haloAmount),
                haloUp = L(a.haloUp, b.haloUp), haloDown = L(a.haloDown, b.haloDown), horizonOffset = L(a.horizonOffset, b.horizonOffset),
                noiseAmount = L(a.noiseAmount, b.noiseAmount), noiseScale = L(a.noiseScale, b.noiseScale),
                noiseSpeed = L(a.noiseSpeed, b.noiseSpeed), noiseStretch = L(a.noiseStretch, b.noiseStretch),
                exposure = L(a.exposure, b.exposure), dither = L(a.dither, b.dither),
                fogDensity = L(a.fogDensity, b.fogDensity), fogStart = L(a.fogStart, b.fogStart), fogEnd = L(a.fogEnd, b.fogEnd),
                fogMaxOpacity = L(a.fogMaxOpacity, b.fogMaxOpacity), fogGray = L(a.fogGray, b.fogGray),
                silhouetteAmount = L(a.silhouetteAmount, b.silhouetteAmount), silhouetteTone = L(a.silhouetteTone, b.silhouetteTone),
                silhouetteLift = L(a.silhouetteLift, b.silhouetteLift), silhouetteStart = L(a.silhouetteStart, b.silhouetteStart),
                silhouetteEnd = L(a.silhouetteEnd, b.silhouetteEnd),
                haloInFront = L(a.haloInFront, b.haloInFront), glowOcclusion = L(a.glowOcclusion, b.glowOcclusion),
                glareAmount = L(a.glareAmount, b.glareAmount), glareWidth = L(a.glareWidth, b.glareWidth),
                glareStart = L(a.glareStart, b.glareStart), glareEnd = L(a.glareEnd, b.glareEnd),
                ambientGray = L(a.ambientGray, b.ambientGray),
            };
        }
    }

    /// <summary>Un ambiente guardado como asset (p. ej. "Vacío", "Niebla luminosa"). Se usa como base o en zonas.</summary>
    [CreateAssetMenu(menuName = "Sinapsis/Perfil de ambiente", fileName = "Ambiente")]
    public class AmbientProfile : ScriptableObject
    {
        public AmbientSettings settings = AmbientSettings.Void;

        [ContextMenu("Restablecer a Vacío")]
        void ResetToVoid() => settings = AmbientSettings.Void;

        [ContextMenu("Restablecer a Niebla luminosa")]
        void ResetToLuminousFog() => settings = AmbientSettings.LuminousFog;
    }
}
