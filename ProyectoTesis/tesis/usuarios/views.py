from django.shortcuts import render, redirect, get_object_or_404
from django.views.generic import ListView, CreateView, UpdateView, DeleteView, DetailView ,TemplateView, View
from django.contrib import messages
from django.contrib.auth import login, authenticate
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.models import User
from django.urls import reverse_lazy
from django.urls import reverse
from django.contrib.auth.decorators import login_required
from django.utils.decorators import method_decorator
from django.db.models import Q
from django.http import HttpResponseRedirect
from tesis.mixins import AdminRequiredMixin, LoginRequiredMessageMixin, TecnicoRequiredMixin
from .models import PerfilUsuario
from .forms import (
    UsuarioAdminForm, PerfilUsuarioForm, UsuarioTecnicoForm,
    PerfilUsuarioSimpleForm, FiltroUsuariosForm
)
from django.shortcuts import render, redirect
from django.contrib.auth import login, authenticate
from django.contrib.auth.forms import AuthenticationForm
from django.contrib import messages
# ==================== VISTAS DE AUTENTICACIÓN ====================

# En LoginView, simplifica la lógica:
class LoginView(View):
    """Vista de login - SIEMPRE muestra el formulario de inicio de sesión"""
    template_name = 'usuarios/login.html'
    
    def get(self, request):
    # Verificar si la sesión es válida
        if request.user.is_authenticated:
            # Verificar si la sesión ha expirado
            if not request.session.exists(request.session.session_key):
                # Sesión inválida, cerrar sesión
                from django.contrib.auth import logout
                logout(request)
                return render(request, self.template_name)
            
            # Si la sesión es válida, mostrar mensaje
            try:
                perfil = request.user.perfilusuario
                rol = "Administrador" if perfil.es_administrador() else "Técnico" if perfil.es_tecnico() else "Usuario"
                
                messages.info(
                    request, 
                    f'Ya tienes una sesión activa como {request.user.username} ({rol}). '
                    f'<a href="{reverse("logout")}" class="alert-link">Cerrar sesión</a> para acceder con otra cuenta.'
                )
            except:
                messages.info(
                    request, 
                    f'Ya tienes una sesión activa como {request.user.username}. '
                    f'<a href="{reverse("logout")}" class="alert-link">Cerrar sesión</a> para acceder con otra cuenta.'
                )

        return render(request, self.template_name)
    
    def post(self, request):
        username = request.POST.get('username')
        password = request.POST.get('password')
        remember_me = request.POST.get('remember_me')
        
        # Validar campos vacíos
        if not username or not password:
            messages.error(request, 'Por favor completa todos los campos')
            return render(request, self.template_name)
        
        # Autenticar usuario
        user = authenticate(request, username=username, password=password)
        
        if user is not None:
            # Verificar si el usuario está activo
            if not user.is_active:
                messages.error(request, 'Esta cuenta está desactivada. Contacta al administrador.')
                return render(request, self.template_name)
            
            # Iniciar sesión
            login(request, user)
            
            # Configurar duración de la sesión
            if not remember_me:
                # Sesión expira al cerrar el navegador
                request.session.set_expiry(0)
            else:
                # Sesión dura 2 semanas
                request.session.set_expiry(1209600)
            
            # Verificar/Crear perfil de usuario
            try:
                perfil = user.perfilusuario
            except PerfilUsuario.DoesNotExist:
                perfil = PerfilUsuario.objects.create(usuario=user)
                messages.info(request, 'Perfil de usuario creado automáticamente.')
            
            # Mensaje de bienvenida
            nombre_completo = user.get_full_name()
            if nombre_completo:
                messages.success(request, f'¡Bienvenido {nombre_completo}!')
            else:
                messages.success(request, f'¡Bienvenido {user.username}!')
            
            # Redirigir según el rol
            if perfil.es_administrador():
                return redirect('admin_dashboard')
            elif perfil.es_tecnico():
                return redirect('dashboard')
            else:
                return redirect('dashboard')
        else:
            messages.error(request, 'Usuario o contraseña incorrectos')
            return render(request, self.template_name)
        
# ==================== VISTA DE LANDING PAGE (OPCIONAL) ====================

