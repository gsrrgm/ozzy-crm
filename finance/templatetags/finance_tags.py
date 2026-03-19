from django import template
register = template.Library()


@register.filter
def get_form_field(form, field_name):
    # Виводимо в консоль для відладки, якщо треба
    print(f"Looking for: {field_name} in {form.fields.keys()}") 
    if field_name in form.fields:
        return form[field_name]
    return ""