"""
Game States — Defines all possible states of the Lords Mobile game.
Used by the state machine to determine appropriate actions.
"""

from enum import Enum


class GameState(Enum):
    """Possible states of the game UI."""

    UNKNOWN = "unknown"         # Cannot determine current state
    LOADING = "loading"         # Game is loading
    TURF = "turf"               # Castle/turf view (home base)
    MAP = "map"                 # Kingdom map view
    GATHERING = "gathering"     # Watching troops gather
    HUNTING = "hunting"         # Monster hunt in progress
    MENU = "menu"               # A menu/panel is open
    POPUP = "popup"             # Popup dialog (needs closing)
    CHAT = "chat"               # Chat is open
    ERROR = "error"             # Error state (screenshot failed, etc.)
    OFFLINE = "offline"         # Game is not running

    def __str__(self):
        return self.value


class BotMode(Enum):
    """Operating modes of the bot."""

    IDLE = "idle"               # Bot is paused/waiting
    RUNNING = "running"         # Bot is actively performing tasks
    PAUSED = "paused"           # User manually paused
    RESTING = "resting"         # Anti-detection rest period
    ERROR = "error"             # Bot encountered an error
    STOPPED = "stopped"         # Bot is fully stopped

    def __str__(self):
        return self.value


class TaskType(Enum):
    """Types of automated tasks."""

    COLLECT = "collect"
    GATHER = "gather"
    MONSTER_HUNT = "monster_hunt"
    SHIELD = "shield"
    DAILY = "daily"

    def __str__(self):
        return self.value