class LandingPageView(TemplateView):
    """Página de inicio para usuarios no autenticados"""
    template_name = 'usuarios/landing.html'
    
    def dispatch(self, request, *args, **kwargs):
        # Si ya está autenticado, redirigir al dashboard
        if request.user.is_authenticated:
            return redirect('dashboard')
        return super().dispatch(request, *args, **kwargs)

# ==================== VISTAS DE ADMINISTRADOR ====================

class AdminDashboardView(LoginRequiredMessageMixin, AdminRequiredMixin, TemplateView):
    template_name = 'admin/dashboard.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # Estadísticas para admin
        total_usuarios = User.objects.count()
        total_admins = PerfilUsuario.objects.filter(tipo_usuario='admin').count()
        total_tecnicos = PerfilUsuario.objects.filter(tipo_usuario='tecnico').count()
        total_usuarios_reg = PerfilUsuario.objects.filter(tipo_usuario='usuario').count()
        
        context.update({
            'total_usuarios': total_usuarios,
            'total_admins': total_admins,
            'total_tecnicos': total_tecnicos,
            'total_usuarios_reg': total_usuarios_reg,
            'usuarios_activos': User.objects.filter(is_active=True).count(),
            'usuarios_inactivos': User.objects.filter(is_active=False).count(),
        })
        
        return context

# ADMIN: Listar todos los usuarios (admin, técnicos, usuarios)
class AdminUsuarioListView(LoginRequiredMessageMixin, AdminRequiredMixin, ListView):
    model = User
    template_name = 'admin/usuario_list_admin.html'
    context_object_name = 'usuarios'
    paginate_by = 20
    
    def get_queryset(self):
        queryset = User.objects.select_related('perfilusuario').all()
        
        # Aplicar filtros
        form = FiltroUsuariosForm(self.request.GET)
        if form.is_valid():
            tipo_usuario = form.cleaned_data.get('tipo_usuario')
            departamento = form.cleaned_data.get('departamento')
            estado = form.cleaned_data.get('estado')
            buscar = form.cleaned_data.get('buscar')
            
            if tipo_usuario:
                queryset = queryset.filter(perfilusuario__tipo_usuario=tipo_usuario)
            
            if departamento:
                queryset = queryset.filter(perfilusuario__departamento=departamento)
            
            if estado == 'activo':
                queryset = queryset.filter(is_active=True)
            elif estado == 'inactivo':
                queryset = queryset.filter(is_active=False)
            
            if buscar:
                queryset = queryset.filter(
                    Q(username__icontains=buscar) |
                    Q(first_name__icontains=buscar) |
                    Q(last_name__icontains=buscar) |
                    Q(email__icontains=buscar) |
                    Q(perfilusuario__dni__icontains=buscar) |
                    Q(perfilusuario__telefono__icontains=buscar)
                )
        
        return queryset.order_by('-date_joined')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['form_filtro'] = FiltroUsuariosForm(self.request.GET)
        context['es_admin'] = True
        return context

# ADMIN: Crear cualquier tipo de usuario
class AdminUsuarioCreateView(LoginRequiredMessageMixin, AdminRequiredMixin, CreateView):
    model = User
    form_class = UsuarioAdminForm
    template_name = 'admin/usuario_form_admin.html'
    success_url = reverse_lazy('admin_usuario_list')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if self.request.POST:
            context['perfil_form'] = PerfilUsuarioForm(self.request.POST)
        else:
            context['perfil_form'] = PerfilUsuarioForm()
        return context
    
    def form_valid(self, form):
        context = self.get_context_data()
        perfil_form = context['perfil_form']
        
        if perfil_form.is_valid():
            self.object = form.save()
            perfil = perfil_form.save(commit=False)
            perfil.usuario = self.object
            perfil.save()
            
            messages.success(self.request, f"Usuario {self.object.username} creado exitosamente")
            return redirect(self.success_url)
        else:
            return self.render_to_response(self.get_context_data(form=form))

