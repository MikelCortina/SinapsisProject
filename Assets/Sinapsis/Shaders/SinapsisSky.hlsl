// Función del cielo del vacío, compartida por el skybox y por la niebla de cielo,
// para que la niebla tenga exactamente el gris del cielo en cada dirección.
#ifndef SINAPSIS_SKY_INCLUDED
#define SINAPSIS_SKY_INCLUDED

struct SinapsisSkyParams
{
    float horizon, zenith, nadir;
    float coreWidth, haloAmount, haloUp, haloDown, horizonOffset;
    float noiseAmount, noiseScale, noiseSpeed, noiseStretch;
    float exposure;
};

float SinapsisHash3(float3 p)
{
    p = frac(p * 0.3183099 + 0.1);
    p *= 17.0;
    return frac(p.x * p.y * p.z * (p.x + p.y + p.z));
}

float SinapsisValueNoise(float3 x)
{
    float3 i = floor(x);
    float3 f = frac(x);
    f = f * f * (3.0 - 2.0 * f);
    return lerp(lerp(lerp(SinapsisHash3(i + float3(0,0,0)), SinapsisHash3(i + float3(1,0,0)), f.x),
                     lerp(SinapsisHash3(i + float3(0,1,0)), SinapsisHash3(i + float3(1,1,0)), f.x), f.y),
                lerp(lerp(SinapsisHash3(i + float3(0,0,1)), SinapsisHash3(i + float3(1,0,1)), f.x),
                     lerp(SinapsisHash3(i + float3(0,1,1)), SinapsisHash3(i + float3(1,1,1)), f.x), f.y), f.z);
}

float SinapsisFbm(float3 p)
{
    float v = 0, a = 0.5;
    for (int k = 0; k < 4; k++) { v += a * SinapsisValueNoise(p); p = p * 2.03 + 17.1; a *= 0.5; }
    return v;
}

// d: dirección de vista normalizada (mundo). Devuelve el gris del cielo (sin grano).
// coreVis / haloVis escalan la luz del horizonte (núcleo y halo): 1 = cielo completo;
// menos de 1 = esa luz queda tapada (la usa la niebla delante de un objeto, que no puede
// contener la luz lejana que el objeto oculta).
float SinapsisSkyGrayOccluded(float3 d, SinapsisSkyParams s, float time, float coreVis, float haloVis)
{
    float y = d.y - s.horizonOffset;
    bool up = y >= 0;
    float ay = abs(y);

    // Núcleo gaussiano fino + halo exponencial largo.
    float core = exp(-(ay * ay) / max(s.coreWidth * s.coreWidth, 1e-6));
    float halo = exp(-ay / max(up ? s.haloUp : s.haloDown, 1e-4));
    float profile = saturate(core * (1.0 - s.haloAmount) * coreVis + halo * s.haloAmount * haloVis);

    float g = lerp(up ? s.zenith : s.nadir, s.horizon, profile);

    // Bruma a gran escala, estirada en horizontal, que deriva lentamente.
    float t = time * s.noiseSpeed;
    float3 np = float3(d.x, d.y * s.noiseStretch, d.z) * s.noiseScale + float3(t, t * 0.35, -t * 0.6);
    float n = SinapsisFbm(np) - 0.47;
    float hazeMask = saturate(halo * haloVis * 1.5 + 0.08);
    g *= 1.0 + n * 2.0 * s.noiseAmount * hazeMask;
    g += n * 0.04 * s.noiseAmount * (1.0 - hazeMask);

    return max(g, 0) * s.exposure;
}

float SinapsisSkyGray(float3 d, SinapsisSkyParams s, float time)
{
    return SinapsisSkyGrayOccluded(d, s, time, 1.0, 1.0);
}

#endif
