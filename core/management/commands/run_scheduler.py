"""Run the scheduled jobs (backup, reminders, trash purge...) in this process, for installs
without Celery beat. The standalone container starts it next to the web server."""

from django.core.management.base import BaseCommand

from core import scheduler


class Command(BaseCommand):
    help = "Run the scheduled jobs from CELERY_BEAT_SCHEDULE in a simple loop (no Celery needed)."

    def add_arguments(self, parser):
        parser.add_argument("--poll", type=int, default=30, help="Seconds between checks")

    def handle(self, *args, **options):
        scheduler.loop(options["poll"])
