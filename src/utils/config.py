"""
Config Manager — Loads and manages YAML configuration files.
"""

import os
import logging

import yaml

logger = logging.getLogger("lords.utils.config")


class ConfigManager:
    """Manages application configuration from YAML files."""

    def __init__(self, config_dir: str = "config"):
        self.config_dir = config_dir
        self._settings = None
        self._schedules = None
        self._tasks = None

    @property
    def settings(self) -> dict:
        """Load and cache settings.yaml."""
        if self._settings is None:
            self._settings = self._load("settings.yaml")
        return self._settings

    @property
    def schedules(self) -> dict:
        """Load and cache schedules.yaml."""
        if self._schedules is None:
            self._schedules = self._load("schedules.yaml")
        return self._schedules

    @property
    def tasks(self) -> dict:
        """Load and cache tasks.yaml."""
        if self._tasks is None:
            self._tasks = self._load("tasks.yaml")
        return self._tasks

    def reload(self):
        """Force reload all configuration files."""
        self._settings = None
        self._schedules = None
        self._tasks = None
        logger.info("Configuración recargada")

    def _load(self, filename: str) -> dict:
        """Load a YAML config file."""
        filepath = os.path.join(self.config_dir, filename)

        if not os.path.exists(filepath):
            logger.warning(f"Archivo de config no encontrado: {filepath}")
            return {}

        try:
            with open(filepath, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
            logger.info(f"Config cargada: {filename}")
            return data
        except yaml.YAMLError as e:
            logger.error(f"Error parseando {filename}: {e}")
            return {}
        except Exception as e:
            logger.error(f"Error leyendo {filename}: {e}")
            return {}