# ADMIN: Editar cualquier usuario
class AdminUsuarioUpdateView(LoginRequiredMessageMixin, AdminRequiredMixin, UpdateView):
    model = User
    form_class = UsuarioAdminForm
    template_name = 'admin/usuario_form_admin.html'
    success_url = reverse_lazy('admin_usuario_list')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if self.request.POST:
            context['perfil_form'] = PerfilUsuarioForm(self.request.POST, instance=self.object.perfilusuario)
        else:
            context['perfil_form'] = PerfilUsuarioForm(instance=self.object.perfilusuario)
        return context
    
    def form_valid(self, form):
        context = self.get_context_data()
        perfil_form = context['perfil_form']
        
        if perfil_form.is_valid():
            self.object = form.save()
            perfil_form.save()
            
            messages.success(self.request, f"Usuario {self.object.username} actualizado exitosamente")
            return redirect(self.success_url)
        else:
            return self.render_to_response(self.get_context_data(form=form))

# ADMIN: Eliminar usuario (solo marcar como inactivo)
class AdminUsuarioDeleteView(LoginRequiredMessageMixin, AdminRequiredMixin, DeleteView):
    model = User
    template_name = 'admin/usuario_confirm_delete.html'
    success_url = reverse_lazy('admin_usuario_list')
    
    def delete(self, request, *args, **kwargs):
        self.object = self.get_object()
        self.object.is_active = False
        self.object.save()
        messages.success(request, f"Usuario {self.object.username} desactivado exitosamente")
        return redirect(self.success_url)

# ==================== VISTAS DE TÉCNICO ====================

# TÉCNICO: Listar técnicos y usuarios (no admins)
class TecnicoUsuarioListView(LoginRequiredMessageMixin, TecnicoRequiredMixin, ListView):
    model = User
    template_name = 'admin/usuario_list_tecnico.html'
    context_object_name = 'usuarios'
    paginate_by = 20
    
    def get_queryset(self):
        queryset = User.objects.select_related('perfilusuario').filter(
            Q(perfilusuario__tipo_usuario='tecnico') |
            Q(perfilusuario__tipo_usuario='usuario')
        ).exclude(id=self.request.user.id)  # Excluir al propio técnico
        
        # Aplicar filtros
        form = FiltroUsuariosForm(self.request.GET)
        if form.is_valid():
            tipo_usuario = form.cleaned_data.get('tipo_usuario')
            departamento = form.cleaned_data.get('departamento')
            estado = form.cleaned_data.get('estado')
            buscar = form.cleaned_data.get('buscar')
            
            if tipo_usuario:
                queryset = queryset.filter(perfilusuario__tipo_usuario=tipo_usuario)
            
            if departamento:
                queryset = queryset.filter(perfilusuario__departamento=departamento)
            
            if estado == 'activo':
                queryset = queryset.filter(is_active=True)
            elif estado == 'inactivo':
                queryset = queryset.filter(is_active=False)
            
            if buscar:
                queryset = queryset.filter(
                    Q(username__icontains=buscar) |
                    Q(first_name__icontains=buscar) |
                    Q(last_name__icontains=buscar) |
                    Q(email__icontains=buscar) |
                    Q(perfilusuario__dni__icontains=buscar) |
                    Q(perfilusuario__telefono__icontains=buscar)
                )
        
        return queryset.order_by('-date_joined')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['form_filtro'] = FiltroUsuariosForm(self.request.GET)
        context['es_admin'] = False
        return context

# TÉCNICO: Crear solo usuarios (no técnicos ni admins)
class TecnicoUsuarioCreateView(LoginRequiredMessageMixin, TecnicoRequiredMixin, CreateView):
    model = User
    form_class = UsuarioTecnicoForm
    template_name = 'admin/usuario_form_tecnico.html'
    success_url = reverse_lazy('tecnico_usuario_list')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if self.request.POST:
            context['perfil_form'] = PerfilUsuarioSimpleForm(self.request.POST)
        else:
            context['perfil_form'] = PerfilUsuarioSimpleForm()
        return context
    
    def form_valid(self, form):
        context = self.get_context_data()
        perfil_form = context['perfil_form']
        
        if perfil_form.is_valid():
            self.object = form.save()
            perfil = perfil_form.save(commit=False)
            perfil.usuario = self.object
            perfil.tipo_usuario = 'usuario'  # Siempre crear como usuario
            perfil.save()
            
            messages.success(self.request, f"Usuario {self.object.username} creado exitosamente")
            return redirect(self.success_url)
        else:
            return self.render_to_response(self.get_context_data(form=form))

