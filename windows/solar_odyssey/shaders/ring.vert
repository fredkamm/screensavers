#version 330 core

layout(location = 0) in vec3 in_position;
layout(location = 1) in vec3 in_normal;
layout(location = 2) in vec2 in_uv;

uniform mat4 u_mvp;
uniform mat4 u_model;
uniform mat3 u_normal_mat;

out vec3 v_world;
out vec3 v_normal;
out vec2 v_uv;
out vec3 v_local;

void main() {
    v_local = in_position;
    v_world = (u_model * vec4(in_position, 1.0)).xyz;
    v_normal = normalize(u_normal_mat * in_normal);
    v_uv = in_uv;
    gl_Position = u_mvp * vec4(in_position, 1.0);
}
