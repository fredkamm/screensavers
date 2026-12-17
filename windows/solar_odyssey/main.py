"""Solar Odyssey.

`python windows/solar_odyssey/main.py` opens the primary display and closes
on Escape. The flight is one continuous journey; it is not a scale model.

Development flags jump to a destination, speed the clock up, cap the frame
rate at 30, or cover every attached monitor. `--capture`, `--record`, and
`--benchmark` use the same renderer without leaving the pictures on screen.
"""

from __future__ import annotations

import argparse
import ctypes
import subprocess
import sys
import time
from pathlib import Path

if not getattr(sys, "frozen", False):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
import pygame

from camera import DESTINATIONS, Pose
from display import Region, layout_viewports, open_gl_window, regions_from_host, window_size
from engine import Engine
from geometry import look_at, normalize


def main(argv: list[str] | None = None) -> int:
    args = _parse(argv)
    if args.capture:
        return _capture()
    if args.benchmark:
        return _benchmark()
    if args.record:
        return _record(args)
    return _run(args)


def _parse(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Solar Odyssey development viewer")
    parser.add_argument("--destination", choices=DESTINATIONS, help="Start at this visit")
    parser.add_argument("--speed", type=float, default=1.0, help="Multiply the journey clock")
    parser.add_argument("--fps", type=int, choices=(30, 60), default=60, help="Frame cap")
    parser.add_argument("--all-monitors", action="store_true", help="One window across every display")
    parser.add_argument("--capture", action="store_true", help="Write the stills in screenshots/")
    parser.add_argument("--record", action="store_true", help="Write a 30 second MP4 of engine frames")
    parser.add_argument("--benchmark", action="store_true", help="Time offscreen frames and exit")
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    if args.speed <= 0:
        parser.error("Speed must be positive.")
    return args


def _run(args: argparse.Namespace) -> int:
    import moderngl

    context, regions = open_gl_window(args.all_monitors)
    print(f"OpenGL {context.version_code} on {context.info.get('GL_RENDERER', 'unknown')}", flush=True)
    engine = Engine(context, speed=args.speed, destination=args.destination)
    viewports = layout_viewports(regions)
    clock = pygame.time.Clock()
    refreshed = time.monotonic()
    try:
        while True:
            dt = clock.tick(args.fps) / 1000.0
            if _escape_pressed():
                return 0
            if args.all_monitors and time.monotonic() - refreshed > 2.0:
                viewports, engine, context = _refresh(engine, context, args, viewports)
                refreshed = time.monotonic()
            engine.update(dt)
            engine.render(viewports)
            pygame.display.flip()
    finally:
        _shutdown()


def _refresh(engine: Engine, context, args, viewports):
    """Rebuild viewports when the desktop changes. Recreate GL only if the window must resize."""
    import moderngl

    try:
        regions = regions_from_host()
    except Exception:
        return viewports, engine, context
    size = window_size(regions)
    surface = pygame.display.get_surface()
    if surface is None:
        return viewports, engine, context
    if surface.get_size() != size:
        pygame.display.set_mode(size, pygame.OPENGL | pygame.DOUBLEBUF | pygame.NOFRAME)
        context = moderngl.create_context()
        engine = Engine(context, speed=args.speed, destination=args.destination)
    return layout_viewports(regions), engine, context


def _escape_pressed() -> bool:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            return True
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            return True
    return False


def _capture() -> int:
    import moderngl

    pygame.init()
    context = moderngl.create_context(standalone=True, require=330)
    print(f"OpenGL {context.version_code} on {context.info.get('GL_RENDERER', 'unknown')}", flush=True)
    engine = Engine(context)
    out = Path(__file__).resolve().parent / "screenshots"
    out.mkdir(exist_ok=True)
    shots = (
        ("sun_corona.png", "sun", "flyby", 0.5, False),
        ("earth_moon.png", "earth", "flyby", 0.06, False),
        ("earth_horizon.png", "earth", "flyby", 0.5, False),
        ("mars.png", "mars", "flyby", 0.48, False),
        ("belt.png", "belt", "flyby", 0.5, False),
        ("jupiter_moons.png", "jupiter", "flyby", 0.12, False),
        ("saturn_rings.png", "saturn", "flyby", 0.42, False),
        ("neptune.png", "neptune", "flyby", 0.45, False),
        ("multi_monitor.png", "saturn", "flyby", 0.42, True),
    )
    for name, destination, phase, fraction, multi in shots:
        engine.journey.seek(destination, phase, fraction)
        engine.pose = engine.journey.pose(1.0 / 60.0)
        pose = engine.pose
        if multi:
            regions = [
                Region(0, 0, 1280, 720, "left", True),
                Region(1280, 0, 1280, 720, "right", False),
            ]
            pose = _shift_toward_edge(pose)
        else:
            regions = [Region(0, 0, 1600, 900, "shot", True)]
        _save_frame(engine, context, regions, pose, out / name)
        print(f"wrote {name}", flush=True)
    context.release()
    _shutdown()
    return 0


def _shift_toward_edge(pose: Pose) -> Pose:
    """Slide the eye so the subject sits on the shared edge of two monitors."""
    forward = normalize(pose.target - pose.position)
    right = normalize(np.cross(forward, np.array([0.0, 1.0, 0.0])))
    distance = float(np.linalg.norm(pose.target - pose.position))
    position = pose.position - right * distance * 0.42
    return Pose(position, pose.target, look_at(position, pose.target, np.array([0.0, 1.0, 0.0])))


def _save_frame(engine: Engine, context, regions, pose: Pose, path: Path) -> None:
    width, height = window_size(regions)
    color = context.texture((width, height), 3)
    depth = context.depth_renderbuffer((width, height))
    frame = context.framebuffer(color_attachments=[color], depth_attachment=depth)
    engine.render(layout_viewports(regions), pose, target=frame)
    context.finish()
    raw = frame.read(components=3, alignment=1)
    image = pygame.image.frombytes(raw, (width, height), "RGB", True)
    pygame.image.save(image, str(path))
    frame.release()
    color.release()
    depth.release()


def _record(args: argparse.Namespace) -> int:
    """Write 30 seconds of engine frames. This is a development capture, not a playback mode."""
    import imageio_ffmpeg
    import moderngl

    pygame.init()
    context = moderngl.create_context(standalone=True, require=330)
    engine = Engine(context, speed=args.speed, destination=args.destination)
    width, height = 1280, 720
    regions = [Region(0, 0, width, height, "record", True)]
    viewports = layout_viewports(regions)
    color = context.texture((width, height), 3)
    depth = context.depth_renderbuffer((width, height))
    frame = context.framebuffer(color_attachments=[color], depth_attachment=depth)
    out = Path(__file__).resolve().parent / "screenshots"
    out.mkdir(exist_ok=True)
    path = out / "preview.mp4"
    command = [
        imageio_ffmpeg.get_ffmpeg_exe(),
        "-y",
        "-f", "rawvideo",
        "-vcodec", "rawvideo",
        "-s", f"{width}x{height}",
        "-pix_fmt", "rgb24",
        "-r", "30",
        "-i", "-",
        "-an",
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-crf", "18",
        str(path),
    ]
    process = subprocess.Popen(command, stdin=subprocess.PIPE)
    frames = 30 * 30
    try:
        for index in range(frames):
            engine.update(1.0 / 30.0)
            engine.render(viewports, target=frame)
            raw = frame.read(components=3, alignment=1)
            image = np.frombuffer(raw, dtype=np.uint8).reshape(height, width, 3)
            process.stdin.write(np.ascontiguousarray(np.flipud(image)).tobytes())
    finally:
        process.stdin.close()
        code = process.wait()
        frame.release()
        color.release()
        depth.release()
        context.release()
        _shutdown()
    print(f"wrote {path.name} ({code})", flush=True)
    return 0 if code == 0 else code


def _benchmark() -> int:
    import moderngl

    pygame.init()
    context = moderngl.create_context(standalone=True, require=330)
    engine = Engine(context)
    print(f"OpenGL {context.version_code} on {context.info.get('GL_RENDERER', 'unknown')}", flush=True)
    before = _working_set()
    single = _time_layout(engine, context, [Region(0, 0, 2560, 1440, "primary", True)], frames=180)
    middle = _working_set()
    multi = _time_layout(
        engine,
        context,
        [
            Region(0, 0, 2560, 1440, "primary", True),
            Region(2560, 100, 1920, 1080, "side", False),
        ],
        frames=120,
    )
    after = _working_set()
    context.release()
    _shutdown()
    print(
        f"2560x1440  {single[0]:.1f} FPS  {single[1]:.2f} ms  "
        f"working set {before / 1e6:.0f} -> {middle / 1e6:.0f} MB"
    )
    print(
        f"2560x1440+1920x1080  {multi[0]:.1f} FPS  {multi[1]:.2f} ms  "
        f"working set {middle / 1e6:.0f} -> {after / 1e6:.0f} MB"
    )
    return 0


def _time_layout(engine: Engine, context, regions, frames: int) -> tuple[float, float]:
    width, height = window_size(regions)
    color = context.texture((width, height), 3)
    depth = context.depth_renderbuffer((width, height))
    frame = context.framebuffer(color_attachments=[color], depth_attachment=depth)
    viewports = layout_viewports(regions)
    engine.update(1.0 / 60.0)
    engine.render(viewports, target=frame)
    context.finish()
    started = time.perf_counter()
    for _ in range(frames):
        engine.update(1.0 / 60.0)
        engine.render(viewports, target=frame)
    context.finish()
    elapsed = time.perf_counter() - started
    frame.release()
    color.release()
    depth.release()
    fps = frames / elapsed if elapsed > 0 else 0.0
    return fps, (elapsed / frames) * 1000.0


def _working_set() -> int:
    class Counters(ctypes.Structure):
        _fields_ = [
            ("cb", ctypes.c_ulong),
            ("PageFaultCount", ctypes.c_ulong),
            ("PeakWorkingSetSize", ctypes.c_size_t),
            ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t),
            ("PeakPagefileUsage", ctypes.c_size_t),
        ]

    counters = Counters()
    counters.cb = ctypes.sizeof(counters)
    get_process = ctypes.windll.kernel32.GetCurrentProcess
    get_process.restype = ctypes.c_void_p
    info = ctypes.windll.psapi.GetProcessMemoryInfo
    info.argtypes = [ctypes.c_void_p, ctypes.POINTER(Counters), ctypes.c_ulong]
    info.restype = ctypes.c_int
    if not info(get_process(), ctypes.byref(counters), counters.cb):
        return 0
    return int(counters.WorkingSetSize)


def _shutdown() -> None:
    if pygame.get_init():
        pygame.mouse.set_visible(True)
        pygame.quit()


if __name__ == "__main__":
    raise SystemExit(main())
