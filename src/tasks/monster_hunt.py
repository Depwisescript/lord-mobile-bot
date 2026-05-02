"""
Monster Hunt Task — Automatically hunts monsters on the kingdom map.
"""

import time
import logging

from src.tasks.base import BaseTask

logger = logging.getLogger("lords.tasks.monster_hunt")


class MonsterHuntTask(BaseTask):
    """Automates monster hunting on the kingdom map."""

    @property
    def name(self) -> str:
        return "Monster Hunt"

    def _execute(self) -> bool:
        """
        Execute monster hunt.

        Flow:
        1. Navigate to kingdom map
        2. Find a monster
        3. Tap monster → Attack → Select heroes → Confirm
        4. Wait for result
        """
        # Navigate to map
        logger.info("Navegando al mapa para caza de monstruos...")
        if not self.bot.navigate_to_map():
            logger.warning("No se pudo navegar al mapa")
            return False

        time.sleep(3)
        self.close_popups()

        # Scroll around to find monsters
        for scroll_attempt in range(3):
            self.input.scroll_map("random")
            time.sleep(2)

            screenshot = self.take_screenshot()
            if screenshot is None:
                continue

            # Find a monster
            monster_pos = self.detector.find_monster(screenshot)

            if monster_pos:
                logger.info(f"Monstruo encontrado en {monster_pos}")

                # Tap the monster
                self.input.tap(*monster_pos)
                time.sleep(2)

                # Look for "Attack" button
                if self.find_and_tap("btn_attack_monster", timeout=5):
                    time.sleep(2)

                    # Confirm attack (select heroes should be auto)
                    if self.find_and_tap("btn_attack_confirm", timeout=5):
                        logger.info("¡Ataque de monstruo lanzado!")
                        time.sleep(3)
                        return True
                    else:
                        logger.warning("No se encontró botón de confirmación")
                        self.input.press_back()
                else:
                    logger.warning("No se encontró botón Attack")
                    self.input.press_back()

                time.sleep(1)

        logger.info("No se encontraron monstruos cercanos")
        return False
