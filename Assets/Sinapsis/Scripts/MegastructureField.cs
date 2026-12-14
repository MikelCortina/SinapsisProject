using System.Collections.Generic;
using UnityEngine;

namespace Sinapsis
{
    /// <summary>
    /// Campo de megaestructuras brutalistas PROVISIONALES para juzgar la estética del exterior:
    /// monolitos, torres con aletas, losas flotantes con pilares, conductos anillados, pilas imposibles,
    /// puentes que cruzan sobre el recorrido y cables colgando.
    ///
    /// Se colocan a lo largo de un pasillo en +Z (el recorrido de la cápsula), a izquierda, derecha,
    /// arriba y abajo, dejando libre el centro. No hay suelo: todo sube y baja hasta perderse.
    /// Cada estructura es una sola malla de pocos polígonos (estilo PSX). Misma semilla = mismo resultado.
    /// </summary>
    public class MegastructureField : MonoBehaviour
    {
        [Header("Distribución")]
        public int seed = 1;
        [Tooltip("Longitud del recorrido (m) a lo largo de +Z.")]
        [Min(100f)] public float length = 4000f;
        [Tooltip("Radio (m) alrededor del recorrido que queda siempre libre.")]
        [Min(0f)] public float corridorRadius = 60f;
        [Tooltip("Distancia mínima y máxima (m) de las estructuras al recorrido.")]
        [Min(0f)] public float minDistance = 90f;
        [Min(0f)] public float maxDistance = 900f;
        [Range(0f, 1f), Tooltip("0 = solo a los lados; 1 = también muchas por encima y por debajo.")]
        public float verticalSpread = 0.35f;

        [Header("Cantidades")]
        [Min(0)] public int structureCount = 45;
        [Min(0)] public int bridgeCount = 6;
        [Min(0)] public int backdropCount = 6;
        [Range(0f, 1f), Tooltip("Probabilidad de que una estructura cercana tenga cables colgando.")]
        public float cableChance = 0.5f;

        [Header("Escala")]
        [Tooltip("Multiplica todos los tamaños.")]
        [Min(0.1f)] public float scale = 1f;

        [Header("Materiales (grises)")]
        public Material[] materials;

        System.Random _rng;
        float R(float a, float b) => a + (float)_rng.NextDouble() * (b - a);
        int RI(int a, int bExclusive) => _rng.Next(a, bExclusive);
        bool Chance(float p) => _rng.NextDouble() < p;

        [ContextMenu("Generar")]
        public void Generate()
        {
            Clear();
            _rng = new System.Random(seed);

            for (int i = 0; i < structureCount; i++)
            {
                float z = R(0f, length);
                Vector3 pos = PositionAround(z, minDistance, maxDistance);
                var mb = new MeshBuilder();
                string kind;
                switch (RI(0, 6))
                {
                    case 0: kind = "Monolito"; BuildMonolith(mb); break;
                    case 1: kind = "Torre"; BuildTower(mb); break;
                    case 2: kind = "Losa"; BuildSlab(mb); break;
                    case 3: kind = "Conducto"; BuildConduit(mb); break;
                    case 4: kind = "Pila"; BuildStack(mb); break;
                    default: kind = "Torre"; BuildTower(mb); break;
                }
                if (Vector3.Distance(pos, new Vector3(0, 0, z)) < maxDistance * 0.45f && Chance(cableChance))
                    AddHangingCables(mb, RI(2, 6));
                Spawn($"{kind}_{i:00}", mb, pos, Quaternion.Euler(0f, R(0f, 360f), 0f));
            }

            for (int i = 0; i < bridgeCount; i++)
            {
                float z = R(length * 0.05f, length);
                var mb = new MeshBuilder();
                BuildBridge(mb);
                float y = R(70f, 350f) * scale * (Chance(0.25f) ? -1f : 1f);
                Spawn($"Puente_{i:00}", mb, new Vector3(R(-80f, 80f), y, z), Quaternion.Euler(0f, R(-25f, 25f), R(-4f, 4f)));
            }

            for (int i = 0; i < backdropCount; i++)
            {
                // Masas enormes muy lejos: solo siluetas contra la niebla.
                float z = R(0f, length);
                var mb = new MeshBuilder();
                BuildBackdropWall(mb);
                float side = Chance(0.5f) ? -1f : 1f;
                Spawn($"Fondo_{i:00}", mb, new Vector3(side * R(maxDistance * 1.3f, maxDistance * 2.2f), R(-200f, 200f), z),
                    Quaternion.Euler(0f, R(-30f, 30f), 0f));
            }
        }

