// Niebla que toma el gris del cielo en la dirección en que miras.
// Pasada a pantalla completa (Full Screen Pass Renderer Feature, antes de los transparentes):
// lee la profundidad, reconstruye la posición de cada píxel y lo funde con el cielo según la distancia.
// Los parámetros llegan como globales desde GrayscaleEnvironment.
Shader "Hidden/Sinapsis/Niebla Cielo"
{
    SubShader
    {
        Tags { "RenderType"="Opaque" "RenderPipeline"="UniversalPipeline" }
        ZTest Always ZWrite Off Cull Off

        Pass
        {
            Name "NieblaCielo"

            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.core/Runtime/Utilities/Blit.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/DeclareDepthTexture.hlsl"
            #include "SinapsisSky.hlsl"

            float4 _SinapsisSkyA;   // horizonte, cénit, nadir, ancho del núcleo
            float4 _SinapsisSkyB;   // intensidad halo, halo arriba, halo abajo, desplazamiento horizonte
            float4 _SinapsisSkyC;   // bruma: intensidad, tamaño, velocidad, estiramiento
            float4 _SinapsisSkyD;   // exposición, grano (igual que _Dither del cielo)
            float4 _SinapsisFogA;   // modo (1 lineal, 2 exp, 3 exp2), densidad, inicio, fin
            float4 _SinapsisFogB;   // activa, opacidad máxima
            float4 _SinapsisFogC;   // silueta: intensidad, tono relativo al cielo, (sin uso), aclarado absoluto
            float4 _SinapsisFogD;   // luz del horizonte: halo delante de los objetos, ocultación (potencia)
            float4 _SinapsisFogE;   // silueta: distancia de inicio, distancia de fin (metros)
            float4 _SinapsisFogF;   // deslumbramiento: intensidad, ancho vertical, distancia de inicio, distancia de fin

            half4 Frag (Varyings input) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(input);
                half4 col = SAMPLE_TEXTURE2D_X(_BlitTexture, sampler_PointClamp, input.texcoord);
                if (_SinapsisFogB.x < 0.5) return col;

                float2 uv = input.positionCS.xy / _ScaledScreenParams.xy;
                float raw = SampleSceneDepth(uv);
                if (raw == UNITY_RAW_FAR_CLIP_VALUE) return col; // el propio cielo ya es el cielo

                #if !UNITY_REVERSED_Z
                    raw = lerp(UNITY_NEAR_CLIP_VALUE, 1, raw);
                #endif

                float3 ws = ComputeWorldSpacePosition(uv, raw, UNITY_MATRIX_I_VP);
                float3 v = ws - _WorldSpaceCameraPos;
                float dist = length(v);
                float3 d = v / max(dist, 1e-5);

                float f;
                int mode = (int)round(_SinapsisFogA.x);
                if (mode == 1)      f = saturate((dist - _SinapsisFogA.z) / max(_SinapsisFogA.w - _SinapsisFogA.z, 1e-3));
                else if (mode == 2) f = 1.0 - exp(-_SinapsisFogA.y * dist);
                else                { float k = _SinapsisFogA.y * dist; f = 1.0 - exp(-k * k); }
                f *= _SinapsisFogB.y;

                SinapsisSkyParams s;
                s.horizon = _SinapsisSkyA.x; s.zenith = _SinapsisSkyA.y; s.nadir = _SinapsisSkyA.z; s.coreWidth = _SinapsisSkyA.w;
                s.haloAmount = _SinapsisSkyB.x; s.haloUp = _SinapsisSkyB.y; s.haloDown = _SinapsisSkyB.z; s.horizonOffset = _SinapsisSkyB.w;
                s.noiseAmount = _SinapsisSkyC.x; s.noiseScale = _SinapsisSkyC.y; s.noiseSpeed = _SinapsisSkyC.z; s.noiseStretch = _SinapsisSkyC.w;
                s.exposure = _SinapsisSkyD.x;

                // La luz del horizonte está infinitamente lejos: el objeto la tapa. La niebla que hay
                // delante solo lleva la bruma (y una parte del halo, luz dispersada cerca); la franja
                // solo reaparece cuando el objeto ya está casi disuelto en la niebla.
                float reveal = pow(saturate(f), max(_SinapsisFogD.y, 0.01));
                float haloVis = lerp(_SinapsisFogD.x, 1.0, reveal);
                float sky = SinapsisSkyGrayOccluded(d, s, _Time.y, reveal, haloVis);

                // Silueta: antes de que la niebla se los coma, los objetos lejanos pierden su
                // sombreado y se acercan a un tono relativo al cielo de detrás
                // (0 = masa negra, 1 = igual que el cielo, >1 = fantasma más claro que el cielo).
                // Rampa suave entre la distancia de inicio y la de fin (metros).
                float sil = smoothstep(_SinapsisFogE.x, max(_SinapsisFogE.y, _SinapsisFogE.x + 0.01), dist) * _SinapsisFogC.x;
                float silTone = saturate(sky * _SinapsisFogC.y + _SinapsisFogC.w);
                col.rgb = lerp(col.rgb, silTone.xxx, sil);

                col.rgb = lerp(col.rgb, sky.xxx, f);

                // Deslumbramiento: cerca de la franja, la luz del horizonte se come las estructuras
                // lejanas (las cercanas siguen tapándola). Es la luz pura del núcleo, sin ocultar.
                float gy = abs(d.y - s.horizonOffset);
                float glareShape = exp(-gy / max(_SinapsisFogF.y, 1e-4));
                float glare = _SinapsisFogF.x * glareShape
                            * smoothstep(_SinapsisFogF.z, max(_SinapsisFogF.w, _SinapsisFogF.z + 0.01), dist);
                // Por encima de 1: la mezcla se satura antes y la luz pasa a ser más brillante que el cielo (HDR → Bloom).
                float glareLight = SinapsisSkyGray(d, s, _Time.y) * (1.0 + 0.5 * max(_SinapsisFogF.x - 1.0, 0.0));
                col.rgb = lerp(col.rgb, glareLight.xxx, saturate(glare));

                // El mismo grano que el skybox, en proporción a la niebla: las zonas lejanas
                // tienen la misma textura que el cielo y no se leen como parches lisos.
                float grain = frac(sin(dot(input.positionCS.xy + frac(_Time.y * 7.13) * 113.0, float2(12.9898, 78.233))) * 43758.5453) - 0.5;
                col.rgb += grain * (_SinapsisSkyD.y / 255.0) * f;
                return col;
            }
            ENDHLSL
        }
    }
}
