# tesis/urls.py - VERSIÓN CORREGIDA

from django.contrib import admin
from django.urls import path
from django.contrib.auth import views as auth_views
from django.views.generic import RedirectView
from django.shortcuts import redirect

# Importaciones CORRECTAS (solo lo que realmente tienes)
from mantenimiento.views import (
    # Vistas existentes
    DashboardView, BasedatosListView, 
    PredictorMantenimientoView, EntrenarModeloView,
    DashboardPredictivoView, ReportesView, ValidacionPilotoView,
    PredictorTiempoRealView, ResultadoPrediccionView,
    HistorialReportesView, descargar_reporte, IngresarParametrosView,
    EliminarEquiposView, RegistrarEquiposRapidoView,
    
    # NUEVAS VISTAS DE GESTIÓN DE EQUIPOS
    EquipoListView,
    EquipoCreateView,
    EquipoUpdateView,
    EquipoDeleteView,
    EquipoDetailView,
    ReporteDeleteView,
)

from usuarios.views import (
    LoginView, AdminDashboardView, PerfilView,
    CambiarPasswordView, GestionUsuariosView,
    AdminUsuarioListView, AdminUsuarioCreateView,
    AdminUsuarioUpdateView, AdminUsuarioDeleteView,
    activar_usuario,
    TecnicoUsuarioListView, TecnicoUsuarioCreateView,
    TecnicoUsuarioUpdateView,
    GrupoListView,
    GrupoCreateView,
    GrupoDetailView,
    GrupoUpdateView,
    GrupoDeleteView,
    GrupoAsignarUsuariosView,
    GrupoUsuariosDisponiblesView
)

def home_redirect(request):
    """Redirige al login si no está autenticado, al dashboard si lo está"""
    if request.user.is_authenticated:
        return redirect('dashboard')
    else:
        return redirect('login')

urlpatterns = [
    # Django Admin
    path('admin/', admin.site.urls),
    
    # Página de inicio
    path('', home_redirect, name='home'),
    
    # Autenticación
    path('login/', LoginView.as_view(), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    
    # Dashboard
    path('dashboard/', DashboardView.as_view(), name='dashboard'),
    path('dashboard-predictivo/', DashboardPredictivoView.as_view(), name='dashboard_predictivo'),
    
    # ========== NUEVAS URLs DE MANTENIMIENTO PREDICTIVO ==========
    # COMENTA TEMPORALMENTE estas líneas si no has creado las vistas aún
     path('predictor-tiempo-real/', PredictorTiempoRealView.as_view(), name='predictor_tiempo_real'),
     path('resultado-prediccion/<int:reporte_id>/', ResultadoPrediccionView.as_view(), name='resultado_prediccion'),
     path('descargar-reporte/<int:reporte_id>/', descargar_reporte, name='descargar_reporte'),
     path('historial-reportes/', HistorialReportesView.as_view(), name='historial_reportes'),
    # ============================================================
    
    # Gestión de usuarios
    path('gestion-usuarios/', GestionUsuariosView.as_view(), name='gestion_usuarios'),
    path('admin-usuarios/', AdminUsuarioListView.as_view(), name='admin_usuario_list'),
    path('admin-usuarios/nuevo/', AdminUsuarioCreateView.as_view(), name='admin_usuario_create'),
    path('admin-usuarios/editar/<int:pk>/', AdminUsuarioUpdateView.as_view(), name='admin_usuario_edit'),
    path('admin-usuarios/eliminar/<int:pk>/', AdminUsuarioDeleteView.as_view(), name='admin_usuario_delete'),
    path('admin-usuarios/activar/<int:pk>/', activar_usuario, name='activar_usuario'),
    
    path('tecnico-usuarios/', TecnicoUsuarioListView.as_view(), name='tecnico_usuario_list'),
    path('tecnico-usuarios/nuevo/', TecnicoUsuarioCreateView.as_view(), name='tecnico_usuario_create'),
    path('tecnico-usuarios/editar/<int:pk>/', TecnicoUsuarioUpdateView.as_view(), name='tecnico_usuario_edit'),

    # URLs para gestión de grupos
    path('grupos/', GrupoListView.as_view(), name='grupo_list'),
    path('grupos/nuevo/', GrupoCreateView.as_view(), name='grupo_create'),
    path('grupos/<int:pk>/', GrupoDetailView.as_view(), name='grupo_detail'),
    path('grupos/<int:pk>/editar/', GrupoUpdateView.as_view(), name='grupo_edit'),
    path('grupos/<int:pk>/eliminar/', GrupoDeleteView.as_view(), name='grupo_delete'),
    path('grupos/<int:pk>/asignar-usuarios/', GrupoAsignarUsuariosView.as_view(), name='grupo_asignar_usuarios'),
    path('grupos/<int:pk>/usuarios-disponibles/', GrupoUsuariosDisponiblesView.as_view(), name='grupo_usuarios_disponibles'),
    
    # Dashboard de administración
    path('admin-dashboard/', AdminDashboardView.as_view(), name='admin_dashboard'),
    
    # Mantenimiento existente
    path('pedidos/', EquipoListView.as_view(), name='basedatos_list'),
    path('predictor/', PredictorMantenimientoView.as_view(), name='predictor'),
    path('entrenar-modelo/', EntrenarModeloView.as_view(), name='entrenar_modelo'),
    
    # Otras vistas
    path('equipos/', EquipoListView.as_view(), name='equipo_list'),
    path('reportes/', ReportesView.as_view(), name='reportes'),
    path('validacion-piloto/', ValidacionPilotoView.as_view(), name='validacion_piloto'),
    
    # Perfil
    path('perfil/', PerfilView.as_view(), name='perfil'),
    path('cambiar-password/', CambiarPasswordView.as_view(), name='cambiar_password'),

    path('registrar-equipos/', RegistrarEquiposRapidoView.as_view(), name='registrar_equipos'),
    path('eliminar-equipos/', EliminarEquiposView.as_view(), name='eliminar_equipos'),

    path('ingresar-parametros/<str:equipo_codigos>/', IngresarParametrosView.as_view(), name='ingresar_parametros'),

    path('equipos/', EquipoListView.as_view(), name='equipo_list'),
    path('equipos/nuevo/', EquipoCreateView.as_view(), name='equipo_create'),
    path('equipos/<str:codigo>/', EquipoDetailView.as_view(), name='equipo_detail'),
    path('equipos/<str:codigo>/editar/', EquipoUpdateView.as_view(), name='equipo_update'),
    path('equipos/<str:codigo>/eliminar/', EquipoDeleteView.as_view(), name='equipo_delete'),
    path('reporte/<int:reporte_id>/eliminar/', ReporteDeleteView.as_view(), name='reporte_delete')
]