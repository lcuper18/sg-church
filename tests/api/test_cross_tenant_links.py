"""
The API only lists a church's own records, and now also refuses to LINK records of another
church: every related id in a request (family, tags, member, event, course...) must belong to the
caller's own church.
"""

from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework import status

from education.models import Course, CourseBlock, Enrollment
from events.models import Event, EventRegistration
from members.models import Family, Member, Tag, User

JSON = {"format": "json"}


@pytest.fixture
def mine(admin_user):
    return admin_user.tenant


@pytest.fixture
def theirs(tenant):
    """Another church's records (the `tenant` fixture is a different tenant from admin's)."""
    return {
        "member": Member.objects.create(tenant=tenant, first_name="Ajena", last_name="Persona"),
        "family": Family.objects.create(tenant=tenant, name="Familia Ajena"),
        "tag": Tag.objects.create(tenant=tenant, name="Ajena"),
        "event": Event.objects.create(tenant=tenant, title="Evento ajeno", start_at=timezone.now() + timedelta(days=3)),
        "course": Course.objects.create(tenant=tenant, title="Curso ajeno"),
        "block": CourseBlock.objects.create(tenant=tenant, name="Bloque ajeno"),
        "user": User.objects.create_user(email="ajeno@otra.org", password="Clave-Segura-2026", role="teacher", tenant=tenant),
    }


@pytest.fixture
def own(mine):
    return {
        "member": Member.objects.create(tenant=mine, first_name="Mi", last_name="Persona"),
        "family": Family.objects.create(tenant=mine, name="Mi Familia"),
        "tag": Tag.objects.create(tenant=mine, name="Mia"),
        "event": Event.objects.create(tenant=mine, title="Mi evento", start_at=timezone.now() + timedelta(days=3)),
        "course": Course.objects.create(tenant=mine, title="Mi curso"),
    }


def post(client, url, data):
    return client.post(url, data, format="json")


@pytest.mark.django_db
class TestMembers:
    def test_a_member_cannot_join_another_churchs_family_or_tag(self, authenticated_api_client, theirs):
        response = post(authenticated_api_client, "/api/v1/members/", {
            "first_name": "Nuevo", "last_name": "X", "family": str(theirs["family"].pk),
        })
        assert response.status_code == status.HTTP_400_BAD_REQUEST and "family" in response.data
        response = post(authenticated_api_client, "/api/v1/members/", {
            "first_name": "Nuevo", "last_name": "X", "tags": [str(theirs["tag"].pk)],
        })
        assert response.status_code == status.HTTP_400_BAD_REQUEST and "tags" in response.data
        assert not Member.objects.filter(first_name="Nuevo").exists()

    def test_own_family_and_tag_still_work(self, authenticated_api_client, own):
        response = post(authenticated_api_client, "/api/v1/members/", {
            "first_name": "Nuevo", "last_name": "X", "family": str(own["family"].pk), "tags": [str(own["tag"].pk)],
        })
        assert response.status_code == status.HTTP_201_CREATED, response.data

    def test_updating_cannot_move_a_member_into_another_church_family(self, authenticated_api_client, own, theirs):
        response = authenticated_api_client.patch(
            f"/api/v1/members/{own['member'].pk}/", {"family": str(theirs["family"].pk)}, format="json"
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        own["member"].refresh_from_db()
        assert own["member"].family_id is None

    def test_a_family_head_must_be_from_the_same_church(self, authenticated_api_client, theirs):
        response = post(authenticated_api_client, "/api/v1/families/", {
            "name": "Nueva", "head_of_family": str(theirs["member"].pk),
        })
        assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestEvents:
    def test_required_courses(self, authenticated_api_client, theirs):
        response = post(authenticated_api_client, "/api/v1/events/", {
            "title": "E", "start_at": (timezone.now() + timedelta(days=2)).isoformat(),
            "required_courses": [str(theirs["course"].pk)],
        })
        assert response.status_code == status.HTTP_400_BAD_REQUEST and "required_courses" in response.data

    def test_registering_a_foreign_member_or_event(self, authenticated_api_client, own, theirs):
        for data in (
            {"member": str(theirs["member"].pk), "event": str(own["event"].pk)},
            {"member": str(own["member"].pk), "event": str(theirs["event"].pk)},
        ):
            assert post(authenticated_api_client, "/api/v1/event-registrations/", data).status_code == 400
        assert EventRegistration.objects.count() == 0

    def test_attendance_of_a_foreign_member(self, authenticated_api_client, own, theirs):
        response = post(authenticated_api_client, "/api/v1/event-attendances/", {
            "member": str(theirs["member"].pk), "event": str(own["event"].pk),
        })
        assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestEducation:
    def test_course_links(self, authenticated_api_client, theirs):
        for field, value in (
            ("instructor", theirs["user"].pk),
            ("course_block", theirs["block"].pk),
            ("prerequisite_courses", [str(theirs["course"].pk)]),
        ):
            data = {"title": "C", field: value if isinstance(value, list) else str(value)}
            response = post(authenticated_api_client, "/api/v1/courses/", data)
            assert response.status_code == 400 and field in response.data, field

    def test_enrolling_a_foreign_member_or_course(self, authenticated_api_client, own, theirs):
        for data in (
            {"member": str(theirs["member"].pk), "course": str(own["course"].pk)},
            {"member": str(own["member"].pk), "course": str(theirs["course"].pk)},
        ):
            assert post(authenticated_api_client, "/api/v1/enrollments/", data).status_code == 400
        assert Enrollment.objects.count() == 0

    def test_an_enrollment_cannot_be_created_already_completed(self, authenticated_api_client, own):
        response = post(authenticated_api_client, "/api/v1/enrollments/", {
            "member": str(own["member"].pk), "course": str(own["course"].pk), "status": "completed",
        })
        assert response.status_code == status.HTTP_201_CREATED, response.data
        assert Enrollment.objects.get().status == "enrolled"

    def test_an_enrollment_is_never_repointed(self, authenticated_api_client, own, mine):
        other = Member.objects.create(tenant=mine, first_name="Otra", last_name="Mia")
        enrollment = Enrollment.objects.create(tenant=mine, member=own["member"], course=own["course"])
        authenticated_api_client.patch(
            f"/api/v1/enrollments/{enrollment.pk}/", {"member": str(other.pk), "status": "dropped"}, format="json"
        )
        enrollment.refresh_from_db()
        assert enrollment.member_id == own["member"].pk


@pytest.mark.django_db
class TestFinance:
    def test_a_donation_cannot_point_at_a_foreign_member(self, authenticated_api_client, theirs):
        response = post(authenticated_api_client, "/api/v1/donations/", {
            "member": str(theirs["member"].pk), "amount": "10.00", "currency": "USD", "donation_type": "one_time",
        })
        assert response.status_code == status.HTTP_400_BAD_REQUEST and "member" in response.data

    def test_a_donation_for_an_own_member_works(self, authenticated_api_client, own):
        response = post(authenticated_api_client, "/api/v1/donations/", {
            "member": str(own["member"].pk), "amount": "10.00", "currency": "USD", "donation_type": "one_time",
        })
        assert response.status_code == status.HTTP_201_CREATED, response.data