# TÉCNICO: Editar solo usuarios (no puede cambiar tipo)
class TecnicoUsuarioUpdateView(LoginRequiredMessageMixin, TecnicoRequiredMixin, UpdateView):
    model = User
    form_class = UsuarioTecnicoForm
    template_name = 'admin/usuario_form_tecnico_edit.html'  # Nuevo template para edición
    success_url = reverse_lazy('tecnico_usuario_list')
    
    def get_queryset(self):
        # Solo puede editar usuarios de tipo 'usuario' que estén activos
        return User.objects.filter(
            perfilusuario__tipo_usuario='usuario',
            is_active=True
        )
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if self.request.POST:
            context['perfil_form'] = PerfilUsuarioSimpleForm(
                self.request.POST, 
                instance=self.object.perfilusuario
            )
        else:
            context['perfil_form'] = PerfilUsuarioSimpleForm(instance=self.object.perfilusuario)
        
        # Agregar información del usuario para el template
        context['usuario'] = self.object
        return context
    
    def form_valid(self, form):
        context = self.get_context_data()
        perfil_form = context['perfil_form']
        
        if perfil_form.is_valid():
            # Verificar que el usuario sigue siendo de tipo 'usuario'
            perfil = self.object.perfilusuario
            if perfil.tipo_usuario != 'usuario':
                messages.error(self.request, "No tienes permisos para editar este tipo de usuario")
                return redirect(self.success_url)
            
            # No permitir cambiar el username si ya existe otro con el mismo
            nuevo_username = form.cleaned_data.get('username')
            if nuevo_username != self.object.username:
                if User.objects.filter(username=nuevo_username).exclude(id=self.object.id).exists():
                    messages.error(self.request, "El nombre de usuario ya está en uso")
                    return self.render_to_response(self.get_context_data(form=form))
            
            # Verificar si se está cambiando la contraseña
            new_password = self.request.POST.get('new_password')
            if new_password:
                confirm_password = self.request.POST.get('confirm_password')
                if new_password == confirm_password:
                    if len(new_password) >= 8:
                        self.object.set_password(new_password)
                    else:
                        messages.error(self.request, "La contraseña debe tener al menos 8 caracteres")
                        return self.render_to_response(self.get_context_data(form=form))
                else:
                    messages.error(self.request, "Las contraseñas no coinciden")
                    return self.render_to_response(self.get_context_data(form=form))
        
        # Guardar cambios
        self.object = form.save()
        perfil_form.save()
        
        if messages.success(self.request, f"Usuario {self.object.username} actualizado exitosamente"):
            return redirect(self.success_url)
        else:
            return self.render_to_response(self.get_context_data(form=form))
    
    def get(self, request, *args, **kwargs):
        try:
            self.object = self.get_object()
        except:
            messages.error(request, "Usuario no encontrado o no tienes permisos para editarlo")
            return redirect(self.success_url)
        
        # Verificar permisos adicionales
        if not self.object.is_active:
            messages.error(request, "No puedes editar usuarios inactivos")
            return redirect(self.success_url)
        
        if not hasattr(self.object, 'perfilusuario') or self.object.perfilusuario.tipo_usuario != 'usuario':
            messages.error(request, "Solo puedes editar usuarios regulares")
            return redirect(self.success_url)
        
        return super().get(request, *args, **kwargs)

# ==================== VISTAS COMUNES ====================

class PerfilView(LoginRequiredMessageMixin, TemplateView):
    template_name = 'usuarios/perfil.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        try:
            context['perfil'] = self.request.user.perfilusuario
        except:
            context['perfil'] = None
        return context

