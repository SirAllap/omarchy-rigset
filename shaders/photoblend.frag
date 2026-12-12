#version 440
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
  mat4 qt_Matrix;
  float qt_Opacity;
  vec2 texel;     // one displayed pixel in texture space
  float feather;  // edge feather radius in displayed px (0 = off)
  float gain;     // brightness multiplier (dark themes < 1)
  float sat;      // saturation multiplier
  float mult;     // 0..1: multiply toward the panel hue
  float rim;      // 0..1: faint accent rim light on the edge
  vec4 panel;     // panel background (hue only)
  vec4 accent;    // theme accent
};
layout(binding = 1) uniform sampler2D source;

vec3 unp(vec4 c) { return c.a > 0.001 ? c.rgb / c.a : vec3(0.0); }

void main() {
  vec4 c = texture(source, qt_TexCoord0);
  vec2 o = texel * max(feather, 0.0);
  // 3x3 ring around the pixel: min alpha (erode), mean alpha (blur), alpha^3-weighted interior colour (defringe)
  float mn = c.a, sm = c.a;
  vec3 ci = unp(c) * c.a * c.a * c.a; float wi = c.a * c.a * c.a;
  for (int i = -1; i <= 1; i++) for (int j = -1; j <= 1; j++) {
    if (i == 0 && j == 0) continue;
    vec4 n = texture(source, qt_TexCoord0 + vec2(float(i), float(j)) * o);
    mn = min(mn, n.a); sm += n.a;
    float w = n.a * n.a * n.a; ci += unp(n) * w; wi += w;
  }
  float mean = sm / 9.0;
  float edge = feather > 0.0 ? 1.0 - smoothstep(0.55, 1.0, mn) : 0.0;     // 1 on the outermost pixels
  float a = c.a;
  if (feather > 0.0) a *= smoothstep(0.2, 0.9, mix(mn, mean, 0.5));      // eroded and softened alpha
  vec3 col = unp(c);
  if (wi > 0.0001) {
    vec3 inner = ci / wi;
    col = mix(col, min(col, inner * 1.02), edge);   // a halo can only be brighter than the body: pull it down
    col = mix(col, inner, edge * 0.6);              // and take the body colour on the very edge
  }
  float l = dot(col, vec3(0.2126, 0.7152, 0.0722));
  col = mix(vec3(l), col, sat) * gain;
  vec3 hue = panel.rgb / max(max(max(panel.r, panel.g), panel.b), 0.001);
  col = mix(col, col * hue, mult);
  col += accent.rgb * rim * edge * a;
  col = clamp(col, 0.0, 1.0);
  fragColor = vec4(col * a, a) * qt_Opacity;
}
