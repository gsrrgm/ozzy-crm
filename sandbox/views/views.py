import json

from xml.dom.minidom import Element
from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpResponse, JsonResponse, HttpResponseRedirect
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.views.generic import ListView



from sandbox.models import Item
from sandbox.forms import ItemForm, OneCiForm
from directory.models import Operation, OperationModifier, BodyElement, Location, OperationCategory
from workshop.models import Car, Client, Order, ServiceJob
from workshop.services.price_services import get_operation_price

# 1C add job
import json
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from workshop.models import Order, ServiceJob
from directory.models import BodyElement, Location, Operation, OperationModifier



@login_required
def one_ci_page(request):
    """Просто відображає сторінку з даними для нашого меню."""
    context = {
        'elements': BodyElement.objects.all(),
        'locations': Location.objects.all(),
        'operations': Operation.objects.all(),
        'order': Order.objects.last(), # Для тесту беремо останній наряд
        
    }
    return render(request, 'sandbox/one_ci_template.html', context)

@login_required
def add_job_minimal(request):
    """Приймає дані від JS-меню та створює роботу."""
    if request.method == 'POST':
        # Якщо відправляємо як звичайну форму через <input type="hidden">
        el_id = request.POST.get('element_item')
        loc_id = request.POST.get('element_loc')
        op_id = request.POST.get('operation')
        mod_id = request.POST.get('operation_modifier')

        # Якщо даних немає в POST, спробуємо дістати з JSON (для fetch)
        if not el_id and request.body:
            data = json.loads(request.body)
            el_id = data.get('el_id')
            loc_id = data.get('loc_id')
            op_id = data.get('op_id')
            mod_id = data.get('mod_id')

        # Валідація "на льоту"
        if not el_id or not op_id:
            return JsonResponse({'status': 'error', 'message': 'Деталь та операція обов’язкові'}, status=400)

        # Отримуємо об'єкти з бази
        order = Order.objects.last() # Або передавай ID наряду з фронтенду
        element = get_object_or_404(BodyElement, id=el_id)
        operation = get_object_or_404(Operation, id=op_id)
        
        # Опціональні поля
        location = Location.objects.filter(id=loc_id).first() if loc_id else None
        modifier = OperationModifier.objects.filter(id=mod_id).first() if mod_id else None

        # Створюємо запис
        ServiceJob.objects.create(
            order=order,
            element_item=element,
            element_loc=location,
            operation=operation,
            operation_modifier=modifier,
            category=operation.category,
            is_approved=True # Або False, якщо це додає маляр
        )

        return JsonResponse({'status': 'success'})
    
@login_required
def save_js_queue(request):
    """Масове збереження робіт з чернетки."""
    if request.method == 'POST':
        data = json.loads(request.body)
        order = Order.objects.last() 
        
        jobs_to_create = []
        for item in data:
            op = Operation.objects.get(id=item['op_id'])
            el = BodyElement.objects.get(id=item['el_id'])
            loc = Location.objects.filter(id=item['loc_id']).first() if item['loc_id'] else None
            mod = OperationModifier.objects.filter(id=item['mod_id']).first() if item['mod_id'] else None

            jobs_to_create.append(ServiceJob(
                order=order,
                operation=op,
                operation_modifier=mod,
                element_item=el,
                element_loc=loc,
                category=op.category,
                price=get_operation_price(op, order.car.car_class, el, mod) # Розрахунок ціни
            ))

        if jobs_to_create:
            ServiceJob.objects.bulk_create(jobs_to_create) # Оптимізовано
            
        return JsonResponse({'status': 'success'})

# --- 1. УПРАВЛІННЯ ДОСТУПОМ (AUTH) ---

def root_redirect(request):
    """Головний диспетчер: залогінених — в додаток, анонімів — на вхід."""
    if request.user.is_authenticated:
        return redirect('sandbox:list')
    return redirect('sandbox:auth_page')

def sandbox_auth_page(request):
    """Сторінка входу/реєстрації."""
    if request.user.is_authenticated:
        return redirect('sandbox:list')
    return render(request, 'sandbox/auth_page.html')

def api_login(request):
    """API для входу через JavaScript."""
    if request.method == 'POST':
        data = json.loads(request.body)
        user = authenticate(username=data.get('username'), password=data.get('password'))
        if user is not None:
            login(request, user)
            return JsonResponse({'status': 'success'})
        return JsonResponse({'status': 'error', 'message': 'Невірний логін або пароль'}, status=400)

def api_register(request):
    """API для реєстрації через JavaScript."""
    if request.method == 'POST':
        data = json.loads(request.body)
        if User.objects.filter(username=data.get('username')).exists():
            return JsonResponse({'status': 'error', 'message': 'Користувач вже існує'}, status=400)
        User.objects.create_user(username=data.get('username'), password=data.get('password'))
        return JsonResponse({'status': 'success'})

def user_logout(request):
    """Вихід із системи."""
    logout(request)
    return redirect('sandbox:auth_page')


