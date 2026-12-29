from django import forms
from django.contrib import admin
from django.contrib.admin.widgets import FilteredSelectMultiple
import json
from .models import (
    Location, CarClass, BodyElement, 
    OperationCategory, Operation, OperationModifier,
    PaintProduct, MixingScheme,
)

@admin.register(Location)
class LocationAdmin(admin.ModelAdmin):
    list_display = ('id', 'icon', 'name')
    search_fields = ('name',)

@admin.register(CarClass)
class CarClassAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'descr')
    search_fields = ('name',)

class _OperationChoiceField(forms.ModelMultipleChoiceField):
    def label_from_instance(self, obj):
        return f"{obj.name} ({obj.category.name})"


class BodyElementAdminForm(forms.ModelForm):
    operations = _OperationChoiceField(
        queryset=Operation.objects.select_related('category').order_by('category__name', 'name'),
        required=False,
        label="Доступні роботи",
        widget=FilteredSelectMultiple("Доступні роботи", is_stacked=False),
    )

    class Meta:
        model = BodyElement
        fields = ('name', 'default_locations', 'categories')

    class Media:
        js = ('js/bodyelement_operations_filter.js',)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        ops_qs = Operation.objects.select_related('category').order_by('category__name', 'name')
        self.fields['operations'].queryset = ops_qs
        self.fields['operations'].widget.attrs['data-operation-categories'] = json.dumps(
            {str(op.pk): str(op.category_id) for op in ops_qs}
        )
        if self.instance and self.instance.pk:
            self.fields['operations'].initial = self.instance.operations.all()

    def save(self, commit=True):
        instance = super().save(commit=commit)
        if commit:
            instance.operations.set(self.cleaned_data['operations'])
        else:
            old_save_m2m = self.save_m2m

            def save_m2m():
                old_save_m2m()
                instance.operations.set(self.cleaned_data['operations'])

            self.save_m2m = save_m2m
        return instance


@admin.register(BodyElement)
class BodyElementAdmin(admin.ModelAdmin):
    form = BodyElementAdminForm
    fields = ('name', 'default_locations', 'categories', 'operations')
    list_display = ('id', 'name', 'get_default_locations', 'get_operations_count', 'get_categories')
    list_filter = ('default_locations', 'operations', 'categories')
    search_fields = ('name',)
    filter_horizontal = ('default_locations', 'categories')

    @admin.display(description="Допустимі локації")
    def get_default_locations(self, obj):
        return ", ".join(loc.name for loc in obj.default_locations.all()) or "-"

    @admin.display(description="Кількість робіт")
    def get_operations_count(self, obj):
        return obj.operations.count()

    @admin.display(description="Категорії робіт")
    def get_categories(self, obj):
        return ", ".join(cat.name for cat in obj.categories.all()) or "-"


class BodyElementCategoryInline(admin.TabularInline):
    model = BodyElement.categories.through
    autocomplete_fields = ('bodyelement',)
    extra = 1
    verbose_name = "Пов'язана деталь"
    verbose_name_plural = "Пов'язані деталі"


@admin.register(OperationCategory)
class OperationCategoryAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'get_body_elements_count')
    search_fields = ('name',)
    inlines = [BodyElementCategoryInline]

    @admin.display(description="Кількість деталей")
    def get_body_elements_count(self, obj):
        return obj.body_elements.count()

@admin.register(Operation)
class OperationAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'category', 'get_body_elements_count', 'get_default_modifiers')
    list_filter = ('category', 'default_modifiers', 'body_elements')
    search_fields = ('name', 'category__name')
    filter_horizontal = ('default_modifiers', 'body_elements')

    @admin.display(description="Кількість деталей")
    def get_body_elements_count(self, obj):
        return obj.body_elements.count()

    @admin.display(description="Допустимі модифікатори")
    def get_default_modifiers(self, obj):
        return ", ".join(mod.name for mod in obj.default_modifiers.all()) or "-"

@admin.register(OperationModifier)
class OperationModifierAdmin(admin.ModelAdmin):
    list_display = ('id', 'name')
    search_fields = ('name',)


@admin.register(PaintProduct)
class PaintProductAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'category', 'density_g_cm3', 'is_active')
    list_filter = ('category', 'is_active')
    search_fields = ('code', 'name')


@admin.register(MixingScheme)
class MixingSchemeAdmin(admin.ModelAdmin):
    list_display = (
        'name', 'base_product', 'base_parts',
        'hardener', 'hardener_parts',
        'reducer', 'reducer_parts',
        'additive', 'additive_parts',
        'is_active',
    )
    list_filter = ('is_active',)
    search_fields = ('name', 'base_product__code', 'base_product__name')