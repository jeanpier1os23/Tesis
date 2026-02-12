from django.contrib import admin
from .models import Equipo, Falla, Sensor, LecturaSensor

@admin.register(Equipo)
class EquipoAdmin(admin.ModelAdmin):
    list_display = ('codigo', 'nombre', 'potencia_kw', 'voltaje', 'horas_operacion', 'estado')
    list_filter = ('estado', 'voltaje')
    search_fields = ('codigo', 'nombre')

@admin.register(Falla)
class FallaAdmin(admin.ModelAdmin):
    list_display = ('equipo', 'fecha_falla', 'tipo', 'tiempo_parada_horas', 'costo_reparacion')
    list_filter = ('tipo',)
    search_fields = ('equipo__nombre',)

admin.site.register(Sensor)
admin.site.register(LecturaSensor)
