"""
Scheduler — Manages task scheduling with anti-detection timing.
Controls when tasks run, enforces rest periods, and adds randomness.
"""

import random
import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, List

from src.core.states import TaskType

logger = logging.getLogger("lords.core.scheduler")


class TaskSchedule:
    """Tracks when a task was last run and when it should run next."""

    def __init__(self, task_type: TaskType, interval_minutes: int, priority: int = 5):
        self.task_type = task_type
        self.interval_minutes = interval_minutes
        self.priority = priority
        self.last_run: Optional[datetime] = None
        self.run_count: int = 0
        self.fail_count: int = 0
        self.enabled: bool = True

    @property
    def is_due(self) -> bool:
        """Check if this task is due to run."""
        if not self.enabled:
            return False
        if self.last_run is None:
            return True
        elapsed = (datetime.now() - self.last_run).total_seconds() / 60
        return elapsed >= self.interval_minutes

    @property
    def minutes_until_due(self) -> float:
        """Minutes until this task is due."""
        if self.last_run is None:
            return 0
        elapsed = (datetime.now() - self.last_run).total_seconds() / 60
        remaining = self.interval_minutes - elapsed
        return max(0, remaining)

    def mark_completed(self):
        """Mark this task as completed."""
        self.last_run = datetime.now()
        self.run_count += 1
        self.fail_count = 0

    def mark_failed(self):
        """Mark this task as failed."""
        self.fail_count += 1
        # Backoff: add delay proportional to failures
        if self.fail_count >= 3:
            self.last_run = datetime.now()  # Delay retry

    def __repr__(self):
        return f"TaskSchedule({self.task_type}, interval={self.interval_minutes}m, due={self.is_due})"


