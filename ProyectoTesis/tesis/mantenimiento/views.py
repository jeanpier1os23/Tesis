# mantenimiento/views.py - VERSIÓN CORREGIDA COMPLETA

from django.shortcuts import render, redirect, get_object_or_404
from django.views.generic import ListView, TemplateView, View
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.utils.decorators import method_decorator
from tesis.mixins import LoginRequiredMessageMixin, AdminRequiredMixin, TecnicoRequiredMixin
from django.db import connection
from django.db.models import Sum, Count, Avg, Q
from django.utils import timezone
from django.http import HttpResponse, JsonResponse
from django.core.mail import send_mail
from django.conf import settings
from django.urls import reverse_lazy

from .models import (
    Basedatos, Equipo, Sensor, LecturaSensor, 
    OrdenTrabajo, Falla, RegistroOperacionEquipo, ReportePrediccion
)

# ==================== VISTAS GENÉRICAS ====================
from django.views.generic import (
    ListView, TemplateView, View,
    CreateView, UpdateView, DeleteView, DetailView  # <-- AGREGADAS
)

# IMPORTACIÓN CORREGIDA
from .ml_model import ModeloPredictivoMantenimiento

import pandas as pd
import numpy as np
import json
from datetime import datetime, timedelta
import pickle
import os
import csv
from io import StringIO
import warnings
warnings.filterwarnings('ignore')

# ==================== VISTAS EXISTENTES (MANTENER) ====================

class DashboardView(LoginRequiredMessageMixin, TemplateView):
    template_name = 'mantenimiento/dashboard.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        try:
            # Obtener tipo de usuario
            context['es_admin'] = self.request.user.perfilusuario.es_administrador()
            context['es_tecnico'] = self.request.user.perfilusuario.es_tecnico()
        except:
            context['es_admin'] = False
            context['es_tecnico'] = False
        
        try:
            # Estadísticas básicas
            total_pedidos = Basedatos.objects.count()
            ventas_totales = Basedatos.objects.aggregate(
                total=Sum('total_pagar')
            )['total'] or 0
            
            promedio_venta = ventas_totales / total_pedidos if total_pedidos > 0 else 0
            clientes_unicos = Basedatos.objects.values('cliente').distinct().count()
            
            # Últimos 10 pedidos
            ultimos_pedidos = Basedatos.objects.all().order_by('-fecha_compra')[:10]
            
            context.update({
                'total_pedidos': total_pedidos,
                'ventas_totales': round(ventas_totales, 2),
                'promedio_venta': round(promedio_venta, 2),
                'clientes_unicos': clientes_unicos,
                'ultimos_pedidos': ultimos_pedidos,
                'hoy': datetime.now().strftime('%d/%m/%Y')
            })
            
        except Exception as e:
            context['error_db'] = f"Error conectando a la base de datos: {str(e)}"
            
        return context

class BasedatosListView(LoginRequiredMessageMixin, TecnicoRequiredMixin, ListView):
    model = Basedatos
    template_name = 'mantenimiento/basedatos_list.html'
    context_object_name = 'pedidos'
    paginate_by = 20
    
    def get_queryset(self):
        queryset = super().get_queryset()
        
        # Filtros
        estado = self.request.GET.get('estado')
        categoria = self.request.GET.get('categoria')
        fecha_inicio = self.request.GET.get('fecha_inicio')
        fecha_fin = self.request.GET.get('fecha_fin')
        
        if estado:
            queryset = queryset.filter(estado_pedido=estado)
        if categoria:
            queryset = queryset.filter(categoria=categoria)
        if fecha_inicio:
            queryset = queryset.filter(fecha_compra__gte=fecha_inicio)
        if fecha_fin:
            queryset = queryset.filter(fecha_compra__lte=fecha_fin)
            
        return queryset.order_by('-fecha_compra')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # Obtener valores únicos para los filtros
        try:
            context['categorias'] = Basedatos.objects.values_list(
                'categoria', flat=True
            ).distinct().order_by('categoria')
            
            context['estados'] = Basedatos.objects.values_list(
                'estado_pedido', flat=True
            ).distinct().order_by('estado_pedido')
            
        except Exception as e:
            context['categorias'] = []
            context['estados'] = []
            
        return context

# ==================== PREDICTOR EXISTENTE (MANTENER COMPATIBILIDAD) ====================

class PredictorMantenimientoView(LoginRequiredMessageMixin, TecnicoRequiredMixin, TemplateView):
    template_name = 'mantenimiento/predictor.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # Usar el nuevo modelo
        modelo = ModeloPredictivoMantenimiento()
        metricas = modelo.obtener_metricas()
        
        context.update({
            'modelo_cargado': metricas['entrenado'],
            'accuracy': round(metricas['accuracy'] * 100, 2) if metricas['entrenado'] else None,
            'fecha_entrenamiento': modelo.model_data.get('fecha_entrenamiento', 'N/A') if hasattr(modelo, 'model_data') else 'N/A',
            'recall': round(metricas['recall'] * 100, 2) if metricas['entrenado'] else None,
            'modelo_tipo': metricas.get('modelo', 'Random Forest'),
        })
        
        return context

class EntrenarModeloView(LoginRequiredMessageMixin, TecnicoRequiredMixin, View):
    def get(self, request):
        modelo = ModeloPredictivoMantenimiento()
        
        # Verificar si ya existe modelo de Colab
        model_path = os.path.join(settings.BASE_DIR, 'modelo_mantenimiento_fiemec.pkl')
        
        if os.path.exists(model_path):
            messages.info(request, "✅ Modelo de Colab detectado. Usando modelo existente.")
            return redirect('predictor')
        
        # Entrenar modelo local
        exito = modelo.entrenar_modelo_local()
        
        if not exito:
            messages.error(request, "No se pudo entrenar el modelo (datos insuficientes)")
            return redirect('predictor')
        
        messages.success(
            request,
            f"✅ Modelo entrenado correctamente. Precisión: {round(modelo.metricas.get('accuracy', 0) * 100, 2)}%"
        )
        return redirect('predictor')

