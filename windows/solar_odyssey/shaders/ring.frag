#version 330 core

in vec3 v_world;
in vec3 v_normal;
in vec2 v_uv;
in vec3 v_local;

uniform sampler2D u_ring;
uniform vec3 u_light_pos;
uniform vec3 u_camera;
uniform vec3 u_center;
uniform float u_planet_radius;
uniform float u_inner;
uniform float u_outer;

out vec4 fragColor;

void main() {
    float radius = length(v_local.xz);
    float along = clamp((radius - u_inner) / (u_outer - u_inner), 0.0, 1.0);
    vec4 tex = texture(u_ring, vec2(along, 0.5));
    if (tex.a < 0.03) {
        discard;
    }
    vec3 normal = normalize(gl_FrontFacing ? v_normal : -v_normal);
    vec3 light_dir = normalize(u_light_pos - v_world);
    vec3 view_dir = normalize(u_camera - v_world);
    float lit = clamp(dot(normal, light_dir), 0.0, 1.0);
    float scatter = pow(clamp(dot(view_dir, light_dir), 0.0, 1.0), 2.2);
    float grazing = 0.55 + 0.45 * abs(dot(normal, view_dir));

    vec3 to_center = u_center - v_world;
    vec3 sun_dir = light_dir;
    float along_ray = dot(to_center, sun_dir);
    float closest = dot(to_center, to_center) - along_ray * along_ray;
    float limit = u_planet_radius * u_planet_radius;
    float shadow = 1.0;
    if (along_ray > 0.0 && closest < limit) {
        shadow = 0.12;
    }

    vec3 color = tex.rgb * (lit * 1.45 + 0.05 + scatter * 0.4) * grazing * shadow;
    fragColor = vec4(color, tex.a * 0.95);
}
