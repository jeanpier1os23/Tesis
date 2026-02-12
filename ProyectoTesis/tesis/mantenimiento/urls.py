from django.urls import path
from . import views

urlpatterns = [
    # Mantenimiento predictivo en tiempo real
    path('predictor-tiempo-real/', views.PredictorTiempoRealView.as_view(), name='predictor_tiempo_real'),
    path('resultado-prediccion/<int:reporte_id>/', views.ResultadoPrediccionView.as_view(), name='resultado_prediccion'),
    path('descargar-reporte/<int:reporte_id>/', views.descargar_reporte, name='descargar_reporte'),
    path('ingresar-parametros/<str:equipo_ids>/', views.IngresarParametrosView.as_view(), name='ingresar_parametros'),
    path('historial-reportes/', views.HistorialReportesView.as_view(), name='historial_reportes'),
]