import json
from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.http import JsonResponse
from django.views.decorators.csrf import ensure_csrf_cookie

def hero_page(request):
    return render(request, 'users/hero.html')

# 1. Диспетчер кореневого шляху (http://127.0.0.1:8000/)
def root_redirect(request):
    if request.user.is_authenticated:
        return redirect('sandbox:list') # Пускаємо в додаток
    return redirect('users:auth_page') # Відправляємо на вхід

# 2. Рендер сторінки авторизації
@ensure_csrf_cookie
def auth_page(request):
    if request.user.is_authenticated:
        return redirect('sandbox:list')
    return render(request, 'users/auth_page.html')

# 3. API для Login (для твого JS)
def api_login(request):
    if request.method == 'POST':
        data = json.loads(request.body)
        user = authenticate(username=data.get('username'), password=data.get('password'))
        if user:
            login(request, user)
            return JsonResponse({'status': 'success'})
        return JsonResponse({'status': 'error', 'message': 'Невірний логін або пароль'}, status=401)

# 4. API для Register
def api_register(request):
    if request.method == 'POST':
        data = json.loads(request.body)
        if User.objects.filter(username=data.get('username')).exists():
            return JsonResponse({'status': 'error', 'message': 'Цей логін уже зайнятий'}, status=400)
        
        User.objects.create_user(username=data.get('username'), password=data.get('password'))
        return JsonResponse({'status': 'success'})

# 5. Logout (простий редирект)
def user_logout(request):
    logout(request)
    return redirect('users:auth_page')