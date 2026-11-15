"""Forms for the education app."""

from django import forms

from .models import CourseBlock


class CourseBlockForm(forms.ModelForm):
    """A block of courses; its name is unique among the church's blocks (a duplicate is a form
    error, not a crash)."""

    class Meta:
        model = CourseBlock
        fields = ["name", "description", "is_active"]

    def __init__(self, *args, tenant=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.tenant = tenant

    def clean_name(self):
        name = (self.cleaned_data["name"] or "").strip()
        taken = CourseBlock.objects.filter(tenant=self.tenant, name__iexact=name)
        if self.instance.pk:
            taken = taken.exclude(pk=self.instance.pk)
        if self.tenant is not None and taken.exists():
            raise forms.ValidationError("Ya existe un bloque con ese nombre.")
        return name
