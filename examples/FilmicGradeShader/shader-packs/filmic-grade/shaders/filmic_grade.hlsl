// Filmic Grade - PoC replacement for the retail HDR->LDR tonemap pass (RenderScript 'filmicMapPS').
//
// Retail pass:  q0 pixel-cache offset 0x00614DA2, 1480 bytes, ps_3_0
//   baseline sha256 = 716b0f06a2fc6eb1b7cccfc44a2d0fd0962a7ff557ad61216bf7068dd98cabdc
//   baseline id     = ps3:547fe6871bf61ade:1480
//   (byte-identical in all four 0x40212004 caches q0..q3 and in the upstream-expected q0 cache)
// Retail source: q2 shader-cache disassembly at 0x1223aa ('filmicMapPS'); the same program appears
// in q0..q3.
//
// Pass contract (from the retail CTAB/disassembly; verified offline with D3DXCompileShader):
//   sampler  map                s0     2D input, full-screen HDR scene colour (A16B16G16R16F)
//   float4   sunSky[9]          c0..c8 only c8.w (mSunColor.w) is read: exposure/white scale
//   float4   mGammaAndFogInfo   c10     only c10.x (mGammaAndFogInfo[0].x) is read: output gamma
//   input    v0.xy (TEXCOORD0)         full-screen quad UV (VS 0x000C3020 passes texcoord through)
//   output   oC0.rgb                   display-referred colour; oC0.a = 1.0
//
// Strategy: reproduce the retail Hejl tonemap + gamma exactly, then append a display-space colour
// grade. The retail portion was verified instruction-for-instruction against the compiled retail
// program in the PoC parity comparison (same 20-slot arithmetic sequence, including c8.w, c10.x and
// the c0/c1 literal defs). This file appends the grade (25 instruction slots, 908 compiled bytes
// offline in the PoC compile check).
//
// The grade constants are compile-time literals on purpose: D3D9 `def` constants are immutable
// for the lifetime of the shader, so no extra constant upload from the game is needed and no
// register the game writes (c8.w, c10.x) is used for grade state. The compiler places the
// literal defs in c0..c3; those overlap sunSky's c0..c8 range, but the game only sets c8 and c10
// for this pass and D3D9 def constants are non-overridable (retail relies on the same layout).
// Edit a grade constant, save, and reload/hot-reload the pack to recompile and see the change
// without restarting the game.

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

// ---- PoC grade (display space, after the retail tonemap + gamma) ------------------------------
// Warm 'golden hour' grade: clearly visible in a before/after frame, still safe for HUD/UI (the
// game draws 2D overlays after this pass on the same LDR target, so they stay ungraded).
static const float  kSaturation = 1.30;              // 1.0 = retail saturation
static const float  kContrast   = 1.10;              // 1.0 = retail contrast
static const float  kLift       = 0.015;             // additive lift around mid-grey
static const float3 kTint       = float3(1.10, 1.02, 0.86);  // warm red/gold, slightly reduced blue
static const float3 kLuma       = float3(0.2126, 0.7152, 0.0722);  // Rec.709 luma

float4 main(float2 uv : TEXCOORD0) : COLOR0
{
    // ---- retail behavior (filmicMapPS) ----
    float3 texColor = tex2D(map, uv).rgb;
    texColor *= sunSky.mSunColor.w;
    float3 x = max(float3(0.0, 0.0, 0.0), texColor - 0.004);
    float3 outColor = (x * (6.2 * x + 0.5)) / (x * (6.2 * x + 1.7) + 0.06);
    float gamma = mGammaAndFogInfo[0].x;
    float3 display = pow(outColor, gamma);

    // ---- PoC grade ----
    float luma = dot(display, kLuma);
    float3 graded = lerp(float3(luma, luma, luma), display, kSaturation);
    graded = (graded - 0.5) * kContrast + 0.5 + kLift;
    graded *= kTint;
    graded = saturate(graded);
    return float4(graded, 1.0);
}
