from django.shortcuts import render

# Create your views here.

def index(request):    
    return render(request, 'invoce/index.html')

def invoce_detail(request, pk):
    return render(request, 'invoce/invoce_detail.html')
