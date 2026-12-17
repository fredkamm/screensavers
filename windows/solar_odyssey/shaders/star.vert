#version 330 core

layout(location = 0) in vec3 in_position;
layout(location = 1) in vec3 in_color;
layout(location = 2) in float in_size;

uniform mat4 u_view_proj;
uniform vec3 u_camera;
uniform float u_lock_radius;

out vec3 v_color;

void main() {
    vec3 world = in_position;
    if (u_lock_radius > 0.0) {
        world = u_camera + normalize(in_position) * u_lock_radius;
    }
    vec4 clip = u_view_proj * vec4(world, 1.0);
    gl_Position = clip;
    float scale = u_lock_radius > 0.0 ? 1.0 : clamp(90.0 / max(clip.w, 0.5), 0.4, 2.6);
    gl_PointSize = in_size * scale;
    v_color = in_color;
}
