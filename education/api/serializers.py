"""
Serializers for Education (courses) API.
"""

from rest_framework import serializers

from core.api import TenantScopedRelatedMixin
from education.models import BlockCertificate, Course, CourseBlock, Enrollment


class CourseBlockSerializer(serializers.ModelSerializer):
    courses_count = serializers.SerializerMethodField()

    class Meta:
        model = CourseBlock
        fields = [
            "id",
            "name",
            "description",
            "is_active",
            "courses_count",
            "created_at",
        ]

    def get_courses_count(self, obj):
        return obj.courses_count()


class CourseSerializer(TenantScopedRelatedMixin, serializers.ModelSerializer):
    is_standalone = serializers.ReadOnlyField()

    class Meta:
        model = Course
        fields = [
            "id",
            "title",
            "description",
            "instructor",
            "is_active",
            "capacity",
            "requires_baptized",
            "requires_married",
            "prerequisite_courses",
            "course_block",
            "order_in_block",
            "is_standalone",
            "created_at",
        ]


class EnrollmentSerializer(TenantScopedRelatedMixin, serializers.ModelSerializer):
    def create(self, validated_data):
        # Always starts as "enrolled": completing goes through Enrollment.mark_completed(),
        # which checks the block certificate and needs the education role.
        validated_data["status"] = "enrolled"
        return super().create(validated_data)

    def update(self, instance, validated_data):
        # An enrollment is never re-pointed at another member or course.
        validated_data.pop("member", None)
        validated_data.pop("course", None)
        return super().update(instance, validated_data)

    class Meta:
        model = Enrollment
        fields = [
            "id",
            "member",
            "course",
            "status",
            "enrolled_at",
            "completed_at",
        ]
        read_only_fields = ["enrolled_at", "completed_at"]


class BlockCertificateSerializer(serializers.ModelSerializer):
    class Meta:
        model = BlockCertificate
        fields = [
            "id",
            "member",
            "course_block",
            "certificate_number",
            "issued_at",
        ]
        read_only_fields = ["certificate_number", "issued_at"]
