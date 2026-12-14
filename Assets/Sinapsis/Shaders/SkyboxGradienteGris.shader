// Skybox del vacío, solo escala de grises.
// Horizonte = luz (núcleo fino + halo exponencial que se difumina lejos), sin bordes.
// Arriba bruma oscura, abajo abismo. Bruma de ruido a gran escala que se mueve muy lento.
// Solo tiene parámetros de gris (floats), así que no puede producir color.
Shader "Sinapsis/Skybox Degradado Gris"
{
    Properties
    {
        [Header(Grises)]
        _Horizon     ("Gris del horizonte (núcleo)", Range(0, 1)) = 0.7
        _Zenith      ("Gris arriba (cénit)", Range(0, 0.3)) = 0.03
        _Nadir       ("Gris abajo (abismo)", Range(0, 0.3)) = 0.005

        [Header(Forma de la luz)]
        _CoreWidth   ("Ancho del núcleo", Range(0.002, 0.3)) = 0.035
        _HaloAmount  ("Intensidad del halo", Range(0, 1)) = 0.45
        _HaloUp      ("Alcance del halo hacia arriba", Range(0.01, 2)) = 0.30
        _HaloDown    ("Alcance del halo hacia abajo", Range(0.01, 2)) = 0.12
        _HorizonOffset ("Desplazamiento del horizonte", Range(-0.5, 0.5)) = 0

        [Header(Bruma en movimiento)]
        _NoiseAmount ("Intensidad de la bruma", Range(0, 1)) = 0.35
        _NoiseScale  ("Tamaño de la bruma (menor = más grande)", Range(0.2, 10)) = 1.6
        _NoiseSpeed  ("Velocidad de la bruma", Range(0, 0.2)) = 0.008
        _NoiseStretch ("Estiramiento horizontal", Range(1, 8)) = 3

        [Header(Salida)]
        _Exposure    ("Exposición", Range(0, 4)) = 1
        _Dither      ("Grano / anti-bandas", Range(0, 6)) = 2
    }

    SubShader
    {
        Tags { "Queue"="Background" "RenderType"="Background" "PreviewType"="Skybox" "RenderPipeline"="UniversalPipeline" }
        Cull Off ZWrite Off

        Pass
        {
            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

            CBUFFER_START(UnityPerMaterial)
                float _Horizon, _Zenith, _Nadir;
                float _CoreWidth, _HaloAmount, _HaloUp, _HaloDown, _HorizonOffset;
                float _NoiseAmount, _NoiseScale, _NoiseSpeed, _NoiseStretch;
                float _Exposure, _Dither;
            CBUFFER_END

            struct Attributes { float4 positionOS : POSITION; UNITY_VERTEX_INPUT_INSTANCE_ID };
            struct Varyings   { float4 positionCS : SV_POSITION; float3 dir : TEXCOORD0; UNITY_VERTEX_OUTPUT_STEREO };

            Varyings vert (Attributes v)
            {
                Varyings o;
                UNITY_SETUP_INSTANCE_ID(v);
                UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
                o.positionCS = TransformObjectToHClip(v.positionOS.xyz);
                o.dir = v.positionOS.xyz;
                return o;
            }

            #include "SinapsisSky.hlsl"

            // Con perfiles de ambiente (zonas), GrayscaleEnvironment pone _SinapsisSkyFromGlobals = 1
            // y el cielo usa los valores mezclados en vez de los del material.
            float  _SinapsisSkyFromGlobals;
            float4 _SinapsisSkyA, _SinapsisSkyB, _SinapsisSkyC, _SinapsisSkyD;

            float Hash2(float2 p) { return frac(sin(dot(p, float2(12.9898, 78.233))) * 43758.5453); }

            half4 frag (Varyings i) : SV_Target
            {
                SinapsisSkyParams s;
                s.horizon = _Horizon; s.zenith = _Zenith; s.nadir = _Nadir;
                s.coreWidth = _CoreWidth; s.haloAmount = _HaloAmount; s.haloUp = _HaloUp; s.haloDown = _HaloDown;
                s.horizonOffset = _HorizonOffset;
                s.noiseAmount = _NoiseAmount; s.noiseScale = _NoiseScale; s.noiseSpeed = _NoiseSpeed; s.noiseStretch = _NoiseStretch;
                s.exposure = _Exposure;
                float dither = _Dither;

                if (_SinapsisSkyFromGlobals > 0.5)
                {
                    s.horizon = _SinapsisSkyA.x; s.zenith = _SinapsisSkyA.y; s.nadir = _SinapsisSkyA.z; s.coreWidth = _SinapsisSkyA.w;
                    s.haloAmount = _SinapsisSkyB.x; s.haloUp = _SinapsisSkyB.y; s.haloDown = _SinapsisSkyB.z; s.horizonOffset = _SinapsisSkyB.w;
                    s.noiseAmount = _SinapsisSkyC.x; s.noiseScale = _SinapsisSkyC.y; s.noiseSpeed = _SinapsisSkyC.z; s.noiseStretch = _SinapsisSkyC.w;
                    s.exposure = _SinapsisSkyD.x;
                    dither = _SinapsisSkyD.y;
                }

                float g = SinapsisSkyGray(normalize(i.dir), s, _Time.y);

                // Grano fino animado: rompe bandas y da textura al negro.
                float grain = Hash2(i.positionCS.xy + frac(_Time.y * 7.13) * 113.0) - 0.5;
                g += grain * (dither / 255.0);

                return half4(g, g, g, 1);
            }
            ENDHLSL
        }
    }
    Fallback Off
}
