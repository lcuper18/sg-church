"""
URL configuration for SG Church project.
"""

from django.contrib import admin
from django.contrib.auth.decorators import login_required
from django.urls import include, path, re_path
from django.conf import settings
from django.conf.urls.static import static
from core.health import health_check
import allauth.urls
from allauth.account.views import (
    AccountInactiveView,
    LoginView,
    LogoutView,
    PasswordResetDoneView,
    PasswordResetFromKeyDoneView,
    PasswordResetFromKeyView,
    PasswordResetView,
    ReauthenticateView,
    SignupView,
)


# The Django admin's own login form knows nothing about two-step verification or the
# attempt limits: anonymous visitors are sent to the normal sign-in first (allauth, with
# both), and only then reach the admin.
admin.site.login = login_required(admin.site.login)

# Override allauth URLs to use custom templates
# Include both old names (account_*) for allauth compatibility and new names
allauth_url_patterns = [
    path(
        "login/",
        LoginView.as_view(template_name="account/login.html"),
        name="login",
    ),
    path(
        "login/",
        LoginView.as_view(template_name="account/login.html"),
        name="account_login",  # Alias for allauth compatibility
    ),
    path(
        "logout/",
        LogoutView.as_view(template_name="account/logout.html"),
        name="logout",
    ),
    path(
        "logout/",
        LogoutView.as_view(template_name="account/logout.html"),
        name="account_logout",  # Alias for allauth
    ),
    path(
        "signup/",
        SignupView.as_view(template_name="account/signup.html"),
        name="signup",
    ),
    path(
        "signup/",
        SignupView.as_view(template_name="account/signup.html"),
        name="account_signup",  # Alias for allauth
    ),
    path(
        "reauthenticate/",
        ReauthenticateView.as_view(template_name="account/reauthenticate.html"),
        name="account_reauthenticate",
    ),
    path(
        "inactive/",
        AccountInactiveView.as_view(template_name="account/account_inactive.html"),
        name="account_inactive",
    ),
    path(
        "password/reset/",
        PasswordResetView.as_view(template_name="account/password_reset.html"),
        name="password_reset",
    ),
    path(
        "password/reset/",
        PasswordResetView.as_view(template_name="account/password_reset.html"),
        name="account_reset_password",  # Alias for allauth
    ),
    # The rest of the reset flow. allauth's own URLconf is not included (the
    # views above are overridden one by one), so these names must exist here or
    # the reset form crashes with NoReverseMatch when it sends the e-mail.
    path(
        "password/reset/done/",
        PasswordResetDoneView.as_view(template_name="account/password_reset_done.html"),
        name="account_reset_password_done",
    ),
    re_path(
        r"^password/reset/key/(?P<uidb36>[0-9A-Za-z]+)-(?P<key>.+)/$",
        PasswordResetFromKeyView.as_view(
            template_name="account/password_reset_from_key.html"
        ),
        name="account_reset_password_from_key",
    ),
    path(
        "password/reset/key/done/",
        PasswordResetFromKeyDoneView.as_view(
            template_name="account/password_reset_from_key_done.html"
        ),
        name="account_reset_password_from_key_done",
    ),
]

urlpatterns = [
    # Admin
    path(settings.ADMIN_URL, admin.site.urls),
    # Health check
    path("health/", health_check, name="health_check"),
    # Allauth (authentication) - custom templates
    path("accounts/", include(allauth_url_patterns)),
    path("accounts/social/", include("allauth.socialaccount.urls")),
    # Two-step verification: set-up page, login challenge, recovery codes
    path("accounts/2fa/", include("allauth.mfa.urls")),
    # Local apps
    path("email/", include("emails.urls")),
    path("api/v1/", include("members.api.urls")),
    path("api/v1/", include("finance.api.urls")),
    path("api/v1/", include("notifications.urls")),
    path("api/v1/", include("education.api.urls")),
    path("api/v1/", include("events.api.urls")),
    # Public donation pages
    path(
        "donate/",
        lambda r: __import__("finance.views", fromlist=["donate_page"]).donate_page(r),
        name="donate_page",
    ),
    path(
        "donate/checkout/",
        lambda r: __import__(
            "finance.views", fromlist=["create_checkout_session"]
        ).create_checkout_session(r),
        name="donate_checkout",
    ),
    path(
        "donate/success/",
        lambda r: __import__(
            "finance.views", fromlist=["donation_success"]
        ).donation_success(r),
        name="donate_success",
    ),
    path(
        "api/v1/webhooks/stripe/",
        lambda r: __import__(
            "finance.views", fromlist=["stripe_webhook"]
        ).stripe_webhook(r),
        name="stripe_webhook",
    ),
    # Home and members
    path("", include("core.urls")),
    path("members/", include("members.urls")),
    path("finance/", include("finance.urls")),
    path("education/", include("education.urls")),
    path("events/", include("events.urls")),
]

# Uploaded files go through a view that checks who may open them (core/media.py).
urlpatterns += [
    re_path(
        rf"^{settings.MEDIA_URL.lstrip('/')}(?P<name>.+)$",
        lambda request, name: __import__("core.media", fromlist=["serve_media"]).serve_media(request, name),
        name="media",
    ),
]

if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