class CambiarPasswordView(LoginRequiredMessageMixin, TemplateView):
    template_name = 'usuarios/cambiar_password.html'
    
    def post(self, request):
        usuario = request.user
        password_actual = request.POST.get('current_password')
        nueva_password = request.POST.get('new_password')
        confirmar_password = request.POST.get('confirm_password')
        
        # Verificar contraseña actual
        if not usuario.check_password(password_actual):
            messages.error(request, "La contraseña actual es incorrecta")
            return render(request, self.template_name)
        
        # Verificar que las nuevas contraseñas coincidan
        if nueva_password != confirmar_password:
            messages.error(request, "Las nuevas contraseñas no coinciden")
            return render(request, self.template_name)
        
        # Verificar longitud mínima
        if len(nueva_password) < 8:
            messages.error(request, "La nueva contraseña debe tener al menos 8 caracteres")
            return render(request, self.template_name)
        
        # Cambiar contraseña
        usuario.set_password(nueva_password)
        usuario.save()
        
        # Re-autenticar al usuario
        from django.contrib.auth import update_session_auth_hash
        update_session_auth_hash(request, usuario)
        
        messages.success(request, "¡Contraseña cambiada exitosamente!")
        return redirect('perfil')
    
    def get(self, request):
        return render(request, self.template_name)

# Vista dinámica que redirige según el rol
class GestionUsuariosView(LoginRequiredMessageMixin, View):
    def get(self, request):
        # Redirigir según el rol del usuario
        try:
            if request.user.perfilusuario.es_administrador():
                return redirect('admin_usuario_list')
            elif request.user.perfilusuario.es_tecnico():
                return redirect('tecnico_usuario_list')
            else:
                messages.error(request, "No tienes permisos para acceder a esta página")
                return redirect('dashboard')
        except:
            messages.error(request, "No tienes permisos para acceder a esta página")
            return redirect('dashboard')

# ==================== FUNCIÓN PARA ACTIVAR USUARIOS ====================

@login_required
def activar_usuario(request, pk):
    if not request.user.perfilusuario.es_administrador():
        messages.error(request, "No tienes permisos para esta acción")
        return redirect('admin_usuario_list')
    
    usuario = get_object_or_404(User, pk=pk)
    usuario.is_active = True
    usuario.save()
    messages.success(request, f"Usuario {usuario.username} activado exitosamente")
    return redirect('admin_usuario_list')

from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from django.db.models import Count
from .models import PerfilUsuario

# ==================== GESTIÓN DE GRUPOS CORREGIDA ====================

class GrupoListView(LoginRequiredMessageMixin, AdminRequiredMixin, ListView):
    """Vista para listar todos los grupos - VERSIÓN CORREGIDA"""
    model = Group
    template_name = 'usuarios/grupo_list.html'
    context_object_name = 'grupos'
    paginate_by = 10
    
    def get_queryset(self):
        # CORREGIDO: Usar 'perfilusuario__grupo' en lugar de 'grupo'
        return Group.objects.annotate(
            total_usuarios=Count('perfilusuario')  # Cambiado de 'user' a 'perfilusuario'
        ).order_by('name')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # Estadísticas de grupos - CORREGIDO
        context.update({
            'total_grupos': Group.objects.count(),
            'total_usuarios_en_grupos': PerfilUsuario.objects.filter(grupo__isnull=False).count(),
            'usuarios_sin_grupo': PerfilUsuario.objects.filter(grupo__isnull=True).count(),
            'permisos_disponibles': Permission.objects.filter(
                content_type__app_label__in=['mantenimiento', 'usuarios']
            ).count(),
        })
        
        return context


