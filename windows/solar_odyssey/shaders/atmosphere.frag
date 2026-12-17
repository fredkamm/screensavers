#version 330 core

in vec3 v_world;

uniform vec3 u_light_pos;
uniform vec3 u_camera;
uniform vec3 u_center;
uniform vec3 u_color;
uniform float u_strength;
uniform float u_power;
uniform float u_mie;
uniform float u_body_radius;
uniform float u_corona;

out vec4 fragColor;

void main() {
    vec3 ray = normalize(v_world - u_camera);
    vec3 to_center = u_center - u_camera;
    float along = dot(to_center, ray);
    vec3 closest = u_camera + ray * max(along, 0.0);
    float impact = length(closest - u_center);
    float shell = max(length(v_world - u_center), u_body_radius + 0.001);
    float body = max(u_body_radius, 0.001);
    vec3 outward = normalize(closest - u_center);
    vec3 light_dir = normalize(u_light_pos - u_center);
    float day = smoothstep(-0.15, 0.45, dot(outward, light_dir));
    float span = max(shell - body, 0.001);
    float x = clamp((impact - body) / span, 0.0, 1.0);

    if (u_corona > 0.5) {
        float glow = exp(-x * 2.8) * smoothstep(1.0, 0.02, x);
        glow *= smoothstep(body * 0.9, body * 1.08, impact);
        vec3 color = u_color * glow * u_strength;
        color += vec3(1.0, 0.72, 0.35) * exp(-x * 8.0) * glow * u_mie;
        if (max(color.r, max(color.g, color.b)) < 0.005) {
            discard;
        }
        fragColor = vec4(color, 1.0);
        return;
    }

    float limb = exp(-x * max(u_power, 0.8)) * smoothstep(1.0, 0.2, x);
    float haze = smoothstep(body * 1.01, body * 0.9, impact) * day * 0.025;
    vec3 color = u_color * (limb * day + haze) * u_strength;
    float forward = pow(clamp(dot(-ray, light_dir), 0.0, 1.0), 14.0);
    color += vec3(1.0, 0.86, 0.68) * forward * limb * day * u_mie * u_strength;
    if (max(color.r, max(color.g, color.b)) < 0.004) {
        discard;
    }
    fragColor = vec4(color, 1.0);
}
