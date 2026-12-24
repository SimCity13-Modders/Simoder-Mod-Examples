// Hejl Grade - PoC replacement for the retail gamma-only tonemap pass (RenderScript 'hejlToneMapPS').
//
// Retail pass: q0 pixel-cache offset 0x006153D8, 952 bytes, ps_3_0
//   baseline sha256 = c71fda8f366e639692a2fd0d919c8dc5afc7b4c1e4e75e290b7fffcaee345ece
//   baseline id     = ps3:be89135ce95444aa:952
//   (byte-identical in all four quality caches q0..q3 and both retail 0x40212004 revisions)
// Retail source: retail 0x40212004 shader-cache q2 disassembly at 0x122759:
//   texColor = tex2D(map, texcoord).rgb; gamma = mGammaAndFogInfo[0].x;
//   oC0 = float4(pow(texColor, gamma/2.2), 1.0);
//
// Pass contract (retail CTAB): sampler map s0; float4 mGammaAndFogInfo c10 (only c10.x used);
//   input v0.xy (TEXCOORD0); output oC0 rgb, alpha 1. No sunSky registers are bound for this pass.
//
// Used by the non-filmic city view (the DoF/TAA chain, first seen in capture frames 4936..4945);
// the standard in-city view uses filmicMapPS (0x00614DA2). Optional second override so both
// view modes share the same grade; can be dropped from pack.toml for a single-pass first test.

sampler2D map : register(s0);
float4 mGammaAndFogInfo[3] : register(c10);

// Same grade constants as filmic_grade.hlsl so both tonemap paths match visually.
static const float  kSaturation = 1.30;
static const float  kContrast   = 1.10;
static const float  kLift       = 0.015;
static const float3 kTint       = float3(1.10, 1.02, 0.86);
static const float3 kLuma       = float3(0.2126, 0.7152, 0.0722);

float4 main(float2 uv : TEXCOORD0) : COLOR0
{
    // ---- retail behavior (hejlToneMapPS: gamma-only, gamma/2.2) ----
    float3 texColor = tex2D(map, uv).rgb;
    float gamma = mGammaAndFogInfo[0].x;
    float3 display = pow(texColor, gamma / 2.2);

    // ---- PoC grade ----
    float luma = dot(display, kLuma);
    float3 graded = lerp(float3(luma, luma, luma), display, kSaturation);
    graded = (graded - 0.5) * kContrast + 0.5 + kLift;
    graded *= kTint;
    graded = saturate(graded);
    return float4(graded, 1.0);
}
