// Última pasada de la cámara del jugador: baja la resolución, reduce la imagen a una paleta corta (negros oliva, verdes
// militares, óxidos, cremas, rojos y amarillos: la misma familia que las texturas de la cápsula) y funde los tonos con tramado.
// Lo que es gris (el exterior) usa solo grises: fuera sigue siendo blanco y negro.
Shader "Hidden/Sinapsis/Tramado Pantalla"
{
    Properties
    {
        _Lineas ("Resolución vertical (píxeles)", Range(180, 1080)) = 540
        _Tramado ("Tramado", Range(0, 1)) = 1
        _Intensidad ("Intensidad del efecto", Range(0, 1)) = 1
        _Sombras ("Aclarar sombras", Range(0, 1)) = 0.15
        _Negro ("Negro más oscuro", Color) = (0.055, 0.052, 0.04, 1)
        _Grises ("Tonos de gris (exterior)", Range(4, 32)) = 9
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" "RenderPipeline"="UniversalPipeline" }
        ZTest Always ZWrite Off Cull Off

        Pass
        {
            Name "Tramado"
            HLSLPROGRAM
            #pragma target 4.5
            #pragma vertex Vert
            #pragma fragment Frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.core/ShaderLibrary/Color.hlsl"
            #include "Packages/com.unity.render-pipelines.core/Runtime/Utilities/Blit.hlsl"

            CBUFFER_START(UnityPerMaterial)
                float4 _Negro;
                float _Lineas, _Tramado, _Intensidad, _Sombras, _Grises;
            CBUFFER_END

            #define N 25
            static const float3 Paleta[N] = {
                float3(0.0471,0.0431,0.0314), float3(0.1059,0.1020,0.0824), float3(0.1804,0.1725,0.1412), float3(0.2902,0.2784,0.2196),
                float3(0.4275,0.4157,0.3686), float3(0.6667,0.6549,0.5922), float3(0.0902,0.1059,0.0784), float3(0.1765,0.2039,0.1529),
                float3(0.2902,0.3333,0.2510), float3(0.4706,0.5216,0.3922), float3(0.1098,0.0706,0.0471), float3(0.2275,0.1412,0.1020),
                float3(0.4784,0.2706,0.1608), float3(0.7412,0.4784,0.2824), float3(0.5412,0.4784,0.3608), float3(0.8039,0.7255,0.5569),
                float3(0.9647,0.9373,0.8471), float3(0.1725,0.0588,0.0471), float3(0.4588,0.1647,0.1294), float3(0.7608,0.3529,0.2706),
                float3(0.2275,0.1961,0.0745), float3(0.4902,0.4157,0.1333), float3(0.8275,0.7333,0.2902), float3(0.9255,0.8510,0.4667),
                float3(0.6706,0.5765,0.1882) };
            static const float Bayer[16] = { 0,8,2,10, 12,4,14,6, 3,11,1,9, 15,7,13,5 };

            int Cercano (float3 c)
            {
                int k = 0; float m = 1e9;
                for (int i = 0; i < N; i++)
                {
                    float3 d = c - Paleta[i];
                    float v = dot(d * d, float3(0.5, 0.8, 0.4));
                    if (v < m) { m = v; k = i; }
                }
                return k;
            }

            half4 Frag (Varyings input) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(input);
                float2 tam = _BlitTexture_TexelSize.zw;
                float bloque = max(1, round(tam.y / _Lineas));
                float2 celda = floor(input.texcoord * tam / bloque);
                float3 lin = SAMPLE_TEXTURE2D_X_LOD(_BlitTexture, sampler_LinearClamp, min((celda + 0.5) * bloque / tam, 1), 0).rgb;
                float3 original = SAMPLE_TEXTURE2D_X_LOD(_BlitTexture, sampler_PointClamp, input.texcoord, 0).rgb;

                float3 c = LinearToSRGB(saturate(lin));
                float mx = max(c.r, max(c.g, c.b)), mn = min(c.r, min(c.g, c.b));
                bool gris = mx - mn < max(0.012, mx * 0.05);
                float luz = dot(c, float3(0.299, 0.587, 0.114));
                // sombras más abiertas sin tocar las luces, conservando el tono
                float abierta = lerp(luz, pow(max(luz, 1e-4), 0.72), _Sombras);
                c *= abierta / max(luz, 1e-4);

                uint2 q = (uint2)celda & 3;
                float b = lerp(0.5, (Bayer[q.y * 4 + q.x] + 0.5) / 16, _Tramado);
                float3 r;
                if (gris)
                {
                    float n = round(_Grises);
                    r = saturate(floor(abierta * n + b) / n).xxx;
                }
                else
                {
                    c = max(c, _Negro.rgb * (1 - saturate(abierta * 4)));
                    // los dos colores de la paleta entre los que cae el tono; el tramado los reparte en su proporción
                    float3 p1 = Paleta[Cercano(c)];
                    float3 p2 = Paleta[Cercano(saturate(c + (c - p1)))];
                    float3 d = p2 - p1;
                    float t = saturate(dot(c - p1, d) / max(dot(d, d), 1e-6));
                    r = t > b ? p2 : p1;
                }
                return half4(lerp(original, SRGBToLinear(r), _Intensidad), 1);
            }
            ENDHLSL
        }
    }
}
