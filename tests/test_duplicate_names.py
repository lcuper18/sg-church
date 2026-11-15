"""A duplicate tag / block name is a form error (the page shows it), not a server error."""

import pytest
from django.urls import reverse

from education.models import CourseBlock
from members.models import Tag


@pytest.fixture
def tenant(admin_user):
    admin_user.tenant.onboarding_completed = True
    admin_user.tenant.save()
    return admin_user.tenant


@pytest.mark.django_db
class TestTags:
    def test_creating_a_duplicate_shows_an_error(self, authenticated_client, tenant):
        Tag.objects.create(tenant=tenant, name="Jóvenes")
        response = authenticated_client.post(reverse("tag_create"), {"name": "jóvenes ", "color": "#3B82F6"})
        assert response.status_code == 200 and "Ya existe una etiqueta" in response.content.decode()
        assert Tag.objects.filter(tenant=tenant).count() == 1

    def test_the_same_name_in_another_church_is_fine(self, authenticated_client, tenant):
        from tenants.models import Tenant

        Tag.objects.create(tenant=Tenant.objects.create(name="Otra", subdomain="otra-tag"), name="Jóvenes")
        response = authenticated_client.post(reverse("tag_create"), {"name": "Jóvenes", "color": "#3B82F6"})
        assert response.status_code == 302

    def test_renaming_to_an_existing_name_is_refused_but_keeping_your_own_is_fine(self, authenticated_client, tenant):
        Tag.objects.create(tenant=tenant, name="Música")
        mine = Tag.objects.create(tenant=tenant, name="Jóvenes")
        refused = authenticated_client.post(reverse("tag_update", args=[mine.pk]), {"name": "Música", "color": "#3B82F6"})
        assert refused.status_code == 200 and "Ya existe" in refused.content.decode()
        fine = authenticated_client.post(reverse("tag_update", args=[mine.pk]), {"name": "Jóvenes", "color": "#112233"})
        assert fine.status_code == 302


@pytest.mark.django_db
class TestBlocks:
    def test_creating_a_duplicate_shows_an_error(self, authenticated_client, tenant):
        CourseBlock.objects.create(tenant=tenant, name="Fundamentos")
        response = authenticated_client.post(reverse("course_block_create"), {"name": "fundamentos", "is_active": "on"})
        assert response.status_code == 200 and "Ya existe un bloque" in response.content.decode()
        assert CourseBlock.objects.filter(tenant=tenant).count() == 1

    def test_a_trashed_block_does_not_block_the_name(self, authenticated_client, tenant):
        CourseBlock.objects.create(tenant=tenant, name="Fundamentos").soft_delete()
        response = authenticated_client.post(reverse("course_block_create"), {"name": "Fundamentos", "is_active": "on"})
        assert response.status_code == 302

    def test_renaming(self, authenticated_client, tenant):
        CourseBlock.objects.create(tenant=tenant, name="A")
        other = CourseBlock.objects.create(tenant=tenant, name="B")
        refused = authenticated_client.post(reverse("course_block_update", args=[other.pk]), {"name": "A", "is_active": "on"})
        assert refused.status_code == 200 and "Ya existe" in refused.content.decode()
