import json

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.csrf import ensure_csrf_cookie


def hero_page(request):
    return render(request, 'users/hero.html')


def root_redirect(request):
    if request.user.is_authenticated:
        return redirect('invoce:invoce_list')
    return redirect('users:auth_page')


@ensure_csrf_cookie
def auth_page(request):
    if request.user.is_authenticated:
        return redirect('invoce:invoce_list')
    return render(request, 'users/auth_page.html')


def api_login(request):
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'Метод не дозволено'}, status=405)

    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, TypeError):
        return JsonResponse({'status': 'error', 'message': 'Некоректний формат запиту'}, status=400)

    username = (data.get('username') or '').strip()
    password = data.get('password') or ''
    user = authenticate(request, username=username, password=password)
    if user:
        login(request, user)
        return JsonResponse({'status': 'success'})
    return JsonResponse({'status': 'error', 'message': 'Невірний логін або пароль'}, status=401)


def api_register(request):
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'Метод не дозволено'}, status=405)

    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, TypeError):
        return JsonResponse({'status': 'error', 'message': 'Некоректний формат запиту'}, status=400)

    username = (data.get('username') or '').strip()
    password = data.get('password') or ''
    if not username or not password:
        return JsonResponse({'status': 'error', 'message': 'Введіть логін та пароль'}, status=400)

    if User.objects.filter(username=username).exists():
        return JsonResponse({'status': 'error', 'message': 'Цей логін уже зайнятий'}, status=400)

    user = User.objects.create_user(username=username, password=password)
    login(request, user)
    return JsonResponse({'status': 'success'})


def user_logout(request):
    logout(request)
    return redirect('users:auth_page')