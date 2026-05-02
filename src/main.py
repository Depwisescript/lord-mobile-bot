"""
Lords Mobile Bot — Entry Point
Initializes all components and starts the bot.
"""

import os
import sys
import logging

# Ensure project root is in path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from src.utils.logger import setup_logging
from src.utils.config import ConfigManager
from src.core.bot import LordsMobileBot
from src.core.states import TaskType
from src.tasks.collect import CollectTask
from src.tasks.gathering import GatheringTask
from src.tasks.monster_hunt import MonsterHuntTask
from src.tasks.shield import ShieldTask
from src.tasks.daily import DailyTask
from src.telegram.bot import TelegramBot


def main():
    """Main entry point."""
    # Load configuration
    config = ConfigManager("config")
    settings = config.settings
    tasks_config = config.tasks.get("tasks", {})

    # Setup logging
    log_cfg = settings.get("logging", {})
    setup_logging(
        level=log_cfg.get("level", "INFO"),
        log_file=log_cfg.get("file", "logs/bot.log"),
        max_size_mb=log_cfg.get("max_size_mb", 10),
        backup_count=log_cfg.get("backup_count", 5),
    )

    logger = logging.getLogger("lords.main")

    logger.info("=" * 60)
    logger.info("  🏰 LORDS MOBILE BOT")
    logger.info("  Automatización con anti-detección")
    logger.info("=" * 60)

    # Initialize bot core
    bot = LordsMobileBot(
        config_dir="config",
        templates_dir="templates",
    )

    # Initialize task implementations
    task_kwargs = {
        "screen": bot.screen,
        "input_handler": bot.input,
        "matcher": bot.matcher,
        "ocr": bot.ocr,
        "detector": bot.detector,
        "bot": bot,
    }

    tasks_map = {}

    if tasks_config.get("collect", {}).get("enabled", True):
        tasks_map[TaskType.COLLECT] = CollectTask(
            **task_kwargs, config=tasks_config.get("collect", {})
        )

    if tasks_config.get("gather", {}).get("enabled", True):
        tasks_map[TaskType.GATHER] = GatheringTask(
            **task_kwargs, config=tasks_config.get("gather", {})
        )

    if tasks_config.get("monster_hunt", {}).get("enabled", True):
        tasks_map[TaskType.MONSTER_HUNT] = MonsterHuntTask(
            **task_kwargs, config=tasks_config.get("monster_hunt", {})
        )

    if tasks_config.get("shield", {}).get("enabled", True):
        tasks_map[TaskType.SHIELD] = ShieldTask(
            **task_kwargs, config=tasks_config.get("shield", {})
        )

    if tasks_config.get("daily", {}).get("enabled", True):
        tasks_map[TaskType.DAILY] = DailyTask(
            **task_kwargs, config=tasks_config.get("daily", {})
        )

    bot.register_game_tasks(tasks_map)

    # Initialize Telegram bot
    tg_cfg = settings.get("telegram", {})
    if tg_cfg.get("token"):
        telegram = TelegramBot(
            token=tg_cfg["token"],
            admin_ids=tg_cfg.get("admin_ids", []),
            bot_core=bot,
        )
        bot.telegram = telegram
        telegram.start()
        logger.info("Bot de Telegram habilitado")
    else:
        logger.warning(
            "Token de Telegram no configurado. "
            "Edita config/settings.yaml para habilitar control remoto."
        )

    # Start the bot
    try:
        bot.start()
    except KeyboardInterrupt:
        logger.info("Interrupción de teclado — cerrando...")
    except Exception as e:
        logger.critical(f"Error fatal: {e}", exc_info=True)
    finally:
        bot.stop()
        logger.info("Bot cerrado")


if __name__ == "__main__":
    main()
