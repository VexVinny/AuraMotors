from django.contrib import admin
from django.urls import path
from core.views import view_home, view_vendas, view_pessoas, view_estoque, view_consultas

urlpatterns = [
    path('admin/', admin.site.urls),

    # Rotas dos Módulos
    path('', view_home, name='home'),
    path('vendas/', view_vendas, name='vendas'),
    path('pessoas/', view_pessoas, name='pessoas'),
    path('estoque/', view_estoque, name='estoque'),
    path('consultas/', view_consultas, name='consultas'),
]
