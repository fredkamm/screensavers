"""Minimal fullscreen prototype for the aquarium screensaver."""

import pygame

FPS = 60
DEEP_BLUE = (0, 32, 64)
PRIMARY_DISPLAY = 0


def primary_resolution() -> tuple[int, int]:
    """Return the primary monitor's desktop resolution in pixels."""
    sizes = pygame.display.get_desktop_sizes()
    if not sizes:
        raise RuntimeError("No active displays were reported.")
    return sizes[PRIMARY_DISPLAY]


def main() -> None:
    """Open a fullscreen deep-blue window and run until Escape is pressed."""
    pygame.init()
    try:
        screen = pygame.display.set_mode(
            primary_resolution(),
            pygame.FULLSCREEN,
            display=PRIMARY_DISPLAY,
        )
        pygame.mouse.set_visible(False)
        clock = pygame.time.Clock()
        running = True
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT or (
                    event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE
                ):
                    running = False

            screen.fill(DEEP_BLUE)
            pygame.display.flip()
            clock.tick(FPS)
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()
