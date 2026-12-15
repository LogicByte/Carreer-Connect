from django import forms
from django.utils import timezone

from .models import Company, CompanyMembership, Job, JobApplication, Resume


class CompanyCreationForm(forms.ModelForm):
    class Meta:
        model = Company
        fields = ("name",)
        widgets = {
            "name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "autocomplete": "organization",
                    "placeholder": "Company name",
                }
            ),
        }


class JobForm(forms.ModelForm):
    status = forms.ChoiceField(
        choices=(
            (Job.Status.DRAFT, Job.Status.DRAFT.label),
            (Job.Status.OPEN, Job.Status.OPEN.label),
            (Job.Status.CLOSED, Job.Status.CLOSED.label),
        ),
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    class Meta:
        model = Job
        fields = ("title", "description", "location", "deadline", "status")
        widgets = {
            "title": forms.TextInput(attrs={"class": "form-control"}),
            "description": forms.Textarea(
                attrs={"class": "form-control", "rows": 8}
            ),
            "location": forms.TextInput(attrs={"class": "form-control"}),
            "deadline": forms.DateTimeInput(
                attrs={"class": "form-control", "type": "datetime-local"},
                format="%Y-%m-%dT%H:%M",
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["deadline"].input_formats = ["%Y-%m-%dT%H:%M"]

    def clean(self):
        cleaned_data = super().clean()
        deadline = cleaned_data.get("deadline")
        status = cleaned_data.get("status")
        if (
            deadline is not None
            and status == Job.Status.OPEN
            and deadline <= timezone.now()
        ):
            self.add_error(
                "deadline",
                "An open job must have a future application deadline.",
            )
        return cleaned_data


class CompanyMembershipRoleForm(forms.Form):
    role = forms.ChoiceField(
        choices=CompanyMembership.Role.choices,
        widget=forms.Select(attrs={"class": "form-select form-select-sm"}),
    )


class ApplicationStatusForm(forms.Form):
    status = forms.ChoiceField(
        choices=(),
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    def __init__(self, *args, choices=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["status"].choices = [("", "Choose a status"), *choices]


class ApplicationForm(forms.ModelForm):
    class Meta:
        model = JobApplication
        fields = ("resume", "cover_letter")
        widgets = {
            "resume": forms.Select(attrs={"class": "form-select"}),
            "cover_letter": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 7,
                    "maxlength": 5000,
                    "placeholder": "Tell the hiring team why this role is a good fit.",
                }
            ),
        }

    def __init__(self, applicant, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["resume"].queryset = Resume.objects.filter(
            owner=applicant
        ).order_by("-is_default", "label")
        self.fields["resume"].empty_label = "Choose a saved resume"
