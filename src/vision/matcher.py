"""
Template Matcher — OpenCV-based template matching for game UI detection.
Finds buttons, icons, and UI elements in screenshots using template images.
"""

import os
import logging
from typing import Optional, List, Tuple, Dict

import cv2
import numpy as np

logger = logging.getLogger("lords.vision.matcher")


class MatchResult:
    """Represents a template match result."""

    def __init__(
        self,
        template_name: str,
        x: int,
        y: int,
        width: int,
        height: int,
        confidence: float,
    ):
        self.template_name = template_name
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.confidence = confidence

    @property
    def center(self) -> Tuple[int, int]:
        """Get the center point of the match."""
        return self.x + self.width // 2, self.y + self.height // 2

    @property
    def center_x(self) -> int:
        return self.x + self.width // 2

    @property
    def center_y(self) -> int:
        return self.y + self.height // 2

    def __repr__(self):
        return (
            f"Match({self.template_name}, pos=({self.x},{self.y}), "
            f"size=({self.width}x{self.height}), conf={self.confidence:.2f})"
        )


class TemplateMatcher:
    """Finds UI elements in screenshots using OpenCV template matching."""

    def __init__(
        self,
        templates_dir: str,
        threshold: float = 0.80,
    ):
        self.templates_dir = templates_dir
        self.threshold = threshold
        self._template_cache: Dict[str, np.ndarray] = {}

    def load_template(self, name: str, subdir: str = "") -> Optional[np.ndarray]:
        """
        Load a template image by name.

        Args:
            name: Template filename (without extension, will try .png then .jpg).
            subdir: Subdirectory within templates folder.

        Returns:
            Template image as numpy array, or None if not found.
        """
        cache_key = f"{subdir}/{name}" if subdir else name

        if cache_key in self._template_cache:
            return self._template_cache[cache_key]

        base_path = os.path.join(self.templates_dir, subdir) if subdir else self.templates_dir

        # Try different extensions
        for ext in [".png", ".jpg", ".jpeg"]:
            filepath = os.path.join(base_path, f"{name}{ext}")
            if os.path.exists(filepath):
                template = cv2.imread(filepath, cv2.IMREAD_COLOR)
                if template is not None:
                    self._template_cache[cache_key] = template
                    logger.debug(f"Template cargado: {cache_key}")
                    return template

        logger.warning(f"Template no encontrado: {cache_key}")
        return None

    def find(
        self,
        screenshot: np.ndarray,
        template_name: str,
        subdir: str = "",
        threshold: Optional[float] = None,
        roi: Optional[Tuple[int, int, int, int]] = None,
    ) -> Optional[MatchResult]:
        """
        Find a single template in the screenshot.

        Args:
            screenshot: Full screenshot as BGR numpy array.
            template_name: Name of the template to find.
            subdir: Subdirectory in templates folder.
            threshold: Custom confidence threshold (overrides default).
            roi: Region of interest (x, y, width, height) to search within.

        Returns:
            MatchResult if found with sufficient confidence, else None.
        """
        template = self.load_template(template_name, subdir)
        if template is None:
            return None

        thresh = threshold or self.threshold

        # Apply ROI if specified
        search_area = screenshot
        offset_x, offset_y = 0, 0
        if roi:
            rx, ry, rw, rh = roi
            search_area = screenshot[ry : ry + rh, rx : rx + rw]
            offset_x, offset_y = rx, ry

        # Template matching
        result = cv2.matchTemplate(search_area, template, cv2.TM_CCOEFF_NORMED)
        min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(result)

        if max_val >= thresh:
            th, tw = template.shape[:2]
            match = MatchResult(
                template_name=template_name,
                x=max_loc[0] + offset_x,
                y=max_loc[1] + offset_y,
                width=tw,
                height=th,
                confidence=max_val,
            )
            logger.debug(f"Match encontrado: {match}")
            return match

        logger.debug(
            f"Template '{template_name}' no encontrado (max_conf={max_val:.2f}, threshold={thresh:.2f})"
        )
        return None

    def find_all(
        self,
        screenshot: np.ndarray,
        template_name: str,
        subdir: str = "",
        threshold: Optional[float] = None,
        roi: Optional[Tuple[int, int, int, int]] = None,
        max_matches: int = 10,
    ) -> List[MatchResult]:
        """
        Find ALL occurrences of a template in the screenshot.

        Returns:
            List of MatchResult objects, sorted by confidence (highest first).
        """
        template = self.load_template(template_name, subdir)
        if template is None:
            return []

        thresh = threshold or self.threshold

        # Apply ROI
        search_area = screenshot
        offset_x, offset_y = 0, 0
        if roi:
            rx, ry, rw, rh = roi
            search_area = screenshot[ry : ry + rh, rx : rx + rw]
            offset_x, offset_y = rx, ry

        result = cv2.matchTemplate(search_area, template, cv2.TM_CCOEFF_NORMED)
        th, tw = template.shape[:2]

        matches = []
        result_copy = result.copy()

        for _ in range(max_matches):
            min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(result_copy)
            if max_val < thresh:
                break

            match = MatchResult(
                template_name=template_name,
                x=max_loc[0] + offset_x,
                y=max_loc[1] + offset_y,
                width=tw,
                height=th,
                confidence=max_val,
            )
            matches.append(match)

            # Suppress this match area to find the next one
            sx = max(0, max_loc[0] - tw // 2)
            sy = max(0, max_loc[1] - th // 2)
            ex = min(result_copy.shape[1], max_loc[0] + tw // 2)
            ey = min(result_copy.shape[0], max_loc[1] + th // 2)
            result_copy[sy:ey, sx:ex] = 0

        logger.debug(f"find_all '{template_name}': {len(matches)} matches")
        return sorted(matches, key=lambda m: m.confidence, reverse=True)

    def find_best(
        self,
        screenshot: np.ndarray,
        template_names: List[str],
        subdir: str = "",
        threshold: Optional[float] = None,
    ) -> Optional[MatchResult]:
        """
        Try multiple templates and return the best match.
        Useful for finding buttons that may look slightly different.

        Args:
            screenshot: Screenshot to search in.
            template_names: List of template names to try.
            subdir: Subdirectory for templates.
            threshold: Confidence threshold.

        Returns:
            Best MatchResult across all templates, or None.
        """
        best_match = None

        for name in template_names:
            match = self.find(screenshot, name, subdir=subdir, threshold=threshold)
            if match and (best_match is None or match.confidence > best_match.confidence):
                best_match = match

        return best_match

    def exists(
        self,
        screenshot: np.ndarray,
        template_name: str,
        subdir: str = "",
        threshold: Optional[float] = None,
        roi: Optional[Tuple[int, int, int, int]] = None,
    ) -> bool:
        """Check if a template exists in the screenshot (no position needed)."""
        return self.find(screenshot, template_name, subdir, threshold, roi) is not None

    def preload_templates(self, subdir: str = ""):
        """Preload all templates from a directory into cache."""
        base_path = os.path.join(self.templates_dir, subdir) if subdir else self.templates_dir

        if not os.path.exists(base_path):
            logger.warning(f"Directorio de templates no existe: {base_path}")
            return

        count = 0
        for filename in os.listdir(base_path):
            if filename.endswith((".png", ".jpg", ".jpeg")):
                name = os.path.splitext(filename)[0]
                self.load_template(name, subdir)
                count += 1

        logger.info(f"Precargados {count} templates de '{subdir or 'root'}'")

    def clear_cache(self):
        """Clear the template cache."""
        self._template_cache.clear()