class GrupoCreateView(LoginRequiredMessageMixin, AdminRequiredMixin, CreateView):
    """Vista para crear nuevos grupos"""
    model = Group
    template_name = 'usuarios/grupo_form.html'
    fields = ['name']
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['titulo'] = 'Crear Nuevo Grupo'
        context['boton'] = 'Crear Grupo'
        context['permisos_disponibles'] = self.obtener_permisos_categorizados()
        context['permisos_actuales'] = []
        return context
    
    def obtener_permisos_categorizados(self):
        """Obtiene permisos categorizados por módulo"""
        categorias = {
            'Mantenimiento Predictivo': Permission.objects.filter(
                content_type__app_label='mantenimiento',
                codename__icontains='predict'
            ),
            'Equipos': Permission.objects.filter(
                content_type__app_label='mantenimiento',
                content_type__model__in=['equipo', 'registrooperacionequipo']
            ),
            'Sensores': Permission.objects.filter(
                content_type__app_label='mantenimiento',
                content_type__model__in=['sensor', 'lecturasensor']
            ),
            'Órdenes de Trabajo': Permission.objects.filter(
                content_type__app_label='mantenimiento',
                content_type__model='ordentrabajo'
            ),
            'Reportes': Permission.objects.filter(
                content_type__app_label='mantenimiento',
                codename__icontains='reporte'
            ),
            'Usuarios': Permission.objects.filter(
                content_type__app_label='usuarios'
            ),
            'Administración': Permission.objects.filter(
                content_type__app_label='admin'
            ),
        }
        return categorias
    
    def post(self, request, *args, **kwargs):
        nombre_grupo = request.POST.get('name')
        
        if not nombre_grupo:
            messages.error(request, 'El nombre del grupo es obligatorio')
            return redirect('grupo_create')
        
        # Verificar si ya existe
        if Group.objects.filter(name=nombre_grupo).exists():
            messages.error(request, f'Ya existe un grupo con el nombre "{nombre_grupo}"')
            return redirect('grupo_create')
        
        # Crear grupo
        grupo = Group.objects.create(name=nombre_grupo)
        
        # Asignar permisos seleccionados
        permisos_seleccionados = request.POST.getlist('permisos')
        if permisos_seleccionados:
            permisos = Permission.objects.filter(id__in=permisos_seleccionados)
            grupo.permissions.set(permisos)
        
        messages.success(request, f'✅ Grupo "{nombre_grupo}" creado exitosamente')
        return redirect('grupo_detail', pk=grupo.id)


class GrupoDetailView(LoginRequiredMessageMixin, AdminRequiredMixin, DetailView):
    """Vista para ver detalles de un grupo"""
    model = Group
    template_name = 'usuarios/grupo_detail.html'
    context_object_name = 'grupo'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        grupo = self.get_object()
        
        # CORREGIDO: Usar 'perfilusuario' en lugar de 'user'
        context['usuarios'] = PerfilUsuario.objects.filter(grupo=grupo).select_related('usuario')
        
        # Permisos agrupados por categoría
        permisos = grupo.permissions.all()
        categorias = {}
        
        for permiso in permisos:
            app = permiso.content_type.app_label
            if app not in categorias:
                categorias[app] = []
            categorias[app].append(permiso)
        
        context['permisos_por_categoria'] = categorias
        context['total_usuarios'] = context['usuarios'].count()
        
        return context


class GrupoUpdateView(LoginRequiredMessageMixin, AdminRequiredMixin, UpdateView):
    """Vista para editar un grupo"""
    model = Group
    template_name = 'usuarios/grupo_form.html'
    fields = ['name']
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['titulo'] = f'Editar Grupo: {self.object.name}'
        context['boton'] = 'Actualizar Grupo'
        context['permisos_disponibles'] = self.obtener_permisos_categorizados()
        context['permisos_actuales'] = self.object.permissions.values_list('id', flat=True)
        return context
    
    def obtener_permisos_categorizados(self):
        """Obtiene permisos categorizados por módulo"""
        categorias = {
            'Mantenimiento Predictivo': Permission.objects.filter(
                content_type__app_label='mantenimiento',
                codename__icontains='predict'
            ),
            'Equipos': Permission.objects.filter(
                content_type__app_label='mantenimiento',
                content_type__model__in=['equipo', 'registrooperacionequipo']
            ),
            'Sensores': Permission.objects.filter(
                content_type__app_label='mantenimiento',
                content_type__model__in=['sensor', 'lecturasensor']
            ),
            'Órdenes de Trabajo': Permission.objects.filter(
                content_type__app_label='mantenimiento',
                content_type__model='ordentrabajo'
            ),
            'Reportes': Permission.objects.filter(
                content_type__app_label='mantenimiento',
                codename__icontains='reporte'
            ),
            'Usuarios': Permission.objects.filter(
                content_type__app_label='usuarios'
            ),
            'Administración': Permission.objects.filter(
                content_type__app_label='admin'
            ),
        }
        return categorias
    
    def post(self, request, *args, **kwargs):
        grupo = self.get_object()
        nombre_grupo = request.POST.get('name')
        
        # Verificar si el nombre ya existe (excepto el actual)
        if nombre_grupo != grupo.name and Group.objects.filter(name=nombre_grupo).exists():
            messages.error(request, f'Ya existe un grupo con el nombre "{nombre_grupo}"')
            return redirect('grupo_edit', pk=grupo.id)
        
        # Actualizar nombre
        grupo.name = nombre_grupo
        grupo.save()
        
        # Actualizar permisos
        permisos_seleccionados = request.POST.getlist('permisos')
        if permisos_seleccionados:
            permisos = Permission.objects.filter(id__in=permisos_seleccionados)
            grupo.permissions.set(permisos)
        else:
            grupo.permissions.clear()
        
        messages.success(request, f'✅ Grupo "{grupo.name}" actualizado exitosamente')
        return redirect('grupo_detail', pk=grupo.id)


