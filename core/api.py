"""Helpers shared by the REST serializers."""

from rest_framework import serializers


class TenantScopedRelatedMixin:
    """Every writable related field (foreign key or many-to-many) only accepts records of
    the caller's own church.

    The viewsets already filter what is *listed* by church, but a serializer's related
    fields default to "any row in the table": without this, a request could link a member,
    family, course... of another church to its own records. Records of a model that has no
    `tenant` column are left alone; a user without a church can reach nothing (a platform
    superuser keeps the unrestricted default)."""

    def get_fields(self):
        fields = super().get_fields()
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if user is None or not getattr(user, "is_authenticated", False):
            return fields
        tenant = getattr(user, "tenant", None)
        if tenant is None and getattr(user, "is_superuser", False):
            return fields
        for field in fields.values():
            relation = getattr(field, "child_relation", field)  # many=True wraps it
            if getattr(field, "read_only", False) or not isinstance(
                relation, serializers.PrimaryKeyRelatedField
            ):
                continue
            queryset = relation.queryset
            if queryset is None or not any(f.name == "tenant" for f in queryset.model._meta.get_fields()):
                continue
            relation.queryset = queryset.filter(tenant=tenant) if tenant else queryset.none()
        return fields
