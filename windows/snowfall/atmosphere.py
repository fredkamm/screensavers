"""Sky grading and storm haze. Weather intensity drives both."""

import pygame

from accumulation import lerp_rgb, scale_gray
from weather import WeatherSnapshot, smoothstep


def _tint(plate: pygame.Surface, mask: pygame.Surface, amount: float, color: tuple[int, int, int]) -> pygame.Surface:
    """Multiply plate by a tint where mask is light. amount is 0 to 1."""
    if amount <= 0.004:
        return plate
    white = pygame.Surface(plate.get_size())
    white.fill((255, 255, 255))
    tint = pygame.Surface(plate.get_size())
    tint.fill(color)
    factor = lerp_rgb(white, tint, scale_gray(mask, amount))
    graded = plate.copy()
    graded.blit(factor, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    return graded


def _column(height: int, shade) -> pygame.Surface:
    column = pygame.Surface((1, height))
    for y in range(height):
        level = int(round(shade(y / max(1, height - 1)) * 255))
        column.set_at((0, y), (level, level, level))
    return column


def _soft_sky(sky: pygame.Surface) -> pygame.Surface:
    """Widen the sky mask so a grade cannot draw its outline."""
    width, height = sky.get_size()
    small = pygame.transform.smoothscale(sky, (max(1, width // 5), max(1, height // 5)))
    small = pygame.transform.box_blur(small, 6)
    return pygame.transform.smoothscale(small, (width, height))


def _night_weight(sky: pygame.Surface, ground: pygame.Surface) -> pygame.Surface:
    """Darken the upper sky, more in the opening than on the trees."""
    width, height = sky.get_size()
    soft = _soft_sky(sky)

    def shade(u: float) -> float:
        return 1.0 - smoothstep(0.16, 0.50, u)

    vertical = pygame.transform.scale(_column(height, shade), (width, height))
    # Trees keep a little of the grade. Open sky keeps all of it.
    trees = vertical.copy()
    hold = pygame.Surface((width, height))
    hold.fill((175, 175, 175))
    trees.blit(hold, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    opening = vertical.copy()
    opening.blit(soft, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    trees.blit(opening, (0, 0), special_flags=pygame.BLEND_RGB_MAX)
    inverse = pygame.Surface((width, height))
    inverse.fill((255, 255, 255))
    inverse.blit(ground, (0, 0), special_flags=pygame.BLEND_RGB_SUB)
    trees.blit(inverse, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    return trees


def _horizon_mask(sky: pygame.Surface) -> pygame.Surface:
    """Weight the band where the warm glow sits, with a wide falloff."""
    width, height = sky.get_size()

    def shade(u: float) -> float:
        rise = smoothstep(0.40, 0.50, u)
        fall = 1.0 - smoothstep(0.55, 0.70, u)
        return rise * fall

    mask = pygame.transform.scale(_column(height, shade), (width, height))
    mask.blit(_soft_sky(sky), (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    return mask


def _distance_mask(sky: pygame.Surface, ground: pygame.Surface) -> pygame.Surface:
    """Veil the ridges and the lower sky. Leave the zenith to the night grade."""
    width, height = sky.get_size()
    small = pygame.transform.smoothscale(sky, (max(1, width // 4), max(1, height // 4)))
    small = pygame.transform.box_blur(small, 3)
    spill = pygame.transform.smoothscale(small, (width, height))

    def lower_sky(u: float) -> float:
        return smoothstep(0.16, 0.46, u) * (1.0 - smoothstep(0.78, 0.92, u))

    spill.blit(pygame.transform.scale(_column(height, lower_sky), (width, height)), (0, 0), special_flags=pygame.BLEND_RGB_MULT)

    def valley(u: float) -> float:
        rise = smoothstep(0.36, 0.50, u)
        fall = 1.0 - smoothstep(0.56, 0.74, u)
        return rise * fall * 0.55

    band = pygame.transform.scale(_column(height, valley), (width, height))
    inverse = pygame.Surface((width, height))
    inverse.fill((255, 255, 255))
    inverse.blit(ground, (0, 0), special_flags=pygame.BLEND_RGB_SUB)
    band.blit(inverse, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    spill.blit(band, (0, 0), special_flags=pygame.BLEND_RGB_MAX)
    tame = pygame.Surface((width, height))
    tame.fill((150, 150, 150))
    spill.blit(tame, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    return spill


class Atmosphere:
    """Cached sky weights. Grading runs when a landscape plate is finished."""

    def __init__(self, sky: pygame.Surface, ground: pygame.Surface) -> None:
        self.size = sky.get_size()
        self.sky = sky
        self.night = _night_weight(sky, ground)
        self.horizon = _horizon_mask(sky)
        self.distance = _distance_mask(sky, ground)
        self.veil = pygame.Surface(self.size)
        self.veil.fill((86, 98, 122))

    def grade_night(self, plate: pygame.Surface, snap: WeatherSnapshot) -> pygame.Surface:
        """Darken the upper sky. Clouds stay because the plate is multiplied."""
        return _tint(plate, self.night, snap.sky_darkness * 0.9, (48, 68, 112))

    def grade_horizon(self, plate: pygame.Surface, snap: WeatherSnapshot) -> pygame.Surface:
        """Cool the warm band on the horizon."""
        return _tint(plate, self.horizon, (1.0 - snap.horizon_glow) * 0.95, (42, 64, 118))

    def grade_sky(self, plate: pygame.Surface, snap: WeatherSnapshot) -> pygame.Surface:
        """Darken the open sky and cool the horizon without painting a flat patch."""
        return self.grade_horizon(self.grade_night(plate, snap), snap)

    def grade_haze(self, plate: pygame.Surface, snap: WeatherSnapshot) -> pygame.Surface:
        """Veil the sky and the far ridges. The near snow stays sharp."""
        amount = max(snap.haze, snap.distant_fade) * 0.82
        if amount < 0.004:
            return plate
        return lerp_rgb(plate, self.veil, scale_gray(self.distance, amount))

    def grade_night_into(self, plate: pygame.Surface, snap: WeatherSnapshot, canvas) -> pygame.Surface:
        """Darken the open sky in place, using the shared plate buffers."""
        return canvas.tint(plate, self.night, snap.sky_darkness * 0.9, (48, 68, 112))

    def grade_horizon_into(self, plate: pygame.Surface, snap: WeatherSnapshot, canvas) -> pygame.Surface:
        """Cool the horizon in place."""
        return canvas.tint(plate, self.horizon, (1.0 - snap.horizon_glow) * 0.95, (42, 64, 118))

    def grade_haze_into(self, plate: pygame.Surface, snap: WeatherSnapshot, canvas) -> pygame.Surface:
        """Veil the distance in a cached buffer. The near snow stays sharp."""
        amount = max(snap.haze, snap.distant_fade) * 0.82
        if amount < 0.004:
            return plate
        mask = canvas.scale_mask(self.distance, amount)
        return canvas.lerp(plate, self.veil, mask)