# ==================== NUEVAS VISTAS PARA MANTENIMIENTO PREDICTIVO ====================

class PredictorTiempoRealView(LoginRequiredMessageMixin, TecnicoRequiredMixin, TemplateView):
    template_name = 'mantenimiento/predictor_tiempo_real.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # Obtener equipos operativos
        equipos = Equipo.objects.all().order_by('codigo')
        
        # Inicializar modelo
        modelo_ia = ModeloPredictivoMantenimiento()
        metricas = modelo_ia.obtener_metricas()
        
        # Obtener último reporte
        ultimo_reporte = ReportePrediccion.objects.filter(
            tecnico=self.request.user
        ).order_by('-fecha_generacion').first()
        
        context.update({
            'equipos': equipos,
            'ultimo_reporte': ultimo_reporte,
            'total_equipos': equipos.count(),
            'modelo_entrenado': metricas['entrenado'],
            'precision_modelo': round(metricas['accuracy'] * 100, 2) if metricas['entrenado'] else 0,
            'recall_modelo': round(metricas['recall'] * 100, 2) if metricas['entrenado'] else 0,
        })
        
        return context
    
    def post(self, request, *args, **kwargs):
        # Los valores de los checkboxes son los códigos, no los IDs
        equipo_codigos = request.POST.getlist('equipos')  # Esto obtiene ['MOT-001', 'BOM-002', etc]
        modo_manual = request.POST.get('modo_avanzado') == 'on'
        
        if not equipo_codigos:
            messages.error(request, 'Debe seleccionar al menos un equipo.')
            return redirect('predictor_tiempo_real')
        
        if modo_manual:
            # Redirigir a formulario manual
            return redirect('ingresar_parametros', equipo_codigos=','.join(equipo_codigos))
        
        # Procesar análisis automático
        return self.procesar_analisis_automatico(request, equipo_codigos)
    
    def procesar_analisis_automatico(self, request, equipo_codigos):
        """Procesa análisis automático con IA"""
        modelo_ia = ModeloPredictivoMantenimiento()
        
        if not modelo_ia.model:
            messages.warning(request, 'El modelo de IA no está disponible. Se usarán datos simulados.')
        
        resultados = []
        registros_creados = []
        
        for equipo_codigo in equipo_codigos:
            try:
                # IMPORTANTE: Buscar por 'codigo' en lugar de 'id'
                equipo = Equipo.objects.get(codigo=equipo_codigo)
                
                # Generar datos automáticos basados en equipo
                datos_operativos = self.generar_datos_equipo(equipo)
                
                # Predecir con IA si disponible
                if modelo_ia.model:
                    prediccion = modelo_ia.predecir_equipo(datos_operativos)
                    probabilidad = prediccion.get('probabilidad_falla', 50)
                    confianza = prediccion.get('confianza_modelo', 62.2)
                else:
                    # Datos simulados
                    probabilidad = self.simular_probabilidad(datos_operativos)
                    confianza = 0
                
                # Determinar acciones
                nivel_alerta, requiere_mant = self.determinar_acciones(probabilidad, datos_operativos)
                recomendacion = self.generar_recomendacion(probabilidad, datos_operativos, nivel_alerta)
                
                # Crear registro en base de datos
                registro = RegistroOperacionEquipo.objects.create(
                    equipo=equipo,
                    horas_operadas_dia=datos_operativos['horas_operadas_dia'],
                    horas_totales=datos_operativos['horas_totales'],
                    temperatura=datos_operativos['temperatura'],
                    vibracion=datos_operativos['vibracion'],
                    presion=datos_operativos['presion'],
                    carga_porcentual=datos_operativos['carga_porcentual'],
                    humedad=datos_operativos['humedad'],
                    num_fallas_previas=datos_operativos.get('num_fallas_previas', 0),
                    dias_desde_ultima_falla=datos_operativos.get('dias_desde_ultima_falla', 999),
                    dia_operacion=datos_operativos.get('dia_operacion', 1),
                    probabilidad_falla=probabilidad,
                    requiere_mantenimiento=requiere_mant,
                    nivel_alerta=nivel_alerta,
                    recomendacion=recomendacion
                )
                
                registros_creados.append(registro.id)
                
                resultados.append({
                    'equipo': equipo,
                    'probabilidad_falla': probabilidad,
                    'prediccion': 'FALLA INMINENTE' if probabilidad >= 70 else 'OPERATIVO',
                    'nivel_alerta': nivel_alerta,
                    'requiere_mantenimiento': requiere_mant,
                    'recomendacion': recomendacion,
                    'datos_operativos': datos_operativos,
                    'confianza_modelo': confianza
                })
                
            except Equipo.DoesNotExist:
                messages.error(request, f'Equipo con código {equipo_codigo} no encontrado')
            except Exception as e:
                messages.error(request, f'Error procesando equipo {equipo_codigo}: {str(e)}')
        
        # Generar reporte
        if resultados:
            reporte = self.generar_reporte_prediccion(resultados, registros_creados, request.user)
            return redirect('resultado_prediccion', reporte_id=reporte.id)
        
        return redirect('predictor_tiempo_real')
    
    def generar_datos_equipo(self, equipo):
        """Genera datos operativos realistas para un equipo - VERSIÓN CORREGIDA"""
        
        # Intentar obtener último registro
        ultimo_registro = RegistroOperacionEquipo.objects.filter(
            equipo=equipo
        ).order_by('-fecha_registro').first()
        
        # Obtener fallas previas
        num_fallas_previas = Falla.objects.filter(equipo=equipo).count()
        
        # Obtener días desde última falla
        ultima_falla = Falla.objects.filter(equipo=equipo).order_by('-fecha_falla').first()
        dias_desde_ultima_falla = (timezone.now() - ultima_falla.fecha_falla).days if ultima_falla else 999
        
        # Calcular antigüedad
        antiguedad_dias = (timezone.now().date() - equipo.fecha_instalacion).days
        
        try:
            if ultimo_registro:
                # CORREGIDO: Convertir Decimal a float explícitamente
                ult_temp = float(ultimo_registro.temperatura) if ultimo_registro.temperatura else 50.0
                ult_vib = float(ultimo_registro.vibracion) if ultimo_registro.vibracion else 3.0
                ult_pres = float(ultimo_registro.presion) if ultimo_registro.presion else 100.0
                ult_horas_totales = int(ultimo_registro.horas_totales) if ultimo_registro.horas_totales else 1000
                ult_dia = int(ultimo_registro.dia_operacion) if ultimo_registro.dia_operacion else 1
                
                datos = {
                    'horas_operadas_dia': int(np.random.randint(4, 16)),
                    'horas_totales': ult_horas_totales + int(np.random.randint(4, 16)),
                    'temperatura': round(ult_temp + float(np.random.uniform(-5, 5)), 2),
                    'vibracion': round(ult_vib + float(np.random.uniform(-0.3, 0.3)), 2),
                    'presion': round(ult_pres + float(np.random.uniform(-10, 10)), 2),
                    'carga_porcentual': round(float(np.random.uniform(60, 95)), 2),
                    'humedad': round(float(np.random.uniform(40, 80)), 2),
                    'num_fallas_previas': int(num_fallas_previas),
                    'dias_desde_ultima_falla': int(dias_desde_ultima_falla),
                    'dia_operacion': ult_dia + 1,
                }
            else:
                # Datos iniciales
                datos = {
                    'horas_operadas_dia': int(np.random.randint(8, 16)),
                    'horas_totales': int(equipo.horas_operacion or np.random.randint(100, 5000)),
                    'temperatura': round(float(np.random.uniform(40, 80)), 2),
                    'vibracion': round(float(np.random.uniform(2.0, 6.0)), 2),
                    'presion': round(float(np.random.uniform(80, 150)), 2),
                    'carga_porcentual': round(float(np.random.uniform(70, 100)), 2),
                    'humedad': round(float(np.random.uniform(30, 70)), 2),
                    'num_fallas_previas': int(num_fallas_previas),
                    'dias_desde_ultima_falla': int(dias_desde_ultima_falla),
                    'dia_operacion': 1,
                }
            
            # Ajustar según antigüedad
            if antiguedad_dias > 365 * 3:  # Más de 3 años
                datos['vibracion'] = round(min(float(datos['vibracion']) * 1.3, 10.0), 2)
                datos['temperatura'] = round(min(float(datos['temperatura']) * 1.2, 100.0), 2)
            
            return datos
            
        except Exception as e:
            print(f"Error generando datos para equipo {equipo.codigo}: {e}")
            # Datos de respaldo en caso de error
            return {
                'horas_operadas_dia': 12,
                'horas_totales': 5000,
                'temperatura': 65.0,
                'vibracion': 4.5,
                'presion': 120.0,
                'carga_porcentual': 80.0,
                'humedad': 60.0,
                'num_fallas_previas': 2,
                'dias_desde_ultima_falla': 90,
                'dia_operacion': 1,
            }
    
    def simular_probabilidad(self, datos):
        """Simula probabilidad si no hay modelo"""
        puntuacion = 0
        
        # CORREGIDO: Convertir a float para comparaciones
        temp = float(datos['temperatura'])
        vib = float(datos['vibracion'])
        carga = float(datos['carga_porcentual'])
        horas = int(datos['horas_totales'])
        fallas = int(datos['num_fallas_previas'])
        dias = int(datos['dias_desde_ultima_falla'])
        
        if temp > 85: puntuacion += 25
        if vib > 6.0: puntuacion += 20
        if carga > 90: puntuacion += 15
        if horas > 7000: puntuacion += 20
        if fallas > 2: puntuacion += 10
        if dias < 30: puntuacion += 10
        
        return min(puntuacion, 100)
    
    def determinar_acciones(self, probabilidad, datos):
        """Determina nivel de alerta basado en probabilidad y parámetros"""
        
        # CORREGIDO: Convertir a float para comparaciones
        prob = float(probabilidad)
        temp = float(datos['temperatura'])
        vib = float(datos['vibracion'])
        pres = float(datos['presion'])
        carga = float(datos['carga_porcentual'])
        
        if prob >= 70:
            return 'critico', True
        elif prob >= 50:
            return 'advertencia', True
        elif prob >= 30:
            return 'advertencia', False
        
        if (temp > 90 or 
            vib > 7.0 or 
            pres > 180 or
            carga > 95):
            return 'advertencia', True
        
        return 'normal', False
    
    def generar_recomendacion(self, probabilidad, datos, nivel_alerta):
        """Genera recomendación personalizada"""
        
        recomendaciones = {
            'critico': [
                "🚨 **DETENER OPERACIÓN INMEDIATAMENTE**",
                "Notificar al supervisor y equipo de mantenimiento"
            ],
            'advertencia': [
                "⚠️ **Programar mantenimiento en las próximas 48 horas**",
                "Reducir carga operativa si es posible"
            ],
            'normal': [
                "✅ **Continuar operación normal**",
                "Mantener programa de mantenimiento preventivo"
            ]
        }
        
        base = recomendaciones.get(nivel_alerta, recomendaciones['normal'])
        
        # Recomendaciones específicas
        especificas = []
        if datos['temperatura'] > 85:
            especificas.append("Verificar sistema de refrigeración")
        if datos['vibracion'] > 5.0:
            especificas.append("Revisar balanceo y alineación")
        
        # Combinar recomendaciones
        todas_recomendaciones = base[:2] + especificas[:2]
        return " • ".join(todas_recomendaciones)
    
    def generar_reporte_prediccion(self, resultados, registros_ids, usuario):
        """Genera reporte completo de predicción con número único"""
        
        # Calcular estadísticas
        total_equipos = len(resultados)
        equipos_con_falla = sum(1 for r in resultados if r.get('prediccion') == 'FALLA INMINENTE' or r.get('probabilidad_falla', 0) >= 70)
        equipos_mantenimiento = sum(1 for r in resultados if r.get('requiere_mantenimiento', False))
        probabilidad_promedio = sum(r.get('probabilidad_falla', 0) for r in resultados) / total_equipos if total_equipos > 0 else 0
        
        # Crear reporte - DEJAR QUE EL MODELO GENERE EL NÚMERO AUTOMÁTICAMENTE
        # NO asignar numero_reporte manualmente
        reporte = ReportePrediccion(
            tecnico=usuario,
            total_equipos=total_equipos,
            equipos_con_falla=equipos_con_falla,
            equipos_mantenimiento=equipos_mantenimiento,
            probabilidad_promedio=round(probabilidad_promedio, 2),
            estado='generado'
        )
        
        # Guardar para que se genere el número automático
        reporte.save()
        
        # Asociar registros
        if registros_ids:
            registros = RegistroOperacionEquipo.objects.filter(id__in=registros_ids)
            reporte.registros_analizados.set(registros)
        
        # Generar CSV
        try:
            archivo_csv = self.generar_csv_reporte(reporte, resultados)
            reporte.archivo_reporte = archivo_csv
            reporte.save(update_fields=['archivo_reporte'])
        except Exception as e:
            print(f"Error generando CSV: {e}")
        
        return reporte
    
    def generar_csv_reporte(self, reporte, resultados):
        """Genera archivo CSV detallado"""
        from django.core.files.base import ContentFile
        from io import StringIO
        
        output = StringIO()
        writer = csv.writer(output)
        
        # Encabezado
        writer.writerow(['REPORTE DE MANTENIMIENTO PREDICTIVO - FIEMEC'])
        writer.writerow([''])
        writer.writerow(['Número de Reporte:', reporte.numero_reporte])
        writer.writerow(['Fecha:', reporte.fecha_generacion.strftime('%Y-%m-%d %H:%M')])
        writer.writerow(['Técnico:', reporte.tecnico.get_full_name()])
        writer.writerow([''])
        
        # Resumen
        writer.writerow(['RESUMEN'])
        writer.writerow(['Equipos Analizados:', reporte.total_equipos])
        writer.writerow(['Falla Inminente:', reporte.equipos_con_falla])
        writer.writerow(['Requieren Mantenimiento:', reporte.equipos_mantenimiento])
        writer.writerow(['Probabilidad Promedio:', f"{reporte.probabilidad_promedio}%"])
        writer.writerow([''])
        
        # Resultados
        writer.writerow(['RESULTADOS DETALLADOS'])
        writer.writerow(['Código', 'Nombre', 'Probabilidad', 'Alerta', 'Mantenimiento', 'Recomendación'])
        
        for resultado in resultados:
            equipo = resultado['equipo']
            writer.writerow([
                equipo.codigo,
                equipo.nombre,
                f"{resultado['probabilidad_falla']}%",
                resultado['nivel_alerta'].upper(),
                'SI' if resultado['requiere_mantenimiento'] else 'NO',
                resultado['recomendacion'][:100]
            ])
        
        # Guardar archivo
        contenido = ContentFile(output.getvalue().encode('utf-8'))
        nombre_archivo = f'reporte_{reporte.id}.csv'
        
        reporte.archivo_reporte.save(nombre_archivo, contenido, save=False)
        
        return reporte.archivo_reporte