# --- 2. РОБОТА З ЗАПЧАСТИНАМИ (HTMX) ---

class ItemListView(ListView):
    """Список запчастин з формою додавання."""
    model = Item
    template_name = 'sandbox/item_list.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['form'] = ItemForm()
        return context

@login_required
def create_item(request):
    """Створення запчастини через HTMX."""
    form = ItemForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        response = render(request, 'sandbox/partials/item_form.html', {'form': ItemForm()})
        response['HX-Trigger'] = 'itemAdded'
        return response
    return render(request, 'sandbox/partials/item_form.html', {'form': form})

@login_required
def delete_item(request, pk):
    """Видалення запчастини через HTMX."""
    item = get_object_or_404(Item, pk=pk)
    item.delete()
    return HttpResponse("")


# --- 3. РЕВОЛЮЦІЙНА JS-МАТРИЦЯ (API) ---

@login_required
def sandbox_js_matrix(request):
    """Рендер сторінки JS-матриці та підготовка даних каталогу."""
    categories = OperationCategory.objects.prefetch_related('operations__modifiers').all()
    
    catalog_data = []
    for cat in categories:
        ops = []
        for op in cat.operations.all():
            mods = [{"id": m.id, "name": m.name} for m in op.modifiers.all()]
            ops.append({"id": op.id, "name": op.name, "modifiers": mods})
        catalog_data.append({"name": cat.name, "operations": ops})

    context = {
        'catalog_json': json.dumps(catalog_data),
        'elements': BodyElement.objects.all(),
        'locations': Location.objects.all(),
    }
    return render(request, 'sandbox/js_matrix_page.html', context)

@login_required
def save_js_queue(request):
    """Масове збереження робіт через JSON-пакет."""
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            order = Order.objects.last() 
            
            if not order:
                return JsonResponse({'status': 'error', 'message': 'Замовлення не знайдено'}, status=400)

            jobs_to_create = []
            for item in data:
                op = Operation.objects.get(id=item['op_id'])
                el = BodyElement.objects.get(id=item['el_id'])
                loc = Location.objects.filter(id=item['loc_id']).first() if item['loc_id'] else None
                mod = OperationModifier.objects.filter(id=item['mod_id']).first() if item['mod_id'] else None

                price = get_operation_price(op, order.car.car_class, el, mod)

                jobs_to_create.append(ServiceJob(
                    order=order,
                    operation=op,
                    operation_modifier=mod,
                    element_item=el,
                    element_loc=loc,
                    category=op.category,
                    price=price
                ))

            if jobs_to_create:
                ServiceJob.objects.bulk_create(jobs_to_create) # Оптимізований запит
            
            messages.success(request, f"Успішно додано {len(jobs_to_create)} робіт у наряд.")
            return JsonResponse({'status': 'success'})
            
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=500)
        



def client_list_view(request):
    return render(request, 'sandbox/universal_list.html', {
        'title': 'Управління Клієнтами',
        'api_url': '/api/clients/',
        'object_list': Client.objects.all(),
        'fields': [
            {'name': 'first_name', 'label': "Ім'я", 'type': 'text'},
            {'name': 'phone', 'label': 'Телефон', 'type': 'tel'},
        ]
    })

def car_list_view(request):
    return render(request, 'sandbox/universal_list.html', {
        'title': 'Автопарк',
        'api_url': '/api/cars/',
        'object_list': Car.objects.all(),
        'fields': [
            {'name': 'brand', 'label': 'Марка', 'type': 'text'},
            {'name': 'license_plate', 'label': 'Держ. номер', 'type': 'text'},
        ]
    })




from django.shortcuts import render
from django.http import JsonResponse
import json
from workshop.models import Client, Car, Order, ServiceJob
from storage.models import Material
# Довідники з твоїх моделей
from directory.models import OperationCategory, BodyElement, OperationModifier 

def jobs_view(request):
    jobs_list = [{
        'id': job.id, f"{job.price} ₴"
        'header': job.element_item if hasattr(job, 'operation') else job.name,
        'details': [job.element_loc, job.operation,  job.operation_modifier, f"{job.price} ₴"]
    } for job in ServiceJob.objects.select_related('category', 'element_item', 'element_loc', 'operation', 'operation_modifier', 'element_loc').all()]
    context = {
        'sections': [
            {
                'type': 'jobs',
                'title': 'Роботи',
                'items': jobs_list,
                'form_template': 'forms/job_form_1c.html'
            },
            
        ],
        'operation_categories': OperationCategory.objects.all(),
        'operation_modifiers': OperationModifier.objects.all(),
        'body_elements': BodyElement.objects.all(),
        'locations': Location.objects.all(),
        'operations': Operation.objects.all(), 
        
    }
    return render(request, 'sandbox/jobs.html', context)



