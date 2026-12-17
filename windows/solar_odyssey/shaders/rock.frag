#version 330 core

in vec3 v_world;
in vec3 v_normal;
in vec3 v_color;

uniform vec3 u_light_pos;
uniform vec3 u_ambient;

out vec4 fragColor;

void main() {
    vec3 normal = normalize(v_normal);
    float ndl = dot(normal, normalize(u_light_pos - v_world));
    float lit = clamp(ndl, 0.0, 1.0);
    float wrap = clamp(ndl * 0.82 + 0.04, 0.0, 1.0);
    float shade = lit * 0.82 + wrap * 0.18;
    fragColor = vec4(v_color * shade + v_color * u_ambient, 1.0);
}
