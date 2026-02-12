from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import Equipo, Sensor, LecturaSensor, OrdenTrabajo, Falla
from .serializers import (
    EquipoSerializer, SensorSerializer, 
    LecturaSensorSerializer, OrdenTrabajoSerializer,
    FallaSerializer, PrediccionSerializer
)
from .ml_model import ModeloPredictivo
import pandas as pd
from datetime import datetime, timedelta
from .ml_model import ModeloPredictivo

class EquipoViewSet(viewsets.ModelViewSet):
    queryset = Equipo.objects.all()
    serializer_class = EquipoSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    @action(detail=True, methods=['get'])
    def sensores(self, request, pk=None):
        equipo = self.get_object()
        sensores = equipo.sensores.all()
        serializer = SensorSerializer(sensores, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['get'])
    def metricas(self, request, pk=None):
        equipo = self.get_object()
        
        # Calcular métricas
        ultimo_mes = datetime.now() - timedelta(days=30)
        
        metricas = {
            'disponibilidad': calcular_disponibilidad(equipo),
            'mtbf': calcular_mtbf(equipo),
            'costo_mantenimiento': calcular_costo_mantenimiento(equipo, ultimo_mes),
            'horas_operacion': equipo.horas_operacion,
        }
        
        return Response(metricas)

class SensorViewSet(viewsets.ModelViewSet):
    queryset = Sensor.objects.all()
    serializer_class = SensorSerializer
    permission_classes = [permissions.IsAuthenticated]

class LecturaSensorViewSet(viewsets.ModelViewSet):
    queryset = LecturaSensor.objects.all()
    serializer_class = LecturaSensorSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        queryset = super().get_queryset()
        sensor_id = self.request.query_params.get('sensor')
        fecha_inicio = self.request.query_params.get('fecha_inicio')
        fecha_fin = self.request.query_params.get('fecha_fin')
        
        if sensor_id:
            queryset = queryset.filter(sensor_id=sensor_id)
        if fecha_inicio:
            queryset = queryset.filter(fecha_hora__gte=fecha_inicio)
        if fecha_fin:
            queryset = queryset.filter(fecha_hora__lte=fecha_fin)
            
        return queryset.order_by('-fecha_hora')

class OrdenTrabajoViewSet(viewsets.ModelViewSet):
    queryset = OrdenTrabajo.objects.all()
    serializer_class = OrdenTrabajoSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    @action(detail=False, methods=['get'])
    def pendientes(self, request):
        ots = OrdenTrabajo.objects.filter(
            estado__in=['pendiente', 'programada']
        ).order_by('prioridad', 'fecha_programada')
        serializer = self.get_serializer(ots, many=True)
        return Response(serializer.data)

class FallaViewSet(viewsets.ModelViewSet):
    queryset = Falla.objects.all()
    serializer_class = FallaSerializer
    permission_classes = [permissions.IsAuthenticated]

class PrediccionAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    
    def post(self, request):
        """Obtener predicciones para equipos"""
        try:
            modelo = ModeloPredictivo()
            
            # Datos de entrada
            equipo_id = request.data.get('equipo_id')
            dias_prediccion = int(request.data.get('dias', 7))
            
            if equipo_id:
                # Predicción para equipo específico
                equipo = Equipo.objects.get(pk=equipo_id)
                prediccion = modelo.predecir_equipo(equipo, dias_prediccion)
            else:
                # Predicción para todos los equipos
                prediccion = modelo.predecir_todos(dias_prediccion)
            
            return Response({
                'success': True,
                'predicciones': prediccion,
                'timestamp': datetime.now().isoformat()
            })
            
        except Exception as e:
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)
    
    def get(self, request):
        """Obtener métricas del modelo"""
        try:
            modelo = ModeloPredictivo()
            metricas = modelo.obtener_metricas()
            
            return Response({
                'success': True,
                'metricas': metricas
            })
            
        except Exception as e:
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)

class DashboardAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    
    def get(self, request):
        """Obtener datos para dashboard"""
        try:
            # Estadísticas generales
            total_equipos = Equipo.objects.count()
            equipos_activos = Equipo.objects.filter(estado='operativo').count()
            equipos_falla = Equipo.objects.filter(estado='falla').count()
            
            # Alertas recientes
            from .alertas import SistemaAlertas
            alertas = SistemaAlertas.verificar_alertas()[:10]
            
            # Costos del mes
            inicio_mes = datetime.now().replace(day=1)
            ots_mes = OrdenTrabajo.objects.filter(
                fecha_solicitud__gte=inicio_mes
            )
            
            costo_preventivo = ots_mes.filter(tipo='preventivo').aggregate(
                total=models.Sum('costo_total')
            )['total'] or 0
            
            costo_correctivo = ots_mes.filter(tipo='correctivo').aggregate(
                total=models.Sum('costo_total')
            )['total'] or 0
            
            # Predicciones
            modelo = ModeloPredictivo()
            predicciones = modelo.predecir_todos(7)[:5]
            
            data = {
                'kpis': {
                    'total_equipos': total_equipos,
                    'equipos_activos': equipos_activos,
                    'equipos_falla': equipos_falla,
                    'tasa_disponibilidad': round((equipos_activos / total_equipos * 100), 2),
                },
                'costos': {
                    'preventivo': float(costo_preventivo),
                    'correctivo': float(costo_correctivo),
                    'ahorro_estimado': float(costo_correctivo * 0.3),  # 30% de ahorro estimado
                },
                'alertas': alertas,
                'predicciones': predicciones,
                'ultima_actualizacion': datetime.now().isoformat()
            }
            
            return Response(data)
            
        except Exception as e:
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)