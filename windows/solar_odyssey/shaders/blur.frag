#version 330 core

in vec2 v_uv;

uniform sampler2D u_image;
uniform vec2 u_direction;

out vec4 fragColor;

void main() {
    vec3 color = texture(u_image, v_uv).rgb * 0.227027;
    color += texture(u_image, v_uv + u_direction * 1.384615).rgb * 0.316216;
    color += texture(u_image, v_uv - u_direction * 1.384615).rgb * 0.316216;
    color += texture(u_image, v_uv + u_direction * 3.230769).rgb * 0.070270;
    color += texture(u_image, v_uv - u_direction * 3.230769).rgb * 0.070270;
    fragColor = vec4(color, 1.0);
}
