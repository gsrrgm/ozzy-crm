"""
URL configuration for app project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

from django.contrib import admin
from django.urls import path, include

from directory import views




urlpatterns = [
    path('admin/', admin.site.urls, name="admin"),
    path('', include('users.urls')), # Корінь тепер під контролем users
    # У головному urls.py (або в urls.py додатка sandbox)
    path('bodypaint/', include('bodypaint.urls', namespace='bodypaint')),
    path('invoce/', include('invoce.urls', namespace='invoce')),

    path('sandbox/', include('sandbox.urls', namespace='sandbox')),
    # path('', include('main.urls', namespace='main')),
    path('storage/', include('storage.urls', namespace='storage')), # Було storage_app
    path('preset/', include('preset.urls', namespace='preset')),
    path('workshop/', include('workshop.urls', namespace='workshop')),    # Було preset_app
]