        [ContextMenu("Borrar estructuras")]
        public void Clear()
        {
            for (int i = transform.childCount - 1; i >= 0; i--)
            {
                var child = transform.GetChild(i).gameObject;
                var mf = child.GetComponent<MeshFilter>();
                if (mf != null && mf.sharedMesh != null && mf.sharedMesh.name.StartsWith("Sinapsis_")) DestroySafe(mf.sharedMesh);
                DestroySafe(child);
            }
        }

        static void DestroySafe(Object o)
        {
            if (Application.isPlaying) Destroy(o); else DestroyImmediate(o);
        }

        Vector3 PositionAround(float z, float minD, float maxD)
        {
            // Más estructuras a los lados que arriba/abajo, y más lejos que cerca.
            float side = Chance(0.5f) ? 0f : Mathf.PI;
            float angle = side + R(-1f, 1f) * Mathf.Lerp(0.35f, 1.5f, verticalSpread);
            float t = (float)_rng.NextDouble();
            float d = Mathf.Max(Mathf.Lerp(minD, maxD, Mathf.Sqrt(t)), corridorRadius + 20f) * scale;
            return new Vector3(Mathf.Cos(angle) * d, Mathf.Sin(angle) * d, z);
        }

        void Spawn(string name, MeshBuilder mb, Vector3 localPos, Quaternion rot)
        {
            var go = new GameObject(name);
            go.transform.SetParent(transform, false);
            go.transform.localPosition = localPos;
            go.transform.localRotation = rot;
            var mesh = mb.ToMesh("Sinapsis_" + name);
            go.AddComponent<MeshFilter>().sharedMesh = mesh;
            var mr = go.AddComponent<MeshRenderer>();
            if (materials != null && materials.Length > 0)
                mr.sharedMaterial = materials[RI(0, materials.Length)];
            go.isStatic = true;
        }

        // ------------------------------------------------------------ Tipos de estructura (espacio local, m)

        void BuildMonolith(MeshBuilder mb)
        {
            float s = scale;
            Vector3 size = new Vector3(R(20f, 60f), R(500f, 1600f), R(40f, 160f)) * s;
            mb.AddBox(new Vector3(0f, R(-0.4f, 0.2f) * size.y, 0f), size);
            // Una hendidura o un saliente que rompe la forma pura.
            if (Chance(0.6f))
                mb.AddBox(new Vector3(size.x * 0.5f, R(-0.2f, 0.3f) * size.y, 0f), new Vector3(R(4f, 10f) * s, R(30f, 120f) * s, size.z * 0.8f));
        }

        void BuildTower(MeshBuilder mb)
        {
            float s = scale;
            float w = R(40f, 120f) * s, d = R(40f, 120f) * s, h = R(900f, 2200f) * s;
            float baseY = R(-0.6f, -0.2f) * h;
            mb.AddBox(new Vector3(0f, baseY + h * 0.5f, 0f), new Vector3(w, h, d));

            // Aletas verticales: ritmo repetitivo en la silueta.
            int fins = RI(3, 9);
            float finDepth = R(3f, 9f) * s, finWidth = R(2f, 6f) * s;
            for (int i = 0; i < fins; i++)
            {
                float x = Mathf.Lerp(-w * 0.45f, w * 0.45f, fins == 1 ? 0.5f : i / (fins - 1f));
                mb.AddBox(new Vector3(x, baseY + h * 0.5f, d * 0.5f + finDepth * 0.5f), new Vector3(finWidth, h, finDepth));
                if (Chance(0.7f)) mb.AddBox(new Vector3(x, baseY + h * 0.5f, -d * 0.5f - finDepth * 0.5f), new Vector3(finWidth, h, finDepth));
            }

            // Collares / ensanchamientos a alturas al azar.
            int collars = RI(1, 5);
            for (int i = 0; i < collars; i++)
            {
                float cy = baseY + R(0.1f, 0.95f) * h;
                float k = R(1.3f, 2.4f);
                mb.AddBox(new Vector3(0f, cy, 0f), new Vector3(w * k, R(15f, 70f) * s, d * k));
            }
        }

