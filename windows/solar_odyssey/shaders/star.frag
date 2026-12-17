#version 330 core

in vec3 v_color;

out vec4 fragColor;

void main() {
    vec2 coord = gl_PointCoord * 2.0 - 1.0;
    float dist = dot(coord, coord);
    if (dist > 1.0) {
        discard;
    }
    float glow = exp(-dist * 2.6);
    fragColor = vec4(v_color * glow, 1.0);
}
