"""
Daily Tasks — Claims daily quests and guild rewards.
"""

import time
import logging

from src.tasks.base import BaseTask

logger = logging.getLogger("lords.tasks.daily")


class DailyTask(BaseTask):
    """Claims daily quests and guild rewards."""

    @property
    def name(self) -> str:
        return "Daily Quests"

    def _execute(self) -> bool:
        """
        Execute daily quest claiming.

        Flow:
        1. Navigate to turf
        2. Open quests menu
        3. Claim completed quests
        4. Open guild quests
        5. Claim guild rewards
        """
        settings = self.config.get("settings", {})

        # Navigate to turf first
        if not self.bot.navigate_to_turf():
            return False

        time.sleep(2)
        self.close_popups()

        claimed = 0

        # Step 1: Open quest menu
        if settings.get("claim_rewards", True):
            logger.info("Abriendo menú de quests...")

            if self.find_and_tap("btn_quests", timeout=5):
                time.sleep(2)
                self.close_popups()

                # Look for "Claim" or "Claim All" buttons
                for _ in range(5):
                    screenshot = self.take_screenshot()
                    if screenshot is None:
                        break

                    # Try "Claim All" first
                    claim_all = self.matcher.find(
                        screenshot, "btn_claim_all", subdir="buttons"
                    )
                    if claim_all:
                        self.input.tap(*claim_all.center)
                        claimed += 1
                        time.sleep(2)
                        self.close_popups()
                        continue

                    # Try individual "Claim" buttons
                    claim = self.matcher.find(
                        screenshot, "btn_claim", subdir="buttons"
                    )
                    if claim:
                        self.input.tap(*claim.center)
                        claimed += 1
                        time.sleep(1.5)
                        self.close_popups()
                    else:
                        break  # No more claims available

                # Close quest menu
                self.input.press_back()
                time.sleep(1)
            else:
                logger.warning("No se encontró botón de quests")

        # Step 2: Guild quests
        if settings.get("guild_quests", True):
            logger.info("Revisando quests de guild...")

            if self.find_and_tap("btn_guild", timeout=5):
                time.sleep(2)
                self.close_popups()

                # Look for guild quest rewards
                if self.find_and_tap("btn_guild_quest", timeout=3):
                    time.sleep(2)

                    # Claim guild rewards
                    for _ in range(3):
                        if self.find_and_tap("btn_claim", timeout=2):
                            claimed += 1
                            time.sleep(1.5)
                            self.close_popups()
                        else:
                            break

                # Close guild menu
                self.input.press_back()
                time.sleep(0.5)
                self.input.press_back()
                time.sleep(1)

        if claimed > 0:
            logger.info(f"Reclamadas {claimed} recompensas")
        else:
            logger.info("No hay recompensas para reclamar")

        return True
