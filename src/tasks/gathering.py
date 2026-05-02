"""
Gathering Task — Sends troops to gather resources on the kingdom map.
Finds resource tiles, deploys troops, and monitors gathering progress.
"""

import time
import random
import logging

from src.tasks.base import BaseTask

logger = logging.getLogger("lords.tasks.gathering")


class GatheringTask(BaseTask):
    """Automates resource gathering on the kingdom map."""

    @property
    def name(self) -> str:
        return "Auto-Gathering"

    def _execute(self) -> bool:
        """
        Execute gathering task.

        Flow:
        1. Navigate to kingdom map
        2. Check available marches
        3. Find resource tile (by priority)
        4. Tap tile → Gather → Select troops → Deploy
        5. Repeat for each available march
        """
        settings = self.config.get("settings", {})
        resource_priority = settings.get(
            "resource_priority", ["food", "wood", "stone", "ore"]
        )

        # Step 1: Navigate to map
        logger.info("Navegando al mapa del reino...")
        if not self.bot.navigate_to_map():
            logger.warning("No se pudo navegar al mapa")
            return False

        time.sleep(3)
        self.close_popups()

        # Step 2: Try to find and gather from a resource tile
        gathered = False

        for resource_type in resource_priority:
            logger.info(f"Buscando tile de {resource_type}...")

            # Scroll map a bit to explore (anti-detection)
            self.input.scroll_map("random")
            time.sleep(2)

            screenshot = self.take_screenshot()
            if screenshot is None:
                continue

            # Find resource tile
            tile_pos = self.detector.find_resource_tile(screenshot, resource_type)

            if tile_pos:
                logger.info(f"Tile de {resource_type} encontrado en {tile_pos}")

                # Tap the tile
                self.input.tap(*tile_pos)
                time.sleep(2)

                # Look for "Gather" button
                if self.find_and_tap("btn_gather", timeout=5):
                    time.sleep(2)

                    # Auto-select troops (or tap deploy directly)
                    if self.find_and_tap("btn_deploy", timeout=5):
                        logger.info(f"Tropas desplegadas para {resource_type}!")
                        gathered = True
                        time.sleep(3)

                        # Wait a bit before next march
                        self.input.wait(2, 5)
                        break
                    else:
                        logger.warning("No se encontró botón Deploy")
                        self.input.press_back()
                        time.sleep(1)
                else:
                    logger.warning("No se encontró botón Gather")
                    self.input.press_back()
                    time.sleep(1)
            else:
                logger.debug(f"No se encontró tile de {resource_type}")

        if not gathered:
            logger.info(
                "No se pudo iniciar gathering (sin tiles visibles o marchas llenas)"
            )

        return gathered