        void BuildSlab(MeshBuilder mb)
        {
            float s = scale;
            Vector3 size = new Vector3(R(200f, 650f), R(15f, 45f), R(80f, 300f)) * s;
            mb.AddBox(Vector3.zero, size);
            int pillars = RI(2, 7);
            for (int i = 0; i < pillars; i++)
            {
                float px = R(-0.45f, 0.45f) * size.x, pz = R(-0.4f, 0.4f) * size.z;
                float ph = R(300f, 1200f) * s;
                if (Chance(0.5f)) mb.AddCylinder(new Vector3(px, -ph * 0.5f, pz), R(5f, 14f) * s, ph, 8);
                else mb.AddBox(new Vector3(px, -ph * 0.5f, pz), new Vector3(R(8f, 20f) * s, ph, R(8f, 20f) * s));
            }
            // A veces otra losa encima, desplazada: nada parece apoyado del todo.
            if (Chance(0.5f))
                mb.AddBox(new Vector3(R(-0.3f, 0.3f) * size.x, R(60f, 200f) * s, R(-0.3f, 0.3f) * size.z),
                    new Vector3(size.x * R(0.4f, 0.8f), size.y, size.z * R(0.5f, 1.2f)));
        }

        void BuildConduit(MeshBuilder mb)
        {
            float s = scale;
            float r = R(15f, 55f) * s, h = R(1200f, 2400f) * s;
            float baseY = R(-0.6f, -0.3f) * h;
            mb.AddCylinder(new Vector3(0f, baseY + h * 0.5f, 0f), r, h, 10);
            float spacing = R(40f, 120f) * s;
            float ringH = R(4f, 12f) * s, ringR = r * R(1.08f, 1.25f);
            for (float y = baseY + spacing; y < baseY + h; y += spacing)
                mb.AddCylinder(new Vector3(0f, y, 0f), ringR, ringH, 10);
        }

        void BuildStack(MeshBuilder mb)
        {
            // Bloques apilados con desplazamientos imposibles.
            float s = scale;
            float y = R(-600f, -200f) * s;
            int blocks = RI(5, 12);
            Vector3 offset = Vector3.zero;
            for (int i = 0; i < blocks; i++)
            {
                Vector3 size = new Vector3(R(40f, 180f), R(40f, 160f), R(40f, 180f)) * s;
                offset += new Vector3(R(-0.6f, 0.6f) * size.x, 0f, R(-0.6f, 0.6f) * size.z);
                mb.AddBox(new Vector3(offset.x, y + size.y * 0.5f, offset.z), size, Quaternion.Euler(0f, R(-8f, 8f), 0f));
                y += size.y;
            }
        }

        void BuildBridge(MeshBuilder mb)
        {
            // Viga enorme que cruza por encima (o por debajo) del recorrido, de lado a lado.
            float s = scale;
            float span = R(900f, 2200f) * s;
            float h = R(18f, 50f) * s, d = R(20f, 60f) * s;
            mb.AddBox(Vector3.zero, new Vector3(span, h, d));
            if (Chance(0.6f)) mb.AddBox(new Vector3(0f, h * 0.5f + 6f * s, 0f), new Vector3(span, 6f * s, d * 0.4f));
            // Cables colgando de la viga.
            int cables = RI(3, 9);
            for (int i = 0; i < cables; i++)
            {
                float x0 = R(-0.45f, 0.45f) * span;
                float x1 = x0 + R(40f, 220f) * s * (Chance(0.5f) ? -1f : 1f);
                AddCatenary(mb, new Vector3(x0, -h * 0.5f, 0f), new Vector3(x1, -h * 0.5f, R(-10f, 10f) * s),
                    R(40f, 200f) * s, R(1.2f, 3f) * s);
            }
            // Y alguno que cae recto hacia el abismo.
            if (Chance(0.6f))
                mb.AddBox(new Vector3(R(-0.4f, 0.4f) * span, -h * 0.5f - 300f * s, 0f), new Vector3(2f * s, 600f * s, 2f * s));
        }

        void BuildBackdropWall(MeshBuilder mb)
        {
            float s = scale;
            Vector3 size = new Vector3(R(80f, 200f), R(2500f, 5000f), R(800f, 2500f)) * s;
            mb.AddBox(Vector3.zero, size);
            int bands = RI(2, 6);
            for (int i = 0; i < bands; i++)
                mb.AddBox(new Vector3(-size.x * 0.5f - 10f * s, R(-0.45f, 0.45f) * size.y, 0f), new Vector3(20f * s, R(20f, 90f) * s, size.z * R(0.6f, 1f)));
        }

        void AddHangingCables(MeshBuilder mb, int count)
        {
            float s = scale;
            for (int i = 0; i < count; i++)
            {
                float y = R(-100f, 300f) * s;
                Vector3 a = new Vector3(R(-60f, 60f) * s, y, R(-60f, 60f) * s);
                Vector3 b = a + new Vector3(R(-250f, 250f) * s, R(-60f, 60f) * s, R(-250f, 250f) * s);
                AddCatenary(mb, a, b, R(30f, 180f) * s, R(1f, 2.5f) * s);
            }
        }

