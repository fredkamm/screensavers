"""Snowfall scene. The Windows host owns the window and the input policy."""

import pygame

from accumulation import Composer, DepositGrid
from atmosphere import Atmosphere
from constants import DEFAULT_FRAME_RATE, FADE_SECONDS, FRAME_RATES, REFERENCE_HEIGHT
from snow import SnowField, SnowRenderer
from weather import WeatherSnapshot, WeatherState, fall_factor


def simulation_steps(dt: float, time_scale: float) -> tuple[float, float]:
    """Split a frame into real flake time and accelerated storm time.

    The rate switch moves the weather clock. Flakes always integrate real
    time, so a faster storm does not throw them across the screen.
    """
    if dt <= 0.0:
        return 0.0, 0.0
    real = dt if dt < 0.25 else 0.25
    weather = real * time_scale
    if weather > 2.0:
        weather = 2.0
    return real, weather


def cover_rect(source_size: tuple[int, int], screen_size: tuple[int, int]) -> tuple[int, int, int, int]:
    """Return the cover-scaled size and the top-left used for every plate.

    One scale is applied to both axes. The picture is large enough to cover
    the display, and the extra edge is cropped by centering. Masks and
    backgrounds share this transform because they share the source pixels.
    """
    source_width, source_height = source_size
    screen_width, screen_height = screen_size
    scale = max(screen_width / source_width, screen_height / source_height)
    width = max(1, round(source_width * scale))
    height = max(1, round(source_height * scale))
    return width, height, (screen_width - width) // 2, (screen_height - height) // 2


class _Deposits:
    """Where flakes crossed the snowline, stored on a coarse grid."""

    def __init__(self, width: int, height: int) -> None:
        self.cols = 96
        self.rows = max(1, round(self.cols * height / max(1, width)))
        self.values = [0.0] * (self.cols * self.rows)
        self.landed = 0
        self.width = max(1, width)
        self.height = max(1, height)

    def add(self, x: float, y: float) -> None:
        column = int(x / self.width * self.cols)
        row = int(y / self.height * self.rows)
        if row < 0 or row >= self.rows:
            return
        # A landing settles on this column and the ground beside it.
        for offset, weight in ((-2, 0.30), (-1, 0.60), (0, 1.0), (1, 0.60), (2, 0.30)):
            neighbor = column + offset
            if neighbor < 0 or neighbor >= self.cols:
                continue
            index = row * self.cols + neighbor
            self.values[index] = min(1.0, self.values[index] + 0.035 * weight)
        self.landed += 1

    def grid(self) -> DepositGrid | None:
        if self.landed <= 0:
            return None
        return DepositGrid(self.cols, self.rows, list(self.values))


class _Bake:
    """Spread a plate across frames so one rebuild cannot miss the frame budget."""

    def __init__(self, composer: Composer, atmosphere: Atmosphere) -> None:
        self.composer = composer
        self.atmosphere = atmosphere
        self.mode = "idle"
        self.snap: WeatherSnapshot | None = None
        self.plate: pygame.Surface | None = None
        self.key: tuple | None = None

    @property
    def idle(self) -> bool:
        return self.mode == "idle"

    def begin(self, snap: WeatherSnapshot, deposit: DepositGrid | None, key: tuple) -> None:
        self.snap = snap
        self.key = key
        self.plate = None
        self.composer.begin(snap, deposit)
        self.mode = "compose"

    def step(self) -> pygame.Surface | None:
        if self.mode == "compose":
            plate = self.composer.step()
            if plate is not None:
                self.plate = plate
                self.mode = "sky"
            return None
        canvas = self.composer.canvas
        if self.mode == "sky" and self.plate is not None and self.snap is not None:
            self.plate = self.atmosphere.grade_night_into(self.plate, self.snap, canvas)
            self.mode = "horizon"
            return None
        if self.mode == "horizon" and self.plate is not None and self.snap is not None:
            self.plate = self.atmosphere.grade_horizon_into(self.plate, self.snap, canvas)
            self.mode = "haze"
            return None
        if self.mode == "haze" and self.plate is not None and self.snap is not None:
            finished = self.atmosphere.grade_haze_into(self.plate, self.snap, canvas)
            self.plate = None
            self.mode = "idle"
            return finished
        return None


