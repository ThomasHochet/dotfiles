//!PARAM burst
//!TYPE float
//!MINIMUM 0
//!MAXIMUM 1
0.0

//!PARAM fail
//!TYPE float
//!MINIMUM 0
//!MAXIMUM 1
0.0

//!PARAM panel
//!TYPE float
//!MINIMUM 0
//!MAXIMUM 1
0.0

//!PARAM light
//!TYPE float
//!MINIMUM 0
//!MAXIMUM 1
0.0

//!HOOK OUTPUT
//!BIND HOOKED
//!SAVE SOFTX
//!WIDTH HOOKED.w 6 /
//!HEIGHT HOOKED.h 6 /
//!DESC neon lock: blur 1
vec4 hook() {
    vec4 c = vec4(0.0); float n = 0.0;
    for (int i = -8; i <= 8; i++) { float g = exp(-float(i * i) / 28.0); c += g * HOOKED_tex(HOOKED_pos + vec2(float(i) * 6.0 * HOOKED_pt.x, 0.0)); n += g; }
    return c / n;
}

//!HOOK OUTPUT
//!BIND SOFTX
//!SAVE SOFT
//!WIDTH SOFTX.w
//!HEIGHT SOFTX.h
//!DESC neon lock: blur 2
vec4 hook() {
    vec4 c = vec4(0.0); float n = 0.0;
    for (int i = -8; i <= 8; i++) { float g = exp(-float(i * i) / 28.0); c += g * SOFTX_tex(SOFTX_pos + vec2(0.0, float(i) * SOFTX_pt.y)); n += g; }
    return c / n;
}

//!HOOK OUTPUT
//!BIND HOOKED
//!BIND SOFT
//!DESC neon lock: glitch + panel
float h(float x) { return fract(sin(x * 91.17) * 43758.5453); }
vec4 hook() {
    vec2 p = HOOKED_pos;
    float t = floor(float(frame) / 2.0);
    float row = floor(p.y * 34.0), big = floor(p.y * 7.0);
    float on = step(1.0 - burst * 0.55, h(row + t * 7.3)), onb = step(1.0 - burst * 0.40, h(big + t * 3.1 + 50.0));
    float dx = on * (h(row * 1.7 + t) - 0.5) * 0.09 * burst + onb * (h(big + t * 1.3) - 0.5) * 0.14 * burst;
    dx += fail * 0.012 * sin(float(frame) * 1.9);                       // shake
    p.x = clamp(p.x + dx, 0.0, 1.0);
    float ca = 0.0006 + 0.009 * burst + 0.006 * fail;                   // colour split
    float left = (1.0 - smoothstep(0.30, 0.47, HOOKED_pos.x)) * panel;    // soft, dimmed side behind the clock
    vec3 a = vec3(HOOKED_tex(p + vec2(ca, 0.0)).r, HOOKED_tex(p).g, HOOKED_tex(p - vec2(ca, 0.0)).b);
    vec3 s = vec3(SOFT_tex(p + vec2(ca, 0.0)).r, SOFT_tex(p).g, SOFT_tex(p - vec2(ca, 0.0)).b);
    vec3 c = mix(a, s, left);
    float lum = dot(s, vec3(0.3, 0.6, 0.1));                             // any wallpaper: enough contrast for the text
    c = mix(c, vec3(light), left * mix(0.48 + 0.36 * lum, 0.86 - 0.26 * lum, light) + (1.0 - left) * 0.10 * panel);
    c = mix(c, mix(vec3(0.75, 0.0, 0.16), vec3(1.0, 0.55, 0.68), light), fail * 0.42);
    float noise = h(HOOKED_pos.x * 917.0 + h(HOOKED_pos.y * 733.0 + t) * 77.0);
    c = mix(c, vec3(noise), burst * 0.16 * step(0.82, h(row + t * 5.0)));
    c *= 1.0 - (1.0 - light) * 0.10 * step(0.5, fract(HOOKED_pos.y * HOOKED_size.y / 4.0));
    return vec4(c, 1.0);
}
