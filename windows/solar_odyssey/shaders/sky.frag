#version 330 core

in vec3 v_world;

uniform vec3 u_camera;

out vec4 fragColor;

void main() {
    vec3 dir = normalize(v_world - u_camera);
    vec3 galactic = normalize(vec3(
        dir.x * 0.22 + dir.z * 0.97,
        dir.y * 0.84 - dir.z * 0.42 + dir.x * 0.12,
        -dir.x * 0.96 + dir.y * 0.18 + dir.z * 0.16
    ));
    float latitude = galactic.y;
    float band = exp(-latitude * latitude * 42.0);
    float longitude = atan(galactic.z, galactic.x);
    float clumps = 0.55 + 0.45 * sin(longitude * 6.0 + galactic.x * 4.0) * sin(galactic.z * 5.0 - longitude * 2.5);
    float dust = smoothstep(0.25, 0.85, 0.5 + 0.5 * sin(longitude * 2.2 + latitude * 8.0));
    vec3 core_dir = normalize(vec3(0.62, 0.06, 0.78));
    float core = exp(-dot(dir - core_dir, dir - core_dir) * 14.0);
    vec3 milk = vec3(0.28, 0.32, 0.48) * band * clumps;
    milk *= mix(1.0, 0.35, dust * band);
    vec3 bulge = vec3(0.55, 0.42, 0.26) * core * 0.28;
    vec3 space = vec3(0.012, 0.014, 0.024);
    fragColor = vec4(space + milk * 0.22 + bulge * 0.55, 1.0);
}
