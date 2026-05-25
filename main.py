import os
import sys
import pygame
from constants import WINDOW_WIDTH, WINDOW_HEIGHT
from game import Game


def smoketest() -> int:
    # CI invokes with `--smoketest`: init pygame, render one frame, exit 0.
    # Validates that PyInstaller bundled SDL + pygame deps correctly on the
    # target platform. Headless via SDL_VIDEODRIVER=dummy.
    os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
    os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
    pygame.init()
    screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
    screen.fill((0, 0, 0))
    pygame.display.flip()
    pygame.quit()
    return 0


def main():
    if '--smoketest' in sys.argv:
        sys.exit(smoketest())
    pygame.init()
    pygame.display.set_caption('CompoundTD')
    screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
    Game(screen).run()


if __name__ == '__main__':
    main()
