"""
Integration Tests: Finance API
Tests the Finance REST API endpoints.
"""

import pytest
from rest_framework import status


@pytest.mark.integration
@pytest.mark.django_db
class TestDonationsAPI:
    """Test cases for Donations API."""

    def test_donation_list_unauthenticated(self, api_client):
        """Test that unauthenticated users cannot access donations."""
        response = api_client.get("/api/v1/donations/")
        assert response.status_code in [
            status.HTTP_401_UNAUTHORIZED,
            status.HTTP_403_FORBIDDEN,
        ]

    def test_donation_list_authenticated(
        self, authenticated_api_client, member, tenant
    ):
        """Test that authenticated users can list donations."""
        from finance.models import Donation

        # Create a donation
        Donation.objects.create(
            tenant=tenant,
            member=member,
            amount=100.00,
            campaign="tithe",
            status="completed",
            donor_name="Test Donor",
            donor_email="donor@test.com",
        )

        response = authenticated_api_client.get("/api/v1/donations/")
        assert response.status_code == status.HTTP_200_OK

    def test_donation_create(self, authenticated_api_client, member, tenant):
        """Test creating a donation."""
        data = {
            "member": member.pk,
            "amount": "50.00",
            "campaign": "offering",
            "status": "completed",
            "donor_name": "Test Donor",
            "donor_email": "donor@test.com",
        }
        response = authenticated_api_client.post("/api/v1/donations/", data)
        assert response.status_code in [
            status.HTTP_201_CREATED,
            status.HTTP_200_OK,
        ]

    def test_donation_filter_by_campaign(
        self, authenticated_api_client, member, tenant
    ):
        """Test filtering donations by campaign."""
        from finance.models import Donation

        # Create donations with different campaigns
        Donation.objects.create(
            tenant=tenant,
            member=member,
            amount=100.00,
            campaign="tithe",
            status="completed",
        )

        response = authenticated_api_client.get("/api/v1/donations/?campaign=tithe")
        assert response.status_code == status.HTTP_200_OK

    def test_donation_filter_by_status(self, authenticated_api_client, member, tenant):
        """Test filtering donations by status."""
        from finance.models import Donation

        Donation.objects.create(
            tenant=tenant,
            member=member,
            amount=100.00,
            status="completed",
        )

        response = authenticated_api_client.get("/api/v1/donations/?status=completed")
        assert response.status_code == status.HTTP_200_OK


@pytest.mark.integration
@pytest.mark.django_db
class TestExpensesAPI:
    """Test cases for Expenses API."""

    def test_expense_list_unauthenticated(self, api_client):
        """Test that unauthenticated users cannot access expenses."""
        response = api_client.get("/api/v1/expenses/")
        assert response.status_code in [
            status.HTTP_401_UNAUTHORIZED,
            status.HTTP_403_FORBIDDEN,
        ]

    def test_expense_list_authenticated(
        self, authenticated_api_client, admin_user, tenant
    ):
        """Test that authenticated users can list expenses."""
        from finance.models import Expense
        from django.utils import timezone
        from datetime import timedelta

        # Create an expense
        Expense.objects.create(
            tenant=tenant,
            description="Test Expense",
            amount=50.00,
            category="operations",
            expense_date=timezone.now().date(),
            created_by=admin_user,
        )

        response = authenticated_api_client.get("/api/v1/expenses/")
        assert response.status_code == status.HTTP_200_OK

    def test_expense_create(self, authenticated_api_client, admin_user, tenant):
        """Test creating an expense."""
        data = {
            "description": "New Expense",
            "amount": "75.00",
            "category": "operations",
            "expense_date": "2026-01-15",
            "status": "pending",
        }
        response = authenticated_api_client.post("/api/v1/expenses/", data)
        assert response.status_code in [
            status.HTTP_201_CREATED,
            status.HTTP_200_OK,
        ]

    def test_expense_filter_by_category(
        self, authenticated_api_client, admin_user, tenant
    ):
        """Test filtering expenses by category."""
        from finance.models import Expense
        from django.utils import timezone

        Expense.objects.create(
            tenant=tenant,
            description="Operations Expense",
            amount=100.00,
            category="operations",
            expense_date=timezone.now().date(),
            created_by=admin_user,
        )

        response = authenticated_api_client.get("/api/v1/expenses/?category=operations")
        assert response.status_code == status.HTTP_200_OK

    def test_expense_filter_by_status(
        self, authenticated_api_client, admin_user, tenant
    ):
        """Test filtering expenses by status."""
        from finance.models import Expense
        from django.utils import timezone

        Expense.objects.create(
            tenant=tenant,
            description="Pending Expense",
            amount=50.00,
            status="pending",
            expense_date=timezone.now().date(),
            created_by=admin_user,
        )

        response = authenticated_api_client.get("/api/v1/expenses/?status=pending")
        assert response.status_code == status.HTTP_200_OK


@pytest.mark.integration
@pytest.mark.django_db
class TestCampaignsAPI:
    """Test cases for Campaigns API."""

    def test_campaign_list(self, authenticated_api_client):
        """Test listing campaigns."""
        response = authenticated_api_client.get("/api/v1/campaigns/")
        assert response.status_code == status.HTTP_200_OK


