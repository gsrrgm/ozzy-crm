# workshop/forms/layout.py
from crispy_forms.layout import LayoutObject
from django.template.loader import render_to_string

class OperationsTreeLayout(LayoutObject):
    def render(self, form, context, template_pack=None, **kwargs):
        # Рендеримо наш окремий файл з акордеоном
        return render_to_string('workshop/partials/operations_tree.html', context.flatten())