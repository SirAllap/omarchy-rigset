#version 440
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
  mat4 qt_Matrix;
  float qt_Opacity;
  float cx;   // stage centre (fraction of the width): the fade is symmetric about it
  float x0;   // half-width (fraction) where the fade starts
  float x1;   // half-width (fraction) where it reaches zero
};
layout(binding = 1) uniform sampler2D source;

void main() {
  float d = abs(qt_TexCoord0.x - cx);
  float t = clamp((d - x0) / (x1 - x0), 0.0, 1.0);
  float k = 1.0 - t * t * (3.0 - 2.0 * t);
  float tp = clamp(qt_TexCoord0.y / 0.12, 0.0, 1.0);   // and to zero at the top edge
  k *= tp * tp * (3.0 - 2.0 * tp);
  fragColor = texture(source, qt_TexCoord0) * k * qt_Opacity;
}
