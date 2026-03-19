from django.contrib import admin
from django.urls import path
from django.shortcuts import render, redirect
from .models import MatrixPrice
from .forms import PriceMatrixForm
from directory.models import CarClass, OperationModifier

@admin.register(MatrixPrice)
class MatrixPriceAdmin(admin.ModelAdmin):
    change_list_template = "admin/finance/matrix_change_list.html"
    list_display = ('operation', 'element_item', 'car_class', 'operation_modifier', 'price')
    list_filter = ('operation', 'car_class', 'element_item')

    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path('add-matrix/', self.admin_site.admin_view(self.matrix_view), name='finance_matrix_add'),
        ]
        return custom_urls + urls

    def matrix_view(self, request):
        car_classes = CarClass.objects.all()
        
        # Визначаємо поточні ID з GET (фільтр) або POST (збереження)
        op_id = request.GET.get('operation') or request.POST.get('operation')
        el_id = request.GET.get('element') or request.POST.get('element')

        # Отримуємо модифікатори тільки для цієї операції
        if op_id:
            modifiers = OperationModifier.objects.filter(operation__id=op_id)
        else:
            modifiers = OperationModifier.objects.none()

        # Збираємо існуючі ціни для предзаповнення полів
        initial_prices = {}
        if op_id and el_id:
            existing = MatrixPrice.objects.filter(operation_id=op_id, element_item_id=el_id)
            for p in existing:
                key = f'price_{p.car_class_id}_{p.operation_modifier_id}'
                initial_prices[key] = p.price

        if request.method == 'POST':
            form = PriceMatrixForm(request.POST, initial_prices=initial_prices, op_id=op_id)
            if form.is_valid():
                op = form.cleaned_data['operation']
                el = form.cleaned_data['element']
                
                for key, val in form.cleaned_data.items():
                    if key.startswith('price_') and val is not None:
                        parts = key.split('_')
                        cc_id = parts[1]
                        mod_id = parts[2]
                        
                        MatrixPrice.objects.update_or_create(
                            operation=op,
                            element_item=el,
                            car_class_id=cc_id,
                            operation_modifier_id=mod_id,
                            defaults={'price': val}
                        )
                return redirect('admin:finance_matrixprice_changelist')
        else:
            # Передаємо початкові дані у форму
            form = PriceMatrixForm(
                initial={'operation': op_id, 'element': el_id, **initial_prices}, 
                initial_prices=initial_prices,
                op_id=op_id
            )

        context = {
            **self.admin_site.each_context(request),
            'form': form,
            'car_classes': car_classes,
            'modifiers': modifiers,
            'title': 'Матричне заповнення цін'
        }
        return render(request, 'admin/finance/matrix_form.html', context)