using System;
using UnityEngine;

namespace Sinapsis
{
    /// <summary>Tipos de masa que sabe montar el generador.</summary>
    public enum InfiernoArquetipo
    {
        Torre = 0, Monolito = 1, Muro = 2, Losas = 3, Pila = 4, Marco = 5, Pozo = 6, Zigurat = 7,
        /// <summary>Sube y baja sin fin. No se elige por peso: depende de "Infinite Chance" del generador.</summary>
        ColumnaInfinita = 8,
    }

    /// <summary>
    /// Cómo moldea una mente su zona del infierno. El mundo se reparte en regiones y cada región pertenece
    /// a una psique, que decide qué estructuras salen, sus proporciones, qué bloques llevan y cuánto se repiten.
    /// </summary>
    [CreateAssetMenu(menuName = "Sinapsis/Infierno/Psique", fileName = "Psique")]
    public class InfiernoPsique : ScriptableObject
    {
        [Serializable] public struct ArchetypeWeight { public InfiernoArquetipo archetype; [Min(0f)] public float weight; }
        [Serializable] public struct BlockWeight { public InfiernoBloque block; [Min(0f)] public float weight; }

        [Tooltip("Etiqueta clínica, p. ej. «Sujeto 04 - Ansiedad leve».")]
        public string label = "Sin señal";
        [Tooltip("Código corto que encabeza el identificador de sus estructuras (S04-7F3A).")]
        public string code = "S00";
        [Tooltip("Frecuencia con la que aparecen regiones de esta psique.")]
        [Min(0f)] public float regionWeight = 1f;

        [Header("Masa")]
        [Tooltip("Multiplica la densidad de estructuras del generador.")]
        [Range(0f, 3f)] public float density = 1f;
        [Range(0.4f, 1.8f)] public float widthScale = 1f;
        [Range(0.3f, 1.2f)] public float heightScale = 1f;
        public ArchetypeWeight[] archetypes = new ArchetypeWeight[0];

        [Header("Carácter")]
        [Tooltip("1 = el mismo bloque se repite sin descanso; 0 = cada celda es distinta.")]
        [Range(0f, 1f)] public float repetition = 0.85f;
        [Tooltip("Cuánto le falta a la masa: 0 = intacta, 1 = muy comida.")]
        [Range(0f, 1f)] public float decay = 0.15f;
        [Tooltip("Probabilidad de puente con la estructura vecina.")]
        [Range(0f, 1f)] public float bridgeChance = 0.3f;
        [Tooltip("Probabilidad de cables tendidos hasta la estructura vecina.")]
        [Range(0f, 1f)] public float cableChance = 0.3f;

        [Header("Bloques")]
        public BlockWeight[] blocks = new BlockWeight[0];
    }
}
