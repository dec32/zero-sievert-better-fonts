// GameMaker's passthrough vertex shader supplies colour/UV as TEXCOORD0/1.
Texture2D texture__gm_BaseTexture : register(t0);
SamplerState sampler__gm_BaseTexture : register(s0);
uniform float4 _bf_core;
uniform float4 _bf_border;
uniform float4 _bf_distance; // radius, SDF spread

float4 main(float4 colour : TEXCOORD0, float2 uv : TEXCOORD1) : SV_Target {
    float distance = (texture__gm_BaseTexture.Sample(sampler__gm_BaseTexture, uv).a - 0.5)
        * (2.0 * _bf_distance.y);
    float aa = max(fwidth(distance) * 0.5, 0.001);
    float core = smoothstep(-aa, aa, distance);
    float outer = smoothstep(-_bf_distance.x - aa, -_bf_distance.x + aa, distance);
    float coreAlpha = core * _bf_core.a * colour.a;
    float borderAlpha = max(outer - core, 0.0) * _bf_border.a;
    float alpha = coreAlpha + borderAlpha;
    float3 rgb = (_bf_core.rgb * colour.rgb * coreAlpha + _bf_border.rgb * borderAlpha) / max(alpha, 0.00001);
    return float4(rgb, alpha);
}
