"""
Shield Task — Monitors and manages the shield/bubble.
Alerts when shield is about to expire and can auto-activate.
"""

import time
import logging
from typing import Optional

from src.tasks.base import BaseTask

logger = logging.getLogger("lords.tasks.shield")


class ShieldTask(BaseTask):
    """Monitors shield status and alerts on expiration."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._last_alert_sent = False
        self._shield_active = None

    @property
    def name(self) -> str:
        return "Shield Monitor"

    def _execute(self) -> bool:
        """
        Monitor shield status.

        Flow:
        1. Navigate to turf
        2. Check for shield icon/timer
        3. Read timer if visible
        4. Alert via Telegram if shield is expiring
        5. Optionally auto-activate shield
        """
        settings = self.config.get("settings", {})
        alert_minutes = settings.get("alert_minutes", 30)
        auto_shield = settings.get("auto_shield", False)

        # Navigate to turf
        if not self.bot.navigate_to_turf():
            return False

        time.sleep(2)
        self.close_popups()

        screenshot = self.take_screenshot()
        if screenshot is None:
            return False

        # Check for shield icon
        shield_visible = self.matcher.exists(
            screenshot, "shield_icon", subdir="icons"
        )

        if shield_visible:
            self._shield_active = True
            logger.info("Shield activo")

            # Try to read shield timer
            shield_timer = self._read_shield_timer(screenshot)
            if shield_timer is not None:
                minutes_left = shield_timer / 60
                logger.info(f"Shield restante: {minutes_left:.0f} minutos")

                # Alert if low
                if minutes_left <= alert_minutes and not self._last_alert_sent:
                    self._send_shield_alert(minutes_left)
                    self._last_alert_sent = True
                elif minutes_left > alert_minutes:
                    self._last_alert_sent = False

        else:
            self._shield_active = False
            logger.warning("⚠️ Shield NO activo")

            if auto_shield:
                logger.info("Intentando activar shield automáticamente...")
                self._activate_shield(settings.get("shield_hours", 8))

            elif not self._last_alert_sent:
                self._send_shield_alert(0)
                self._last_alert_sent = True

        return True

    def _read_shield_timer(self, screenshot) -> Optional[int]:
        """Read the shield timer from the screen."""
        # Shield timer is usually near the top of the screen
        timer_roi = (200, 10, 320, 40)
        return self.ocr.read_timer(screenshot, roi=timer_roi)

    def _activate_shield(self, hours: int):
        """Try to activate a shield from items."""
        # This is game-specific UI navigation
        # Tap items bag → find shield → use
        logger.info(f"Auto-shield: activando {hours}h shield")

        # Open items/bag menu
        if self.find_and_tap("btn_items", subdir="buttons", timeout=5):
            time.sleep(2)

            # Find shield item
            shield_template = f"item_shield_{hours}h"
            if self.find_and_tap(shield_template, subdir="icons", timeout=5):
                time.sleep(1)

                # Use item
                if self.find_and_tap("btn_use", timeout=3):
                    time.sleep(1)
                    # Confirm
                    self.find_and_tap("btn_confirm", timeout=3)
                    logger.info(f"Shield de {hours}h activado!")
                    self._shield_active = True
                    return

        logger.warning("No se pudo activar shield automáticamente")
        self.input.press_back()
        time.sleep(1)

    def _send_shield_alert(self, minutes_left: float):
        """Send shield alert via Telegram."""
        if self.bot.telegram:
            if minutes_left > 0:
                msg = f"⚠️ ALERTA: Shield expira en {minutes_left:.0f} minutos!"
            else:
                msg = "🚨 ALERTA: ¡NO HAY SHIELD ACTIVO!"

            try:
                self.bot.telegram.send_alert(msg)
            except Exception as e:
                logger.error(f"Error enviando alerta Telegram: {e}")

        logger.warning(f"Shield alert: {minutes_left:.0f}min restantes")
