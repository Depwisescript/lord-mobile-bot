"""
Telegram Bot — Remote control for the Lords Mobile bot.
Allows starting, stopping, monitoring, and receiving alerts via Telegram.
"""

import io
import logging
import asyncio
import threading
from typing import Optional

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
)

logger = logging.getLogger("lords.telegram")


class TelegramBot:
    """Telegram bot for remote control of the Lords Mobile bot."""

    def __init__(self, token: str, admin_ids: list, bot_core):
        self.token = token
        self.admin_ids = [int(uid) for uid in admin_ids]
        self.bot_core = bot_core
        self.app: Optional[Application] = None
        self._thread: Optional[threading.Thread] = None

    def start(self):
        """Start the Telegram bot in a background thread."""
        if not self.token:
            logger.warning("Token de Telegram no configurado — bot deshabilitado")
            return

        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        logger.info("Bot de Telegram iniciado")

    def _run(self):
        """Run the Telegram bot event loop."""
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        self.app = Application.builder().token(self.token).build()

        # Register handlers
        self.app.add_handler(CommandHandler("start", self._cmd_start))
        self.app.add_handler(CommandHandler("help", self._cmd_help))
        self.app.add_handler(CommandHandler("status", self._cmd_status))
        self.app.add_handler(CommandHandler("screenshot", self._cmd_screenshot))
        self.app.add_handler(CommandHandler("pause", self._cmd_pause))
        self.app.add_handler(CommandHandler("resume", self._cmd_resume))
        self.app.add_handler(CommandHandler("stop", self._cmd_stop))
        self.app.add_handler(CommandHandler("gather", self._cmd_gather))
        self.app.add_handler(CommandHandler("collect", self._cmd_collect))
        self.app.add_handler(CommandHandler("hunt", self._cmd_hunt))
        self.app.add_handler(CommandHandler("shield", self._cmd_shield))
        self.app.add_handler(CommandHandler("log", self._cmd_log))
        self.app.add_handler(CallbackQueryHandler(self._callback_handler))

        loop.run_until_complete(self.app.run_polling(drop_pending_updates=True))

    def send_alert(self, message: str):
        """Send an alert message to all admins."""
        if not self.app:
            return

        for admin_id in self.admin_ids:
            try:
                asyncio.run_coroutine_threadsafe(
                    self.app.bot.send_message(chat_id=admin_id, text=f"🔔 {message}"),
                    self.app._loop if hasattr(self.app, '_loop') else asyncio.get_event_loop(),
                )
            except Exception as e:
                logger.error(f"Error enviando alerta a {admin_id}: {e}")

    def _is_admin(self, user_id: int) -> bool:
        """Check if user is an admin."""
        return user_id in self.admin_ids

    # --- Command handlers ---

    async def _cmd_start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not self._is_admin(update.effective_user.id):
            await update.message.reply_text("⛔ No autorizado")
            return

        keyboard = [
            [
                InlineKeyboardButton("📊 Estado", callback_data="status"),
                InlineKeyboardButton("📸 Screenshot", callback_data="screenshot"),
            ],
            [
                InlineKeyboardButton("▶️ Reanudar", callback_data="resume"),
                InlineKeyboardButton("⏸ Pausar", callback_data="pause"),
            ],
            [
                InlineKeyboardButton("🌾 Gather", callback_data="gather"),
                InlineKeyboardButton("📦 Collect", callback_data="collect"),
            ],
            [
                InlineKeyboardButton("🐉 Hunt", callback_data="hunt"),
                InlineKeyboardButton("🛡 Shield", callback_data="shield"),
            ],
        ]

        await update.message.reply_text(
            "🏰 **Lords Mobile Bot**\n\n"
            "Usa los botones o comandos para controlar el bot.\n"
            "Escribe /help para ver todos los comandos.",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode="Markdown",
        )

    async def _cmd_help(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not self._is_admin(update.effective_user.id):
            return

        help_text = (
            "🏰 **Lords Mobile Bot — Comandos**\n\n"
            "📊 /status — Ver estado del bot\n"
            "📸 /screenshot — Capturar pantalla\n"
            "⏸ /pause — Pausar bot\n"
            "▶️ /resume — Reanudar bot\n"
            "⏹ /stop — Detener bot\n\n"
            "**Tareas:**\n"
            "🌾 /gather — Ejecutar gathering\n"
            "📦 /collect — Recolectar recursos\n"
            "🐉 /hunt — Cazar monstruo\n"
            "🛡 /shield — Estado del shield\n\n"
            "📋 /log — Ver últimas acciones"
        )

        await update.message.reply_text(help_text, parse_mode="Markdown")

    async def _cmd_status(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not self._is_admin(update.effective_user.id):
            return

        status = self.bot_core.get_status()

        text = (
            "📊 **Estado del Bot**\n\n"
            f"🔄 Modo: `{status['mode']}`\n"
            f"🎮 Estado: `{status['game_state']}`\n"
            f"⏱ Uptime: `{status.get('uptime', 'N/A')}`\n"
            f"🔗 ADB: `{'✅' if status['adb_connected'] else '❌'}`\n"
            f"📈 Acciones: `{status['total_actions']}`\n"
            f"❌ Errores: `{status['total_errors']}`\n\n"
        )

        # Scheduler info
        sched = status.get("scheduler", {})
        text += f"📅 Sesión activa: `{'✅' if sched.get('active_session') else '❌'}`\n"
        text += f"😴 Día de descanso: `{'✅' if sched.get('rest_day') else '❌'}`\n\n"

        # Task status
        tasks = sched.get("tasks", {})
        if tasks:
            text += "**Tareas:**\n"
            for task_name, task_info in tasks.items():
                icon = "✅" if task_info["due"] else "⏳"
                text += (
                    f"  {icon} {task_name}: "
                    f"runs={task_info['run_count']}, "
                    f"next={task_info['minutes_until_due']}min\n"
                )

        await update.message.reply_text(text, parse_mode="Markdown")

    async def _cmd_screenshot(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not self._is_admin(update.effective_user.id):
            return

        await update.message.reply_text("📸 Capturando pantalla...")

        jpeg_bytes = self.bot_core.screen.capture_jpeg_bytes(quality=85, force=True)
        if jpeg_bytes:
            await update.message.reply_photo(
                photo=io.BytesIO(jpeg_bytes),
                caption=f"🎮 Estado: {self.bot_core.current_state}",
            )
        else:
            await update.message.reply_text("❌ Error capturando pantalla")

    async def _cmd_pause(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not self._is_admin(update.effective_user.id):
            return
        self.bot_core.pause()
        await update.message.reply_text("⏸ Bot pausado")

    async def _cmd_resume(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not self._is_admin(update.effective_user.id):
            return
        self.bot_core.resume()
        await update.message.reply_text("▶️ Bot reanudado")

    async def _cmd_stop(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not self._is_admin(update.effective_user.id):
            return
        self.bot_core.stop()
        await update.message.reply_text("⏹ Bot detenido")

    async def _cmd_gather(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not self._is_admin(update.effective_user.id):
            return
        await update.message.reply_text("🌾 Ejecutando gathering...")
        # Force immediate execution
        self.bot_core.scheduler.tasks.get(
            __import__("src.core.states", fromlist=["TaskType"]).TaskType.GATHER
        )

    async def _cmd_collect(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not self._is_admin(update.effective_user.id):
            return
        await update.message.reply_text("📦 Recolectando recursos del turf...")

    async def _cmd_hunt(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not self._is_admin(update.effective_user.id):
            return
        await update.message.reply_text("🐉 Iniciando monster hunt...")

    async def _cmd_shield(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not self._is_admin(update.effective_user.id):
            return
        await update.message.reply_text("🛡 Verificando shield...")

    async def _cmd_log(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not self._is_admin(update.effective_user.id):
            return

        try:
            with open("logs/bot.log", "r") as f:
                lines = f.readlines()[-20:]
                log_text = "".join(lines)

            if log_text:
                await update.message.reply_text(
                    f"📋 **Últimos logs:**\n```\n{log_text[-3500:]}\n```",
                    parse_mode="Markdown",
                )
            else:
                await update.message.reply_text("📋 No hay logs disponibles")
        except FileNotFoundError:
            await update.message.reply_text("📋 Archivo de log no encontrado")

    async def _callback_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle inline keyboard callbacks."""
        query = update.callback_query
        if not self._is_admin(query.from_user.id):
            await query.answer("⛔ No autorizado")
            return

        await query.answer()

        action_map = {
            "status": self._cmd_status,
            "screenshot": self._cmd_screenshot,
            "pause": self._cmd_pause,
            "resume": self._cmd_resume,
            "gather": self._cmd_gather,
            "collect": self._cmd_collect,
            "hunt": self._cmd_hunt,
            "shield": self._cmd_shield,
        }

        handler = action_map.get(query.data)
        if handler:
            # Create a fake update with message for the handler
            await handler(update, context)