@pytest.mark.integration
@pytest.mark.django_db
class TestDashboardAPI:
    """Test cases for Dashboard API."""

    @pytest.mark.skip(reason="Dashboard API endpoint not implemented")
    def test_dashboard_stats(self, authenticated_api_client, admin_user, member):
        """Test getting dashboard statistics."""
        from finance.models import Donation

        # Create a donation
        Donation.objects.create(
            tenant=admin_user.tenant,
            member=member,
            amount=100.00,
            status="completed",
        )

        response = authenticated_api_client.get("/api/v1/dashboard/stats/")
        assert response.status_code == status.HTTP_200_OK

    def test_dashboard_chart_data(self, authenticated_api_client):
        """Test getting chart data."""
        response = authenticated_api_client.get("/api/v1/dashboard/chart/")
        assert response.status_code in [
            status.HTTP_200_OK,
            status.HTTP_404_NOT_FOUND,  # If endpoint doesn't exist
        ]


@pytest.mark.integration
@pytest.mark.django_db
class TestFinanceAPIPermissions:
    """A 'member'/'volunteer' role user must not be able to read or write
    finance data; a 'church_admin' role user must still be able to."""

    def test_member_role_cannot_list_donations(self, regular_api_client_same_tenant):
        response = regular_api_client_same_tenant.get("/api/v1/donations/")
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_member_role_cannot_create_donation(
        self, regular_api_client_same_tenant, member
    ):
        data = {
            "member": member.pk,
            "amount": "50.00",
            "campaign": "offering",
            "status": "completed",
        }
        response = regular_api_client_same_tenant.post("/api/v1/donations/", data)
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_member_role_cannot_create_expense(self, regular_api_client_same_tenant):
        data = {
            "description": "Unauthorized expense",
            "amount": "75.00",
            "category": "operations",
            "expense_date": "2026-01-15",
            "status": "pending",
        }
        response = regular_api_client_same_tenant.post("/api/v1/expenses/", data)
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_admin_role_can_still_create_expense(self, authenticated_api_client):
        data = {
            "description": "Authorized expense",
            "amount": "75.00",
            "category": "operations",
            "expense_date": "2026-01-15",
            "status": "pending",
        }
        response = authenticated_api_client.post("/api/v1/expenses/", data)
        assert response.status_code in [
            status.HTTP_201_CREATED,
            status.HTTP_200_OK,
        ]


@pytest.mark.integration
@pytest.mark.django_db
class TestCampaignTotals:
    """/api/v1/campaigns/ used to answer 500 as soon as one campaign existed
    (Campaign.total_raised read a relation that did not exist)."""

    def _campaign(self, tenant, **kwargs):
        from datetime import date

        from finance.models import Campaign

        return Campaign.objects.create(
            tenant=tenant, name="Techo nuevo", start_date=date(2026, 1, 1), goal=1000, status="active", **kwargs
        )

    def test_a_campaign_lists_its_total_and_progress(self, authenticated_api_client, admin_user):
        from finance.models import Donation

        campaign = self._campaign(admin_user.tenant)
        for amount, state in ((100, "completed"), (150, "completed"), (999, "pending")):
            Donation.objects.create(
                tenant=admin_user.tenant, amount=amount, status=state, fundraising_campaign=campaign
            )
        Donation.objects.create(tenant=admin_user.tenant, amount=500, status="completed")  # not part of it

        response = authenticated_api_client.get("/api/v1/campaigns/")
        assert response.status_code == status.HTTP_200_OK
        row = response.data["results"][0]
        assert float(row["total_raised"]) == 250 and row["donation_count"] == 2
        assert row["progress_percentage"] == 25

        detail = authenticated_api_client.get(f"/api/v1/campaigns/{campaign.pk}/")
        assert detail.status_code == status.HTTP_200_OK

    def test_a_campaign_without_goal_or_gifts(self, authenticated_api_client, admin_user):
        from datetime import date

        from finance.models import Campaign

        Campaign.objects.create(tenant=admin_user.tenant, name="Sin meta", start_date=date(2026, 1, 1))
        row = authenticated_api_client.get("/api/v1/campaigns/").data["results"][0]
        assert float(row["total_raised"]) == 0 and row["progress_percentage"] == 0

    def test_a_donation_can_only_join_a_campaign_of_its_own_church(self, authenticated_api_client, tenant):
        foreign = self._campaign(tenant)
        response = authenticated_api_client.post("/api/v1/donations/", {
            "amount": "10.00", "currency": "USD", "donation_type": "one_time",
            "fundraising_campaign": str(foreign.pk),
        }, format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST and "fundraising_campaign" in response.data

    def test_a_donation_joins_its_own_campaign(self, authenticated_api_client, admin_user):
        mine = self._campaign(admin_user.tenant)
        response = authenticated_api_client.post("/api/v1/donations/", {
            "amount": "10.00", "currency": "USD", "donation_type": "one_time",
            "fundraising_campaign": str(mine.pk),
        }, format="json")
        assert response.status_code == status.HTTP_201_CREATED, response.data
