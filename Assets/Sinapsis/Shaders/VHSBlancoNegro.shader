// Imagen de cinta VHS en blanco y negro para la cámara exterior de la cápsula (VisorVHS).
// Se dibuja a pantalla completa con Graphics.DrawTexture: temblor de líneas, banda de tracking,
// emborronado horizontal, alto contraste, grano, líneas de barrido, viñeta y estática.
Shader "Sinapsis/VHS Blanco y Negro"
{
    Properties
    {
        _MainTex ("Imagen", 2D) = "black" {}
        _Contrast ("Contraste", Range(0.5, 3)) = 1.7
        _Brightness ("Brillo", Range(-0.5, 0.5)) = 0.02
        _Noise ("Grano", Range(0, 1)) = 0.14
        _Scanlines ("Líneas de barrido", Range(0, 1)) = 0.3
        _Jitter ("Temblor de líneas", Range(0, 0.02)) = 0.0025
        _Tracking ("Banda de tracking", Range(0, 1)) = 0.7
        _Vignette ("Viñeta", Range(0, 3)) = 1.1
        _Blur ("Emborronado horizontal", Range(0, 4)) = 1.3
        _Static ("Estática", Range(0, 1)) = 0
        _Aspect ("Proporción", Float) = 1.3333
        _Corner ("Redondeo esquinas", Range(0, 0.2)) = 0.04
        _Frame ("Borde", Range(0, 1)) = 0.75
        _FramePx ("Grosor de 1 px", Float) = 0.001
    }
    SubShader
    {
        Tags { "Queue" = "Overlay" "RenderType" = "Opaque" "IgnoreProjector" = "True" }
        Cull Off ZWrite Off ZTest Always Blend Off

        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "UnityCG.cginc"

            sampler2D _MainTex;
            float4 _MainTex_TexelSize;
            float _Contrast, _Brightness, _Noise, _Scanlines, _Jitter, _Tracking, _Vignette, _Blur, _Static, _Aspect, _Corner, _Frame, _FramePx;

            struct appdata { float4 vertex : POSITION; float2 uv : TEXCOORD0; };
            struct v2f { float4 pos : SV_POSITION; float2 uv : TEXCOORD0; };

            v2f vert (appdata v)
            {
                v2f o;
                o.pos = UnityObjectToClipPos(v.vertex);
                o.uv = v.uv;
                return o;
            }

            float hash (float2 p)
            {
                p = frac(p * float2(123.34, 456.21));
                p += dot(p, p + 45.32);
                return frac(p.x * p.y);
            }

            float lum (float3 c) { return dot(c, float3(0.299, 0.587, 0.114)); }

            float sampleRow (float2 uv, float px)
            {
                float g = lum(tex2D(_MainTex, uv).rgb) * 0.36;
                g += lum(tex2D(_MainTex, uv + float2( px, 0)).rgb) * 0.2;
                g += lum(tex2D(_MainTex, uv + float2(-px, 0)).rgb) * 0.2;
                g += lum(tex2D(_MainTex, uv + float2( px * 2, 0)).rgb) * 0.12;
                g += lum(tex2D(_MainTex, uv + float2(-px * 2, 0)).rgb) * 0.12;
                return g;
            }

            fixed4 frag (v2f i) : SV_Target
            {
                float t = _Time.y;
                float2 uv = i.uv;
                float rows = max(_MainTex_TexelSize.w, 1);

                // Temblor por línea (cambia unas 30 veces por segundo) y ondulación lenta
                float row = floor(uv.y * rows);
                float frame = floor(t * 30);
                float j = (hash(float2(row, frame)) - 0.5) * _Jitter;
                j += sin(uv.y * 7 + t * 1.3) * _Jitter * 0.3;

                // Banda de tracking que baja lentamente por la imagen
                float bandY = 1 - frac(t * 0.06);
                float band = smoothstep(0.05, 0.0, abs(uv.y - bandY)) * _Tracking;
                j += band * (hash(float2(row, t)) - 0.5) * 0.05;

                // Tirón ocasional de toda la imagen
                float yank = step(0.985, hash(float2(floor(t * 4), 7))) * (hash(float2(frame, 3)) - 0.5) * 0.02;
                uv.x += j + yank;

                float px = _MainTex_TexelSize.x * _Blur;
                float g = sampleRow(uv, px);
                // Fantasma: la imagen se arrastra un poco hacia la derecha
                g = max(g, sampleRow(uv - float2(px * 5, 0), px) * 0.35);

                // Alto contraste
                g = saturate((g - 0.5) * _Contrast + 0.5 + _Brightness);

                // Parpadeo de brillo
                g *= 1 + (hash(float2(frame, 11)) - 0.5) * 0.06;

                // Grano
                float n = hash(i.uv * _ScreenParams.xy * 0.5 + frac(t * 61.0) * 113.0);
                g += (n - 0.5) * _Noise;
                g += band * n * 0.45;

                // Líneas de barrido (cada 3 píxeles de pantalla)
                float sl = sin(i.uv.y * _ScreenParams.y * 3.14159 / 1.5) * 0.5 + 0.5;
                g *= 1 - _Scanlines * sl * 0.6;

                // Viñeta
                float2 v = i.uv - 0.5;
                g *= saturate(1 - dot(v, v) * _Vignette);

                // Estática (entrar / salir de la cámara)
                float sn = hash(floor(i.uv * _ScreenParams.xy / 2) + frac(t * 47.0) * 91.0);
                g = lerp(g, sn * (0.6 + 0.4 * sin(i.uv.y * 40 + t * 90)), _Static);

                g = saturate(g);

                // Esquinas redondeadas y borde fino claro (marco de pantalla de cámara antigua)
                float2 hp = float2(_Aspect * 0.5, 0.5);
                float2 q = abs((i.uv - 0.5) * float2(_Aspect, 1)) - (hp - _Corner);
                float sd = length(max(q, 0)) + min(max(q.x, q.y), 0) - _Corner; // <0 dentro
                float fpx = _FramePx;
                float inside = smoothstep(0, -fpx * 1.5, sd);
                float border = smoothstep(-fpx * 4, -fpx * 2.5, sd) * inside;
                g = lerp(g, _Frame, border * step(0.001, _Frame));
                g *= inside;
                return fixed4(g, g, g, 1);
            }
            ENDCG
        }
    }
    Fallback Off
}
