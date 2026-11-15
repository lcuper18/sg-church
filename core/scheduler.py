"""A tiny scheduler for installs that have no Celery beat (the single-church / SQLite setup).

It reads the same CELERY_BEAT_SCHEDULE the hosted setup uses and calls each due task directly
(tasks run inline there), so nightly backups, the trash purge, event reminders and session
cleanup happen without extra services. State is kept in memory: after a restart it simply starts
counting again, which is fine for jobs that run every few minutes or once a day."""

import logging
import time

from celery import current_app
from django.conf import settings
from django.utils.module_loading import import_string

logger = logging.getLogger(__name__)


def run_due(schedule, last_run, now):
    """Run every job in `schedule` that is due. `last_run` maps job name -> datetime of its last
    run and is updated in place. Returns the names that ran."""
    ran = []
    for name, entry in schedule.items():
        is_due, _next_check = entry["schedule"].is_due(last_run.setdefault(name, now))
        if not is_due:
            continue
        last_run[name] = now
        try:
            task = import_string(entry["task"].rsplit(".", 1)[0] + "." + entry["task"].rsplit(".", 1)[1])
            task()
            ran.append(name)
        except Exception:  # one failing job never stops the others, nor the loop
            logger.exception("Scheduled job %s failed", name)
    return ran


def loop(poll_seconds=30):
    last_run = {}
    schedule = getattr(settings, "CELERY_BEAT_SCHEDULE", {})
    logger.info("Scheduler started with jobs: %s", ", ".join(schedule) or "none")
    while True:
        run_due(schedule, last_run, current_app.now())
        time.sleep(poll_seconds)
