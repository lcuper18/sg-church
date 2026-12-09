"""
Operations safety nets: the in-process scheduler, the single-church first boot, the demo seeder
guard, and session cleanup.
"""

from datetime import datetime, timedelta
from io import StringIO
from unittest import mock
from zoneinfo import ZoneInfo

import pytest
from celery.schedules import crontab
from django.conf import settings
from django.core.management import call_command
from django.core.management.base import CommandError

from core import scheduler
from members.models import Member, User
from tenants.models import Tenant

def at(hour, minute):
    # crontab hours are read in CELERY_TIMEZONE (celery >= 5.7 converts the time it is given to it).
    return datetime(2026, 11, 15, hour, minute, tzinfo=ZoneInfo(settings.CELERY_TIMEZONE))


class TestScheduler:
    def entry(self, name, **cron):
        return {"task": f"core.tasks.{name}", "schedule": crontab(nowfun=lambda: self.now, **cron)}

    def test_runs_a_due_job_once_and_not_before(self, monkeypatch):
        ran = []
        monkeypatch.setattr(scheduler, "import_string", lambda path: (lambda: ran.append(path)))
        schedule = {"nightly": self.entry("run_backup", hour=3, minute=0)}
        last = {}

        self.now = at(2, 59)
        assert scheduler.run_due(schedule, last, self.now) == []
        self.now = at(3, 0)
        assert scheduler.run_due(schedule, last, self.now) == ["nightly"]
        self.now = at(3, 1)
        assert scheduler.run_due(schedule, last, self.now) == []  # not again the same night
        assert ran == ["core.tasks.run_backup"]

    def test_an_every_five_minutes_job_runs_each_time(self, monkeypatch):
        ran = []
        monkeypatch.setattr(scheduler, "import_string", lambda path: (lambda: ran.append(1)))
        schedule = {"reminders": self.entry("send", minute="*/5")}
        last = {}
        for minute in (0, 5, 10):
            self.now = at(12, minute)
            scheduler.run_due(schedule, last, self.now)
        # The first look only starts the clock (a restart must not re-run everything at once).
        assert len(ran) == 2

    def test_a_failing_job_does_not_stop_the_others(self, monkeypatch):
        calls = []

        def importer(path):
            def task():
                calls.append(path)
                if path.endswith("bad"):
                    raise RuntimeError("boom")
            return task

        monkeypatch.setattr(scheduler, "import_string", importer)
        self.now = at(3, 0)
        schedule = {"a": self.entry("bad", hour=3, minute=0), "b": self.entry("good", hour=3, minute=0)}
        before = at(2, 59)
        assert scheduler.run_due(schedule, {"a": before, "b": before}, self.now) == ["b"]
        assert len(calls) == 2

    def test_the_real_schedule_is_loadable(self, settings):
        for name, entry in settings.CELERY_BEAT_SCHEDULE.items():
            from django.utils.module_loading import import_string

            assert callable(import_string(entry["task"])), name

    def test_the_command_exists(self):
        from django.core.management import get_commands

        assert "run_scheduler" in get_commands()


@pytest.mark.django_db
class TestBootstrap:
    def run(self, monkeypatch, **env):
        for key in ("ADMIN_EMAIL", "ADMIN_PASSWORD", "CHURCH_NAME"):
            monkeypatch.delenv(key, raising=False)
        for key, value in env.items():
            monkeypatch.setenv(key, value)
        out = StringIO()
        call_command("bootstrap_tenant", stdout=out)
        return out.getvalue()

    def test_without_an_admin_email_no_church_is_created_so_the_wizard_stays_open(self, monkeypatch, settings):
        output = self.run(monkeypatch)
        assert "ADMIN_EMAIL is not set" in output and not Tenant.objects.exists()
        settings.SINGLE_CHURCH_INSTALL = True
        from tenants.signup import signup_open

        assert signup_open() is True  # nobody is locked out

    def test_a_missing_password_is_generated_and_shown_once(self, monkeypatch):
        output = self.run(monkeypatch, ADMIN_EMAIL="admin@iglesia.org", CHURCH_NAME="Mi Iglesia")
        user = User.objects.get(email="admin@iglesia.org")
        password = output.split("admin@iglesia.org: ")[1].split()[0]
        assert user.role == "admin" and user.check_password(password) and len(password) >= 12

    def test_a_given_password_is_used_and_not_printed(self, monkeypatch):
        output = self.run(monkeypatch, ADMIN_EMAIL="a@iglesia.org", ADMIN_PASSWORD="Mi-Clave-Segura-1")
        assert "Mi-Clave-Segura-1" not in output
        assert User.objects.get(email="a@iglesia.org").check_password("Mi-Clave-Segura-1")

    def test_running_it_again_changes_nothing(self, monkeypatch):
        self.run(monkeypatch, ADMIN_EMAIL="a@iglesia.org", ADMIN_PASSWORD="Mi-Clave-Segura-1")
        again = self.run(monkeypatch, ADMIN_EMAIL="otro@iglesia.org")
        assert "already exists" in again and User.objects.count() == 1


@pytest.mark.django_db
class TestSeedGuard:
    def seed(self, tenant, **kwargs):
        call_command("seed_demo_data", tenant=tenant.subdomain, members=30, stdout=StringIO(), **kwargs)

    def test_refuses_a_church_with_real_members(self, tenant):
        Member.objects.create(tenant=tenant, first_name="Real", last_name="Persona", email="real@gmail.com")
        with pytest.raises(CommandError, match="not demo data"):
            self.seed(tenant)
        assert Member.objects.filter(tenant=tenant).count() == 1  # nothing touched

    def test_a_member_without_email_also_counts_as_real(self, tenant):
        Member.objects.create(tenant=tenant, first_name="Sin", last_name="Correo")
        with pytest.raises(CommandError):
            self.seed(tenant)

    def test_an_empty_church_is_seeded_and_marked_as_demo(self, tenant):
        self.seed(tenant)
        tenant.refresh_from_db()
        assert tenant.settings["is_demo"] is True and Member.objects.filter(tenant=tenant).count() >= 30

    def test_a_marked_demo_church_can_be_reseeded_even_after_someone_adds_a_real_member(self, tenant):
        self.seed(tenant)
        Member.objects.create(tenant=tenant, first_name="Visita", last_name="Demo", email="x@gmail.com")
        self.seed(tenant)  # still the demo church: allowed

    def test_the_override_exists_for_experts(self, tenant):
        Member.objects.create(tenant=tenant, first_name="Real", last_name="Persona", email="real@gmail.com")
        self.seed(tenant, allow_real_data=True)


@pytest.mark.django_db
def test_expired_sessions_are_cleared(settings):
    settings.SESSION_ENGINE = "django.contrib.sessions.backends.db"
    from django.contrib.sessions.models import Session
    from django.utils import timezone

    from core.tasks import clear_expired_sessions

    Session.objects.create(session_key="old", session_data="x", expire_date=timezone.now() - timedelta(days=1))
    Session.objects.create(session_key="new", session_data="x", expire_date=timezone.now() + timedelta(days=1))
    clear_expired_sessions()
    assert list(Session.objects.values_list("session_key", flat=True)) == ["new"]