class Scheduler:
    """Manages task scheduling with anti-detection features."""

    def __init__(self, config: dict):
        self.config = config
        self.schedules_config = config.get("schedules", {})
        self.anti_detection = config.get("anti_detection", {})
        self.tasks: Dict[TaskType, TaskSchedule] = {}
        self._rest_day_selected: Optional[int] = None  # Day of week (0=Monday)
        self._session_start: Optional[datetime] = None

        # Select random rest day for the week
        self._select_rest_day()

    def register_task(self, task_type: TaskType, interval_minutes: int, priority: int = 5):
        """Register a task with the scheduler."""
        self.tasks[task_type] = TaskSchedule(task_type, interval_minutes, priority)
        logger.info(f"Tarea registrada: {task_type} (cada {interval_minutes}m, prioridad {priority})")

    def get_next_task(self) -> Optional[TaskType]:
        """
        Get the next task that should be executed.
        Returns the highest priority task that is due.

        Returns:
            TaskType to execute, or None if no tasks are due.
        """
        # Check if we should be active right now
        if not self.is_active_session():
            return None

        # Check if it's a rest day
        if self.is_rest_day():
            return None

        # Get all due tasks, sorted by priority (lower number = higher priority)
        due_tasks = [
            schedule
            for schedule in self.tasks.values()
            if schedule.is_due and schedule.enabled
        ]

        if not due_tasks:
            return None

        due_tasks.sort(key=lambda s: s.priority)

        # Add some randomness: occasionally shuffle top priorities
        if len(due_tasks) > 1 and random.random() < 0.2:
            # 20% chance to do second-priority task first
            due_tasks[0], due_tasks[1] = due_tasks[1], due_tasks[0]

        return due_tasks[0].task_type

    def mark_completed(self, task_type: TaskType):
        """Mark a task as completed."""
        if task_type in self.tasks:
            self.tasks[task_type].mark_completed()
            logger.info(f"Tarea completada: {task_type}")

    def mark_failed(self, task_type: TaskType):
        """Mark a task as failed."""
        if task_type in self.tasks:
            self.tasks[task_type].mark_failed()
            logger.warning(f"Tarea fallida: {task_type} (fallos: {self.tasks[task_type].fail_count})")

    def is_active_session(self) -> bool:
        """
        Check if we're within an active play session.
        Uses the schedule config to determine play windows.
        """
        sessions = self.schedules_config.get("sessions", {})
        if not sessions:
            return True  # No schedule = always active

        now = datetime.now()
        variance = self.anti_detection.get("time_variance_minutes", 0)

        for session_name, session in sessions.items():
            if not session.get("enabled", True):
                continue

            try:
                start_h, start_m = map(int, session["start"].split(":"))
                end_h, end_m = map(int, session["end"].split(":"))

                session_start = now.replace(hour=start_h, minute=start_m, second=0)
                session_end = now.replace(hour=end_h, minute=end_m, second=0)

                # Apply variance
                if variance > 0:
                    # Use consistent daily seed so variance is stable throughout the day
                    daily_seed = now.year * 10000 + now.month * 100 + now.day
                    rng = random.Random(daily_seed + hash(session_name))
                    offset = rng.randint(-variance, variance)
                    session_start += timedelta(minutes=offset)
                    session_end += timedelta(minutes=offset)

                if session_start <= now <= session_end:
                    return True

            except (ValueError, KeyError) as e:
                logger.warning(f"Error parsing session '{session_name}': {e}")
                continue

        return False

    def get_current_session_tasks(self) -> List[TaskType]:
        """Get the list of tasks for the current active session."""
        sessions = self.schedules_config.get("sessions", {})
        now = datetime.now()

        for session_name, session in sessions.items():
            if not session.get("enabled", True):
                continue

            try:
                start_h, start_m = map(int, session["start"].split(":"))
                end_h, end_m = map(int, session["end"].split(":"))

                session_start = now.replace(hour=start_h, minute=start_m, second=0)
                session_end = now.replace(hour=end_h, minute=end_m, second=0)

                if session_start <= now <= session_end:
                    task_names = session.get("tasks", [])
                    return [
                        TaskType(name)
                        for name in task_names
                        if name in TaskType.__members__.values()
                        or any(t.value == name for t in TaskType)
                    ]
            except (ValueError, KeyError):
                continue

        return list(self.tasks.keys())  # Default: all tasks

    def is_rest_day(self) -> bool:
        """Check if today is a scheduled rest day."""
        rest_days = self.anti_detection.get("rest_days_per_week", 0)
        if rest_days <= 0:
            return False

        today = datetime.now().weekday()
        return today == self._rest_day_selected

    def should_idle(self) -> bool:
        """
        Randomly decide if the bot should take an idle pause.
        Used for anti-detection between actions.
        """
        probability = self.anti_detection.get("idle_probability", 0.15)
        return random.random() < probability

    def get_idle_duration(self) -> float:
        """Get random idle duration in seconds."""
        min_dur = self.anti_detection.get("idle_min_duration", 30)
        max_dur = self.anti_detection.get("idle_max_duration", 180)
        return random.uniform(min_dur, max_dur)

    def get_task_pause(self) -> float:
        """Get random pause duration between tasks."""
        min_pause = self.anti_detection.get("min_task_pause", 5)
        max_pause = self.anti_detection.get("max_task_pause", 30)
        return random.uniform(min_pause, max_pause)

    def get_status(self) -> dict:
        """Get scheduler status for reporting."""
        return {
            "active_session": self.is_active_session(),
            "rest_day": self.is_rest_day(),
            "tasks": {
                task_type.value: {
                    "due": schedule.is_due,
                    "minutes_until_due": round(schedule.minutes_until_due, 1),
                    "run_count": schedule.run_count,
                    "fail_count": schedule.fail_count,
                    "enabled": schedule.enabled,
                }
                for task_type, schedule in self.tasks.items()
            },
        }

    def _select_rest_day(self):
        """Select a random rest day for the current week."""
        week_number = datetime.now().isocalendar()[1]
        rng = random.Random(week_number)
        self._rest_day_selected = rng.randint(0, 6)
        day_names = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
        logger.info(f"Día de descanso esta semana: {day_names[self._rest_day_selected]}")
