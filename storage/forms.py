from decimal import Decimal
from django import forms
from django.core.exceptions import ValidationError

from .models import Brand, Category, Material


class MaterialForm(forms.ModelForm):
    """Форма створення та редагування матеріалу на складі."""

    class Meta:
        model = Material
        fields = (
            "name",
            "article",
            "category",
            "brand",
            "unit",
            "quantity",
            "min_limit",
            "price_per_unit",
        )
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control", "placeholder": "Напр.: Грунт Dynacoat 1л"}),
            "article": forms.TextInput(attrs={"class": "form-control", "placeholder": "Напр.: DYN-ART-500"}),
            "category": forms.Select(attrs={"class": "form-select"}),
            "brand": forms.Select(attrs={"class": "form-select"}),
            "unit": forms.Select(attrs={"class": "form-select"}),
            "quantity": forms.NumberInput(attrs={"class": "form-control", "step": "0.001", "min": "0", "inputmode": "decimal"}),
            "min_limit": forms.NumberInput(attrs={"class": "form-control", "step": "0.001", "min": "0", "inputmode": "decimal"}),
            "price_per_unit": forms.NumberInput(attrs={"class": "form-control", "step": "0.01", "min": "0", "inputmode": "decimal"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = Category.objects.select_related("parent").order_by("name")
        self.fields["brand"].queryset = Brand.objects.order_by("name")

    def clean_article(self):
        article = (self.cleaned_data.get("article") or "").strip().upper()
        if not article:
            raise ValidationError("Вкажіть артикул матеріалу.")
        return article

    def clean_quantity(self):
        qty = self.cleaned_data.get("quantity")
        if qty is None:
            return Decimal("0")
        if qty < 0:
            raise ValidationError("Залишок не може бути від'ємним.")
        return qty

    def clean_min_limit(self):
        limit = self.cleaned_data.get("min_limit")
        if limit is None:
            return Decimal("0")
        if limit < 0:
            raise ValidationError("Мінімальний ліміт не може бути від'ємним.")
        return limit

    def clean_price_per_unit(self):
        price = self.cleaned_data.get("price_per_unit")
        if price is None:
            return Decimal("0")
        if price < 0:
            raise ValidationError("Ціна не може бути від'ємною.")
        return price


MaterialCreateForm = MaterialForm


class CategoryForm(forms.ModelForm):
    """Швидке додавання категорії або підкатегорії матеріалів."""

    class Meta:
        model = Category
        fields = ("name", "parent")
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control", "placeholder": "Назва категорії"}),
            "parent": forms.Select(attrs={"class": "form-select"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["parent"].required = False
        self.fields["parent"].queryset = Category.objects.select_related("parent").order_by("name")


class BrandForm(forms.ModelForm):
    """Швидке додавання бренду."""

    class Meta:
        model = Brand
        fields = ("name", "country")
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control", "placeholder": "Напр.: Dynacoat або 3M"}),
            "country": forms.TextInput(attrs={"class": "form-control", "placeholder": "Країна (необов'язково)"}),
        }
