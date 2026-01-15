from dal import autocomplete
from django.db.models import Q
from .models import Material

# Переконайся, що імпортував саме модель Material (товару), а не JobMaterial
class MaterialAutocomplete(autocomplete.Select2QuerySetView):
    def get_queryset(self):
        # Якщо користувач не увійшов - нічого не показуємо
        if not self.request.user.is_authenticated:
            return Material.objects.none()

        qs = Material.objects.all()

        if self.q:
            # Шукаємо і по назві, і по артикулу
            qs = qs.filter(
                Q(name__icontains=self.q) | 
                Q(article__icontains=self.q)
            )
        return qs