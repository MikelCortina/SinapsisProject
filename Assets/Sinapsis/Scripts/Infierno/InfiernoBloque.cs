using UnityEngine;

namespace Sinapsis
{
    /// <summary>En qué cara de la celda se puede poner un bloque.</summary>
    public enum InfiernoCara { Fachada = 0, Cubierta = 1, Vientre = 2 }

    /// <summary>Formas que se construyen por código (si el bloque no tiene modelo propio).</summary>
    public enum InfiernoForma
    {
        Liso = 0,
        // Fachadas
        Ventanas = 10, Nicho = 11, Aletas = 12, Cornisa = 13, Tuberias = 14,
        Contrafuerte = 15, Rendija = 16, Cajas = 17, Escalera = 18,
        // Cubiertas
        Casetones = 30, Caseta = 31, Chimeneas = 32, Mastil = 33,
        // Vientres (la cara de abajo)
        Cables = 50, Pilotes = 51, Escalones = 52,
    }

    /// <summary>
    /// Un bloque del infierno: la pieza que viste UNA cara de una celda (20 x 20 m por defecto).
    /// Puede ser una forma por código o un modelo vuestro.
    ///
    /// Modelo propio: centrado en el origen, con la pared en Z = 0 y los salientes hacia +Z (en Unity),
    /// y de <see cref="modelSize"/> metros de ancho y alto. Los bordes tienen que llegar al límite de la celda
    /// para que no queden huecos con los bloques vecinos. En cubiertas y vientres, +Z es "hacia fuera" (arriba o abajo).
    /// </summary>
    [CreateAssetMenu(menuName = "Sinapsis/Infierno/Bloque", fileName = "Bloque")]
    public class InfiernoBloque : ScriptableObject
    {
        public InfiernoCara face = InfiernoCara.Fachada;
        [Tooltip("Forma por código. Se ignora si hay un modelo.")]
        public InfiernoForma shape = InfiernoForma.Liso;

        [Header("Modelo propio (opcional)")]
        [Tooltip("FBX o prefab que sustituye a la forma por código. Necesita Read/Write activado en la importación.")]
        public GameObject model;
        [Tooltip("Ancho (m) con el que está hecho el modelo. Se escala solo al tamaño de la celda.")]
        [Min(0.01f)] public float modelSize = 20f;
        [Tooltip("El modelo sobresale más de media celda: no se pone cerca de la ruta de la cápsula.")]
        public bool longModel = false;
    }
}