class ResultadoPrediccionView(LoginRequiredMessageMixin, TecnicoRequiredMixin, TemplateView):
    template_name = 'mantenimiento/resultado_prediccion.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        reporte_id = self.kwargs.get('reporte_id')
        
        try:
            reporte = ReportePrediccion.objects.get(id=reporte_id)
            
            # Verificar permisos
            if reporte.tecnico != self.request.user and not self.request.user.perfilusuario.es_administrador():
                messages.error(self.request, 'No tiene permisos para ver este reporte.')
                return None
            
            # Obtener resultados de registros asociados
            resultados = []
            for registro in reporte.registros_analizados.all():
                resultados.append({
                    'equipo': registro.equipo,
                    'probabilidad_falla': registro.probabilidad_falla,
                    'nivel_alerta': registro.nivel_alerta,
                    'requiere_mantenimiento': registro.requiere_mantenimiento,
                    'recomendacion': registro.recomendacion,
                    'datos_operativos': {
                        'temperatura': registro.temperatura,
                        'vibracion': registro.vibracion,
                        'carga_porcentual': registro.carga_porcentual,
                        'horas_totales': registro.horas_totales,
                    }
                })
            
            context.update({
                'reporte': reporte,
                'resultados': resultados,
                'hoy': timezone.now().strftime('%d/%m/%Y %H:%M'),
            })
            
        except ReportePrediccion.DoesNotExist:
            messages.error(self.request, 'El reporte no existe.')
            return None
        
        return context

