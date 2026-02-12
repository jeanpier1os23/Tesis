from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm
from django.core.exceptions import ValidationError
from .models import PerfilUsuario
import re

class UsuarioAdminForm(forms.ModelForm):
    password1 = forms.CharField(
        label='Contraseña',
        widget=forms.PasswordInput(attrs={'class': 'form-control'}),
        required=False
    )
    password2 = forms.CharField(
        label='Confirmar Contraseña',
        widget=forms.PasswordInput(attrs={'class': 'form-control'}),
        required=False
    )
    
    class Meta:
        model = User
        fields = ['username', 'email', 'first_name', 'last_name', 'is_active']
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
        }
    
    def clean_password2(self):
        password1 = self.cleaned_data.get("password1")
        password2 = self.cleaned_data.get("password2")
        
        if password1 and password2 and password1 != password2:
            raise ValidationError("Las contraseñas no coinciden")
        
        if password1 and len(password1) < 8:
            raise ValidationError("La contraseña debe tener al menos 8 caracteres")
        
        return password2
    
    def save(self, commit=True):
        user = super().save(commit=False)
        
        if self.cleaned_data["password1"]:
            user.set_password(self.cleaned_data["password1"])
        
        if commit:
            user.save()
        return user

class PerfilUsuarioForm(forms.ModelForm):
    class Meta:
        model = PerfilUsuario
        fields = ['tipo_usuario', 'departamento', 'telefono', 'dni', 
                 'fecha_nacimiento', 'direccion', 'activo', 'observaciones']
        widgets = {
            'tipo_usuario': forms.Select(attrs={'class': 'form-select'}),
            'departamento': forms.Select(attrs={'class': 'form-select'}),
            'telefono': forms.TextInput(attrs={'class': 'form-control'}),
            'dni': forms.TextInput(attrs={'class': 'form-control'}),
            'fecha_nacimiento': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'direccion': forms.Textarea(attrs={'rows': 2, 'class': 'form-control'}),
            'observaciones': forms.Textarea(attrs={'rows': 2, 'class': 'form-control'}),
        }
    
    def clean_dni(self):
        dni = self.cleaned_data.get('dni')
        if dni:
            if not dni.isdigit():
                raise ValidationError("El DNI debe contener solo números")
            if len(dni) != 8:
                raise ValidationError("El DNI debe tener 8 dígitos")
        return dni
    
    def clean_telefono(self):
        telefono = self.cleaned_data.get('telefono')
        if telefono:
            if not re.match(r'^[0-9+() -]+$', telefono):
                raise ValidationError("Número de teléfono no válido")
        return telefono

class UsuarioTecnicoForm(forms.ModelForm):
    password1 = forms.CharField(
        label='Contraseña',
        widget=forms.PasswordInput(attrs={'class': 'form-control'})
    )
    password2 = forms.CharField(
        label='Confirmar Contraseña',
        widget=forms.PasswordInput(attrs={'class': 'form-control'})
    )
    
    class Meta:
        model = User
        fields = ['username', 'email', 'first_name', 'last_name']
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
        }
    
    def clean(self):
        cleaned_data = super().clean()
        password1 = cleaned_data.get("password1")
        password2 = cleaned_data.get("password2")
        
        if password1 != password2:
            self.add_error('password2', "Las contraseñas no coinciden")
        
        if password1 and len(password1) < 8:
            self.add_error('password1', "La contraseña debe tener al menos 8 caracteres")
        
        return cleaned_data
    
    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password1"])
        
        if commit:
            user.save()
        return user

class PerfilUsuarioSimpleForm(forms.ModelForm):
    class Meta:
        model = PerfilUsuario
        fields = ['departamento', 'telefono', 'dni', 'direccion']
        widgets = {
            'departamento': forms.Select(attrs={'class': 'form-select'}),
            'telefono': forms.TextInput(attrs={'class': 'form-control'}),
            'dni': forms.TextInput(attrs={'class': 'form-control'}),
            'direccion': forms.Textarea(attrs={'rows': 2, 'class': 'form-control'}),
        }

class FiltroUsuariosForm(forms.Form):
    TIPO_FILTRO_CHOICES = [
        ('', 'Todos'),
        ('admin', 'Administradores'),
        ('tecnico', 'Técnicos'),
        ('usuario', 'Usuarios'),
    ]
    
    DEPARTAMENTO_FILTRO_CHOICES = [
        ('', 'Todos'),
        ('mantenimiento', 'Mantenimiento'),
        ('produccion', 'Producción'),
        ('calidad', 'Calidad'),
        ('logistica', 'Logística'),
        ('administracion', 'Administración'),
        ('sistemas', 'Sistemas'),
    ]
    
    ESTADO_FILTRO_CHOICES = [
        ('', 'Todos'),
        ('activo', 'Activos'),
        ('inactivo', 'Inactivos'),
    ]
    
    tipo_usuario = forms.ChoiceField(
        choices=TIPO_FILTRO_CHOICES,
        required=False,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    departamento = forms.ChoiceField(
        choices=DEPARTAMENTO_FILTRO_CHOICES,
        required=False,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    estado = forms.ChoiceField(
        choices=ESTADO_FILTRO_CHOICES,
        required=False,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    buscar = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Buscar por nombre, usuario, email...'
        })
    )