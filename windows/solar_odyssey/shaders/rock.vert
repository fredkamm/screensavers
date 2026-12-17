#version 330 core

layout(location = 0) in vec3 in_position;
layout(location = 1) in vec3 in_normal;
layout(location = 3) in vec4 in_col0;
layout(location = 4) in vec4 in_col1;
layout(location = 5) in vec4 in_col2;
layout(location = 6) in vec4 in_col3;
layout(location = 7) in vec4 in_color;

uniform mat4 u_view_proj;

out vec3 v_world;
out vec3 v_normal;
out vec3 v_color;

void main() {
    mat4 model = mat4(in_col0, in_col1, in_col2, in_col3);
    vec4 world = model * vec4(in_position, 1.0);
    v_world = world.xyz;
    v_normal = normalize(mat3(model) * in_normal);
    v_color = in_color.rgb;
    gl_Position = u_view_proj * world;
}
