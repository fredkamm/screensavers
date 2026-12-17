#version 330 core

in vec2 v_uv;

uniform sampler2D u_hdr;
uniform sampler2D u_bloom;
uniform float u_exposure;
uniform float u_bloom_strength;

out vec4 fragColor;

vec3 aces(vec3 x) {
    return clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0);
}

void main() {
    vec3 hdr = texture(u_hdr, v_uv).rgb;
    vec3 bloom = texture(u_bloom, v_uv).rgb;
    vec3 color = (hdr + bloom * u_bloom_strength) * u_exposure;
    color = pow(aces(color), vec3(1.0 / 2.2));
    fragColor = vec4(color, 1.0);
}
