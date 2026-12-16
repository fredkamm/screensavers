"""Fullscreen aquarium screensaver prototype with a school of fish."""

import random

import pygame

from bubbles import BubbleSystem
from fish import LAYER_SIZE, LAYER_SPEED, Fish
from scenery import Scenery
from species import SPECIES
from stage import world_scale

FPS = 60
BACKGROUND = (0, 0, 0)
PRIMARY_DISPLAY = 0
FISH_COUNT = 26
SOFT_CAP = 4
MIN_SCALE = 0.9
MAX_SCALE = 1.1


def primary_resolution() -> tuple[int, int]:
    """Return the primary monitor's desktop resolution in pixels."""
    sizes = pygame.display.get_desktop_sizes()
    if not sizes:
        raise RuntimeError("No active displays were reported.")
    return sizes[PRIMARY_DISPLAY]


def create_school(screen_width: int, screen_height: int) -> list[Fish]:
    """Create a varied school sized for this display.

    One of every species comes first, so each kind appears. Further fish are
    drawn at random from species that are still under their limit.
    """
    counts = {species: 0 for species in SPECIES}
    roster = []
    for species in SPECIES:
        if len(roster) >= FISH_COUNT:
            break
        roster.append(species)
        counts[species] += 1
    while len(roster) < FISH_COUNT:
        eligible = [
            species
            for species in SPECIES
            if counts[species] < (species.max_count if species.max_count is not None else SOFT_CAP)
        ]
        if not eligible:
            break
        species = random.choice(eligible)
        roster.append(species)
        counts[species] += 1
    random.shuffle(roster)

    scale = world_scale(screen_height)
    school: list[Fish] = []
    for index, species in enumerate(roster):
        layer = index % 3
        speed = random.uniform(species.min_speed, species.max_speed) * LAYER_SPEED[layer] * scale
        direction = random.choice((-1, 1))
        size = random.uniform(MIN_SCALE, MAX_SCALE) * LAYER_SIZE[layer] * scale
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
                size,
                layer,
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
        bubbles = BubbleSystem(width, height, enabled=True, scenery=scenery)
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
                fish.update(dt, school)
            bubbles.update(dt)
            screen.fill(BACKGROUND)
            scenery.draw(screen)
            ordered = sorted(school, key=lambda fish: (fish.layer, fish.position.y))
            for layer in range(3):
                if layer < 2:
                    bubbles.draw(screen, layer)
                for fish in ordered:
                    if fish.layer == layer:
                        fish.draw(screen)
            pygame.display.flip()
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()