class _GroundLine:
    """Screen-space copy of the composer's snow surface."""

    def __init__(self) -> None:
        self.samples: list[float | None] = []
        self.bucket: tuple | None = None
        self._width = -1

    def at(self, x: float) -> float | None:
        samples = self.samples
        count = len(samples)
        if count == 0:
            return None
        index = int(x)
        if index < 0:
            return None
        if index >= count:
            index = count - 1
        return samples[index]

    def refresh(self, app: "SnowfallApp", snap: WeatherSnapshot, deposits: "_Deposits | None") -> None:
        width = app.screen_width
        if width != self._width or len(self.samples) != width:
            self.samples = [None] * width
            self._width = width
            self.bucket = None
        landed = 0 if deposits is None else deposits.landed // 24
        bucket = (round(snap.depth, 2), round(snap.wind_direction * snap.wind_strength, 2), landed)
        if bucket == self.bucket:
            return
        composer = app.composer
        if composer is None:
            return
        plate_width, plate_height, origin_x, origin_y = app.cover
        if plate_width <= 0:
            return
        grid = None if deposits is None else deposits.grid()
        rows = composer.surface_rows(
            snap.depth, snap.wind_direction, snap.wind_strength, grid, landing=True
        )
        last = len(rows) - 1
        plate_limit = composer.size[1]
        samples = self.samples
        for index in range(width):
            across = (index + 0.5 - origin_x) / plate_width
            if across < 0.0 or across > 1.0 or last < 0:
                samples[index] = None
                continue
            pos = across * last
            column = int(pos)
            if column >= last:
                row = rows[last]
            else:
                frac = pos - column
                row = rows[column] * (1.0 - frac) + rows[column + 1] * frac
            samples[index] = None if row >= plate_limit else origin_y + row / plate_limit * plate_height
        self.bucket = bucket


