from django import forms

from .models import Article, ArticleCategory, Tag


class ArticleForm(forms.ModelForm):
    tags = forms.ModelMultipleChoiceField(
        queryset=Tag.objects.order_by("name"),
        required=False,
        widget=forms.SelectMultiple(
            attrs={"class": "form-select", "size": 6}
        ),
    )
    status = forms.ChoiceField(
        choices=(
            (Article.Status.DRAFT, Article.Status.DRAFT.label),
            (Article.Status.PUBLISHED, Article.Status.PUBLISHED.label),
        ),
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    class Meta:
        model = Article
        fields = (
            "title",
            "excerpt",
            "body",
            "cover_image",
            "category",
            "tags",
            "status",
        )
        widgets = {
            "title": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "A clear, engaging title",
                }
            ),
            "excerpt": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "maxlength": 500,
                    "placeholder": "A short introduction (optional)",
                }
            ),
            "body": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 16,
                    "placeholder": "Write your article...",
                }
            ),
            "cover_image": forms.ClearableFileInput(
                attrs={"class": "form-control", "accept": "image/*"}
            ),
            "category": forms.Select(attrs={"class": "form-select"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = ArticleCategory.objects.order_by("name")

    def clean_body(self):
        body = self.cleaned_data["body"]
        if not body.strip():
            raise forms.ValidationError("Write some content before saving.")
        return body

    def clean_tags(self):
        tags = self.cleaned_data["tags"]
        if tags.count() > 5:
            raise forms.ValidationError("Choose no more than five tags.")
        return tags
