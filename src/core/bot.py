"""
Bot Core — Main bot loop and orchestration.
Manages the game lifecycle, task execution, and error recovery.
"""

import os
import sys
import time
import signal
import logging
import traceback
from datetime import datetime
from typing import Optional

from src.core.states import GameState, BotMode, TaskType
from src.core.scheduler import Scheduler
from src.device.adb import ADBController
from src.device.screen import ScreenCapture
from src.device.input import HumanizedInput
from src.vision.matcher import TemplateMatcher
from src.vision.ocr import OCREngine
from src.vision.detector import GameDetector
from src.utils.config import ConfigManager

logger = logging.getLogger("lords.core.bot")


class LordsMobileBot:
    """Main bot class that orchestrates all components."""

    def __init__(self, config_dir: str = "config", templates_dir: str = "templates"):
        # Load configuration
        self.config = ConfigManager(config_dir)
        settings = self.config.settings

        # Initialize components
        adb_cfg = settings.get("adb", {})
        self.adb = ADBController(
            host=adb_cfg.get("host", "localhost"),
            port=adb_cfg.get("port", 5555),
            timeout=adb_cfg.get("timeout", 10),
        )

        screen_cfg = settings.get("screen", {})
        self.screen = ScreenCapture(
            adb=self.adb,
            cache_enabled=settings.get("vision", {}).get("cache_screenshots", True),
            cache_ttl=settings.get("vision", {}).get("max_cache_age", 2),
        )

        self.input = HumanizedInput(
            adb=self.adb,
            screen_width=screen_cfg.get("width", 720),
            screen_height=screen_cfg.get("height", 1280),
            mistake_probability=self.config.schedules.get(
                "anti_detection", {}
            ).get("mistake_probability", 0.05),
        )

        vision_cfg = settings.get("vision", {})
        self.matcher = TemplateMatcher(
            templates_dir=templates_dir,
            threshold=vision_cfg.get("match_threshold", 0.80),
        )

        self.ocr = OCREngine(
            language=vision_cfg.get("ocr_language", "eng"),
        )

        self.detector = GameDetector(matcher=self.matcher)

        # Scheduler
        self.scheduler = Scheduler({
            "schedules": self.config.schedules.get("sessions", {}),
            "anti_detection": self.config.schedules.get("anti_detection", {}),
        })

        # Register tasks from config
        self._register_tasks()

        # State
        self.mode = BotMode.IDLE
        self.current_state = GameState.UNKNOWN
        self._running = False
        self._tasks_map = {}  # Populated by register_game_tasks()

        # Stats
        self.start_time: Optional[datetime] = None
        self.total_actions = 0
        self.total_errors = 0

        # Telegram bot reference (set externally)
        self.telegram = None

        # Signal handling for graceful shutdown
        signal.signal(signal.SIGINT, self._handle_signal)
        signal.signal(signal.SIGTERM, self._handle_signal)

    def _register_tasks(self):
        """Register tasks from configuration."""
        tasks_cfg = self.config.tasks.get("tasks", {})

        task_mapping = {
            "collect": TaskType.COLLECT,
            "gather": TaskType.GATHER,
            "monster_hunt": TaskType.MONSTER_HUNT,
            "shield": TaskType.SHIELD,
            "daily": TaskType.DAILY,
        }

        for task_name, task_cfg in tasks_cfg.items():
            if not task_cfg.get("enabled", True):
                continue

            task_type = task_mapping.get(task_name)
            if task_type:
                self.scheduler.register_task(
                    task_type=task_type,
                    interval_minutes=task_cfg.get("interval_minutes", 30),
                    priority=task_cfg.get("priority", 5),
                )

    def register_game_tasks(self, tasks_map: dict):
        """
        Register task implementations.
        Called after all task classes are initialized.

        Args:
            tasks_map: Dict mapping TaskType to task handler instances.
        """
        self._tasks_map = tasks_map
        logger.info(f"Registradas {len(tasks_map)} implementaciones de tareas")

    def start(self):
        """Start the bot main loop."""
        logger.info("=" * 60)
        logger.info("   LORDS MOBILE BOT — INICIANDO")
        logger.info("=" * 60)

        self._running = True
        self.mode = BotMode.RUNNING
        self.start_time = datetime.now()

        # Connect to device
        if not self.adb.connect(
            max_retries=self.config.settings.get("adb", {}).get("reconnect_attempts", 5),
            retry_delay=self.config.settings.get("adb", {}).get("reconnect_delay", 5),
        ):
            logger.error("No se pudo conectar al dispositivo ADB")
            self.mode = BotMode.ERROR
            return

        # Preload templates
        for subdir in ["buttons", "icons", "screens", "monsters"]:
            self.matcher.preload_templates(subdir)

        # Ensure game is running
        self._ensure_game_running()

        # Main loop
        self._main_loop()

    def stop(self):
        """Stop the bot gracefully."""
        logger.info("Deteniendo bot...")
        self._running = False
        self.mode = BotMode.STOPPED

    def pause(self):
        """Pause the bot."""
        self.mode = BotMode.PAUSED
        logger.info("Bot pausado")

    def resume(self):
        """Resume the bot from pause."""
        self.mode = BotMode.RUNNING
        logger.info("Bot reanudado")

    def get_status(self) -> dict:
        """Get comprehensive bot status."""
        uptime = None
        if self.start_time:
            uptime = str(datetime.now() - self.start_time).split(".")[0]

        return {
            "mode": str(self.mode),
            "game_state": str(self.current_state),
            "uptime": uptime,
            "total_actions": self.total_actions,
            "total_errors": self.total_errors,
            "adb_connected": self.adb.connected,
            "scheduler": self.scheduler.get_status(),
            "input_stats": self.input.stats,
        }

    # --- Main Loop ---

    def _main_loop(self):
        """Main bot execution loop."""
        logger.info("Entrando al loop principal")
        consecutive_errors = 0
        max_consecutive_errors = 10

        while self._running:
            try:
                # Check if paused
                if self.mode == BotMode.PAUSED:
                    time.sleep(5)
                    continue

                # Check if we should be active
                if not self.scheduler.is_active_session():
                    if self.mode != BotMode.RESTING:
                        logger.info("Fuera de horario de sesión — descansando")
                        self.mode = BotMode.RESTING
                    time.sleep(60)  # Check every minute
                    continue

                # Check rest day
                if self.scheduler.is_rest_day():
                    if self.mode != BotMode.RESTING:
                        logger.info("Día de descanso — bot inactivo")
                        self.mode = BotMode.RESTING
                    time.sleep(300)  # Check every 5 minutes
                    continue

                self.mode = BotMode.RUNNING

                # Step 1: Capture screenshot and detect state
                screenshot = self.screen.capture(force=True)
                if screenshot is None:
                    logger.warning("Screenshot fallido — reintentando")
                    consecutive_errors += 1
                    time.sleep(5)
                    continue

                self.current_state = self.detector.detect_state(screenshot)

                # Step 2: Handle current state
                self._handle_state(screenshot)

                # Step 3: Get next task and execute
                next_task = self.scheduler.get_next_task()
                if next_task and next_task in self._tasks_map:
                    logger.info(f"Ejecutando tarea: {next_task}")

                    # Random pre-task idle
                    if self.scheduler.should_idle():
                        idle_time = self.scheduler.get_idle_duration()
                        logger.info(f"Pausa anti-detección: {idle_time:.0f}s")
                        time.sleep(idle_time)

                    # Execute task
                    success = self._execute_task(next_task)

                    if success:
                        self.scheduler.mark_completed(next_task)
                        self.total_actions += 1
                    else:
                        self.scheduler.mark_failed(next_task)
                        self.total_errors += 1

                    # Post-task pause
                    pause = self.scheduler.get_task_pause()
                    time.sleep(pause)

                else:
                    # No tasks due — wait
                    time.sleep(10)

                consecutive_errors = 0

            except KeyboardInterrupt:
                logger.info("Interrupción de teclado")
                break

            except Exception as e:
                consecutive_errors += 1
                self.total_errors += 1
                logger.error(f"Error en loop principal: {e}")
                logger.debug(traceback.format_exc())

                # Save error screenshot
                self._save_error_screenshot(str(e))

                if consecutive_errors >= max_consecutive_errors:
                    logger.critical(
                        f"Demasiados errores consecutivos ({consecutive_errors}). "
                        "Deteniendo bot."
                    )
                    self.mode = BotMode.ERROR
                    break

                time.sleep(10)

        logger.info("Bot detenido")
        self.mode = BotMode.STOPPED

    def _handle_state(self, screenshot):
        """Handle the current game state (close popups, recover, etc.)."""
        state = self.current_state

        if state == GameState.POPUP:
            self._close_popup(screenshot)

        elif state == GameState.LOADING:
            logger.debug("Juego cargando, esperando...")
            time.sleep(5)

        elif state == GameState.OFFLINE:
            logger.warning("Juego no está corriendo, relanzando...")
            self._ensure_game_running()

        elif state == GameState.ERROR:
            logger.warning("Estado de error detectado")
            self._recover_from_error()

        elif state == GameState.CHAT:
            # Close chat if it's open
            self.input.press_back()
            time.sleep(1)

    def _execute_task(self, task_type: TaskType) -> bool:
        """Execute a game task."""
        task = self._tasks_map.get(task_type)
        if task is None:
            logger.warning(f"No hay implementación para tarea: {task_type}")
            return False

        try:
            return task.execute()
        except Exception as e:
            logger.error(f"Error ejecutando {task_type}: {e}")
            logger.debug(traceback.format_exc())
            return False

    def _close_popup(self, screenshot):
        """Try to close a popup dialog."""
        close_pos = self.detector.find_popup_close(screenshot)
        if close_pos:
            logger.info(f"Cerrando popup en {close_pos}")
            self.input.tap(*close_pos)
            time.sleep(1)
        else:
            # Try pressing back
            self.input.press_back()
            time.sleep(1)

    def _ensure_game_running(self):
        """Make sure Lords Mobile is running and in foreground."""
        game_cfg = self.config.settings.get("game", {})
        package = game_cfg.get("package", "com.igg.android.lordsmobile")
        activity = game_cfg.get("activity", f"{package}.MainActivity")

        if not self.adb.is_app_running(package):
            logger.info("Lanzando Lords Mobile...")
            self.adb.launch_app(package, activity)
            # Wait for game to load
            time.sleep(30)

    def _recover_from_error(self):
        """Try to recover from an error state."""
        logger.info("Intentando recuperación...")

        # Press back a few times to close any menus
        for _ in range(3):
            self.input.press_back()
            time.sleep(1)

        # Check if we're back to a known state
        screenshot = self.screen.capture(force=True)
        if screenshot is not None:
            state = self.detector.detect_state(screenshot)
            if state in (GameState.TURF, GameState.MAP):
                logger.info(f"Recuperación exitosa — ahora en {state}")
                return

        # Force restart game
        logger.warning("Reiniciando juego para recuperación...")
        game_cfg = self.config.settings.get("game", {})
        package = game_cfg.get("package", "com.igg.android.lordsmobile")
        self.adb.force_stop_app(package)
        time.sleep(5)
        self._ensure_game_running()

    def _save_error_screenshot(self, error_msg: str):
        """Save a screenshot when an error occurs for debugging."""
        if not self.config.settings.get("logging", {}).get("screenshot_on_error", True):
            return

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filepath = f"logs/error_{timestamp}.jpg"

        try:
            os.makedirs("logs", exist_ok=True)
            self.screen.save_screenshot(filepath, force=True)
            logger.info(f"Error screenshot guardado: {filepath}")
        except Exception:
            pass

    def _handle_signal(self, signum, frame):
        """Handle OS signals for graceful shutdown."""
        logger.info(f"Señal recibida: {signum}")
        self.stop()

    # --- Navigation helpers ---

    def navigate_to_turf(self) -> bool:
        """Navigate to the turf (castle) view."""
        screenshot = self.screen.capture(force=True)
        if screenshot is None:
            return False

        state = self.detector.detect_state(screenshot)

        if state == GameState.TURF:
            return True

        if state == GameState.MAP:
            btn = self.detector.find_button(screenshot, "btn_turf")
            if btn:
                self.input.tap(*btn)
                time.sleep(3)
                return True

        # Press back until we reach turf
        for _ in range(5):
            self.input.press_back()
            time.sleep(2)
            screenshot = self.screen.capture(force=True)
            if screenshot is not None:
                if self.detector.detect_state(screenshot) == GameState.TURF:
                    return True

        return False

    def navigate_to_map(self) -> bool:
        """Navigate to the kingdom map."""
        # First go to turf
        if not self.navigate_to_turf():
            return False

        screenshot = self.screen.capture(force=True)
        if screenshot is None:
            return False

        btn = self.detector.find_button(screenshot, "btn_map")
        if btn:
            self.input.tap(*btn)
            time.sleep(3)

            # Verify we're on the map
            screenshot = self.screen.capture(force=True)
            if screenshot is not None:
                return self.detector.detect_state(screenshot) == GameState.MAP

        return False
