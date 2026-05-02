"""
Screen Capture — Optimized screenshot capture and caching.
Converts ADB screenshots to OpenCV-compatible numpy arrays.
"""

import io
import time
import logging
from typing import Optional, Tuple

import cv2
import numpy as np
from PIL import Image

from src.device.adb import ADBController

logger = logging.getLogger("lords.device.screen")


class ScreenCapture:
    """Captures and caches screenshots from the Android device."""

    def __init__(self, adb: ADBController, cache_enabled: bool = True, cache_ttl: float = 2.0):
        self.adb = adb
        self.cache_enabled = cache_enabled
        self.cache_ttl = cache_ttl
        self._cache: Optional[np.ndarray] = None
        self._cache_time: float = 0
        self._resolution: Optional[Tuple[int, int]] = None

    @property
    def resolution(self) -> Tuple[int, int]:
        """Get screen resolution (width, height)."""
        if self._resolution is None:
            self._resolution = self.adb.get_screen_resolution()
        return self._resolution

    def capture(self, force: bool = False) -> Optional[np.ndarray]:
        """
        Capture a screenshot and return as OpenCV BGR numpy array.

        Args:
            force: If True, bypass cache and take a fresh screenshot.

        Returns:
            numpy array in BGR format (OpenCV standard), or None on failure.
        """
        # Check cache first
        if not force and self.cache_enabled and self._cache is not None:
            age = time.time() - self._cache_time
            if age < self.cache_ttl:
                return self._cache.copy()

        try:
            # Get raw PNG bytes from ADB
            raw_bytes = self.adb.screencap_raw()

            if not raw_bytes or len(raw_bytes) < 100:
                logger.warning("Screenshot vacío o demasiado pequeño")
                return None

            # Convert bytes to numpy array
            img_array = np.frombuffer(raw_bytes, dtype=np.uint8)
            img = cv2.imdecode(img_array, cv2.IMREAD_COLOR)

            if img is None:
                logger.warning("No se pudo decodificar el screenshot")
                return None

            # Update cache
            self._cache = img
            self._cache_time = time.time()

            return img.copy()

        except Exception as e:
            logger.error(f"Error capturando pantalla: {e}")
            return None

    def capture_region(
        self, x: int, y: int, width: int, height: int, force: bool = False
    ) -> Optional[np.ndarray]:
        """
        Capture a specific region of the screen (ROI).

        Args:
            x, y: Top-left corner coordinates.
            width, height: Size of the region.
            force: Bypass cache.

        Returns:
            Cropped numpy array in BGR format.
        """
        full_img = self.capture(force=force)
        if full_img is None:
            return None

        h, w = full_img.shape[:2]

        # Clamp to screen bounds
        x = max(0, min(x, w - 1))
        y = max(0, min(y, h - 1))
        x2 = min(x + width, w)
        y2 = min(y + height, h)

        return full_img[y:y2, x:x2].copy()

    def capture_pil(self, force: bool = False) -> Optional[Image.Image]:
        """Capture screenshot as PIL Image (for Telegram sending)."""
        img = self.capture(force=force)
        if img is None:
            return None

        # Convert BGR to RGB for PIL
        rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        return Image.fromarray(rgb)

    def capture_jpeg_bytes(self, quality: int = 80, force: bool = False) -> Optional[bytes]:
        """Capture screenshot and return as JPEG bytes (small size, good for Telegram)."""
        img = self.capture(force=force)
        if img is None:
            return None

        success, buffer = cv2.imencode(
            ".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, quality]
        )
        if success:
            return buffer.tobytes()
        return None

    def save_screenshot(self, filepath: str, force: bool = False) -> bool:
        """Save a screenshot to file."""
        img = self.capture(force=force)
        if img is None:
            return False

        try:
            cv2.imwrite(filepath, img)
            logger.info(f"Screenshot guardado: {filepath}")
            return True
        except Exception as e:
            logger.error(f"Error guardando screenshot: {e}")
            return False

    def invalidate_cache(self):
        """Force cache invalidation."""
        self._cache = None
        self._cache_time = 0
