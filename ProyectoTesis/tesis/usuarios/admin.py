from django.contrib import admin
from .models import PerfilUsuario

@admin.register(PerfilUsuario)
class PerfilUsuarioAdmin(admin.ModelAdmin):
    list_display = ('usuario', 'tipo_usuario', 'telefono', 'fecha_creacion')
    list_filter = ('tipo_usuario',)
    search_fields = ('usuario__username', 'usuario__email', 'telefono')