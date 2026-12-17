#version 330 core

in vec3 v_world;
in vec3 v_normal;
in vec2 v_uv;

uniform sampler2D u_day;
uniform sampler2D u_night;
uniform sampler2D u_clouds;
uniform vec3 u_light_pos;
uniform vec3 u_camera;
uniform vec3 u_ambient;
uniform float u_time;
uniform float u_specular;
uniform float u_wrap;
uniform int u_mode;
uniform int u_has_rings;
uniform vec3 u_center;
uniform vec3 u_axis;
uniform float u_ring_inner;
uniform float u_ring_outer;

out vec4 fragColor;

float ring_shadow(float lit) {
    float shadow = 1.0;
    if (u_has_rings != 0) {
        vec3 axis = normalize(u_axis);
        vec3 rel = v_world - u_center;
        vec3 sun = u_light_pos - u_center;
        float height = dot(rel, axis);
        float sun_height = dot(sun, axis);
        float span = sun_height - height;
        float along = -height / span;
        vec3 hit = rel + (sun - rel) * along;
        float radial = length(hit - axis * dot(hit, axis));
        bool crosses = height * sun_height < 0.0 && abs(span) > 0.0001 && along > 0.0 && along < 1.0;
        bool on_ring = radial > u_ring_inner && radial < u_ring_outer;
        shadow = (crosses && on_ring) ? 0.28 : 1.0;
    }
    return shadow * (0.999 + 0.001 * lit);
}

void main() {
    vec3 normal = normalize(v_normal);
    vec3 light_dir = normalize(u_light_pos - v_world);
    vec3 view_dir = normalize(u_camera - v_world);
    float ndl = dot(normal, light_dir);
    float lit = clamp(ndl, 0.0, 1.0);
    float wrap = clamp(ndl * 0.9 + u_wrap, 0.0, 1.0);
    float shade = lit * 0.88 + wrap * 0.12;
    float shadow = ring_shadow(lit);
    vec3 day = texture(u_day, v_uv).rgb;

    if (u_mode == 0) {
        float flow = sin(v_uv.x * 46.0 + u_time * 0.07) * sin(v_uv.y * 34.0 - u_time * 0.05);
        float fine = sin((v_uv.x * 1.7 + v_uv.y) * 80.0 + u_time * 0.13);
        float gran = 0.86 + 0.10 * flow + 0.05 * fine;
        vec3 hot = day * vec3(1.15, 0.92, 0.7);
        fragColor = vec4(hot * (4.8 * gran), 1.0);
        return;
    }

    vec3 color;
    if (u_mode == 2) {
        vec3 night = texture(u_night, v_uv).rgb;
        vec3 clouds = texture(u_clouds, v_uv).rgb;
        float cover = smoothstep(0.035, 0.30, dot(clouds, vec3(0.333)));
        float lamp = smoothstep(0.02, 0.16, max(night.r, night.g) - night.b);
        float dark = 1.0 - smoothstep(-0.02, 0.25, lit);
        float ocean = smoothstep(0.02, 0.14, day.b - max(day.r, day.g));
        vec3 ground = day * shade * (1.0 - cover * 0.7);
        vec3 cities = vec3(1.0, 0.78, 0.42) * lamp * dark * (1.0 - cover * 0.8) * 1.35;
        vec3 half_dir = normalize(light_dir + view_dir);
        float glint = pow(clamp(dot(normal, half_dir), 0.0, 1.0), 96.0) * ocean * lit;
        color = ground + cities + vec3(0.62, 0.78, 1.0) * glint * 0.7;
    } else if (u_mode == 3) {
        vec3 haze = texture(u_clouds, v_uv).rgb;
        color = mix(day, haze, 0.88) * shade;
    } else if (u_mode == 4) {
        float bands = 0.5 + 0.5 * sin(v_uv.y * 18.0 + sin(v_uv.x * 6.0) * 1.4 + u_time * 0.02);
        float mottled = 0.5 + 0.5 * sin(v_world.x * 0.8 + v_world.z * 1.1);
        vec3 haze = mix(vec3(0.38, 0.18, 0.06), vec3(0.82, 0.48, 0.18), clamp(bands * 0.72 + mottled * 0.28, 0.0, 1.0));
        color = haze * shade;
    } else if (u_mode == 5) {
        float lum = dot(texture(u_clouds, v_uv).rgb, vec3(0.333));
        float cover = smoothstep(0.03, 0.26, lum);
        float alpha = cover * mix(0.34, 0.94, smoothstep(0.0, 0.35, lit));
        vec3 white = vec3(0.93, 0.96, 1.0) * (0.2 + 0.8 * lit);
        fragColor = vec4(white * shadow, alpha);
        return;
    } else {
        color = day * shade;
        if (u_specular > 0.0) {
            vec3 half_dir = normalize(light_dir + view_dir);
            float gloss = mix(28.0, 72.0, clamp(u_specular, 0.0, 1.0));
            float spec = pow(clamp(dot(normal, half_dir), 0.0, 1.0), gloss) * u_specular * lit;
            float fres = pow(1.0 - clamp(dot(normal, view_dir), 0.0, 1.0), 4.0) * u_specular * 0.12 * lit;
            color += vec3(0.82, 0.88, 0.96) * (spec + fres);
        }
    }

    color = color * shadow + day * u_ambient;
    fragColor = vec4(color, 1.0);
}
