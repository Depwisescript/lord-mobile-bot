"""
Game State Detector — Identifies the current state of Lords Mobile
by analyzing screenshots using template matching.
"""

import logging
from typing import Optional

import numpy as np

from src.core.states import GameState
from src.vision.matcher import TemplateMatcher

logger = logging.getLogger("lords.vision.detector")


class GameDetector:
    """Detects the current game state from screenshots."""

    def __init__(self, matcher: TemplateMatcher):
        self.matcher = matcher

        # Screen region definitions (ROIs) for 720x1280 resolution
        # Format: (x, y, width, height)
        self.regions = {
            # Top bar (resources, shield timer)
            "top_bar": (0, 0, 720, 80),
            # Bottom navigation bar
            "bottom_bar": (0, 1180, 720, 100),
            # Center of screen
            "center": (160, 340, 400, 600),
            # Map button area (bottom-left)
            "map_button": (0, 1100, 150, 100),
            # Turf button area (bottom-left when on map)
            "turf_button": (0, 1100, 150, 100),
            # Chat area
            "chat_area": (0, 800, 200, 300),
            # Popup/dialog center
            "popup_area": (60, 200, 600, 800),
            # Close button (X) common positions
            "close_btn_top_right": (600, 100, 120, 120),
            # Loading screen area
            "loading_area": (200, 500, 320, 300),
        }

    def detect_state(self, screenshot: np.ndarray) -> GameState:
        """
        Analyze a screenshot and determine the current game state.

        Args:
            screenshot: Full screenshot as BGR numpy array.

        Returns:
            Detected GameState enum value.
        """
        if screenshot is None:
            return GameState.ERROR

        # Check states in priority order

        # 1. Check for loading screen
        if self._is_loading(screenshot):
            return GameState.LOADING

        # 2. Check for popup/dialog
        if self._is_popup(screenshot):
            return GameState.POPUP

        # 3. Check if on turf (castle view)
        if self._is_turf(screenshot):
            return GameState.TURF

        # 4. Check if on kingdom map
        if self._is_map(screenshot):
            return GameState.MAP

        # 5. Check if in a menu
        if self._is_menu(screenshot):
            return GameState.MENU

        # 6. Check if chat is open
        if self._is_chat(screenshot):
            return GameState.CHAT

        # Could not determine state
        logger.warning("Estado del juego no reconocido")
        return GameState.UNKNOWN

    def find_popup_close(self, screenshot: np.ndarray) -> Optional[tuple]:
        """
        Find the close button (X) on a popup.

        Returns:
            (x, y) coordinates of close button center, or None.
        """
        # Try common close button templates
        close_templates = ["close_x", "close_btn", "btn_close", "x_button"]

        for tpl in close_templates:
            match = self.matcher.find(screenshot, tpl, subdir="buttons")
            if match:
                return match.center

        return None

    def find_button(
        self, screenshot: np.ndarray, button_name: str
    ) -> Optional[tuple]:
        """
        Find a specific button on screen.

        Returns:
            (x, y) center coordinates, or None if not found.
        """
        match = self.matcher.find(screenshot, button_name, subdir="buttons")
        if match:
            return match.center
        return None

    def has_collect_icons(self, screenshot: np.ndarray) -> bool:
        """Check if there are resource collection icons visible on turf."""
        # Look for the green/yellow collection arrows above buildings
        matches = self.matcher.find_all(
            screenshot, "collect_icon", subdir="icons", max_matches=5
        )
        return len(matches) > 0

    def find_collect_icons(self, screenshot: np.ndarray) -> list:
        """Find all collection icons on the turf."""
        return self.matcher.find_all(
            screenshot, "collect_icon", subdir="icons", max_matches=20
        )

    def find_resource_tile(self, screenshot: np.ndarray, resource_type: str) -> Optional[tuple]:
        """
        Find a resource tile on the kingdom map.

        Args:
            resource_type: 'food', 'wood', 'stone', 'ore', 'gold'

        Returns:
            (x, y) center of the tile, or None.
        """
        tile_name = f"tile_{resource_type}"
        match = self.matcher.find(screenshot, tile_name, subdir="icons")
        if match:
            return match.center
        return None

    def find_monster(self, screenshot: np.ndarray) -> Optional[tuple]:
        """Find a monster on the kingdom map."""
        monster_templates = [
            "monster_lv1", "monster_lv2", "monster_lv3",
            "monster_generic"
        ]
        match = self.matcher.find_best(
            screenshot, monster_templates, subdir="monsters"
        )
        if match:
            return match.center
        return None

    # --- Private detection methods ---

    def _is_loading(self, screenshot: np.ndarray) -> bool:
        """Check if the game is on a loading screen."""
        return self.matcher.exists(
            screenshot, "loading_screen", subdir="screens",
            roi=self.regions["loading_area"]
        )

    def _is_popup(self, screenshot: np.ndarray) -> bool:
        """Check if there's a popup/dialog open."""
        # Look for common popup elements
        popup_indicators = ["popup_bg", "dialog_bg", "close_x"]
        for indicator in popup_indicators:
            if self.matcher.exists(
                screenshot, indicator, subdir="screens",
                roi=self.regions["popup_area"]
            ):
                return True
        return False

    def _is_turf(self, screenshot: np.ndarray) -> bool:
        """Check if player is on their turf (castle view)."""
        # Look for turf-specific elements like the map button
        return self.matcher.exists(
            screenshot, "turf_view", subdir="screens"
        ) or self.matcher.exists(
            screenshot, "btn_map", subdir="buttons",
            roi=self.regions["map_button"]
        )

    def _is_map(self, screenshot: np.ndarray) -> bool:
        """Check if player is on the kingdom map."""
        return self.matcher.exists(
            screenshot, "map_view", subdir="screens"
        ) or self.matcher.exists(
            screenshot, "btn_turf", subdir="buttons",
            roi=self.regions["turf_button"]
        )

    def _is_menu(self, screenshot: np.ndarray) -> bool:
        """Check if a menu is open."""
        return self.matcher.exists(
            screenshot, "menu_bg", subdir="screens"
        )

    def _is_chat(self, screenshot: np.ndarray) -> bool:
        """Check if the chat is open."""
        return self.matcher.exists(
            screenshot, "chat_open", subdir="screens",
            roi=self.regions["chat_area"]
        )
