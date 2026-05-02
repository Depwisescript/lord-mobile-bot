"""
Collect Task — Collects resources from turf buildings.
Taps on resource collection icons (farms, mines, quarries, lumber mills).
"""

import time
import logging

from src.tasks.base import BaseTask

logger = logging.getLogger("lords.tasks.collect")


class CollectTask(BaseTask):
    """Collects resources from turf buildings."""

    @property
    def name(self) -> str:
        return "Recolectar Recursos"

    def _execute(self) -> bool:
        """
        Execute resource collection from turf buildings.

        Flow:
        1. Navigate to turf view
        2. Look for collection icons above buildings
        3. Tap each one
        4. Verify collection
        """
        # Step 1: Navigate to turf
        logger.info("Navegando al turf...")
        if not self.bot.navigate_to_turf():
            logger.warning("No se pudo navegar al turf")
            return False

        time.sleep(2)

        # Step 2: Close any popups first
        self.close_popups()

        # Step 3: Find and tap collection icons
        collected = 0
        max_scrolls = 3  # Scroll around the turf to find more icons

        for scroll_round in range(max_scrolls):
            screenshot = self.take_screenshot()
            if screenshot is None:
                continue

            # Find all collection icons
            icons = self.detector.find_collect_icons(screenshot)

            if not icons:
                if scroll_round == 0:
                    logger.info("No hay recursos para recolectar")
                break

            logger.info(f"Encontrados {len(icons)} iconos de recolección")

            for icon in icons:
                # Tap the collection icon
                self.input.tap(*icon.center)
                collected += 1
                time.sleep(0.8)

                # Close any popup that might appear
                self.close_popups(max_attempts=1)

            # Scroll slightly to find more icons
            if scroll_round < max_scrolls - 1:
                self.input.swipe_up(distance=200)
                time.sleep(1.5)

        if collected > 0:
            logger.info(f"Recolectados {collected} recursos")
        else:
            logger.info("Nada que recolectar")

        return True
