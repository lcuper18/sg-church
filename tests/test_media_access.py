"""
Uploaded files are private: random names under the church id, served only to the people who may see
them. Church logos are public (the donation page shows them).
"""

import io
import uuid

import pytest
from django.core.files.base import ContentFile
from django.test import Client
from django.urls import reverse
from PIL import Image

from finance.models import Expense
from members.models import Member, User
from tenants.models import Tenant


def png_bytes():
    buffer = io.BytesIO()
    Image.new("RGB", (4, 4), "red").save(buffer, "PNG")
    return buffer.getvalue()


@pytest.fixture(autouse=True)
def media_root(settings, tmp_path):
    settings.MEDIA_ROOT = str(tmp_path / "media")


@pytest.fixture
def tenant(admin_user):
    return admin_user.tenant


@pytest.fixture
def photo_member(tenant):
    member = Member.objects.create(tenant=tenant, first_name="Con", last_name="Foto")
    member.photo.save("yo.png", ContentFile(png_bytes()))
    return member


@pytest.fixture
def receipt(tenant, admin_user):
    expense = Expense.objects.create(
        tenant=tenant, description="Luz", amount=10, expense_date="2026-01-01", created_by=admin_user
    )
    expense.receipt.save("factura-luz.pdf", ContentFile(b"%PDF-1.4 recibo"))
    return expense


def login(user):
    client = Client()
    client.force_login(user)
    return client


def make_user(tenant, role):
    return User.objects.create_user(email=f"{role}-{uuid.uuid4().hex[:5]}@t.org", password="Clave-Segura-2026", role=role, tenant=tenant)


@pytest.mark.django_db
class TestPaths:
    def test_names_are_random_and_carry_the_church(self, photo_member, receipt, tenant):
        for name, kind in ((photo_member.photo.name, "members/photos"), (receipt.receipt.name, "expenses/receipts")):
            assert name.startswith(f"{kind}/{tenant.pk}/")
            assert "yo" not in name.rsplit("/", 1)[1] and "factura" not in name

    def test_two_uploads_of_the_same_name_do_not_collide(self, tenant):
        first = Member.objects.create(tenant=tenant, first_name="A", last_name="A")
        second = Member.objects.create(tenant=tenant, first_name="B", last_name="B")
        first.photo.save("yo.png", ContentFile(png_bytes()))
        second.photo.save("yo.png", ContentFile(png_bytes()))
        assert first.photo.name != second.photo.name

    def test_the_extension_is_kept_lowercase(self, tenant):
        member = Member.objects.create(tenant=tenant, first_name="A", last_name="A")
        member.photo.save("YO.PNG", ContentFile(png_bytes()))
        assert member.photo.name.endswith(".png")


@pytest.mark.django_db
class TestPhotos:
    def test_staff_of_the_same_church_can_open_it(self, admin_user, photo_member):
        response = login(admin_user).get(photo_member.photo.url)
        assert response.status_code == 200 and response["Content-Type"] == "image/png"
        assert b"".join(response.streaming_content).startswith(b"\x89PNG")
        assert "private" in response["Cache-Control"] and response["X-Content-Type-Options"] == "nosniff"

    def test_anonymous_gets_nothing(self, photo_member):
        assert Client().get(photo_member.photo.url).status_code == 404

    def test_a_plain_member_of_the_same_church_gets_nothing(self, tenant, photo_member):
        assert login(make_user(tenant, "member")).get(photo_member.photo.url).status_code == 404

    def test_another_church_gets_nothing(self, photo_member):
        other = Tenant.objects.create(name="Otra", subdomain="otra-media")
        assert login(make_user(other, "admin")).get(photo_member.photo.url).status_code == 404

    def test_the_member_list_shows_the_photo_to_staff(self, admin_user, photo_member):
        admin_user.tenant.onboarding_completed = True
        admin_user.tenant.save()
        assert photo_member.photo.url in login(admin_user).get(reverse("member_list")).content.decode()


