"""Onboarding wizard for a new church."""

import re

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.hashers import make_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.views.generic import TemplateView, View

from members.models import User
from tenants import signup
from tenants.models import Tenant
from tenants.timezones import DEFAULT_TIMEZONE, TIMEZONE_CHOICES, defaults_for_country, get_zone

RESERVED_SUBDOMAINS = {"www", "admin", "api", "app", "mail", "static", "media", "demo", "login", "health"}


class OpenSignupMixin:
    """Every step is closed when public sign-up is closed."""

    def dispatch(self, request, *args, **kwargs):
        if not signup.signup_open():
            messages.error(request, "El registro de nuevas iglesias está cerrado.")
            return redirect("login")
        return super().dispatch(request, *args, **kwargs)


class OnboardingStartView(OpenSignupMixin, TemplateView):
    """Start page for onboarding wizard."""

    template_name = "onboarding/start.html"

    def dispatch(self, request, *args, **kwargs):
        # If user is already logged in and has completed onboarding, redirect to dashboard
        if request.user.is_authenticated:
            tenant = getattr(request.user, "tenant", None)
            if tenant and tenant.onboarding_completed:
                return redirect("dashboard")
        return super().dispatch(request, *args, **kwargs)


class OnboardingChurchView(OpenSignupMixin, View):
    """Step 1: Church information."""

    template_name = "onboarding/church.html"

    def get(self, request):
        return render(
            request,
            self.template_name,
            {"country_choices": Tenant.COUNTRY_CHOICES},
        )

    def post(self, request):
        name = (request.POST.get("name") or "").strip()
        if not name:
            return render(
                request,
                self.template_name,
                {
                    "country_choices": Tenant.COUNTRY_CHOICES,
                    "errors": ["El nombre de la iglesia es obligatorio."],
                    "data": request.POST,
                },
            )
        # Store church info in session
        request.session["onboarding_church"] = {
            "name": name[:200],
            "denomination": request.POST.get("denomination"),
            "country": request.POST.get("country"),
            "city": request.POST.get("city"),
            "state": request.POST.get("state"),
            "address": request.POST.get("address"),
            "phone": request.POST.get("phone"),
        }
        return redirect("onboarding_admin")


class OnboardingAdminView(OpenSignupMixin, View):
    """Step 2: Create admin user."""

    template_name = "onboarding/admin.html"

    def get(self, request):
        # Check if previous step is complete
        if "onboarding_church" not in request.session:
            return redirect("onboarding_church")
        return render(request, self.template_name)

    def post(self, request):
        if "onboarding_church" not in request.session:
            return redirect("onboarding_church")

        first_name = (request.POST.get("first_name") or "").strip()
        last_name = (request.POST.get("last_name") or "").strip()
        email = (request.POST.get("email") or "").strip().lower()
        password = request.POST.get("password") or ""
        password_confirm = request.POST.get("password_confirm") or ""

        errors = []
        if not first_name:
            errors.append("El nombre es obligatorio.")
        if not last_name:
            errors.append("El apellido es obligatorio.")
        if not email:
            errors.append("El correo es obligatorio.")
        if not password:
            errors.append("La contraseña es obligatoria.")
        elif password != password_confirm:
            errors.append("Las contraseñas no coinciden.")
        else:
            # Django's own rules (length, common passwords, similarity to the name/e-mail...).
            try:
                validate_password(password, User(email=email, first_name=first_name, last_name=last_name))
            except ValidationError as error:
                errors.extend(error.messages)
        if not request.POST.get("terms"):
            errors.append("Debes aceptar los términos y condiciones.")
        if email and User.objects.filter(email__iexact=email).exists():
            errors.append("Ya existe una cuenta con ese correo.")

        if errors:
            return render(request, self.template_name, {"errors": errors, "data": request.POST})

        # Only the hash is kept in the session (which sits in the database), never the password.
        request.session["onboarding_admin"] = {
            "first_name": first_name,
            "last_name": last_name,
            "email": email,
            "password_hash": make_password(password),
        }
        return redirect("onboarding_settings")


