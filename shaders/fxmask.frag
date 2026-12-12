#version 440
// The effect times the alpha of a soft radial sprite: every side reaches 0 before the box edge,
// so the box an effect is drawn in never shows as a straight line.
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf { mat4 qt_Matrix; float qt_Opacity; };
layout(binding = 1) uniform sampler2D source;
layout(binding = 2) uniform sampler2D maskSource;
void main() {
    fragColor = texture(source, qt_TexCoord0) * texture(maskSource, qt_TexCoord0).a * qt_Opacity;
}
