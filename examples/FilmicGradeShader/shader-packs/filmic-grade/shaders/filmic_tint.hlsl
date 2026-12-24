// Filmic Tint - smallest safe first PoC replacement for the retail HDR->LDR tonemap pass.
//
// Same pass contract as filmic_grade.hlsl (retail RenderScript 'filmicMapPS'):
//   map s0 (full-screen HDR scene), sunSky c0..c8 (only c8.w = mSunColor.w),
//   mGammaAndFogInfo c10 (only c10.x = gamma), v0.xy texcoord0 -> oC0 rgb, alpha 1.
//
// This variant keeps the retail Hejl tonemap and gamma untouched and only multiplies the
// display-referred result by a warm tint: one extra instruction (21 vs 20 slots, 812 compiled bytes
// offline). Setting kTint = float3(1,1,1) reproduces the retail output for all in-range pixels.
// Recommended first live A/B: tiny diff, trivially attributable, clearly visible on sky/grass/roads.

struct cSunSkyInfo
{
    float4 mPerezA;
    float4 mPerezB;
    float4 mPerezC;
    float4 mPerezD;
    float4 mPerezE;
    float4 mInvDensity;
    float4 mSunDir;
    float4 mZenith;
    float4 mSunColor;
};

sampler2D map : register(s0);
cSunSkyInfo sunSky : register(c0);
float4 mGammaAndFogInfo[3] : register(c10);

static const float3 kTint = float3(1.12, 1.02, 0.84);  // warm golden-hour cast; (1,1,1) = retail

float4 main(float2 uv : TEXCOORD0) : COLOR0
{
    float3 texColor = tex2D(map, uv).rgb;
    texColor *= sunSky.mSunColor.w;
    float3 x = max(float3(0.0, 0.0, 0.0), texColor - 0.004);
    float3 outColor = (x * (6.2 * x + 0.5)) / (x * (6.2 * x + 1.7) + 0.06);
    float gamma = mGammaAndFogInfo[0].x;
    float3 display = pow(outColor, gamma);
    display = saturate(display * kTint);
    return float4(display, 1.0);
}