@pytest.mark.django_db
class TestReceipts:
    def test_finance_staff_can_open_it(self, admin_user, receipt):
        response = login(admin_user).get(receipt.receipt.url)
        assert response.status_code == 200 and b"".join(response.streaming_content).startswith(b"%PDF")

    @pytest.mark.parametrize("role", ["volunteer", "pastor", "teacher", "member"])
    def test_other_roles_get_nothing(self, tenant, receipt, role):
        assert login(make_user(tenant, role)).get(receipt.receipt.url).status_code == 404

    def test_the_treasurer_can(self, tenant, receipt):
        assert login(make_user(tenant, "treasurer")).get(receipt.receipt.url).status_code == 200

    def test_another_church_gets_nothing(self, receipt):
        other = Tenant.objects.create(name="Otra", subdomain="otra-media2")
        assert login(make_user(other, "admin")).get(receipt.receipt.url).status_code == 404


@pytest.mark.django_db
class TestLogos:
    def test_a_logo_is_public(self, tenant):
        tenant.logo.save("logo.png", ContentFile(png_bytes()))
        response = Client().get(tenant.logo.url)
        assert response.status_code == 200 and "public" in response["Cache-Control"]


@pytest.mark.django_db
class TestSafety:
    @pytest.mark.parametrize("path", [
        "/media/../../etc/passwd", "/media/members/photos/../../../etc/passwd",
        "/media/members/photos/%2e%2e/%2e%2e/etc/passwd", "/media/nonsense", "/media/",
    ])
    def test_nothing_outside_the_folder(self, admin_user, path):
        assert login(admin_user).get(path).status_code == 404

    def test_a_missing_file_is_a_404_not_an_error(self, admin_user, tenant):
        assert login(admin_user).get(f"/media/members/photos/{tenant.pk}/{uuid.uuid4().hex}.png").status_code == 404

    def test_old_files_with_the_original_name_are_resolved_through_the_database(self, admin_user, tenant, settings):
        import os

        member = Member.objects.create(tenant=tenant, first_name="Vieja", last_name="Foto")
        os.makedirs(os.path.join(settings.MEDIA_ROOT, "members/photos"))
        with open(os.path.join(settings.MEDIA_ROOT, "members/photos/vieja.png"), "wb") as handle:
            handle.write(png_bytes())
        Member.objects.filter(pk=member.pk).update(photo="members/photos/vieja.png")
        assert login(admin_user).get("/media/members/photos/vieja.png").status_code == 200
        assert Client().get("/media/members/photos/vieja.png").status_code == 404

    def test_only_get(self, admin_user, photo_member):
        assert login(admin_user).post(photo_member.photo.url).status_code == 405


@pytest.mark.django_db
class TestExpenseApprover:
    def test_editing_no_longer_wipes_the_approver_and_records_who_approved(self, admin_user, receipt):
        admin_user.tenant.onboarding_completed = True
        admin_user.tenant.save()
        client = login(admin_user)
        data = {"description": "Luz", "amount": "10", "category": "other", "status": "approved", "expense_date": "2026-01-01"}
        client.post(reverse("expense_update", args=[receipt.pk]), data)
        receipt.refresh_from_db()
        assert receipt.approved_by == admin_user
        data["description"] = "Luz y agua"
        client.post(reverse("expense_update", args=[receipt.pk]), data)
        receipt.refresh_from_db()
        assert receipt.approved_by == admin_user and receipt.description == "Luz y agua"

    def test_a_user_of_another_church_cannot_be_injected(self, admin_user, receipt):
        stranger = User.objects.create_user(email="x@otra.org", password="Clave-Segura-2026", role="admin", tenant=Tenant.objects.create(name="Z", subdomain="zz-media"))
        data = {"description": "Luz", "amount": "10", "category": "other", "status": "pending", "expense_date": "2026-01-01", "approved_by": str(stranger.pk)}
        login(admin_user).post(reverse("expense_update", args=[receipt.pk]), data)
        receipt.refresh_from_db()
        assert receipt.approved_by is None
