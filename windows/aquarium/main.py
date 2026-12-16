"""Fullscreen aquarium screensaver prototype with a school of fish."""

import random

import pygame

from bubbles import BubbleSystem
from fish import Fish
from scenery import Scenery
from species import SPECIES

FPS = 60
BACKGROUND = (0, 0, 0)
PRIMARY_DISPLAY = 0
FISH_COUNT = 12
MIN_SCALE = 0.6
MAX_SCALE = 1.4


def primary_resolution() -> tuple[int, int]:
    """Return the primary monitor's desktop resolution in pixels."""
    sizes = pygame.display.get_desktop_sizes()
    if not sizes:
        raise RuntimeError("No active displays were reported.")
    return sizes[PRIMARY_DISPLAY]


def create_school(screen_width: int, screen_height: int) -> list[Fish]:
    """Create fish spread across the screen with individual speeds and sizes."""
    roster = list(SPECIES)
    if FISH_COUNT >= len(roster):
        pool = [species for species in SPECIES if species.max_count != 1] or list(SPECIES)
        roster.extend(random.choice(pool) for _ in range(FISH_COUNT - len(roster)))
    else:
        roster = random.sample(roster, FISH_COUNT)
    random.shuffle(roster)

    school: list[Fish] = []
    for species in roster:
        speed = random.uniform(species.min_speed, species.max_speed)
        direction = random.choice((-1, 1))
        school.append(
            Fish(
                species,
                pygame.Vector2(
                    random.uniform(0, screen_width),
                    random.uniform(
                        screen_height * species.depth_min,
                        screen_height * species.depth_max,
                    ),
                ),
                pygame.Vector2(speed * direction, 0),
                screen_width,
                screen_height,
                random.uniform(MIN_SCALE, MAX_SCALE),
            )
        )
    return school


def main() -> None:
    """Open a fullscreen black window and swim a school of fish until Escape."""
    pygame.init()
    try:
        screen = pygame.display.set_mode(
            primary_resolution(),
            pygame.FULLSCREEN,
            display=PRIMARY_DISPLAY,
        )
        pygame.mouse.set_visible(False)
        width, height = screen.get_size()
        school = create_school(width, height)
        scenery = Scenery(width, height, enabled=True)
        bubbles = BubbleSystem(width, height, enabled=True)
        clock = pygame.time.Clock()
        running = True
        while running:
            dt = clock.tick(FPS) / 1000
            for event in pygame.event.get():
                if event.type == pygame.QUIT or (
                    event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE
                ):
                    running = False

            for fish in school:
                fish.update(dt)
            bubbles.update(dt)
            screen.fill(BACKGROUND)
            scenery.draw(screen)
            bubbles.draw(screen)
            for fish in school:
                fish.draw(screen)
            pygame.display.flip()
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()
