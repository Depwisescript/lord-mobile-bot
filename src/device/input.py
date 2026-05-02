"""
Humanized Input — Simulates realistic human touch interactions.
Uses gaussian distributions for coordinate offsets and timing delays
to avoid detection by anti-cheat systems.
"""

import time
import random
import logging
from typing import Optional, Tuple

from src.device.adb import ADBController

logger = logging.getLogger("lords.device.input")


class HumanizedInput:
    """Sends humanized touch inputs to the Android device via ADB."""

    def __init__(
        self,
        adb: ADBController,
        offset_std: float = 8.0,
        min_delay: float = 0.3,
        max_delay: float = 1.5,
        min_duration: int = 50,
        max_duration: int = 180,
        mistake_probability: float = 0.05,
        screen_width: int = 720,
        screen_height: int = 1280,
    ):
        self.adb = adb
        self.offset_std = offset_std
        self.min_delay = min_delay
        self.max_delay = max_delay
        self.min_duration = min_duration
        self.max_duration = max_duration
        self.mistake_probability = mistake_probability
        self.screen_width = screen_width
        self.screen_height = screen_height

        # Stats tracking
        self._tap_count = 0
        self._mistake_count = 0

    def tap(
        self,
        x: int,
        y: int,
        pre_delay: bool = True,
        post_delay: bool = True,
        humanize: bool = True,
    ):
        """
        Send a humanized tap at the given coordinates.

        Args:
            x, y: Target coordinates.
            pre_delay: Add a random delay before tapping (simulates "thinking").
            post_delay: Add a random delay after tapping (simulates "reading result").
            humanize: Apply gaussian offset to coordinates.
        """
        # Pre-tap delay (simulates thinking/reading)
        if pre_delay:
            self._think_delay()

        # Simulate occasional mistakes
        if humanize and random.random() < self.mistake_probability:
            self._simulate_mistake(x, y)

        # Apply gaussian offset
        if humanize:
            tap_x, tap_y = self._humanize_coords(x, y)
        else:
            tap_x, tap_y = x, y

        # Variable touch duration
        duration = random.randint(self.min_duration, self.max_duration)

        # Execute tap
        self.adb.tap(tap_x, tap_y, duration)
        self._tap_count += 1

        logger.debug(
            f"Tap: ({x},{y}) -> ({tap_x},{tap_y}) dur={duration}ms"
        )

        # Post-tap delay
        if post_delay:
            self._post_delay()

    def tap_precise(self, x: int, y: int):
        """Tap without humanization (for critical actions like confirming)."""
        self.tap(x, y, humanize=False, pre_delay=False, post_delay=True)

    def long_press(self, x: int, y: int, duration_ms: int = 1000):
        """Long press at coordinates."""
        self._think_delay()
        tap_x, tap_y = self._humanize_coords(x, y)
        self.adb.tap(tap_x, tap_y, duration_ms)
        self._post_delay()

    def swipe(
        self,
        x1: int,
        y1: int,
        x2: int,
        y2: int,
        duration_ms: Optional[int] = None,
    ):
        """
        Send a humanized swipe gesture.

        Args:
            x1, y1: Start coordinates.
            x2, y2: End coordinates.
            duration_ms: Swipe duration (randomized if None).
        """
        self._think_delay()

        # Humanize start and end points
        sx, sy = self._humanize_coords(x1, y1, std=5)
        ex, ey = self._humanize_coords(x2, y2, std=5)

        # Variable duration
        if duration_ms is None:
            duration_ms = random.randint(200, 500)

        self.adb.swipe(sx, sy, ex, ey, duration_ms)

        logger.debug(
            f"Swipe: ({x1},{y1})->({x2},{y2}) actual: ({sx},{sy})->({ex},{ey})"
        )

        self._post_delay()

    def swipe_up(self, distance: int = 400):
        """Swipe up from center of screen."""
        cx = self.screen_width // 2
        cy = self.screen_height // 2
        self.swipe(cx, cy + distance // 2, cx, cy - distance // 2)

    def swipe_down(self, distance: int = 400):
        """Swipe down from center of screen."""
        cx = self.screen_width // 2
        cy = self.screen_height // 2
        self.swipe(cx, cy - distance // 2, cx, cy + distance // 2)

    def swipe_left(self, distance: int = 300):
        """Swipe left from center of screen."""
        cx = self.screen_width // 2
        cy = self.screen_height // 2
        self.swipe(cx + distance // 2, cy, cx - distance // 2, cy)

    def swipe_right(self, distance: int = 300):
        """Swipe right from center of screen."""
        cx = self.screen_width // 2
        cy = self.screen_height // 2
        self.swipe(cx - distance // 2, cy, cx + distance // 2, cy)

    def scroll_map(self, direction: str = "random"):
        """
        Scroll the game map in a direction (for exploring).
        Used as anti-detection: looks like the player is browsing.
        """
        directions = {
            "up": self.swipe_up,
            "down": self.swipe_down,
            "left": self.swipe_left,
            "right": self.swipe_right,
        }

        if direction == "random":
            direction = random.choice(list(directions.keys()))

        if direction in directions:
            distance = random.randint(150, 400)
            cx = self.screen_width // 2
            cy = self.screen_height // 2
            offsets = {
                "up": (cx, cy + distance // 2, cx, cy - distance // 2),
                "down": (cx, cy - distance // 2, cx, cy + distance // 2),
                "left": (cx + distance // 2, cy, cx - distance // 2, cy),
                "right": (cx - distance // 2, cy, cx + distance // 2, cy),
            }
            coords = offsets[direction]
            self.swipe(*coords, duration_ms=random.randint(300, 700))

    def press_back(self):
        """Press the Android back button."""
        self._think_delay()
        self.adb.press_back()
        self._post_delay()

    def wait(self, min_sec: float = 1.0, max_sec: float = 3.0):
        """Wait for a random duration (simulates reading/observing)."""
        duration = random.uniform(min_sec, max_sec)
        logger.debug(f"Esperando {duration:.1f}s")
        time.sleep(duration)

    def idle_pause(self, min_sec: float = 30, max_sec: float = 180):
        """
        Long idle pause (simulates player being distracted).
        Used between major actions for anti-detection.
        """
        duration = random.uniform(min_sec, max_sec)
        logger.info(f"Pausa idle: {duration:.0f}s")
        time.sleep(duration)

    @property
    def stats(self) -> dict:
        """Get input statistics."""
        return {
            "total_taps": self._tap_count,
            "mistakes_simulated": self._mistake_count,
        }

    # --- Private methods ---

    def _humanize_coords(
        self, x: int, y: int, std: Optional[float] = None
    ) -> Tuple[int, int]:
        """Apply gaussian offset to coordinates."""
        std = std or self.offset_std
        new_x = int(x + random.gauss(0, std))
        new_y = int(y + random.gauss(0, std * 0.75))  # Less vertical variance

        # Clamp to screen bounds
        new_x = max(5, min(new_x, self.screen_width - 5))
        new_y = max(5, min(new_y, self.screen_height - 5))

        return new_x, new_y

    def _think_delay(self):
        """Delay before action (simulates human thinking/reading)."""
        delay = random.uniform(self.min_delay, self.max_delay)
        time.sleep(delay)

    def _post_delay(self):
        """Delay after action (simulates human observing result)."""
        delay = random.uniform(self.min_delay * 0.5, self.max_delay * 0.6)
        time.sleep(delay)

    def _simulate_mistake(self, target_x: int, target_y: int):
        """
        Simulate a human mistake: tap wrong spot, wait, then the caller
        will tap the correct spot. Makes behavior look more natural.
        """
        # Tap 30-80px away from target
        offset = random.randint(30, 80)
        direction = random.choice([-1, 1])
        axis = random.choice(["x", "y"])

        if axis == "x":
            wrong_x = target_x + (offset * direction)
            wrong_y = target_y
        else:
            wrong_x = target_x
            wrong_y = target_y + (offset * direction)

        # Clamp
        wrong_x = max(5, min(wrong_x, self.screen_width - 5))
        wrong_y = max(5, min(wrong_y, self.screen_height - 5))

        logger.debug(f"Simulando error: tap en ({wrong_x},{wrong_y}) en vez de ({target_x},{target_y})")
        self.adb.tap(wrong_x, wrong_y, random.randint(50, 100))

        # Brief pause (human noticing mistake)
        time.sleep(random.uniform(0.5, 1.5))

        self._mistake_count += 1
