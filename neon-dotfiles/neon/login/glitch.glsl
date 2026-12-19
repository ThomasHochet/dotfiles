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

//!PARAM cr
//!TYPE float
//!MINIMUM 0
//!MAXIMUM 1
0.0

//!PARAM cg
//!TYPE float
//!MINIMUM 0
//!MAXIMUM 1
0.9

//!PARAM cb
//!TYPE float
//!MINIMUM 0
//!MAXIMUM 1
1.0

//!PARAM ar
//!TYPE float
//!MINIMUM 0
//!MAXIMUM 1
1.0

//!PARAM ag
//!TYPE float
//!MINIMUM 0
//!MAXIMUM 1
0.1

//!PARAM ab
//!TYPE float
//!MINIMUM 0
//!MAXIMUM 1
0.5

//!PARAM speed
//!TYPE float
//!MINIMUM -20
//!MAXIMUM 20
0.3

//!HOOK OUTPUT
//!BIND HOOKED
//!SAVE SOFTX
//!WIDTH HOOKED.w 6 /
//!HEIGHT HOOKED.h 6 /
//!DESC neon login: blur 1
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
//!DESC neon login: blur 2
vec4 hook() {
    vec4 c = vec4(0.0); float n = 0.0;
    for (int i = -8; i <= 8; i++) { float g = exp(-float(i * i) / 28.0); c += g * SOFTX_tex(SOFTX_pos + vec2(0.0, float(i) * SOFTX_pt.y)); n += g; }
    return c / n;
}

