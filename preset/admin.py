
# Register your models here.
from django.contrib import admin
from .models import JobPreset, PresetItem

class PresetItemInline(admin.TabularInline):
    model = PresetItem
    extra = 1
    autocomplete_fields = ['material'] # Щоб зручно шукати матеріали

@admin.register(JobPreset)
class JobPresetAdmin(admin.ModelAdmin):
    inlines = [PresetItemInline]
    list_display = ['name']
    search_fields = ['name']