class HistorialReportesView(LoginRequiredMessageMixin, TemplateView):
    template_name = 'mantenimiento/historial_reportes.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        usuario = self.request.user
        
        if usuario.perfilusuario.es_administrador():
            reportes = ReportePrediccion.objects.all().order_by('-fecha_generacion')
        else:
            reportes = ReportePrediccion.objects.filter(tecnico=usuario).order_by('-fecha_generacion')
        
        context.update({
            'reportes': reportes,
            'es_admin': usuario.perfilusuario.es_administrador(),
        })
        
        return context

@login_required
def descargar_reporte(request, reporte_id):
    """Descarga el archivo CSV del reporte"""
    reporte = get_object_or_404(ReportePrediccion, id=reporte_id)
    
    # Verificar permisos
    if reporte.tecnico != request.user and not request.user.perfilusuario.es_administrador():
        messages.error(request, 'No tiene permisos para descargar este reporte.')
        return redirect('dashboard')
    
    if not reporte.archivo_reporte:
        messages.error(request, 'El reporte no tiene archivo adjunto.')
        return redirect('resultado_prediccion', reporte_id=reporte_id)
    
    # Crear respuesta de descarga
    response = HttpResponse(reporte.archivo_reporte.read(), content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="{reporte.numero_reporte}.csv"'
    
    return response

class IngresarParametrosView(LoginRequiredMessageMixin, TecnicoRequiredMixin, TemplateView):
    template_name = 'mantenimiento/ingresar_parametros.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # Obtener códigos de equipos de la URL
        equipo_codigos = self.kwargs.get('equipo_codigos', '')
        
        if equipo_codigos:
            equipo_codigos_lista = equipo_codigos.split(',')
            # Filtrar valores vacíos
            equipo_codigos_lista = [codigo for codigo in equipo_codigos_lista if codigo]
            
            # Obtener equipos por código
            equipos = Equipo.objects.filter(codigo__in=equipo_codigos_lista)
            
            context.update({
                'equipos': equipos,
                'equipo_codigos': equipo_codigos,
                'total_equipos': equipos.count(),
            })
        else:
            context.update({
                'equipos': [],
                'equipo_codigos': '',
                'total_equipos': 0,
                'error': 'No se especificaron equipos'
            })
        
        return context
    
    def post(self, request, *args, **kwargs):
        # Obtener códigos de equipos
        equipo_codigos_str = request.POST.get('equipo_codigos', '')
        equipo_codigos = equipo_codigos_str.split(',') if equipo_codigos_str else []
        
        resultados = []
        registros_creados = []
        
        # Inicializar modelo
        modelo_ia = ModeloPredictivoMantenimiento()
        
        for codigo in equipo_codigos:
            if not codigo:
                continue
                
            try:
                equipo = Equipo.objects.get(codigo=codigo)
                
                # Obtener datos del formulario
                datos_operativos = {
                    'horas_operadas_dia': int(request.POST.get(f'horas_{codigo}', 8)),
                    'horas_totales': int(request.POST.get(f'horas_totales_{codigo}', equipo.horas_operacion or 1000)),
                    'temperatura': float(request.POST.get(f'temperatura_{codigo}', 65.0)),
                    'vibracion': float(request.POST.get(f'vibracion_{codigo}', 4.5)),
                    'presion': float(request.POST.get(f'presion_{codigo}', 120.0)),
                    'carga_porcentual': float(request.POST.get(f'carga_{codigo}', 80.0)),
                    'humedad': float(request.POST.get(f'humedad_{codigo}', 60.0)),
                    'num_fallas_previas': Falla.objects.filter(equipo=equipo).count(),
                    'dias_desde_ultima_falla': self.calcular_dias_ultima_falla(equipo),
                    'dia_operacion': 1,
                }
                
                # Predecir con IA
                if modelo_ia.model:
                    prediccion = modelo_ia.predecir_equipo(datos_operativos)
                    probabilidad = prediccion.get('probabilidad_falla', 50)
                else:
                    probabilidad = self.simular_probabilidad(datos_operativos)
                
                # Determinar acciones
                nivel_alerta, requiere_mant = self.determinar_acciones(probabilidad, datos_operativos)
                recomendacion = self.generar_recomendacion(probabilidad, datos_operativos, nivel_alerta)
                
                # Crear registro
                registro = RegistroOperacionEquipo.objects.create(
                    equipo=equipo,
                    **datos_operativos,
                    probabilidad_falla=probabilidad,
                    requiere_mantenimiento=requiere_mant,
                    nivel_alerta=nivel_alerta,
                    recomendacion=recomendacion
                )
                
                registros_creados.append(registro.id)
                
                resultados.append({
                    'equipo': equipo,
                    'probabilidad_falla': probabilidad,
                    'nivel_alerta': nivel_alerta,
                    'requiere_mantenimiento': requiere_mant,
                    'recomendacion': recomendacion,
                    'datos_operativos': datos_operativos
                })
                
            except Equipo.DoesNotExist:
                messages.error(request, f'Equipo {codigo} no encontrado')
            except Exception as e:
                messages.error(request, f'Error con equipo {codigo}: {str(e)}')
        
        # Generar reporte
        if resultados:
            reporte = self.generar_reporte_prediccion(resultados, registros_creados, request.user)
            return redirect('resultado_prediccion', reporte_id=reporte.id)
        
        return redirect('predictor_tiempo_real')
    
    def calcular_dias_ultima_falla(self, equipo):
        """Calcula días desde última falla"""
        ultima_falla = Falla.objects.filter(equipo=equipo).order_by('-fecha_falla').first()
        if ultima_falla:
            return (timezone.now() - ultima_falla.fecha_falla).days
        return 999
    
    def simular_probabilidad(self, datos):
        """Simula probabilidad de falla"""
        puntuacion = 0
        if datos['temperatura'] > 85: puntuacion += 25
        if datos['vibracion'] > 6.0: puntuacion += 20
        if datos['carga_porcentual'] > 90: puntuacion += 15
        if datos['horas_totales'] > 7000: puntuacion += 20
        return min(puntuacion, 100)
    
    def determinar_acciones(self, probabilidad, datos):
        """Determina nivel de alerta"""
        if probabilidad >= 70:
            return 'critico', True
        elif probabilidad >= 50:
            return 'advertencia', True
        elif probabilidad >= 30:
            return 'advertencia', False
        return 'normal', False
    
    def generar_recomendacion(self, probabilidad, datos, nivel_alerta):
        """Genera recomendación"""
        if nivel_alerta == 'critico':
            return "🚨 DETENER OPERACIÓN - Mantenimiento correctivo urgente"
        elif nivel_alerta == 'advertencia':
            return "⚠️ Programar mantenimiento preventivo esta semana"
        else:
            return "✅ Continuar operación normal - Monitoreo rutinario"
    
    def generar_reporte_prediccion(self, resultados, registros_ids, usuario):
        """Genera reporte de predicción - VERSIÓN CORREGIDA"""
        
        total = len(resultados)
        fallas = sum(1 for r in resultados if r.get('probabilidad_falla', 0) >= 70)
        mantenimiento = sum(1 for r in resultados if r.get('requiere_mantenimiento', False))
        prob_promedio = sum(r.get('probabilidad_falla', 0) for r in resultados) / total if total > 0 else 0
        
        # NO asignar numero_reporte manualmente
        reporte = ReportePrediccion(
            tecnico=usuario,
            total_equipos=total,
            equipos_con_falla=fallas,
            equipos_mantenimiento=mantenimiento,
            probabilidad_promedio=round(prob_promedio, 2),
            estado='generado'
        )
        reporte.save()  # El modelo genera el número automáticamente
        
        # Asociar registros
        if registros_ids:
            registros = RegistroOperacionEquipo.objects.filter(id__in=registros_ids)
            reporte.registros_analizados.set(registros)
        
        # Generar CSV
        try:
            archivo_csv = self.generar_csv_reporte(reporte, resultados)
            reporte.archivo_reporte = archivo_csv
            reporte.save(update_fields=['archivo_reporte'])
        except Exception as e:
            print(f"Error generando CSV: {e}")
        
        return reporte
    
    def generar_csv_reporte(self, reporte, resultados):
        """Genera archivo CSV"""
        import csv
        from io import StringIO
        from django.core.files.base import ContentFile
        
        output = StringIO()
        writer = csv.writer(output)
        
        writer.writerow(['REPORTE MODO AVANZADO', reporte.numero_reporte])
        writer.writerow(['Fecha', reporte.fecha_generacion.strftime('%Y-%m-%d %H:%M')])
        writer.writerow([''])
        
        for resultado in resultados:
            equipo = resultado['equipo']
            writer.writerow([
                equipo.codigo,
                equipo.nombre,
                f"{resultado['probabilidad_falla']}%",
                resultado['nivel_alerta'].upper(),
                'SI' if resultado['requiere_mantenimiento'] else 'NO',
                resultado['recomendacion']
            ])
        
        contenido = ContentFile(output.getvalue().encode('utf-8'))
        nombre = f'reporte_avanzado_{reporte.id}.csv'
        reporte.archivo_reporte.save(nombre, contenido, save=False)
        
        return reporte.archivo_reporte

# ==================== VISTAS EXISTENTES (MANTENER) ====================

class DashboardPredictivoView(LoginRequiredMessageMixin, TecnicoRequiredMixin, TemplateView):
    template_name = 'mantenimiento/dashboard.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        try:
            # Estadísticas básicas
            total_pedidos = Basedatos.objects.count()
            ventas_totales = Basedatos.objects.aggregate(
                total=Sum('total_pagar')
            )['total'] or 0
            
            context.update({
                'total_pedidos': total_pedidos,
                'ventas_totales': round(ventas_totales, 2),
                'hoy': datetime.now().strftime('%d/%m/%Y'),
                'precision_modelo': 97.91,
            })
            
        except Exception as e:
            context['error_db'] = f"Error: {str(e)}"
            
        return context

class EquipoListView(LoginRequiredMessageMixin, TecnicoRequiredMixin, ListView):
    """Vista para listar todos los equipos del sistema"""
    model = Equipo
    template_name = 'mantenimiento/equipo_list.html'
    context_object_name = 'equipos'
    paginate_by = 15
    
    def get_queryset(self):
        # IMPORTANTE: Mostrar TODOS los equipos, no solo operativos
        queryset = Equipo.objects.all().order_by('codigo')
        
        # Aplicar filtros si existen
        tipo = self.request.GET.get('tipo')
        estado = self.request.GET.get('estado')
        busqueda = self.request.GET.get('q')
        
        if tipo:
            queryset = queryset.filter(tipo=tipo)
        if estado:
            queryset = queryset.filter(estado=estado)
        if busqueda:
            queryset = queryset.filter(
                Q(codigo__icontains=busqueda) |
                Q(nombre__icontains=busqueda) |
                Q(serial__icontains=busqueda) |
                Q(ubicacion__icontains=busqueda)
            )
        
        return queryset
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # Estadísticas para las tarjetas
        context.update({
            'total_equipos': Equipo.objects.count(),
            'equipos_operativos': Equipo.objects.filter(estado='operativo').count(),
            'equipos_mantenimiento': Equipo.objects.filter(estado='mantenimiento').count(),
            'equipos_falla': Equipo.objects.filter(estado='falla').count(),
            'total_equipos_retirados': Equipo.objects.filter(estado='retirado').count(),
            
            # Para los filtros
            'tipos_equipo': Equipo.TIPO_EQUIPO_CHOICES,
            'estados_equipo': Equipo.ESTADO_EQUIPO_CHOICES,
            
            # Filtros actuales
            'filtro_tipo': self.request.GET.get('tipo', ''),
            'filtro_estado': self.request.GET.get('estado', ''),
            'busqueda': self.request.GET.get('q', ''),
        })
        
        return context

class ReportesView(LoginRequiredMessageMixin, TecnicoRequiredMixin, TemplateView):
    template_name = 'mantenimiento/reportes.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['mensaje'] = "Módulo de reportes en desarrollo"
        return context

class ValidacionPilotoView(LoginRequiredMessageMixin, AdminRequiredMixin, TemplateView):
    template_name = 'mantenimiento/validacion_piloto.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # Datos de ejemplo
        context.update({
            'precision_modelo': 97.91,
            'reduccion_costos': 35.5,
            'reduccion_fallas': 42.3,
            'reduccion_tiempo_parada': 48.7,
            'cumple_objetivos': {
                'detalle': {
                    'precision_85': True,
                    'reduccion_costos_20': True,
                    'reduccion_fallas_25': True,
                },
                'cumplidos': 3,
                'total': 3,
                'porcentaje': 100
            }
        })
        
        return context
    
# En mantenimiento/views.py - Agrega al final

class RegistrarEquiposRapidoView(LoginRequiredMessageMixin, AdminRequiredMixin, TemplateView):
    """Vista temporal para registrar equipos rápidamente"""
    template_name = 'mantenimiento/registrar_equipos_rapido.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['total_equipos'] = Equipo.objects.count()
        context['equipos_operativos'] = Equipo.objects.filter(estado='operativo').count()
        return context
    
    def post(self, request, *args, **kwargs):
        from datetime import date
        
        equipos_creados = 0
        equipos_actualizados = 0
        
        equipos_ejemplo = [
            {
                'codigo': 'MOT-001',
                'nombre': 'Motor Principal',
                'tipo': 'motor',
                'marca': 'Siemens',
                'modelo': '1LE1503',
                'serial': f'SN-MOT-001-{date.today().year}',
                'ubicacion': 'Planta A - Área 1',
                'fecha_instalacion': date(2024, 1, 15),
                'estado': 'operativo',
                'potencia_kw': 150,
                'voltaje': 440,
                'corriente_nominal': 250,
                'horas_operacion': 4250,
                'costo_adquisicion': 15000,
            },
            {
                'codigo': 'BOM-002',
                'nombre': 'Bomba Hidráulica',
                'tipo': 'bomba',
                'marca': 'Grundfos',
                'modelo': 'NB 125-200',
                'serial': f'SN-BOM-002-{date.today().year}',
                'ubicacion': 'Planta A - Área 2',
                'fecha_instalacion': date(2024, 2, 20),
                'estado': 'operativo',
                'potencia_kw': 75,
                'voltaje': 380,
                'corriente_nominal': 140,
                'horas_operacion': 3200,
                'costo_adquisicion': 8500,
            },
            {
                'codigo': 'COM-003',
                'nombre': 'Compresor Industrial',
                'tipo': 'compresor',
                'marca': 'Atlas Copco',
                'modelo': 'GA 75',
                'serial': f'SN-COM-003-{date.today().year}',
                'ubicacion': 'Planta B - Área 1',
                'fecha_instalacion': date(2023, 11, 10),
                'estado': 'operativo',
                'potencia_kw': 75,
                'voltaje': 440,
                'corriente_nominal': 120,
                'horas_operacion': 5600,
                'costo_adquisicion': 12000,
            },
        ]
        
        for equipo_data in equipos_ejemplo:
            equipo, created = Equipo.objects.update_or_create(
                codigo=equipo_data['codigo'],
                defaults=equipo_data
            )
            if created:
                equipos_creados += 1
            else:
                equipos_actualizados += 1
        
        messages.success(request, f'✅ {equipos_creados} equipos creados, {equipos_actualizados} actualizados')
        return redirect('predictor_tiempo_real')
    
class EliminarEquiposView(LoginRequiredMessageMixin, AdminRequiredMixin, View):
    """Vista para eliminar equipos seleccionados"""
    
    def post(self, request, *args, **kwargs):
        equipos_codigos = request.POST.getlist('equipos_eliminar')
        
        if not equipos_codigos:
            messages.warning(request, 'No se seleccionaron equipos para eliminar')
            return redirect('predictor_tiempo_real')
        
        eliminados = 0
        no_eliminados = 0
        
        for codigo in equipos_codigos:
            try:
                equipo = Equipo.objects.get(codigo=codigo)
                
                # Verificar si tiene registros asociados
                tiene_registros = RegistroOperacionEquipo.objects.filter(equipo=equipo).exists()
                tiene_fallas = Falla.objects.filter(equipo=equipo).exists()
                tiene_ots = OrdenTrabajo.objects.filter(equipo=equipo).exists()
                
                if tiene_registros or tiene_fallas or tiene_ots:
                    no_eliminados += 1
                    messages.warning(
                        request, 
                        f'Equipo {codigo} no se puede eliminar porque tiene registros asociados'
                    )
                else:
                    equipo.delete()
                    eliminados += 1
                    
            except Equipo.DoesNotExist:
                messages.error(request, f'Equipo {codigo} no encontrado')
        
        if eliminados > 0:
            messages.success(request, f'✅ {eliminados} equipo(s) eliminados correctamente')
        
        return redirect('predictor_tiempo_real')
    
# ==================== GESTIÓN DE EQUIPOS ====================

class EquipoDetailView(LoginRequiredMessageMixin, TecnicoRequiredMixin, DetailView):
    """Vista para ver detalles de un equipo"""
    model = Equipo
    template_name = 'mantenimiento/equipo_detail.html'
    context_object_name = 'equipo'
    
    # IMPORTANTE: Usar 'codigo' en lugar de 'pk'
    slug_field = 'codigo'
    slug_url_kwarg = 'codigo'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        equipo = self.get_object()
        
        # Obtener registros relacionados
        context['ultimos_registros'] = RegistroOperacionEquipo.objects.filter(
            equipo=equipo
        ).order_by('-fecha_registro')[:10]
        
        context['total_fallas'] = Falla.objects.filter(equipo=equipo).count()
        context['total_ots'] = OrdenTrabajo.objects.filter(equipo=equipo).count()
        
        return context


class EquipoUpdateView(LoginRequiredMessageMixin, AdminRequiredMixin, UpdateView):
    """Vista para editar un equipo"""
    model = Equipo
    template_name = 'mantenimiento/equipo_form.html'
    fields = [
        'nombre', 'tipo', 'marca', 'modelo', 'serial', 'ubicacion',
        'fecha_instalacion', 'estado', 'potencia_kw', 'voltaje',
        'corriente_nominal', 'horas_operacion', 'observaciones'
    ]
    
    # IMPORTANTE: Usar 'codigo' en lugar de 'pk'
    slug_field = 'codigo'
    slug_url_kwarg = 'codigo'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['titulo'] = f'Editar Equipo: {self.object.codigo}'
        context['boton'] = 'Actualizar Equipo'
        return context
    
    def form_valid(self, form):
        messages.success(self.request, f'✅ Equipo {self.object.codigo} actualizado exitosamente')
        return super().form_valid(form)
    
    def get_success_url(self):
        return reverse_lazy('equipo_detail', kwargs={'codigo': self.object.codigo})


class EquipoDeleteView(LoginRequiredMessageMixin, AdminRequiredMixin, DeleteView):
    """Vista para eliminar un equipo"""
    model = Equipo
    template_name = 'mantenimiento/equipo_confirm_delete.html'
    
    # IMPORTANTE: Usar 'codigo' en lugar de 'pk'
    slug_field = 'codigo'
    slug_url_kwarg = 'codigo'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        equipo = self.get_object()
        
        # Verificar si tiene registros asociados
        context['tiene_registros'] = RegistroOperacionEquipo.objects.filter(equipo=equipo).exists()
        context['tiene_fallas'] = Falla.objects.filter(equipo=equipo).exists()
        context['tiene_ots'] = OrdenTrabajo.objects.filter(equipo=equipo).exists()
        context['puede_eliminar'] = not (context['tiene_registros'] or context['tiene_fallas'] or context['tiene_ots'])
        
        return context
    
    def delete(self, request, *args, **kwargs):
        equipo = self.get_object()
        codigo = equipo.codigo
        
        # Verificar si tiene registros asociados
        if (RegistroOperacionEquipo.objects.filter(equipo=equipo).exists() or
            Falla.objects.filter(equipo=equipo).exists() or
            OrdenTrabajo.objects.filter(equipo=equipo).exists()):
            
            messages.error(request, f'❌ No se puede eliminar el equipo {codigo} porque tiene registros asociados')
            return redirect('equipo_detail', codigo=codigo)
        
        result = super().delete(request, *args, **kwargs)
        messages.success(request, f'✅ Equipo {codigo} eliminado exitosamente')
        return result
    
    def get_success_url(self):
        return reverse_lazy('equipo_list')


class EquipoCreateView(LoginRequiredMessageMixin, AdminRequiredMixin, CreateView):
    """Vista para crear un nuevo equipo"""
    model = Equipo
    template_name = 'mantenimiento/equipo_form.html'
    fields = [
        'codigo', 'nombre', 'tipo', 'marca', 'modelo', 'serial',
        'ubicacion', 'fecha_instalacion', 'estado', 'potencia_kw',
        'voltaje', 'corriente_nominal', 'horas_operacion', 
        'costo_adquisicion', 'observaciones'
    ]
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['titulo'] = 'Registrar Nuevo Equipo'
        context['boton'] = 'Crear Equipo'
        return context
    
    def form_valid(self, form):
        messages.success(self.request, f'✅ Equipo {form.instance.codigo} creado exitosamente')
        return super().form_valid(form)
    
    def get_success_url(self):
        return reverse_lazy('equipo_detail', kwargs={'codigo': self.object.codigo})

# ==================== ELIMINAR REPORTES ====================

class ReporteDeleteView(LoginRequiredMessageMixin, View):
    """Vista para eliminar reportes de predicción"""
    
    def post(self, request, reporte_id):
        try:
            reporte = ReportePrediccion.objects.get(id=reporte_id)
            
            # Verificar permisos: solo admin o el técnico que creó el reporte
            if not (request.user.perfilusuario.es_administrador() or reporte.tecnico == request.user):
                messages.error(request, 'No tiene permisos para eliminar este reporte.')
                return redirect('historial_reportes')
            
            # Guardar información para el mensaje
            numero_reporte = reporte.numero_reporte
            fecha_reporte = reporte.fecha_generacion.strftime('%d/%m/%Y')
            
            # Eliminar archivo físico si existe
            if reporte.archivo_reporte:
                if os.path.isfile(reporte.archivo_reporte.path):
                    os.remove(reporte.archivo_reporte.path)
            
            # Eliminar reporte de la base de datos
            reporte.delete()
            
            messages.success(
                request, 
                f'✅ Reporte {numero_reporte} del {fecha_reporte} eliminado exitosamente.'
            )
            
        except ReportePrediccion.DoesNotExist:
            messages.error(request, '❌ El reporte no existe.')
        except Exception as e:
            messages.error(request, f'❌ Error al eliminar el reporte: {str(e)}')
        
        return redirect('historial_reportes')
    
    def get(self, request, reporte_id):
        """Redirigir POST como GET no está permitido"""
        return redirect('historial_reportes')        
    
class HistorialReportesView(LoginRequiredMessageMixin, ListView):
    """Vista para listar reportes con filtros"""
    model = ReportePrediccion
    template_name = 'mantenimiento/historial_reportes.html'
    context_object_name = 'reportes'
    paginate_by = 20
    ordering = ['-fecha_generacion']
    
    def get_queryset(self):
        usuario = self.request.user
        
        # Base queryset según rol
        if usuario.perfilusuario.es_administrador():
            queryset = ReportePrediccion.objects.all()
        else:
            queryset = ReportePrediccion.objects.filter(tecnico=usuario)
        
        # Aplicar filtros
        busqueda = self.request.GET.get('busqueda')
        fecha_desde = self.request.GET.get('fecha_desde')
        fecha_hasta = self.request.GET.get('fecha_hasta')
        
        if busqueda:
            queryset = queryset.filter(
                Q(numero_reporte__icontains=busqueda) |
                Q(tecnico__username__icontains=busqueda) |
                Q(tecnico__first_name__icontains=busqueda) |
                Q(tecnico__last_name__icontains=busqueda)
            )
        
        if fecha_desde:
            queryset = queryset.filter(fecha_generacion__date__gte=fecha_desde)
        
        if fecha_hasta:
            queryset = queryset.filter(fecha_generacion__date__lte=fecha_hasta)
        
        return queryset.order_by('-fecha_generacion')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        usuario = self.request.user
        queryset = self.get_queryset()
        
        # Estadísticas
        context['es_admin'] = usuario.perfilusuario.es_administrador()
        context['total_reportes'] = queryset.count()
        context['total_fallas'] = queryset.aggregate(total=Sum('equipos_con_falla'))['total'] or 0
        context['total_mantenimiento'] = queryset.aggregate(total=Sum('equipos_mantenimiento'))['total'] or 0
        
        # Probabilidad promedio
        prob_promedio = queryset.aggregate(avg=Avg('probabilidad_promedio'))['avg']
        context['probabilidad_promedio'] = round(prob_promedio, 1) if prob_promedio else 0
        
        # Mantener filtros en paginación
        context['filtros'] = self.request.GET.copy()
        if 'page' in context['filtros']:
            del context['filtros']['page']
        
        return context