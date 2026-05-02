"""
ADB Controller — Manages connection to Redroid Android container.
Handles device connection, reconnection, and raw ADB commands.
"""

import subprocess
import time
import logging
from typing import Optional

logger = logging.getLogger("lords.device.adb")


class ADBController:
    """Manages ADB connection to the Redroid Android container."""

    def __init__(self, host: str = "localhost", port: int = 5555, timeout: int = 10):
        self.host = host
        self.port = port
        self.timeout = timeout
        self.device_serial = f"{host}:{port}"
        self._connected = False

    @property
    def connected(self) -> bool:
        """Check if ADB is currently connected."""
        return self._connected and self._check_alive()

    def connect(self, max_retries: int = 5, retry_delay: int = 5) -> bool:
        """Connect to the ADB device with retry logic."""
        for attempt in range(1, max_retries + 1):
            try:
                result = self._run_adb(["connect", self.device_serial])
                if "connected" in result.lower():
                    self._connected = True
                    logger.info(f"ADB conectado a {self.device_serial}")
                    return True
                elif "already connected" in result.lower():
                    self._connected = True
                    logger.info(f"ADB ya conectado a {self.device_serial}")
                    return True
            except Exception as e:
                logger.warning(
                    f"Intento {attempt}/{max_retries} fallido: {e}"
                )

            if attempt < max_retries:
                time.sleep(retry_delay)

        logger.error(f"No se pudo conectar a {self.device_serial}")
        self._connected = False
        return False

    def disconnect(self):
        """Disconnect from ADB device."""
        try:
            self._run_adb(["disconnect", self.device_serial])
            self._connected = False
            logger.info("ADB desconectado")
        except Exception as e:
            logger.warning(f"Error al desconectar: {e}")

    def shell(self, command: str, timeout: Optional[int] = None) -> str:
        """Execute a shell command on the device."""
        if not self.connected:
            self.connect()
        return self._run_adb(
            ["-s", self.device_serial, "shell", command],
            timeout=timeout or self.timeout,
        )

    def shell_bytes(self, command: str, timeout: Optional[int] = None) -> bytes:
        """Execute a shell command and return raw bytes (for screenshots)."""
        if not self.connected:
            self.connect()
        return self._run_adb_bytes(
            ["-s", self.device_serial, "shell", command],
            timeout=timeout or self.timeout,
        )

    def tap(self, x: int, y: int, duration_ms: int = 100):
        """Send a tap event at coordinates (x, y)."""
        if duration_ms <= 100:
            self.shell(f"input tap {x} {y}")
        else:
            # Long press using swipe with same start/end
            self.shell(f"input swipe {x} {y} {x} {y} {duration_ms}")

    def swipe(self, x1: int, y1: int, x2: int, y2: int, duration_ms: int = 300):
        """Send a swipe gesture."""
        self.shell(f"input swipe {x1} {y1} {x2} {y2} {duration_ms}")

    def key_event(self, keycode: int):
        """Send a key event (e.g., KEYCODE_BACK=4, KEYCODE_HOME=3)."""
        self.shell(f"input keyevent {keycode}")

    def press_back(self):
        """Press the back button."""
        self.key_event(4)

    def press_home(self):
        """Press the home button."""
        self.key_event(3)

    def launch_app(self, package: str, activity: str):
        """Launch an application."""
        self.shell(f"am start -n {package}/{activity}")
        logger.info(f"App lanzada: {package}")

    def force_stop_app(self, package: str):
        """Force stop an application."""
        self.shell(f"am force-stop {package}")
        logger.info(f"App detenida: {package}")

    def is_app_running(self, package: str) -> bool:
        """Check if an app is currently in the foreground."""
        try:
            result = self.shell("dumpsys window | grep mCurrentFocus")
            return package in result
        except Exception:
            return False

    def get_screen_resolution(self) -> tuple:
        """Get the current screen resolution."""
        try:
            result = self.shell("wm size")
            # Output: "Physical size: 720x1280"
            parts = result.strip().split(": ")[-1].split("x")
            return int(parts[0]), int(parts[1])
        except Exception:
            return 720, 1280  # Default

    def screencap_raw(self) -> bytes:
        """Capture screenshot as raw PNG bytes."""
        return self.shell_bytes("screencap -p")

    def screencap_jpeg(self, quality: int = 80) -> bytes:
        """Capture screenshot and convert to JPEG for smaller size."""
        # Capture as PNG first, then we'll convert in Python
        return self.screencap_raw()

    def _check_alive(self) -> bool:
        """Quick check if the device is responsive."""
        try:
            result = self._run_adb(
                ["-s", self.device_serial, "get-state"], timeout=5
            )
            return "device" in result.lower()
        except Exception:
            self._connected = False
            return False

    def _run_adb(self, args: list, timeout: Optional[int] = None) -> str:
        """Run an ADB command and return stdout as string."""
        cmd = ["adb"] + args
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout or self.timeout,
            )
            if result.returncode != 0 and result.stderr:
                logger.debug(f"ADB stderr: {result.stderr.strip()}")
            return result.stdout.strip()
        except subprocess.TimeoutExpired:
            logger.error(f"ADB timeout: {' '.join(cmd)}")
            raise
        except FileNotFoundError:
            logger.error("ADB no encontrado. Instala con: apt install adb")
            raise

    def _run_adb_bytes(self, args: list, timeout: Optional[int] = None) -> bytes:
        """Run an ADB command and return stdout as raw bytes."""
        cmd = ["adb"] + args
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                timeout=timeout or self.timeout,
            )
            return result.stdout
        except subprocess.TimeoutExpired:
            logger.error(f"ADB timeout: {' '.join(cmd)}")
            raise

    def __repr__(self):
        status = "connected" if self._connected else "disconnected"
        return f"ADBController({self.device_serial}, {status})"
