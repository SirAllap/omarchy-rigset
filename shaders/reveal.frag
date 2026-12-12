#version 440
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
  mat4 qt_Matrix;
  float qt_Opacity;
  vec2 center;   // in item pixels
  vec2 size;     // item size in pixels
  float radius;
  float invert;  // 1 = keep what is outside the circle
};
layout(binding = 1) uniform sampler2D source;

void main() {
  vec2 px = qt_TexCoord0 * size;
  float d = length(px - center) - radius;
  float inside = 1.0 - smoothstep(-0.5, 0.5, d);
  float k = invert > 0.5 ? 1.0 - inside : inside;
  fragColor = texture(source, qt_TexCoord0) * k * qt_Opacity;
}
