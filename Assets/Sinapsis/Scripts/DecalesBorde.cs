using System;
using System.Runtime.InteropServices;
using UnityEngine;
using UnityEngine.Rendering;

namespace Sinapsis
{
    /// <summary>
    /// Tiras de decal pegadas a los bordes de una malla (Sinapsis > Decales de bordes).
    /// Guarda los bordes elegidos y la geometría ya calculada, y monta la malla al activarse: así no hay archivos sueltos,
    /// funciona en prefabs y al duplicar, y en el juego no hace falta leer la malla original.
    /// Los vértices están en el espacio local del objeto original, del que este es hijo.
    /// </summary>
    [ExecuteAlways, DisallowMultipleComponent, RequireComponent(typeof(MeshFilter), typeof(MeshRenderer))]
    public class DecalesBorde : MonoBehaviour
    {
        [Serializable] public struct Segmento { public Vector3 a, b; }

        [StructLayout(LayoutKind.Sequential)]
        public struct Vertice { public Vector3 pos, normalBorde, normalCara; public Vector2 uv; }

        [Tooltip("Objeto al que pertenecen los bordes")] public MeshFilter origen;
        [Tooltip("Metros que ocupa el decal en cada cara, a cada lado del borde"), Range(0.002f, 0.5f)] public float ancho = 0.05f;
        [Tooltip("Estrecha la tira en las caras pequeñas para que no se las coma enteras")] public bool adaptar = true;
        [Tooltip("Estira (más de 1) o aprieta (menos de 1) la textura a lo largo del borde"), Range(0.25f, 4f)] public float largo = 1f;
        [HideInInspector] public Segmento[] bordes = Array.Empty<Segmento>();
        [SerializeField, HideInInspector] byte[] verticesGuardados = Array.Empty<byte>();
        [SerializeField, HideInInspector] int[] indices = Array.Empty<int>();

        Mesh malla;

        public int Triangulos => indices.Length / 3;

        void OnEnable() => Montar();

        void OnDestroy()
        {
            if (malla == null) return;
            if (Application.isPlaying) Destroy(malla); else DestroyImmediate(malla);
        }

        public void Guardar(Vertice[] v, int[] i)
        {
            verticesGuardados = MemoryMarshal.AsBytes(v.AsSpan()).ToArray();
            indices = i;
            Montar();
        }

        /// <summary>Rehace la malla visible con la geometría guardada.</summary>
        public void Montar()
        {
            if (malla == null) malla = new Mesh { name = "Decales de borde", hideFlags = HideFlags.HideAndDontSave };
            malla.Clear();
            int n = verticesGuardados.Length / Marshal.SizeOf<Vertice>();
            if (n > 0)
            {
                malla.SetVertexBufferParams(n,
                    new VertexAttributeDescriptor(VertexAttribute.Position),
                    new VertexAttributeDescriptor(VertexAttribute.Normal),
                    new VertexAttributeDescriptor(VertexAttribute.TexCoord0, VertexAttributeFormat.Float32, 3, 0),
                    new VertexAttributeDescriptor(VertexAttribute.TexCoord1, VertexAttributeFormat.Float32, 2, 0));
                malla.SetVertexBufferData(verticesGuardados, 0, 0, verticesGuardados.Length);
                malla.indexFormat = n > 65535 ? IndexFormat.UInt32 : IndexFormat.UInt16;
                malla.SetTriangles(indices, 0, true);
            }
            GetComponent<MeshFilter>().sharedMesh = malla;
        }
    }
}