class GrupoDeleteView(LoginRequiredMessageMixin, AdminRequiredMixin, DeleteView):
    """Vista para eliminar un grupo"""
    model = Group
    template_name = 'usuarios/grupo_confirm_delete.html'
    success_url = reverse_lazy('grupo_list')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        grupo = self.get_object()
        
        # CORREGIDO: Usar 'perfilusuario' en lugar de 'user'
        context['usuarios_asignados'] = PerfilUsuario.objects.filter(grupo=grupo).count()
        context['puede_eliminar'] = context['usuarios_asignados'] == 0
        
        return context
    
    def delete(self, request, *args, **kwargs):
        grupo = self.get_object()
        nombre_grupo = grupo.name
        
        # Verificar si hay usuarios asignados
        if PerfilUsuario.objects.filter(grupo=grupo).exists():
            messages.error(
                request, 
                f'No se puede eliminar el grupo "{nombre_grupo}" porque tiene usuarios asignados'
            )
            return redirect('grupo_detail', pk=grupo.id)
        
        result = super().delete(request, *args, **kwargs)
        messages.success(request, f'✅ Grupo "{nombre_grupo}" eliminado exitosamente')
        return result


class GrupoAsignarUsuariosView(LoginRequiredMessageMixin, AdminRequiredMixin, View):
    """Vista para asignar/remover usuarios de un grupo"""
    
    def post(self, request, pk):
        grupo = get_object_or_404(Group, pk=pk)
        usuario_ids = request.POST.getlist('usuarios')
        accion = request.POST.get('accion')
        
        if accion == 'asignar':
            # Asignar usuarios al grupo
            perfiles = PerfilUsuario.objects.filter(id__in=usuario_ids)
            for perfil in perfiles:
                perfil.grupo = grupo
                perfil.save()
            
            messages.success(
                request, 
                f'✅ {len(usuario_ids)} usuario(s) asignado(s) al grupo "{grupo.name}"'
            )
        
        elif accion == 'remover':
            # Remover usuarios del grupo
            perfiles = PerfilUsuario.objects.filter(id__in=usuario_ids, grupo=grupo)
            for perfil in perfiles:
                perfil.grupo = None
                perfil.save()
            
            messages.success(
                request, 
                f'✅ {len(usuario_ids)} usuario(s) removido(s) del grupo "{grupo.name}"'
            )
        
        return redirect('grupo_detail', pk=grupo.id)


class GrupoUsuariosDisponiblesView(LoginRequiredMessageMixin, AdminRequiredMixin, View):
    """API para obtener usuarios disponibles para asignar a un grupo"""
    
    def get(self, request, pk):
        grupo = get_object_or_404(Group, pk=pk)
        
        # CORREGIDO: Usuarios sin grupo o con grupo diferente
        usuarios_disponibles = PerfilUsuario.objects.filter(
            Q(grupo__isnull=True) | ~Q(grupo=grupo)
        ).select_related('usuario')
        
        data = []
        for perfil in usuarios_disponibles:
            data.append({
                'id': perfil.id,
                'username': perfil.usuario.username,
                'nombre_completo': perfil.usuario.get_full_name() or perfil.usuario.username,
                'email': perfil.usuario.email,
                'rol': perfil.get_tipo_usuario_display(),  # Cambiado de get_rol_display a get_tipo_usuario_display
                'departamento': perfil.get_departamento_display() or 'No especificado',  # Corregido
            })
        
        return JsonResponse({'usuarios': data})