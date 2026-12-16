from django import forms
from django.db import IntegrityError, transaction
from django.utils.text import slugify

from .models import Article, ArticleCategory, ArticleComment, Tag


class ArticleCommentForm(forms.ModelForm):
    class Meta:
        model = ArticleComment
        fields = ('body',)
        widgets = {'body': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'maxlength': 1000, 'placeholder': 'Add a thoughtful comment...'})}


class ArticleForm(forms.ModelForm):
    new_category = forms.CharField(
        required=False,
        max_length=100,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Or create a category",
                "autocomplete": "off",
            }
        ),
    )
    new_tags = forms.CharField(
        required=False,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Add tags separated by commas",
                "autocomplete": "off",
            }
        ),
    )
    category = forms.ModelChoiceField(
        queryset=ArticleCategory.objects.order_by("name"),
        required=False,
        empty_label="Select an existing category",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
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
            "new_category",
            "tags",
            "new_tags",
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
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = ArticleCategory.objects.order_by("name")

    def clean_body(self):
        body = self.cleaned_data["body"]
        if not body.strip():
            raise forms.ValidationError("Write some content before saving.")
        return body

    def clean_new_category(self):
        name = " ".join(self.cleaned_data["new_category"].split())
        if name and not slugify(name):
            raise forms.ValidationError("Use a category name containing letters or numbers.")
        return name

    def clean_new_tags(self):
        raw_tags = self.cleaned_data["new_tags"]
        names = []
        seen = set()
        for value in raw_tags.split(","):
            name = " ".join(value.split())
            key = slugify(name).casefold()
            if name and not key:
                raise forms.ValidationError(
                    "Each tag must contain at least one letter or number."
                )
            if name and key and key not in seen:
                names.append(name)
                seen.add(key)
        return names

    def clean(self):
        cleaned_data = super().clean()
        category = cleaned_data.get("category")
        new_category = cleaned_data.get("new_category")
        if not category and not new_category:
            self.add_error("category", "Choose a category or create one.")
        elif category and new_category:
            self.add_error(
                "new_category",
                "Choose an existing category or create a new one, not both.",
            )

        selected_tags = cleaned_data.get("tags")
        new_tags = cleaned_data.get("new_tags", [])
        if selected_tags is not None:
            selected_slugs = {tag.slug for tag in selected_tags}
            all_slugs = selected_slugs | {slugify(name).casefold() for name in new_tags}
            if len(all_slugs) > 5:
                self.add_error("new_tags", "Choose or add no more than five tags in total.")
        return cleaned_data

    @staticmethod
    def _get_or_create_named(model, name):
        base_slug = slugify(name)
        if not base_slug:
            raise forms.ValidationError("Use a name containing letters or numbers.")
        slug_field = model._meta.get_field("slug")
        base_slug = base_slug[: slug_field.max_length].rstrip("-") or "item"
        suffix = 1
        while True:
            suffix_text = "" if suffix == 1 else f"-{suffix}"
            slug = f"{base_slug[:slug_field.max_length - len(suffix_text)]}{suffix_text}"
            try:
                with transaction.atomic():
                    item, _ = model.objects.get_or_create(
                        slug=slug,
                        defaults={"name": name},
                    )
                if item.name.casefold() == name.casefold():
                    return item
            except IntegrityError:
                existing = model.objects.filter(slug=slug).first()
                if existing and existing.name.casefold() == name.casefold():
                    return existing
                if existing is None:
                    raise
            suffix += 1

    def resolve_category(self):
        return self.cleaned_data.get("category") or self._get_or_create_named(
            ArticleCategory, self.cleaned_data["new_category"]
        )

    def resolve_tags(self):
        tags = {tag.pk: tag for tag in self.cleaned_data.get("tags", [])}
        for name in self.cleaned_data.get("new_tags", []):
            tag = self._get_or_create_named(Tag, name)
            tags[tag.pk] = tag
        return list(tags.values())

    def clean_tags(self):
        tags = self.cleaned_data["tags"]
        if tags.count() > 5:
            raise forms.ValidationError("Choose no more than five tags.")
        return tags
