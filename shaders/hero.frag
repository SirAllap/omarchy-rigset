#version 440
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
  mat4 qt_Matrix;
  float qt_Opacity;
  vec4 tint;
  vec2 texel;
  float rimR;
  float add;     // 1 = additive light (dark themes), 0 = normal blend
  float bounce;  // strength of the base bounce light
  vec2 light;    // tilt-driven light (-1..1): moves the specular and weights the rim, so the photo reads as a lit solid
};
layout(binding = 1) uniform sampler2D src;

// Light on the mouse, computed from its own alpha: a rim on the silhouette
// edge (strong at the sides and bottom), a bounce from the floor, a soft sheen.
void main() {
  vec2 uv = qt_TexCoord0;
  float a = texture(src, uv).a;
  float s = 0.0;
  for (int i = 0; i < 12; i++) {
    float ang = 6.2831853 * float(i) / 12.0;
    s += texture(src, uv + vec2(cos(ang), sin(ang)) * texel * rimR).a;
    s += texture(src, uv + vec2(cos(ang), sin(ang)) * texel * rimR * 0.5).a;
  }
  float rim = clamp(a * (1.0 - s / 24.0) * 2.2, 0.0, 1.0);
  // rim brighter on the edge that faces the light
  vec2 n = normalize(uv - vec2(0.5, 0.5) + 1e-4);
  rim *= 0.75 + 0.6 * clamp(dot(n, -light), -0.5, 1.0);
  float vm = uv.y < 0.45 ? mix(0.05, 0.5, uv.y / 0.45) : mix(0.5, 1.0, (uv.y - 0.45) / 0.55);
  vec3 c = tint.rgb * rim * vm;
  // bounce: ellipse at the base and two side ellipses
  float b1 = clamp(1.0 - length(vec2((uv.x - 0.5) / 0.62, (uv.y - 1.04) / 0.42)) / 0.72, 0.0, 1.0);
  float b2 = clamp(1.0 - length(vec2((uv.x - 0.0) / 0.22, (uv.y - 0.70) / 0.38)) / 0.75, 0.0, 1.0);
  float b3 = clamp(1.0 - length(vec2((uv.x - 1.0) / 0.22, (uv.y - 0.70) / 0.38)) / 0.75, 0.0, 1.0);
  c += tint.rgb * a * (bounce * b1 + 0.38 * (b2 + b3));
  // sheen: faint white wash on the top shell, symmetric about the centre axis
  float sh = clamp(1.0 - uv.y / 0.30, 0.0, 1.0) * clamp(1.0 - abs(uv.x - 0.5) * 1.6, 0.0, 1.0);
  c += vec3(1.0) * a * sh * 0.07;
  // moving specular: a soft oval highlight on the shell that slides against the tilt
  vec2 hp = vec2(0.5 - light.x * 0.28, 0.30 - light.y * 0.20);
  float spec = exp(-pow(length((uv - hp) * vec2(1.6, 1.0)) / 0.20, 2.0));
  c += vec3(1.0) * a * spec * 0.11 * clamp(length(light) * 1.4, 0.0, 1.0);
  float k = max(c.r, max(c.g, c.b));
  vec4 o = add > 0.5 ? vec4(c, 0.0) : vec4(c * 0.65, min(1.0, k * 0.65));
  fragColor = o * qt_Opacity;
}