class OnboardingSettingsView(OpenSignupMixin, View):
    """Step 3: Basic settings. Submitting it creates the church."""

    template_name = "onboarding/settings.html"

    def _context(self, request, **extra):
        country = request.session["onboarding_church"].get("country")
        selected_timezone, selected_currency = defaults_for_country(country)
        return {
            "currency_choices": Tenant.CURRENCY_CHOICES,
            "timezone_choices": TIMEZONE_CHOICES,
            "selected_currency": selected_currency,
            "selected_timezone": selected_timezone,
            **extra,
        }

    def _incomplete(self, request):
        if "onboarding_church" not in request.session:
            return redirect("onboarding_church")
        if "onboarding_admin" not in request.session:
            return redirect("onboarding_admin")
        return None

    def get(self, request):
        return self._incomplete(request) or render(request, self.template_name, self._context(request))

    def post(self, request):
        incomplete = self._incomplete(request)
        if incomplete:
            return incomplete

        currency = request.POST.get("currency", "USD")
        date_format = request.POST.get("date_format", "DD/MM/YYYY")
        request.session["onboarding_settings"] = {
            "currency": currency if currency in dict(Tenant.CURRENCY_CHOICES) else "USD",
            "timezone": (
                request.POST.get("timezone")
                if get_zone(request.POST.get("timezone"))
                else DEFAULT_TIMEZONE
            ),
            "date_format": date_format if date_format in dict(Tenant.DATE_FORMAT_CHOICES) else "DD/MM/YYYY",
            "enable_families": request.POST.get("enable_families") == "on",
            "enable_tags": request.POST.get("enable_tags") == "on",
        }

        if signup.over_limit(request):
            messages.error(
                request,
                "Se crearon demasiadas iglesias desde tu conexión. Inténtalo de nuevo en una hora.",
            )
            return render(request, self.template_name, self._context(request), status=429)
        return create_church(request)


def _subdomain_for(name):
    """A free subdomain made of the church's name (letters and digits only)."""
    base = re.sub(r"[^a-z0-9]", "", name.lower())[:50] or "iglesia"
    if base in RESERVED_SUBDOMAINS:
        base = f"{base}iglesia"
    subdomain, counter = base, 1
    while Tenant.objects.filter(subdomain=subdomain).exists():
        subdomain = f"{base}{counter}"
        counter += 1
    return subdomain


def create_church(request):
    """Create the church and its administrator from what the wizard collected, sign the
    administrator in and clear the session. Only ever called from a POST."""
    church_data = request.session["onboarding_church"]
    admin_data = request.session["onboarding_admin"]
    settings_data = request.session["onboarding_settings"]

    for attempt in range(3):  # two simultaneous sign-ups can pick the same free subdomain
        try:
            with transaction.atomic():
                tenant = Tenant.objects.create(
                    name=church_data.get("name", ""),
                    subdomain=_subdomain_for(church_data.get("name", "")),
                    denomination=church_data.get("denomination") or "",
                    country=church_data.get("country") or "",
                    city=church_data.get("city") or "",
                    state=church_data.get("state") or "",
                    address=church_data.get("address") or "",
                    phone=church_data.get("phone") or "",
                    email=admin_data.get("email", ""),
                    currency=settings_data.get("currency", "USD"),
                    timezone=settings_data.get("timezone", "America/New_York"),
                    date_format=settings_data.get("date_format", "DD/MM/YYYY"),
                    enable_families=settings_data.get("enable_families", True),
                    enable_tags=settings_data.get("enable_tags", True),
                    onboarding_completed=True,
                )
                user = User.objects.create_user(
                    email=admin_data["email"],
                    first_name=admin_data.get("first_name", ""),
                    last_name=admin_data.get("last_name", ""),
                    role="admin",
                    tenant=tenant,
                )
                user.password = admin_data["password_hash"]  # already hashed
                user.save(update_fields=["password"])
            break
        except IntegrityError:
            if attempt == 2:
                raise
    signup.count_creation(request)

    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    for key in ("onboarding_church", "onboarding_admin", "onboarding_settings"):
        request.session.pop(key, None)
    messages.success(request, f"¡Bienvenido a {tenant.name}!")
    return redirect("dashboard")


class OnboardingCompleteView(OpenSignupMixin, View):
    """Kept for old links: the church is created when step 3 is submitted (a POST), so
    opening this address never creates anything."""

    def get(self, request):
        if request.user.is_authenticated:
            return redirect("dashboard")
        return redirect("onboarding_church")
