# workshop/views/mixins.py
from django.views.generic import CreateView, DetailView, DeleteView
from django.http import HttpResponse
from django.db.models import Q



class AjaxCreateView(CreateView):
    """
    Універсальний клас для створення об'єктів через модалку HTMX.
    """
    template_name = "workshop/modals/universal_form.html" # Єдиний шаблон для всіх

    def form_valid(self, form):
        # Якщо форма валідна - зберігаємо
        self.object = form.save()
        
        # Повертаємо пусту відповідь (204 No Content), але з заголовком-тригером.
        # HTMX зловить цей заголовок і виконає подію 'modalSuccess'
        return HttpResponse(
            status=204, 
            headers={
                'HX-Trigger': 'modalSuccess' 
            }
        )


class AjaxDeleteMixin:
    def delete(self, request, *args, **kwargs):
        self.object = self.get_object()
        self.object.delete()
        response = HttpResponse("")
        response['HX-Trigger'] = 'orderUpdated' # Цей сигнал оновлює суми
        return response

    def post(self, request, *args, **kwargs):
        return self.delete(request, *args, **kwargs)
    
    
class SearchMixin:
    """
    Міксін, який автоматично фільтрує QuerySet, якщо є параметр ?q=
    Тобі треба просто вказати search_fields = ['name', 'phone'] у View.
    """
    search_fields = []

    def get_queryset(self):
        queryset = super().get_queryset()
        query = self.request.GET.get('q')
        
        if query and self.search_fields:
            q_objects = Q()
            for field in self.search_fields:
                # icontains = нечутливий до регістру пошук
                q_objects |= Q(**{f"{field}__icontains": query})
            return queryset.filter(q_objects)
            
        return queryset