        void AddCatenary(MeshBuilder mb, Vector3 a, Vector3 b, float sag, float thickness)
        {
            const int segments = 14;
            Vector3 prev = a;
            for (int i = 1; i <= segments; i++)
            {
                float t = i / (float)segments;
                Vector3 p = Vector3.Lerp(a, b, t) + Vector3.down * (sag * 4f * t * (1f - t));
                Vector3 dir = p - prev;
                float len = dir.magnitude;
                if (len > 0.001f)
                    mb.AddBox((p + prev) * 0.5f, new Vector3(thickness, thickness, len + thickness * 0.5f), Quaternion.LookRotation(dir));
                prev = p;
            }
        }

        // ------------------------------------------------------------ Malla

        public class MeshBuilder
        {
            readonly List<Vector3> v = new List<Vector3>();
            readonly List<Vector3> n = new List<Vector3>();
            readonly List<int> t = new List<int>();

            void Quad(Vector3 a, Vector3 b, Vector3 c, Vector3 d, Vector3 normal)
            {
                int i = v.Count;
                v.Add(a); v.Add(b); v.Add(c); v.Add(d);
                n.Add(normal); n.Add(normal); n.Add(normal); n.Add(normal);
                t.Add(i); t.Add(i + 1); t.Add(i + 2);
                t.Add(i); t.Add(i + 2); t.Add(i + 3);
            }

            public void AddBox(Vector3 center, Vector3 size) => AddBox(center, size, Quaternion.identity);

            public void AddBox(Vector3 center, Vector3 size, Quaternion rot)
            {
                Vector3 h = size * 0.5f;
                Vector3 P(float x, float y, float z) => center + rot * new Vector3(x * h.x, y * h.y, z * h.z);
                Vector3 N(Vector3 dir) => rot * dir;
                Quad(P(-1, -1, 1), P(1, -1, 1), P(1, 1, 1), P(-1, 1, 1), N(Vector3.forward));
                Quad(P(1, -1, -1), P(-1, -1, -1), P(-1, 1, -1), P(1, 1, -1), N(Vector3.back));
                Quad(P(1, -1, 1), P(1, -1, -1), P(1, 1, -1), P(1, 1, 1), N(Vector3.right));
                Quad(P(-1, -1, -1), P(-1, -1, 1), P(-1, 1, 1), P(-1, 1, -1), N(Vector3.left));
                Quad(P(-1, 1, 1), P(1, 1, 1), P(1, 1, -1), P(-1, 1, -1), N(Vector3.up));
                Quad(P(-1, -1, -1), P(1, -1, -1), P(1, -1, 1), P(-1, -1, 1), N(Vector3.down));
            }

            /// <summary>Cilindro de caras planas (pocos lados, aspecto PSX).</summary>
            public void AddCylinder(Vector3 center, float radius, float height, int sides)
            {
                float hy = height * 0.5f;
                for (int i = 0; i < sides; i++)
                {
                    float a0 = i / (float)sides * Mathf.PI * 2f, a1 = (i + 1) / (float)sides * Mathf.PI * 2f;
                    Vector3 d0 = new Vector3(Mathf.Cos(a0), 0f, Mathf.Sin(a0)), d1 = new Vector3(Mathf.Cos(a1), 0f, Mathf.Sin(a1));
                    Vector3 normal = ((d0 + d1) * 0.5f).normalized;
                    Vector3 b0 = center + d0 * radius + Vector3.down * hy, b1 = center + d1 * radius + Vector3.down * hy;
                    Vector3 t0 = b0 + Vector3.up * height, t1 = b1 + Vector3.up * height;
                    Quad(b1, b0, t0, t1, normal);
                    // Tapas
                    int c = v.Count;
                    v.Add(center + Vector3.up * hy); v.Add(t1); v.Add(t0);
                    n.Add(Vector3.up); n.Add(Vector3.up); n.Add(Vector3.up);
                    t.Add(c); t.Add(c + 1); t.Add(c + 2);
                    c = v.Count;
                    v.Add(center + Vector3.down * hy); v.Add(b0); v.Add(b1);
                    n.Add(Vector3.down); n.Add(Vector3.down); n.Add(Vector3.down);
                    t.Add(c); t.Add(c + 1); t.Add(c + 2);
                }
            }

            public Mesh ToMesh(string name)
            {
                var m = new Mesh { name = name };
                if (v.Count > 65000) m.indexFormat = UnityEngine.Rendering.IndexFormat.UInt32;
                m.SetVertices(v);
                m.SetNormals(n);
                m.SetTriangles(t, 0);
                m.RecalculateBounds();
                return m;
            }
        }
    }
}