def client_view(request):
    # 1. Клієнти
    clients_list = [{
        'id': c.id,
        'header': f"{c.first_name} {c.last_name}",
        'details': [c.phone]
    } for c in Client.objects.all()]
    context = {
        'sections': [
            {
                'type': 'clients',
                'title': 'Клієнти',
                'items': clients_list,
                'form_template': 'forms/client_form.html'
            },
            
        ],
        
    }
    return render(request, 'sandbox/client.html', context)

def dashboard_view(request):
    

    # 2. Автомобілі
    cars_list = [{
        'id': car.id,
        'header': f"{car.brand} {car.model}",
        'details': [car.license_plate, car.vin, str(car.year or "---")]
    } for car in Car.objects.all()]

    
    # 3. Роботи (ServiceJob)
    jobs_list = [{
        'id': job.id,
        'header': job.operation.name if hasattr(job, 'operation') else job.name,
        'details': [job.category.name, job.element_item.name, f"{job.price} ₴"]
    } for job in ServiceJob.objects.select_related('category', 'element_item', 'operation').all()]

    # Контекст для "Блоку Екшен" (довідники для select-ів)
    context = {
        'sections': [
            
            {
                'type': 'cars',
                'title': 'Автомобілі',
                'items': cars_list,
                'form_template': 'forms/car_form.html'
            },
            {
                'type': 'jobs',
                'title': 'Роботи',
                'items': jobs_list,
                'form_template': 'forms/job_form.html'
            },
            {
                'type': 'jobs',
                'title': 'Роботи (1С Style)',
                'items': jobs_list,
                'form_template': 'forms/job_form_1c.html' # Використовуємо нову форму
            }
        ],
        # Дані для випадаючих списків у job_form.html
        'operation_categories': OperationCategory.objects.all(),
        'operation_modifiers': OperationModifier.objects.all(),
        'body_elements': BodyElement.objects.all(),
        'locations': Location.objects.all(),
        'operations': Operation.objects.all(), # Всі операції для меню
    }
    return render(request, 'sandbox/dashboard.html', context)

def api_save_item(request, item_type):
    if request.method != 'POST':
        return JsonResponse({'error': 'Only POST allowed'}, status=405)

    try:
        data = json.loads(request.body)
        item_id = data.get('id')
        header = data.get('header')
        details = data.get('details') # Масив значень з .desc-input

        if item_type == 'clients':
            # details[0] - це телефон
            obj, created = Client.objects.update_or_create(
                id=item_id,
                defaults={
                    'first_name': header.split()[0] if header else "---",
                    'last_name': header.split()[1] if len(header.split()) > 1 else "",
                    'phone': details[0]
                }
            )

        elif item_type == 'cars':
            # details: [license_plate, year, vin]
            obj, created = Car.objects.update_or_create(
                id=item_id,
                defaults={
                    'brand': header.split()[0] if header else "---",
                    'model': " ".join(header.split()[1:]) if len(header.split()) > 1 else "",
                    'license_plate': details[0],
                    'year': int(details[1]) if details[1].isdigit() else None,
                    'vin': details[2]
                }
            )

        # views.py
        elif item_type == 'jobs':
            try:
                # details приходить як ['1', '', '5', '2'] (елемент, локація, операція, модифікатор)
                el_id = details[0] if len(details) > 0 and details[0] else None
                loc_id = details[1] if len(details) > 1 and details[1] else None
                op_id = details[2] if len(details) > 2 and details[2] else None
                mod_id = details[3] if len(details) > 3 and details[3] else None

                if not el_id or not op_id:
                    raise ValueError("Деталь та Операція обов'язкові!")

                # Знаходимо категорію для ServiceJob
                operation = Operation.objects.get(id=op_id)

                obj, created = ServiceJob.objects.update_or_create(
                    id=item_id,
                    defaults={
                        'order': Order.objects.last(), # Тимчасово беремо останній
                        'element_item_id': el_id,
                        'element_loc_id': loc_id,
                        'operation_id': op_id,
                        'operation_modifier_id': mod_id,
                        'category': operation.category,
                        'name': header, # Це той самий selected-job-name з JS
                        'price': 0 # Поки 0, або додай логіку розрахунку
                    }
                )
            except Exception as e:
                return JsonResponse({'status': 'error', 'message': f"Помилка БД: {str(e)}"}, status=400)
            
        elif item_type == 'jobs':
            # details: [element_id, location_id, operation_id, modifier_id]
            obj, created = ServiceJob.objects.update_or_create(
                id=item_id,
                defaults={
                    'order': Order.objects.last(),
                    'element_item_id': details[0],
                    'element_loc_id': details[1] if details[1] else None,
                    'operation_id': details[2],
                    'operation_modifier_id': details[3] if details[3] else None,
                    'name': header, # Назва, сформована в JS
                    'category': Operation.objects.get(id=details[2]).category,
                }
            )
        return JsonResponse({
            'status': 'success', 
            'id': obj.id, 
            'header': str(obj), 
            'details': details
        })

    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=400)