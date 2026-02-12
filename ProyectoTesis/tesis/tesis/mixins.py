from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.shortcuts import redirect
from django.contrib import messages

class RolRequeridoMixin(UserPassesTestMixin):
    """Mixin para verificar el rol del usuario"""
    rol_requerido = None
    
    def test_func(self):
        if not self.request.user.is_authenticated:
            return False
        
        try:
            perfil = self.request.user.perfilusuario
            if self.rol_requerido == 'admin':
                return perfil.es_administrador()
            elif self.rol_requerido == 'tecnico':
                return perfil.es_tecnico() or perfil.es_administrador()
            elif self.rol_requerido == 'usuario':
                return True
        except:
            return False
        
        return False
    
    def handle_no_permission(self):
        messages.error(self.request, "No tienes permisos para acceder a esta página.")
        return redirect('dashboard')

class AdminRequiredMixin(RolRequeridoMixin):
    """Solo para administradores"""
    rol_requerido = 'admin'

class TecnicoRequiredMixin(RolRequeridoMixin):
    """Para técnicos y administradores"""
    rol_requerido = 'tecnico'

class LoginRequiredMessageMixin(LoginRequiredMixin):
    """Login required con mensaje personalizado"""
    def handle_no_permission(self):
        messages.error(self.request, "Debes iniciar sesión para acceder a esta página.")
        return super().handle_no_permission()