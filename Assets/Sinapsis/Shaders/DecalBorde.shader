// Tira de decal pegada a un borde (Sinapsis > Decales de bordes).
// Textura: U a lo largo del borde, V a lo ancho con el borde en el centro. RGB = color; alfa = orden en que aparece
// cada píxel al subir el desgaste (0 sale el primero, 1 no sale nunca), igual que la capa de óxido de Capsula Metal.
// Se dibuja con los opacos para que la niebla de pantalla le afecte como a la superficie de debajo.
Shader "Sinapsis/Decal Borde"
{
    Properties
    {
        [MainTexture] _BaseMap ("Textura (alfa = orden en que sale)", 2D) = "white" {}
        [MainColor] _BaseColor ("Tinte", Color) = (1,1,1,1)
        _Claridad ("Claridad", Range(0.25, 3)) = 1
        _Desgaste ("Cantidad", Range(0, 1)) = 0.45
        _Suave ("Degradado (tramado)", Range(0, 1)) = 0
        _Opacidad ("Opacidad", Range(0, 1)) = 1
        _Smoothness ("Brillo", Range(0, 1)) = 0.5
        _Metallic ("Metálico", Range(0, 1)) = 0
        _Bisel ("Redondear la luz en el borde", Range(0, 1)) = 0.7
    }
    SubShader
    {
        Tags { "RenderType" = "TransparentCutout" "Queue" = "AlphaTest+30" "RenderPipeline" = "UniversalPipeline" "UniversalMaterialType" = "Lit" "IgnoreProjector" = "True" }
        Pass
        {
            Name "ForwardLit"
            Tags { "LightMode" = "UniversalForward" }
            Blend SrcAlpha OneMinusSrcAlpha, Zero One
            ZWrite Off
            ZTest LEqual
            Cull Back

            HLSLPROGRAM
            #pragma target 4.5
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE _MAIN_LIGHT_SHADOWS_SCREEN
            #pragma multi_compile _ _ADDITIONAL_LIGHTS_VERTEX _ADDITIONAL_LIGHTS
            #pragma multi_compile_fragment _ _ADDITIONAL_LIGHT_SHADOWS
            #pragma multi_compile_fragment _ _REFLECTION_PROBE_BLENDING
            #pragma multi_compile_fragment _ _REFLECTION_PROBE_BOX_PROJECTION
            #pragma multi_compile_fragment _ _REFLECTION_PROBE_ATLAS
            #pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH
            #pragma multi_compile_fragment _ _SCREEN_SPACE_OCCLUSION
            #pragma multi_compile_fragment _ _LIGHT_COOKIES
            #pragma multi_compile _ _LIGHT_LAYERS
            #pragma multi_compile _ _CLUSTER_LIGHT_LOOP
            #include_with_pragmas "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Fog.hlsl"
            #pragma multi_compile_instancing
            #pragma instancing_options renderinglayer
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"

            CBUFFER_START(UnityPerMaterial)
                float4 _BaseMap_ST;
                float4 _BaseMap_TexelSize;
                half4 _BaseColor;
                half _Claridad, _Desgaste, _Suave, _Opacidad, _Smoothness, _Metallic, _Bisel;
            CBUFFER_END
            TEXTURE2D(_BaseMap); SAMPLER(sampler_BaseMap);

            struct Entrada
            {
                float4 pos : POSITION;
                float3 nBorde : NORMAL;
                float3 nCara : TEXCOORD0;
                float2 uv : TEXCOORD1;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };
            struct Paso
            {
                float4 posCS : SV_POSITION;
                float2 uv : TEXCOORD0;
                float3 posWS : TEXCOORD1;
                half3 nBorde : TEXCOORD2;
                half3 nCara : TEXCOORD3;
                half4 nieblaYLuz : TEXCOORD4;
                UNITY_VERTEX_INPUT_INSTANCE_ID
                UNITY_VERTEX_OUTPUT_STEREO
            };

            float Trama (float2 t) // Bayer 4x4
            {
                uint2 q = (uint2)(int2)floor(t) & 3;
                const float m[16] = { 0,8,2,10, 12,4,14,6, 3,11,1,9, 15,7,13,5 };
                return (m[q.y * 4 + q.x] + 0.5) / 16;
            }

            Paso Vert (Entrada e)
            {
                Paso o = (Paso)0;
                UNITY_SETUP_INSTANCE_ID(e);
                UNITY_TRANSFER_INSTANCE_ID(e, o);
                UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
                o.posWS = TransformObjectToWorld(e.pos.xyz);
                o.posCS = TransformWorldToHClip(o.posWS);
                // La tira está justo sobre la superficie: solo su profundidad se acerca un poco a la cámara para que no parpadee
                float3 v = TransformWorldToView(o.posWS);
                v.z += unity_OrthoParams.w > 0.5 ? 0.01 : 0.0005 - v.z * 0.0015;
                float4 c = TransformWViewToHClip(v);
                if (c.w > 0 && o.posCS.w > 0) o.posCS.z = c.z / c.w * o.posCS.w;
                o.nBorde = TransformObjectToWorldNormal(e.nBorde);
                o.nCara = TransformObjectToWorldNormal(e.nCara);
                o.uv = TRANSFORM_TEX(e.uv, _BaseMap);
                o.nieblaYLuz = half4(ComputeFogFactor(o.posCS.z), VertexLighting(o.posWS, o.nCara));
                return o;
            }

            half4 Frag (Paso i) : SV_Target
            {
                UNITY_SETUP_INSTANCE_ID(i);
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(i);
                half4 t = SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, i.uv);
                float lejos = saturate(max(length(ddx(i.uv) * _BaseMap_TexelSize.zw), length(ddy(i.uv) * _BaseMap_TexelSize.zw)) * 1.5 - 0.5);
                half w = 0.004 + 0.12 * lejos;
                half a = smoothstep(-w, w + _Suave, _Desgaste - t.a);
                a = lerp(step(Trama(i.uv * _BaseMap_TexelSize.zw), a), a, lejos);
                a *= step(0.001, _Desgaste) * step(t.a, 0.995) * _Opacidad * _BaseColor.a;
                clip(a - 0.004);

                SurfaceData s = (SurfaceData)0;
                s.albedo = saturate(t.rgb * _BaseColor.rgb * _Claridad);
                s.metallic = _Metallic;
                s.smoothness = _Smoothness;
                s.occlusion = 1;
                s.alpha = 1;
                s.normalTS = half3(0, 0, 1);

                InputData d = (InputData)0;
                d.positionWS = i.posWS;
                d.positionCS = i.posCS;
                d.normalWS = normalize(lerp(normalize(i.nCara), normalize(i.nBorde), _Bisel));
                d.viewDirectionWS = GetWorldSpaceNormalizeViewDir(i.posWS);
                d.shadowCoord = TransformWorldToShadowCoord(i.posWS);
                d.fogCoord = InitializeInputDataFog(float4(i.posWS, 1), i.nieblaYLuz.x);
                d.vertexLighting = i.nieblaYLuz.yzw;
                d.bakedGI = SampleSH(d.normalWS);
                d.normalizedScreenSpaceUV = GetNormalizedScreenSpaceUV(i.posCS);
                d.shadowMask = half4(1, 1, 1, 1);

                half4 c = UniversalFragmentPBR(d, s);
                return half4(MixFog(c.rgb, d.fogCoord), a);
            }
            ENDHLSL
        }
    }
}
