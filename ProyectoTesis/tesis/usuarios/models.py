from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver

class PerfilUsuario(models.Model):
    TIPO_USUARIO_CHOICES = [
        ('admin', 'Administrador'),
        ('tecnico', 'Técnico'),
        ('usuario', 'Usuario Regular'),
    ]
    
    DEPARTAMENTO_CHOICES = [
        ('mantenimiento', 'Mantenimiento'),
        ('produccion', 'Producción'),
        ('calidad', 'Calidad'),
        ('logistica', 'Logística'),
        ('administracion', 'Administración'),
        ('sistemas', 'Sistemas'),
    ]
    
    usuario = models.OneToOneField(User, on_delete=models.CASCADE)
    tipo_usuario = models.CharField(max_length=10, choices=TIPO_USUARIO_CHOICES, default='usuario')
    departamento = models.CharField(max_length=20, choices=DEPARTAMENTO_CHOICES, null=True, blank=True)
    telefono = models.CharField(max_length=15, blank=True, null=True)
    dni = models.CharField(max_length=8, blank=True, null=True, verbose_name="DNI")
    fecha_nacimiento = models.DateField(null=True, blank=True)
    direccion = models.TextField(blank=True, null=True)
    fecha_ingreso = models.DateField(auto_now_add=True)
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    fecha_actualizacion = models.DateTimeField(auto_now=True)
    activo = models.BooleanField(default=True)
    observaciones = models.TextField(blank=True, null=True)
    
    def __str__(self):
        return f"{self.usuario.username} - {self.get_tipo_usuario_display()}"
    
    def es_administrador(self):
        return self.tipo_usuario == 'admin'
    
    def es_tecnico(self):
        return self.tipo_usuario == 'tecnico'
    
    def es_usuario(self):
        return self.tipo_usuario == 'usuario'
    
    class Meta:
        verbose_name = "Perfil de Usuario"
        verbose_name_plural = "Perfiles de Usuario"
        ordering = ['usuario__username']

@receiver(post_save, sender=User)
def crear_perfil_usuario(sender, instance, created, **kwargs):
    if created:
        PerfilUsuario.objects.create(usuario=instance)

@receiver(post_save, sender=User)
def guardar_perfil_usuario(sender, instance, **kwargs):
    try:
        instance.perfilusuario.save()
    except PerfilUsuario.DoesNotExist:
        PerfilUsuario.objects.create(usuario=instance)