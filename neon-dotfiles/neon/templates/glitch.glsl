#version 330
// Neon glitch. Animations drive `opacity` 0 -> 1, which is used here as progress:
// the further from 1, the more the window tears. At rest (opacity 1) it's a no-op
// apart from a slight tint on dimmed (unfocused) windows.
// Template: colours come from the palette.
const vec3 NOISE_A = {{static_a|glsl}}, NOISE_B = {{static_b|glsl}};
const vec3 BAR_A = {{primary|glsl}}, BAR_B = {{accent|glsl}};
in vec2 texcoord;
uniform sampler2D tex;
uniform float opacity;
uniform float dim;
uniform float time;

vec4 default_post_processing(vec4 c);

// no sin(): it loses all precision on large inputs, making whole windows drop out at once
float hash(float n) {
    n = fract(n * 0.1031);
    n *= n + 33.33;
    n *= n + n;
    return fract(n);
}

vec4 at(vec2 p, vec2 size) {
    if (p.x < 0.0 || p.y < 0.0 || p.x >= size.x || p.y >= size.y) return vec4(0.0);
    return texelFetch(tex, ivec2(p), 0);
}

// Optional HUD outline, same shape as the launcher panel: cut top-right and
// bottom-left corners, accent bar top-left. Enabled per rule by defining OUTLINE (a colour).
vec4 outline(vec4 c, vec2 size) {
#ifdef OUTLINE
    const float CUT = 26.0;
    vec2 p = texcoord;
    float tr = (size.x - p.x) + p.y;
    float bl = p.x + (size.y - p.y);
    float d = min(tr, bl);
    if (d < CUT) return vec4(0.0);
    vec3 edge = OUTLINE;
    float e = min(min(p.x, size.x - p.x), min(p.y, size.y - p.y));
    if (e < 2.0) c = vec4(mix(c.rgb, edge, 0.7), 1.0);
    if (p.x < 5.0 && p.y < 120.0) c = vec4(edge, 1.0);
    if (d < CUT + 4.5) c = vec4(CORNER, 1.0);
#endif
    return c;
}

vec4 window_shader() {
    vec2 size = vec2(textureSize(tex, 0));
    float g = clamp(1.0 - opacity, 0.0, 1.0);

    if (g < 0.004) {
        vec4 c = default_post_processing(outline(texelFetch(tex, ivec2(texcoord), 0), size));
        float l = dot(c.rgb, vec3(0.299, 0.587, 0.114));
        c.rgb = mix(c.rgb, l * {{dim_tint}}, clamp(dim, 0.0, 1.0) * 0.8);
        return c;
    }

    float tick = mod(floor(time / 40.0), 251.0);  // keep it small: `time` grows with uptime
    float band = floor(texcoord.y / 22.0);
    float big  = floor(texcoord.y / 90.0);
    float off = (hash(band + tick * 13.0) - 0.5) * step(0.55, hash(band * 3.1 + tick)) * g * 200.0
              + (hash(big * 5.3 + tick * 7.0) - 0.5) * g * 90.0;
    float split = 2.0 + g * 24.0;

    vec2 p = texcoord + vec2(off, 0.0);
    vec4 cr = at(p + vec2(split, 0.0), size);
    vec4 cg = at(p, size);
    vec4 cb = at(p - vec2(split, 0.0), size);
    vec4 c = vec4(cr.r, cg.g, cb.b, max(cg.a, max(cr.a, cb.a)));

    // neon static, so closing windows (already blanked by then) still light up
    float n = hash(floor(texcoord.x / 5.0) + floor(texcoord.y / 5.0) * 57.0 + tick);
    c.rgb = mix(c.rgb, (n > 0.5 ? NOISE_A : NOISE_B) * c.a, min(1.0, n * g * (1.0 - g) * 3.2));

    // scanlines, neon bars, dropped bands
    c.rgb *= 1.0 - 0.35 * g * step(2.0, mod(texcoord.y, 4.0));
    float bar = step(0.965, hash(band * 9.7 + tick * 3.0)) * g * c.a;
    c.rgb = mix(c.rgb, (hash(band + tick) > 0.5 ? BAR_A : BAR_B) * c.a, bar);
    c *= 1.0 - step(hash(band * 7.7 + tick * 5.0), g * 0.55 - 0.05);

    // the default step multiplies by opacity; swap that for a quicker ramp
    c = default_post_processing(c);
    return c * (smoothstep(0.0, 0.3, opacity) / max(opacity, 0.02));
}
