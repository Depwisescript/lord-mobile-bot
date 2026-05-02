"""
Base Task — Abstract base class for all game automation tasks.
"""

import time
import logging
from abc import ABC, abstractmethod
from typing import Optional

from src.core.states import GameState
from src.device.screen import ScreenCapture
from src.device.input import HumanizedInput
from src.vision.matcher import TemplateMatcher
from src.vision.ocr import OCREngine
from src.vision.detector import GameDetector

logger = logging.getLogger("lords.tasks")


class BaseTask(ABC):
    """Abstract base class for game tasks."""

    def __init__(
        self,
        screen: ScreenCapture,
        input_handler: HumanizedInput,
        matcher: TemplateMatcher,
        ocr: OCREngine,
        detector: GameDetector,
        bot,  # Reference to main bot for navigation
        config: dict = None,
    ):
        self.screen = screen
        self.input = input_handler
        self.matcher = matcher
        self.ocr = ocr
        self.detector = detector
        self.bot = bot
        self.config = config or {}
        self.max_retries = self.config.get("max_retries", 3)

    @property
    @abstractmethod
    def name(self) -> str:
        """Human readable name of the task."""
        pass

    @abstractmethod
    def _execute(self) -> bool:
        """
        Execute the task logic.
        Must be implemented by subclasses.

        Returns:
            True if task completed successfully, False otherwise.
        """
        pass

    def execute(self) -> bool:
        """Execute the task with retry logic."""
        for attempt in range(1, self.max_retries + 1):
            logger.info(f"[{self.name}] Intento {attempt}/{self.max_retries}")

            try:
                success = self._execute()
                if success:
                    logger.info(f"[{self.name}] ✅ Completada")
                    return True
                else:
                    logger.warning(f"[{self.name}] ⚠️ Falló intento {attempt}")

            except Exception as e:
                logger.error(f"[{self.name}] ❌ Error: {e}")

            if attempt < self.max_retries:
                time.sleep(5)

        logger.error(f"[{self.name}] ❌ Fallida después de {self.max_retries} intentos")
        return False

    # --- Helper methods available to all tasks ---

    def take_screenshot(self, force: bool = True):
        """Take a fresh screenshot."""
        return self.screen.capture(force=force)

    def find_and_tap(
        self,
        template_name: str,
        subdir: str = "buttons",
        timeout: float = 10,
        interval: float = 1,
    ) -> bool:
        """
        Find a template on screen and tap it.
        Retries until found or timeout.

        Returns:
            True if found and tapped, False if timeout.
        """
        start = time.time()
        while time.time() - start < timeout:
            screenshot = self.take_screenshot()
            if screenshot is None:
                time.sleep(interval)
                continue

            match = self.matcher.find(screenshot, template_name, subdir=subdir)
            if match:
                self.input.tap(*match.center)
                return True

            time.sleep(interval)

        logger.warning(f"Timeout esperando template: {template_name}")
        return False

    def wait_for_screen(
        self,
        template_name: str,
        subdir: str = "screens",
        timeout: float = 15,
        interval: float = 1,
    ) -> bool:
        """Wait until a specific screen/element appears."""
        start = time.time()
        while time.time() - start < timeout:
            screenshot = self.take_screenshot()
            if screenshot is not None:
                if self.matcher.exists(screenshot, template_name, subdir=subdir):
                    return True
            time.sleep(interval)

        return False

    def wait_for_state(
        self, state: GameState, timeout: float = 15, interval: float = 1
    ) -> bool:
        """Wait until the game reaches a specific state."""
        start = time.time()
        while time.time() - start < timeout:
            screenshot = self.take_screenshot()
            if screenshot is not None:
                current = self.detector.detect_state(screenshot)
                if current == state:
                    return True
            time.sleep(interval)

        return False

    def close_popups(self, max_attempts: int = 3) -> bool:
        """Close any popup dialogs that may be blocking."""
        for _ in range(max_attempts):
            screenshot = self.take_screenshot()
            if screenshot is None:
                return False

            state = self.detector.detect_state(screenshot)
            if state != GameState.POPUP:
                return True

            close_pos = self.detector.find_popup_close(screenshot)
            if close_pos:
                self.input.tap(*close_pos)
            else:
                self.input.press_back()

            time.sleep(1.5)

        return False
