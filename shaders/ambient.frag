#version 440
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
  mat4 qt_Matrix;
  float qt_Opacity;
  vec4 c1;
  vec4 c2;
  vec4 c3;
  float time;   // 0..1, loops; every motion below uses whole multiples of the phase, so the loop is seamless
  float kind;   // 0 aurora, 1 fire, 2 precision, 3 speed
  float aspect; // width / height
  float hpx;    // height in px (scanline pitch)
  float burst;  // 0..1 switch sweep, negative when idle
  float offx;   // item x in the card (px), for the horizontal feather
  float offy;   // item y in the card (px)
  float cardW;  // card size and corner radius (px): the output reaches 0 before the border
  float cardH;
  float cardR;
  float fcx;    // centre of the horizontal feather (px, card space): the mouse column
  float fsc;    // scale of the feather widths (1 in the detail view; tile height / 748 in a tile)
  float lite;   // 1 on a light theme: adding light is invisible there, so paint tinted ink with alpha
};

const float TAU = 6.2831853;

float band(vec2 p, float r, float ph) {
  float y = 0.28 + r * 0.17 + sin(p.x * 5.5 + r * 1.3 + ph) * 0.085 + sin(p.x * 14.0 + r * 2.1 - ph * 2.0) * 0.02;
  float h = 0.20 + 0.07 * sin(p.x * 9.0 + r + ph);
  float d = (p.y - y) / h;
  float up = d < 0.0 ? exp(-d * d * 3.0) : exp(-d * d * 9.0);
  return up * (0.55 + 0.45 * smoothstep(-1.0, 0.0, d));
}

vec3 aurora(vec2 p, float ph) {
  vec3 col = c1.rgb * band(p, 0.0, ph) + c2.rgb * band(p, 1.0, ph + 2.1) + c3.rgb * band(p, 2.0, ph + 4.2) + c1.rgb * band(p, 3.0, ph + 1.0);
  return col * 0.13;
}

float wob(float x, float y, float ph) {
  return sin(x * 5.3 + y * 3.1 - ph * 2.0) + 0.5 * sin(x * 9.7 - y * 5.9 - ph * 1.0 + 1.7) + 0.25 * sin(x * 17.0 + y * 11.0 - ph * 3.0);
}

// Gaming "arcade": faint CRT scanlines faded radially around the mouse, a soft light band sweeping down
vec3 arcade(vec2 p, float ph) {
  vec2 q = (p - 0.5) * vec2(aspect, 1.0);
  float m = smoothstep(0.50, 0.12, length(q * vec2(1.0, 0.8)));
  float lines = step(fract(p.y * hpx / 7.0), 1.0 / 7.0);
  float band = exp(-pow((p.y - (-0.25 + 1.5 * time)) * 5.0, 2.0));
  float a = lines * 0.18 * m + band * 0.16 * m;
  if (burst >= 0.0) {
    float by = -0.2 + 1.4 * burst;
    a += exp(-pow((p.y - by) * 9.0, 2.0)) * 0.55 * m * sin(burst * 3.14159);
  }
  return c1.rgb * a;
}

vec3 reticle(vec2 p, float ph) {
  vec2 q = (p - 0.5) * vec2(aspect, 1.0);
  float r = length(q);
  float a = 0.0;
  for (int i = 0; i < 3; i++) {
    float f = fract(time + float(i) / 3.0);
    float rr = 0.5 * (1.0 - f);
    a += exp(-pow((r - rr) * 70.0, 2.0)) * sin(f * 3.14159) * 0.9;
  }
  float ease = 0.5 + 0.5 * sin(ph);
  float cross = exp(-pow(q.x * 160.0, 2.0)) * smoothstep(0.55, 0.0, abs(q.y)) + exp(-pow(q.y * 160.0, 2.0)) * smoothstep(0.55, 0.0, abs(q.x));
  a += cross * (0.25 + 0.35 * ease);
  vec2 g = abs(fract(q * 14.0 + 0.5) - 0.5);
  a += (1.0 - smoothstep(0.0, 0.03, min(g.x, g.y))) * 0.10 * smoothstep(0.5, 0.1, r);
  return c1.rgb * a * 0.55;
}

vec3 speed(vec2 p, float ph) {
  float s = p.x * 0.6 + p.y * 0.8;
  float q = (p.x * 0.8 - p.y * 0.6) * 26.0;
  float id = floor(q);
  float h = fract(sin(id * 12.9898) * 43758.5453);
  float lane = 1.0 - smoothstep(0.0, 0.12, abs(fract(q) - 0.5));
  float spd = 1.0 + floor(h * 3.0);
  float pos = fract(s * 0.8 + h + time * spd);
  float streak = smoothstep(0.0, 0.3, pos) * smoothstep(0.5, 0.3, pos);
  float on = step(0.45, h);
  return c1.rgb * lane * streak * on * 0.35;
}

void main() {
  vec2 p = qt_TexCoord0;
  float ph = time * TAU;
  vec3 col = kind < 0.5 ? aurora(p, ph) : kind < 1.5 ? arcade(p, ph) : kind < 2.5 ? reticle(p, ph) : speed(p, ph);
  float edge = smoothstep(0.0, 0.08, p.x) * smoothstep(1.0, 0.92, p.x) * smoothstep(0.0, 0.08, p.y) * smoothstep(1.0, 0.92, p.y);
  float xabs = offx + p.x * (aspect * hpx);
  float feather = 1.0 - smoothstep(120.0 * fsc, 250.0 * fsc, abs(xabs - fcx));   // symmetric about the mouse column
  vec2 ap = vec2(offx, offy) + p * vec2(aspect * hpx, hpx);
  vec2 hs = vec2(cardW, cardH) * 0.5;
  vec2 qd = abs(ap - hs) - (hs - vec2(cardR));
  float sd = length(max(qd, 0.0)) + min(max(qd.x, qd.y), 0.0) - cardR;   // < 0 inside the card
  float inside = smoothstep(0.0, 1.0, clamp(-sd / 24.0, 0.0, 1.0));
  vec3 o = col * edge * feather * inside;
  if (lite > 0.5) {
    float m = max(max(o.r, o.g), o.b);
    // a soft pastel wash: low ceiling and a long ramp, so the band fades out instead of ending in grey blots
    float a = 0.42 * smoothstep(0.0, 0.35, m);
    vec3 tint = m > 0.0001 ? o / m : vec3(0.0);
    fragColor = vec4(tint * 0.92 * a, a) * qt_Opacity;   // premultiplied, normal blend
  } else {
    fragColor = vec4(o, 0.0) * qt_Opacity;               // additive light on a dark card
  }
}
