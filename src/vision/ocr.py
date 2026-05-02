"""
OCR Engine — Reads text from game screenshots using Tesseract.
Optimized for reading numbers (resources, timers, coordinates).
"""

import re
import logging
from typing import Optional, Tuple

import cv2
import numpy as np

try:
    import pytesseract
except ImportError:
    pytesseract = None

logger = logging.getLogger("lords.vision.ocr")


class OCREngine:
    """Reads text from game screenshots using Tesseract OCR."""

    def __init__(self, language: str = "eng"):
        self.language = language

        if pytesseract is None:
            logger.error("pytesseract no instalado. pip install pytesseract")

    def read_text(
        self,
        image: np.ndarray,
        roi: Optional[Tuple[int, int, int, int]] = None,
        preprocess: bool = True,
        whitelist: str = "",
    ) -> str:
        """
        Read text from an image region.

        Args:
            image: Screenshot as BGR numpy array.
            roi: Region of interest (x, y, w, h) to read from.
            preprocess: Apply image preprocessing for better OCR.
            whitelist: Characters to limit OCR to (e.g., "0123456789" for numbers only).

        Returns:
            Extracted text string.
        """
        if pytesseract is None:
            return ""

        # Crop to ROI if specified
        if roi:
            x, y, w, h = roi
            image = image[y : y + h, x : x + w]

        # Preprocess for better OCR accuracy
        if preprocess:
            image = self._preprocess(image)

        # Build Tesseract config
        config = f"--oem 3 --psm 7 -l {self.language}"
        if whitelist:
            config += f' -c tessedit_char_whitelist="{whitelist}"'

        try:
            text = pytesseract.image_to_string(image, config=config)
            return text.strip()
        except Exception as e:
            logger.error(f"Error OCR: {e}")
            return ""

    def read_number(
        self,
        image: np.ndarray,
        roi: Optional[Tuple[int, int, int, int]] = None,
    ) -> Optional[int]:
        """
        Read a number from the image. Handles K/M/B suffixes.

        Examples:
            "12,345" -> 12345
            "1.2M" -> 1200000
            "500K" -> 500000
        """
        text = self.read_text(
            image, roi=roi, whitelist="0123456789,.KMBkmb"
        )

        if not text:
            return None

        return self._parse_number(text)

    def read_timer(
        self,
        image: np.ndarray,
        roi: Optional[Tuple[int, int, int, int]] = None,
    ) -> Optional[int]:
        """
        Read a timer/countdown from the image.
        Returns total seconds remaining.

        Handles formats:
            "01:23:45" (HH:MM:SS) -> seconds
            "23:45" (MM:SS) -> seconds
            "1d 02:30:00" (days) -> seconds
        """
        text = self.read_text(
            image, roi=roi, whitelist="0123456789:dhms "
        )

        if not text:
            return None

        return self._parse_timer(text)

    def read_coordinates(
        self,
        image: np.ndarray,
        roi: Optional[Tuple[int, int, int, int]] = None,
    ) -> Optional[Tuple[int, int]]:
        """
        Read map coordinates (X, Y) from the image.

        Returns:
            Tuple (x, y) or None if not readable.
        """
        text = self.read_text(
            image, roi=roi, whitelist="0123456789,. XxYy:("
        )

        if not text:
            return None

        # Try to parse "X:123 Y:456" or "(123, 456)" patterns
        numbers = re.findall(r"\d+", text)
        if len(numbers) >= 2:
            return int(numbers[0]), int(numbers[1])

        return None

    # --- Private methods ---

    def _preprocess(self, image: np.ndarray) -> np.ndarray:
        """
        Preprocess image for better OCR accuracy.
        Applies grayscale, contrast enhancement, and thresholding.
        """
        # Convert to grayscale
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image.copy()

        # Scale up for better OCR (small text)
        h, w = gray.shape[:2]
        if h < 50:
            scale = 3
            gray = cv2.resize(
                gray, (w * scale, h * scale), interpolation=cv2.INTER_CUBIC
            )

        # Increase contrast
        gray = cv2.convertScaleAbs(gray, alpha=1.5, beta=30)

        # Adaptive thresholding for variable lighting
        binary = cv2.adaptiveThreshold(
            gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2
        )

        # Denoise
        binary = cv2.medianBlur(binary, 3)

        return binary

    def _parse_number(self, text: str) -> Optional[int]:
        """Parse a number string, handling K/M/B suffixes and commas."""
        text = text.strip().upper().replace(",", "").replace(" ", "")

        if not text:
            return None

        try:
            # Handle suffixes
            multiplier = 1
            if text.endswith("B"):
                multiplier = 1_000_000_000
                text = text[:-1]
            elif text.endswith("M"):
                multiplier = 1_000_000
                text = text[:-1]
            elif text.endswith("K"):
                multiplier = 1_000
                text = text[:-1]

            # Parse the numeric part
            if "." in text:
                return int(float(text) * multiplier)
            else:
                return int(text) * multiplier

        except (ValueError, OverflowError):
            logger.debug(f"No se pudo parsear número: '{text}'")
            return None

    def _parse_timer(self, text: str) -> Optional[int]:
        """Parse a timer string to total seconds."""
        text = text.strip().lower()

        if not text:
            return None

        try:
            total_seconds = 0

            # Handle days
            day_match = re.search(r"(\d+)\s*d", text)
            if day_match:
                total_seconds += int(day_match.group(1)) * 86400
                text = text[day_match.end() :]

            # Handle HH:MM:SS or MM:SS
            time_parts = re.findall(r"\d+", text)
            if len(time_parts) == 3:
                total_seconds += int(time_parts[0]) * 3600  # hours
                total_seconds += int(time_parts[1]) * 60  # minutes
                total_seconds += int(time_parts[2])  # seconds
            elif len(time_parts) == 2:
                total_seconds += int(time_parts[0]) * 60  # minutes
                total_seconds += int(time_parts[1])  # seconds
            elif len(time_parts) == 1:
                total_seconds += int(time_parts[0])

            return total_seconds

        except (ValueError, IndexError):
            logger.debug(f"No se pudo parsear timer: '{text}'")
            return None
