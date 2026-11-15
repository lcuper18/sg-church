"""
E2E Tests: taking attendance in a church with more than 1000 members.
"""

from datetime import timedelta

import pytest
from django.utils import timezone

PASSWORD = "testpassword123"


@pytest.fixture
def big_event(admin_user):
    from events.models import Event
    from members.models import Member

    Member.objects.bulk_create(
        [
            Member(tenant=admin_user.tenant, first_name=f"N{i:04d}", last_name="Grande", search_text=f"n{i:04d} grande")
            for i in range(1100)  # bulk_create skips save(), which is what fills search_text
        ]
    )
    return Event.objects.create(
        tenant=admin_user.tenant, title="Culto grande", start_at=timezone.now() - timedelta(hours=2)
    )


@pytest.mark.e2e
@pytest.mark.django_db
class TestBigAttendanceE2E:
    def test_a_1100_member_sheet_saves(self, big_event, page, live_server_url, admin_user):
        page.goto(f"{live_server_url}/accounts/login/")
        page.fill("#id_login", admin_user.email)
        page.fill("#id_password", PASSWORD)
        page.click("button[type='submit']")
        page.wait_for_url(lambda url: "/accounts/login/" not in url)

        page.goto(f"{live_server_url}/events/{big_event.pk}/attendance/")
        page.wait_for_selector(".attendance-row")
        page.fill("#live-search", "N0007")
        page.press("#live-search", "Enter")  # one match: Enter marks it present
        page.click("button:has-text('Guardar asistencia')")
        page.wait_for_url(lambda url: "/attendance/" not in url)
        assert "Asistencia guardada: 1 presentes" in page.inner_text("body")
