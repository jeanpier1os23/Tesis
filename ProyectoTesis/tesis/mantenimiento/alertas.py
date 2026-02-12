from django.utils import timezone
from django.db.models import Q
from .models import Equipo, LecturaSensor, OrdenTrabajo
import json
from django.core.cache import cache
from datetime import datetime, timedelta

class SistemaAlertas:
    @staticmethod
    def verificar_alertas():
        """Verifica condiciones para generar alertas"""
        alertas = []
        
        # 1. Verificar lecturas de sensores anormales
        lecturas_criticas = LecturaSensor.objects.filter(
            estado__in=['advertencia', 'critico', 'falla'],
            fecha_hora__gte=timezone.now() - timedelta(hours=24)
        ).select_related('sensor__equipo')
        
        for lectura in lecturas_criticas:
            alerta = {
                'tipo': 'sensor',
                'nivel': lectura.estado,
                'equipo': lectura.sensor.equipo.codigo,
                'sensor': lectura.sensor.codigo,
                'valor': float(lectura.valor),
                'unidad': lectura.sensor.unidad,
                'descripcion': f"Valor {lectura.estado}: {lectura.valor} {lectura.sensor.unidad}",
                'fecha': lectura.fecha_hora,
                'prioridad': 'alta' if lectura.estado in ['critico', 'falla'] else 'media'
            }
            alertas.append(alerta)
        
        # 2. Verificar equipos con mantenimiento atrasado
        equipos_atrasados = Equipo.objects.filter(
            Q(proximo_mantenimiento__lt=timezone.now().date()) |
            Q(proximo_mantenimiento__isnull=True, ultimo_mantenimiento__lt=timezone.now().date() - timedelta(days=180))
        )
        
        for equipo in equipos_atrasados:
            alerta = {
                'tipo': 'mantenimiento',
                'nivel': 'advertencia',
                'equipo': equipo.codigo,
                'descripcion': f"Mantenimiento atrasado para {equipo.nombre}",
                'fecha': timezone.now(),
                'prioridad': 'media'
            }
            alertas.append(alerta)
        
        # 3. Verificar OTs vencidas
        ots_vencidas = OrdenTrabajo.objects.filter(
            estado='en_progreso',
            fecha_programada__lt=timezone.now().date()
        )
        
        for ot in ots_vencidas:
            alerta = {
                'tipo': 'ot_vencida',
                'nivel': 'advertencia',
                'equipo': ot.equipo.codigo,
                'descripcion': f"OT {ot.numero} vencida",
                'fecha': timezone.now(),
                'prioridad': 'media'
            }
            alertas.append(alerta)
        
        # Guardar en cache
        cache.set('alertas_activas', alertas, timeout=300)
        
        return alertas
    
    @staticmethod
    def enviar_notificaciones():
        """Envía notificaciones por diferentes canales"""
        alertas = SistemaAlertas.verificar_alertas()
        
        # Aquí se integraría con:
        # - Email (Django send_mail)
        # - WhatsApp (API)
        # - Telegram Bot
        # - Sistema de mensajería interna
        
        return len(alertas)