//!HOOK OUTPUT
//!BIND HOOKED
//!BIND SOFT
//!DESC neon login: glitch + panel
float h(float x) { return fract(sin(x * 91.17) * 43758.5453); }
float band(float v, float lo, float hi, float w) { return smoothstep(lo - w, lo + w, v) - smoothstep(hi - w, hi + w, v); }
float arc(float an, float from, float len, float w) { float m = mod(an - from + w, 360.0) - w; return smoothstep(-w, w, m) - smoothstep(len - w, len + w, m); }
vec4 hook() {
    vec2 p = HOOKED_pos;
    float t = floor(float(frame) / 2.0);
    float row = floor(p.y * 34.0), big = floor(p.y * 7.0);
    float on = step(1.0 - burst * 0.55, h(row + t * 7.3)), onb = step(1.0 - burst * 0.40, h(big + t * 3.1 + 50.0));
    float dx = on * (h(row * 1.7 + t) - 0.5) * 0.09 * burst + onb * (h(big + t * 1.3) - 0.5) * 0.14 * burst;
    dx += fail * 0.012 * sin(float(frame) * 1.9);                       // shake
    p.x = clamp(p.x + dx, 0.0, 1.0);
    float ca = 0.0005 * panel + 0.009 * burst + 0.006 * fail;                   // colour split
    vec2 q = (HOOKED_pos - vec2(0.5, 0.476)) * vec2(HOOKED_size.x / HOOKED_size.y, 1.0);
    float d = length(q);                                                 // 1.0 = height of the screen
    float disc = (1.0 - smoothstep(0.355, 0.385, d)) * panel;            // the dark lens behind the prompt
    float side = smoothstep(0.42, 0.85, abs(q.x)) * panel;               // the columns left and right
    vec3 a = vec3(HOOKED_tex(p + vec2(ca, 0.0)).r, HOOKED_tex(p).g, HOOKED_tex(p - vec2(ca, 0.0)).b);
    vec3 s = vec3(SOFT_tex(p + vec2(ca, 0.0)).r, SOFT_tex(p).g, SOFT_tex(p - vec2(ca, 0.0)).b);
    float lum = dot(s, vec3(0.3, 0.6, 0.1));                             // any wallpaper: enough contrast for the text
    vec3 c = mix(a, s, max(disc, side * 0.8));
    vec3 base = mix(vec3(0.015, 0.01, 0.04), vec3(1.0), light);
    c = mix(c, base, max(disc * mix(0.66 + 0.2 * lum, 0.88 - 0.2 * lum, light), side * mix(0.56 + 0.30 * lum, 0.92 - 0.3 * lum, light)));
    c = mix(c, base, 0.16 * panel);
    vec2 u = q * 34.0, r = vec2(1.0, 1.7320508);                         // faint hexagons in the lens
    vec2 ha = mod(u, r) - r * 0.5, hb = mod(u - r * 0.5, r) - r * 0.5;
    vec2 hx = abs(dot(ha, ha) < dot(hb, hb) ? ha : hb);
    float edge = smoothstep(0.455, 0.495, max(dot(hx, vec2(0.5, 0.8660254)), hx.x));
    float wave = 0.35 + 0.65 * smoothstep(0.06, 0.0, abs(d - fract(float(frame) / 170.0) * 0.42));
    c = mix(c, mix(mix(vec3(0.0, 0.9, 1.0), vec3(1.0, 0.1, 0.5), light), vec3(1.0, 0.05, 0.2), fail), edge * disc * smoothstep(0.10, 0.36, d) * 0.20 * wave);
    // the turning rings, in the units of screen.lua (840 = height of the screen)
    float rr = d * 840.0, an = degrees(atan(q.y, q.x)), w = 420.0 / HOOKED_size.y, aw = degrees(w / max(rr, 1.0));
    float spin = mod(float(frame) * speed, 3600.0), s3 = -spin * 1.3, grow = 360.0 * panel * panel * (3.0 - 2.0 * panel);
    vec3 main = vec3(cr, cg, cb), side2 = vec3(ar, ag, ab);
    float dash = band(mod(an + 90.0, 5.0), 0.0, 3.6, aw) * step(mod(an + 90.0, 360.0), grow - 0.01);
    c = mix(c, mix(vec3(0.75, 0.78, 0.95), vec3(0.75, 0.2, 0.45), light), 0.36 * dash * band(rr, 300.0, 304.0, w) * step(0.01, panel));
    float ta = an + spin * 0.4, on1 = step(mod(ta, 360.0), grow - 0.01) * step(0.01, panel);
    c = mix(c, main, 0.55 * on1 * band(rr, 322.0, 327.0, w) * (1.0 - smoothstep(0.2 - aw, 0.2 + aw, abs(mod(ta + 1.5, 3.0) - 1.5))));
    c = mix(c, main, 0.90 * on1 * band(rr, 322.0, 334.0, w) * (1.0 - smoothstep(0.35 - aw, 0.35 + aw, abs(mod(ta + 15.0, 30.0) - 15.0))));
    float g1 = clamp(panel, 0.0, 1.0);
    c = mix(c, main, 0.85 * step(0.01, panel) * band(rr, 282.0, 286.0, w) * max(arc(an, s3, 70.0 * g1, aw), max(arc(an, s3 + 120.0, 34.0 * g1, aw), arc(an, s3 + 200.0, 100.0 * g1, aw))));
    c = mix(c, side2, 0.92 * step(0.01, panel) * band(rr, 282.0, 290.0, w) * max(arc(an, s3 + 76.0, 8.0, aw), arc(an, s3 + 308.0, 20.0, aw)));
    vec3 red = mix(vec3(0.75, 0.0, 0.12), vec3(1.0, 0.45, 0.6), light);
    c = mix(c, red * (0.35 + lum), fail * (0.46 + 0.16 * sin(float(frame) * 0.47)) * (1.0 - disc * 0.55));
    float noise = h(HOOKED_pos.x * 917.0 + h(HOOKED_pos.y * 733.0 + t) * 77.0);
    c = mix(c, vec3(noise), burst * 0.16 * step(0.82, h(row + t * 5.0)));
    c *= 1.0 - (1.0 - light) * 0.12 * panel * step(0.5, fract(HOOKED_pos.y * HOOKED_size.y / 4.0));
    return vec4(c, 1.0);
}
