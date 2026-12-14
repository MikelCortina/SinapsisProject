// Material de todo el interior de la cápsula: textura pixelada repetible + mugre a gran escala con tramado.
//  - Carcasa (_UsarUV = 1): usa las UVs que pone Blender/uv_capsula.py.
//  - Objetos (_UsarUV = 0): no necesitan UVs; la textura se proyecta por los tres ejes del propio objeto (se mueve con él),
//    así que cualquier pieza nueva sale texturizada sin hacer nada más.
// La luz, las sombras y las capas de luz son las de URP/Lit.
Shader "Sinapsis/Capsula Metal"
{
    Properties
    {
        [MainTexture] _BaseMap ("Textura (alfa = brillo)", 2D) = "white" {}
        [MainColor] _BaseColor ("Tinte", Color) = (1,1,1,1)
        _Claridad ("Claridad", Range(0.25, 3)) = 1
        [Toggle] _UsarUV ("Usar UVs del modelo (carcasa)", Float) = 0
        _Tamano ("Metros por repetición (sin UVs)", Range(0.05, 4)) = 0.5
        _Smoothness ("Brillo", Range(0, 1)) = 0.5
        _Metallic ("Metálico", Range(0, 1)) = 0
        _Oxido ("Óxido (0 nada, 0.5 normal, 1 comido)", Range(0, 1)) = 0.5
        [NoScaleOffset] _OxidoMap ("Capa de óxido (alfa = orden en que sale)", 2D) = "white" {}
        _Mugre ("Mugre", Range(0, 1)) = 0.6
        _MugreTam ("Tamaño de las manchas (m)", Range(0.05, 4)) = 1.1
        _ColorMugre ("Color de la mugre", Color) = (0.30, 0.26, 0.20, 1)
        [HideInInspector] _Cutoff ("", Float) = 0.5
        [HideInInspector] _Cull ("", Float) = 2
    }
    SubShader
    {
        Tags { "RenderType" = "Opaque" "RenderPipeline" = "UniversalPipeline" "UniversalMaterialType" = "Lit" "IgnoreProjector" = "True" }
        Cull [_Cull]

        HLSLINCLUDE
        #define UNIVERSAL_LIT_INPUT_INCLUDED // las propiedades son las de abajo, no las de URP/Lit
        #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
        #include "Packages/com.unity.render-pipelines.core/ShaderLibrary/CommonMaterial.hlsl"
        #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/SurfaceInput.hlsl"
        CBUFFER_START(UnityPerMaterial)
            float4 _BaseMap_ST;
            float4 _BaseMap_TexelSize;
            half4 _BaseColor;
            half4 _ColorMugre;
            half _Claridad, _UsarUV, _Smoothness, _Metallic, _Mugre, _Cutoff, _Oxido;
            float _Tamano, _MugreTam;
        CBUFFER_END
        TEXTURE2D(_OxidoMap);

        float Azar (float3 p)
        {
            p = frac(p * 0.3183099 + 0.1); p *= 17.0;
            return frac(p.x * p.y * p.z * (p.x + p.y + p.z));
        }
        float Ruido (float3 x)
        {
            float3 i = floor(x), f = frac(x); f = f * f * (3 - 2 * f);
            return lerp(lerp(lerp(Azar(i), Azar(i + float3(1,0,0)), f.x), lerp(Azar(i + float3(0,1,0)), Azar(i + float3(1,1,0)), f.x), f.y),
                        lerp(lerp(Azar(i + float3(0,0,1)), Azar(i + float3(1,0,1)), f.x), lerp(Azar(i + float3(0,1,1)), Azar(i + 1), f.x), f.y), f.z);
        }
        float Trama (float2 t) // Bayer 4x4
        {
            uint2 q = (uint2)(int2)floor(t) & 3;
            const float m[16] = { 0,8,2,10, 12,4,14,6, 3,11,1,9, 15,7,13,5 };
            return (m[q.y * 4 + q.x] + 0.5) / 16;
        }
        // Cuánto óxido hay en un texel. lejos (0..1): de lejos el alfa ya viene promediado y el corte se suaviza.
        // Sin capa de óxido la textura es blanca (alfa 1) y no sale nunca.
        half CantidadOxido (half orden, half lejos)
        {
            half w = 0.004 + 0.06 * lejos;
            return smoothstep(-w, w, _Oxido - orden) * step(0.001, _Oxido) * step(orden, 0.995);
        }
        // pos: en metros, en los ejes del objeto; n: normal en los ejes del objeto
        void Superficie (float2 uvMalla, float3 pos, float3 n, out SurfaceData s)
        {
            float3 a = abs(n);
            float2 uv = uvMalla;
            float2 dx = ddx(uvMalla), dy = ddy(uvMalla);
            if (_UsarUV < 0.5)
            {
                float3 q = pos / _Tamano, qx = ddx(q), qy = ddy(q);
                if (a.x > a.y && a.x > a.z) { uv = q.zy; dx = qx.zy; dy = qy.zy; }
                else if (a.y > a.z)         { uv = q.xz + 0.37; dx = qx.xz; dy = qy.xz; }
                else                        { uv = q.xy + 0.71; dx = qx.xy; dy = qy.xy; }
            }
            half4 t = SAMPLE_TEXTURE2D_GRAD(_BaseMap, sampler_BaseMap, uv, dx, dy);
            float lejos = saturate(max(length(dx), length(dy)) * _BaseMap_TexelSize.z * 1.5 - 0.5);
            half4 o = SAMPLE_TEXTURE2D_GRAD(_OxidoMap, sampler_BaseMap, uv, dx, dy);
            half ox = CantidadOxido(o.a, lejos);
            half3 c = lerp(t.rgb, o.rgb, ox) * _BaseColor.rgb;

            float3 m = pos / _MugreTam;
            float g = Ruido(m * 2.0) * 0.6 + Ruido(m * 5.3 + 7.1) * 0.28 + Ruido(m * 13.0 + 3.7) * 0.12;
            float mug = smoothstep(0.42, 0.72, g);
            // tramado a la resolución de la textura; de lejos (texel menor que un píxel) se funde para que no hierva
            float2 tx = uv * _BaseMap_TexelSize.zw;
            mug = lerp(step(Trama(tx), mug), mug, lejos) * _Mugre;
            c = lerp(c, c * _ColorMugre.rgb * 1.6, mug);

            s = (SurfaceData)0;
            s.albedo = saturate(c * _Claridad);
            s.metallic = _Metallic * (1 - ox);
            s.smoothness = t.a * _Smoothness * (1 - mug * 0.8) * (1 - ox * 0.7);
            s.occlusion = 1;
            s.alpha = 1;
            s.normalTS = half3(0, 0, 1);
        }
        float3 EscalaObjeto ()
        {
            float4x4 m = GetObjectToWorldMatrix();
            return float3(length(m._m00_m10_m20), length(m._m01_m11_m21), length(m._m02_m12_m22));
        }
        ENDHLSL

        Pass
        {
            Name "ForwardLit"
            Tags { "LightMode" = "UniversalForward" }
            HLSLPROGRAM
            #pragma target 4.5
            #pragma vertex LitPassVertex
            #pragma fragment Frag
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE _MAIN_LIGHT_SHADOWS_SCREEN
            #pragma multi_compile _ _ADDITIONAL_LIGHTS_VERTEX _ADDITIONAL_LIGHTS
            #pragma multi_compile _ EVALUATE_SH_MIXED EVALUATE_SH_VERTEX
            #pragma multi_compile_fragment _ _ADDITIONAL_LIGHT_SHADOWS
            #pragma multi_compile_fragment _ _REFLECTION_PROBE_BLENDING
            #pragma multi_compile_fragment _ _REFLECTION_PROBE_BOX_PROJECTION
            #pragma multi_compile_fragment _ _REFLECTION_PROBE_ATLAS
            #pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH
            #pragma multi_compile_fragment _ _SCREEN_SPACE_OCCLUSION
            #pragma multi_compile_fragment _ _LIGHT_COOKIES
            #pragma multi_compile _ _LIGHT_LAYERS
            #pragma multi_compile _ _CLUSTER_LIGHT_LOOP
            #pragma multi_compile _ LIGHTMAP_SHADOW_MIXING
            #pragma multi_compile _ SHADOWS_SHADOWMASK
            #pragma multi_compile _ DIRLIGHTMAP_COMBINED
            #pragma multi_compile _ LIGHTMAP_ON
            #pragma multi_compile_fragment _ LIGHTMAP_BICUBIC_SAMPLING
            #include_with_pragmas "Packages/com.unity.render-pipelines.universal/ShaderLibrary/RenderingLayers.hlsl"
            #include_with_pragmas "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Fog.hlsl"
            #include_with_pragmas "Packages/com.unity.render-pipelines.universal/ShaderLibrary/ProbeVolumeVariants.hlsl"
            #pragma multi_compile_instancing
            #pragma instancing_options renderinglayer

            #define REQUIRES_WORLD_SPACE_POS_INTERPOLATOR
            bool IsSurfaceTypeTransparent () { return false; }
            void InitializeStandardLitSurfaceData (float2 uv, out SurfaceData s) { s = (SurfaceData)0; } // la pide LitForwardPass; no se usa
            #include "Packages/com.unity.render-pipelines.universal/Shaders/LitForwardPass.hlsl"

            void Frag (Varyings input, out half4 outColor : SV_Target0
            #ifdef _WRITE_RENDERING_LAYERS
                , out uint outRenderingLayers : SV_Target1
            #endif
            )
            {
                UNITY_SETUP_INSTANCE_ID(input);
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(input);
                SurfaceData s;
                Superficie(input.uv, TransformWorldToObject(input.positionWS) * EscalaObjeto(), TransformWorldToObjectNormal(input.normalWS), s);
                InputData i;
                InitializeInputData(input, s.normalTS, i);
                InitializeBakedGIData(input, i);
                half4 c = UniversalFragmentPBR(i, s);
                outColor = half4(MixFog(c.rgb, i.fogCoord), 1);
                #ifdef _WRITE_RENDERING_LAYERS
                outRenderingLayers = EncodeMeshRenderingLayer();
                #endif
            }
            ENDHLSL
        }
        Pass
        {
            Name "ShadowCaster"
            Tags { "LightMode" = "ShadowCaster" }
            ZWrite On ZTest LEqual ColorMask 0
            HLSLPROGRAM
            #pragma target 4.5
            #pragma vertex ShadowPassVertex
            #pragma fragment ShadowPassFragment
            #pragma multi_compile_instancing
            #pragma multi_compile_vertex _ _CASTING_PUNCTUAL_LIGHT_SHADOW
            #include "Packages/com.unity.render-pipelines.universal/Shaders/ShadowCasterPass.hlsl"
            ENDHLSL
        }
        Pass
        {
            Name "DepthOnly"
            Tags { "LightMode" = "DepthOnly" }
            ZWrite On ColorMask R
            HLSLPROGRAM
            #pragma target 4.5
            #pragma vertex DepthOnlyVertex
            #pragma fragment DepthOnlyFragment
            #pragma multi_compile_instancing
            #include "Packages/com.unity.render-pipelines.universal/Shaders/DepthOnlyPass.hlsl"
            ENDHLSL
        }
        Pass
        {
            Name "DepthNormals"
            Tags { "LightMode" = "DepthNormals" }
            ZWrite On
            HLSLPROGRAM
            #pragma target 4.5
            #pragma vertex DepthNormalsVertex
            #pragma fragment DepthNormalsFragment
            #pragma multi_compile_instancing
            #include_with_pragmas "Packages/com.unity.render-pipelines.universal/ShaderLibrary/RenderingLayers.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/Shaders/LitDepthNormalsPass.hlsl"
            ENDHLSL
        }
        Pass // para hornear la luz (Sinapsis > Iluminación > Hornear AO)
        {
            Name "Meta"
            Tags { "LightMode" = "Meta" }
            Cull Off
            HLSLPROGRAM
            #pragma target 4.5
            #pragma vertex UniversalVertexMeta
            #pragma fragment FragMeta
            #pragma shader_feature EDITOR_VISUALIZATION
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/UniversalMetaPass.hlsl"
            half4 FragMeta (Varyings input) : SV_Target
            {
                MetaInput m = (MetaInput)0;
                half4 o = SAMPLE_TEXTURE2D(_OxidoMap, sampler_BaseMap, input.uv);
                m.Albedo = lerp(SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, input.uv).rgb, o.rgb, CantidadOxido(o.a, 1)) * _BaseColor.rgb * _Claridad;
                return UniversalFragmentMeta(input, m);
            }
            ENDHLSL
        }
    }
    FallBack "Hidden/Universal Render Pipeline/FallbackError"
}