class SnowfallApp:
    """The winter scene, driven by elapsed time and the flakes that land."""

    def __init__(
        self,
        seed: int = 1,
        start_time: float = 0.0,
        time_scale: float = 1.0,
        frame_rate: int = DEFAULT_FRAME_RATE,
    ) -> None:
        if frame_rate not in FRAME_RATES:
            raise ValueError("frame rate must be 30 or 60")
        if time_scale <= 0.0:
            raise ValueError("time scale must be positive")
        self.seed = seed
        self.start_time = max(0.0, start_time)
        self.time_scale = time_scale
        self.frame_rate = frame_rate
        self.weather = WeatherState()
        self.screen_width = 0
        self.screen_height = 0
        self.cover = (0, 0, 0, 0)
        self.composer: Composer | None = None
        self.atmosphere: Atmosphere | None = None
        self.snow: SnowField | None = None
        self.renderer: SnowRenderer | None = None
        self.deposits: _Deposits | None = None
        self.screen_plate: pygame.Surface | None = None
        self._origin = (0, 0)
        self._bake: _Bake | None = None
        self._baked_key: tuple | None = None
        self._ready: pygame.Surface | None = None
        self._ready_key: tuple | None = None
        self._shown: pygame.Surface | None = None
        self._incoming: pygame.Surface | None = None
        self._queued: pygame.Surface | None = None
        self._slots: list[pygame.Surface] = []
        self._fade = 1.0
        self._ground = _GroundLine()

    def start(self, screen: pygame.Surface) -> None:
        """Load the plates, seek the clock, and draw the opening landscape."""
        self.screen_width, self.screen_height = screen.get_size()
        self.composer = Composer()
        self.atmosphere = Atmosphere(self.composer.sky, self.composer.ground)
        self.cover = cover_rect(self.composer.size, screen.get_size())
        scale = self.screen_height / REFERENCE_HEIGHT
        self.snow = SnowField(self.screen_width, self.screen_height, self.seed, scale)
        self.renderer = SnowRenderer(scale)
        self.deposits = _Deposits(self.screen_width, self.screen_height)
        self._bake = _Bake(self.composer, self.atmosphere)
        self.weather.seek(self.start_time)
        snap = self.weather.snapshot()
        self.snow.fill(snap.intensity, snap.wind_direction)
        plate = self.atmosphere.grade_sky(self.composer.compose(snap, None), snap)
        plate = self.atmosphere.grade_haze(plate, snap)
        self._publish(plate)
        self._baked_key = self._key(snap)
        self._ground.refresh(self, snap, self.deposits)

    def update(self, dt: float) -> None:
        """Advance the storm by dt seconds of real time.

        ``time_scale`` speeds the weather clock only. Flakes keep real-time
        speed, and a finished plate fades in instead of replacing the view.
        """
        if dt <= 0.0 or self.snow is None or self.deposits is None:
            return
        real, weather_dt = simulation_steps(dt, self.time_scale)
        self._advance_fade(real)
        snap = self.weather.snapshot()
        self._ground.refresh(self, snap, self.deposits)
        self.snow.update(
            real,
            intensity=snap.intensity,
            wind_x=snap.wind_direction,
            wind_strength=snap.wind_strength,
            gust=snap.gust,
            ground_at=self._ground.at,
            fall=fall_factor(snap.elapsed),
        )
        for landing_x in self.snow.landings:
            landing_y = self._ground.at(landing_x)
            if landing_y is not None:
                self.deposits.add(landing_x, landing_y)
        self.weather.advance(weather_dt, landed=len(self.snow.landings), width=self.screen_width)
        self._pump()

    def draw(self, screen: pygame.Surface) -> None:
        """Draw the landscape, blending toward the next plate, then the flakes."""
        shown = self._shown
        if shown is None:
            screen.fill((6, 10, 18))
            return
        origin = self._origin
        screen.blit(shown, origin)
        incoming = self._incoming
        if incoming is not None:
            level = int(min(1.0, self._fade) * 255)
            if level > 0:
                # 255 is a slow special case in pygame, so the last step stays opaque.
                incoming.set_alpha(None if level >= 255 else level)
                screen.blit(incoming, origin)
                incoming.set_alpha(None)
        if self.renderer is not None and self.snow is not None:
            self.renderer.draw(screen, self.snow)

    def stop(self) -> None:
        """Drop scene surfaces. The host still closes pygame."""
        self.snow = None
        self.renderer = None
        self.screen_plate = None
        self.composer = None
        self.atmosphere = None
        self.deposits = None
        self._bake = None
        self._ready = None
        self._shown = None
        self._incoming = None
        self._queued = None
        self._slots.clear()

    def _key(self, snap: WeatherSnapshot) -> tuple:
        landed = 0 if self.deposits is None else self.deposits.landed // 40
        return (
            round(snap.depth, 3),
            round(snap.wind_direction * snap.wind_strength, 2),
            round(snap.sky_darkness, 2),
            round(snap.horizon_glow, 2),
            round(snap.haze, 2),
            round(snap.distant_fade, 2),
            landed,
        )

    def _advance_fade(self, real: float) -> None:
        if self._incoming is None:
            return
        self._fade += real / FADE_SECONDS
        if self._fade < 1.0:
            return
        self._incoming.set_alpha(None)
        self._shown = self._incoming
        self._incoming = self._queued
        self._queued = None
        self.screen_plate = self._shown
        self._fade = 0.0 if self._incoming is not None else 1.0

    def _slot(self) -> pygame.Surface:
        for slot in self._slots:
            if slot is not self._shown and slot is not self._incoming and slot is not self._queued:
                return slot
        slot = pygame.Surface((max(1, self.cover[0]), max(1, self.cover[1])))
        self._slots.append(slot)
        return slot

    def _blit_plate(self, plate: pygame.Surface, dest: pygame.Surface, width: int, height: int) -> None:
        if plate.get_size() == (width, height):
            dest.blit(plate, (0, 0))
        else:
            pygame.transform.smoothscale(plate, (width, height), dest)
        # A per-surface alpha of 255 takes the slow blend path. None stays opaque.
        dest.set_alpha(None)

    def _publish(self, plate: pygame.Surface) -> None:
        """Scale a finished plate into a cached screen buffer and fade toward it."""
        width, height, origin_x, origin_y = self.cover
        self._origin = (origin_x, origin_y)
        if self._shown is None:
            dest = self._slot()
            self._blit_plate(plate, dest, width, height)
            self._shown = dest
            self.screen_plate = dest
            self._fade = 1.0
            return
        if self._incoming is None:
            dest = self._slot()
            self._blit_plate(plate, dest, width, height)
            self._incoming = dest
            self._fade = 0.0
            return
        if self._queued is None:
            self._queued = self._slot()
        self._blit_plate(plate, self._queued, width, height)

    def _pump(self) -> None:
        """One slice of plate work. Scaling waits until the next frame."""
        if self._ready is not None:
            plate = self._ready
            key = self._ready_key
            self._ready = None
            self._ready_key = None
            self._publish(plate)
            self._baked_key = key
            return
        if self._bake is None or self.deposits is None:
            return
        if not self._bake.idle:
            finished = self._bake.step()
            if finished is None:
                return
            # Hold the plate one frame so the scale does not share a bake slice.
            self._ready = finished
            self._ready_key = self._bake.key
            return
        snap = self.weather.snapshot()
        key = self._key(snap)
        if key != self._baked_key and self._bake.idle:
            self._bake.begin(snap, self.deposits.grid(), key)
