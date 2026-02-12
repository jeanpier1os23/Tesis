from django import forms
from django.forms import ModelForm, DateInput, DateTimeInput
from .models import Equipo, Sensor, LecturaSensor, OrdenTrabajo, Falla, Basedatos
from django.contrib.auth.models import User

class EquipoForm(ModelForm):
    class Meta:
        model = Equipo
        fields = '__all__'
        widgets = {
            'fecha_instalacion': DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'ultimo_mantenimiento': DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'proximo_mantenimiento': DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'observaciones': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Agregar clases Bootstrap a todos los campos
        for field_name, field in self.fields.items():
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs['class'] = 'form-check-input'
            elif isinstance(field.widget, forms.Select):
                field.widget.attrs['class'] = 'form-select'
            else:
                field.widget.attrs['class'] = 'form-control'

class SensorForm(ModelForm):
    class Meta:
        model = Sensor
        fields = '__all__'
        exclude = ['codigo']
        widgets = {
            'fecha_instalacion': DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'observaciones': forms.Textarea(attrs={'rows': 2, 'class': 'form-control'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name, field in self.fields.items():
            if isinstance(field.widget, forms.Select):
                field.widget.attrs['class'] = 'form-select'
            else:
                field.widget.attrs['class'] = 'form-control'

class LecturaSensorForm(ModelForm):
    class Meta:
        model = LecturaSensor
        fields = ['sensor', 'valor', 'estado', 'observaciones']
        widgets = {
            'fecha_hora': DateTimeInput(attrs={'type': 'datetime-local', 'class': 'form-control'}),
            'valor': forms.NumberInput(attrs={'step': '0.0001', 'class': 'form-control'}),
            'observaciones': forms.Textarea(attrs={'rows': 2, 'class': 'form-control'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name, field in self.fields.items():
            if isinstance(field.widget, forms.Select):
                field.widget.attrs['class'] = 'form-select'
            else:
                field.widget.attrs['class'] = 'form-control'

class OrdenTrabajoForm(ModelForm):
    class Meta:
        model = OrdenTrabajo
        fields = '__all__'
        exclude = ['numero', 'costo_total']
        widgets = {
            'fecha_solicitud': DateTimeInput(attrs={'type': 'datetime-local', 'class': 'form-control'}),
            'fecha_programada': DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'fecha_inicio': DateTimeInput(attrs={'type': 'datetime-local', 'class': 'form-control'}),
            'fecha_fin': DateTimeInput(attrs={'type': 'datetime-local', 'class': 'form-control'}),
            'descripcion': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
            'causas': forms.Textarea(attrs={'rows': 2, 'class': 'form-control'}),
            'solucion': forms.Textarea(attrs={'rows': 2, 'class': 'form-control'}),
            'observaciones': forms.Textarea(attrs={'rows': 2, 'class': 'form-control'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name, field in self.fields.items():
            if isinstance(field.widget, forms.Select):
                field.widget.attrs['class'] = 'form-select'
            else:
                field.widget.attrs['class'] = 'form-control'

class FallaForm(ModelForm):
    class Meta:
        model = Falla
        fields = '__all__'
        exclude = ['orden_trabajo']
        widgets = {
            'fecha_falla': DateTimeInput(attrs={'type': 'datetime-local', 'class': 'form-control'}),
            'descripcion': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name, field in self.fields.items():
            if isinstance(field.widget, forms.Select):
                field.widget.attrs['class'] = 'form-select'
            else:
                field.widget.attrs['class'] = 'form-control'

class BasedatosForm(ModelForm):
    class Meta:
        model = Basedatos
        fields = '__all__'
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name, field in self.fields.items():
            if isinstance(field.widget, forms.Select):
                field.widget.attrs['class'] = 'form-select'
            elif isinstance(field.widget, forms.DateInput):
                field.widget.attrs['class'] = 'form-control'
                field.widget.attrs['type'] = 'date'
            elif isinstance(field.widget, forms.TimeInput):
                field.widget.attrs['class'] = 'form-control'
                field.widget.attrs['type'] = 'time'
            else:
                field.widget.attrs['class'] = 'form-control'

class FiltroReporteForm(forms.Form):
    fecha_inicio = forms.DateField(
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
        required=False,
        label='Fecha Inicio'
    )
    fecha_fin = forms.DateField(
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
        required=False,
        label='Fecha Fin'
    )
    tipo_equipo = forms.ChoiceField(
        choices=[('', 'Todos')] + list(Equipo.TIPO_EQUIPO_CHOICES),
        widget=forms.Select(attrs={'class': 'form-select'}),
        required=False,
        label='Tipo de Equipo'
    )
    tipo_mantenimiento = forms.ChoiceField(
        choices=[('', 'Todos')] + list(OrdenTrabajo.TIPO_MANTENIMIENTO_CHOICES),
        widget=forms.Select(attrs={'class': 'form-select'}),
        required=False,
        label='Tipo de Mantenimiento'
    )