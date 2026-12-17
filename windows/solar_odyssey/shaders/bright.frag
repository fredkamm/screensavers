#version 330 core

in vec2 v_uv;

uniform sampler2D u_hdr;
uniform float u_threshold;

out vec4 fragColor;

void main() {
    vec3 color = texture(u_hdr, v_uv).rgb;
    fragColor = vec4(max(color - vec3(u_threshold), 0.0), 1.0);
}
