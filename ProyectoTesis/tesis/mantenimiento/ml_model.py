# mantenimiento/ml_model.py

import pandas as pd
import numpy as np
import pickle
import os
import joblib
from datetime import datetime, timedelta
from django.conf import settings
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score
from .models import Equipo, Sensor, LecturaSensor, Falla, RegistroOperacionEquipo

class ModeloPredictivoMantenimiento:
    """Nuevo modelo específico para mantenimiento predictivo con la nueva estructura"""
    
    def __init__(self):
        self.model_path = os.path.join(settings.BASE_DIR, 'modelo_mantenimiento_fiemec.pkl')
        self.model = None
        self.scaler = None
        self.features = None
        self.metricas = None
        self._cargar_modelo()
    
    def _cargar_modelo(self):
        """Carga el modelo entrenado desde Google Colab"""
        if os.path.exists(self.model_path):
            try:
                with open(self.model_path, 'rb') as f:
                    modelo_data = pickle.load(f)
                    self.model = modelo_data['model']
                    self.scaler = modelo_data['scaler']
                    self.features = modelo_data['features']
                    self.metricas = modelo_data['metricas']
                    print(f"✅ Modelo cargado: {self.model_path}")
                    print(f"📊 Métricas: Accuracy={self.metricas.get('accuracy', 0):.3f}, Recall={self.metricas.get('recall', 0):.3f}")
            except Exception as e:
                print(f"❌ Error cargando modelo: {e}")
                self.entrenar_modelo_local()
        else:
            print("⚠️ Modelo no encontrado, entrenando localmente...")
            self.entrenar_modelo_local()
    
    def entrenar_modelo_local(self):
        """Entrena un modelo local si no existe el de Colab"""
        print("🔄 Entrenando modelo local...")
        
        # Generar datos sintéticos basados en tu estructura
        X, y = self.generar_datos_sinteticos()
        
        if X is None or len(X) == 0:
            print("❌ No hay datos para entrenar")
            return False
        
        # Dividir datos
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.25, random_state=42, stratify=y
        )
        
        # Escalar
        self.scaler = StandardScaler()
        X_train_scaled = self.scaler.fit_transform(X_train)
        X_test_scaled = self.scaler.transform(X_test)
        
        # Entrenar Random Forest (con hiperparámetros de tu Colab)
        self.model = RandomForestClassifier(
            n_estimators=700,
            max_depth=6,
            min_samples_split=10,
            min_samples_leaf=2,
            max_features='log2',
            class_weight='balanced',
            random_state=42,
            n_jobs=-1
        )
        
        self.model.fit(X_train_scaled, y_train)
        
        # Evaluar
        y_pred = self.model.predict(X_test_scaled)
        y_prob = self.model.predict_proba(X_test_scaled)[:, 1]
        
        self.metricas = {
            'accuracy': accuracy_score(y_test, y_pred),
            'precision': precision_score(y_test, y_pred),
            'recall': recall_score(y_test, y_pred),
            'f1': f1_score(y_test, y_pred),
            'roc_auc': np.nan  # Necesitarías importar roc_auc_score
        }
        
        # Definir features
        self.features = [
            'horas_operadas_dia',
            'horas_totales', 
            'temperatura',
            'vibracion',
            'presion',
            'carga_porcentual',
            'humedad'
        ]
        
        # Guardar modelo
        modelo_data = {
            'model': self.model,
            'scaler': self.scaler,
            'features': self.features,
            'metricas': self.metricas,
            'fecha_entrenamiento': datetime.now().isoformat()
        }
        
        with open(self.model_path, 'wb') as f:
            pickle.dump(modelo_data, f)
        
        print(f"✅ Modelo local entrenado y guardado: Accuracy={self.metricas['accuracy']:.3f}")
        return True
    
    def generar_datos_sinteticos(self):
        """Genera datos sintéticos basados en registros existentes"""
        try:
            # Intentar usar datos reales si existen
            registros = RegistroOperacionEquipo.objects.all()
            
            if registros.count() > 50:
                # Usar datos reales
                data = []
                for reg in registros:
                    data.append([
                        reg.horas_operadas_dia,
                        reg.horas_totales,
                        float(reg.temperatura),
                        float(reg.vibracion),
                        float(reg.presion),
                        float(reg.carga_porcentual),
                        float(reg.humedad),
                        reg.falla_real  # Usar como objetivo
                    ])
                
                df = pd.DataFrame(data, columns=self.features + ['falla'])
                X = df[self.features]
                y = df['falla']
                return X, y
            
            else:
                # Generar datos sintéticos
                np.random.seed(42)
                n_samples = 1000
                
                data = {
                    'horas_operadas_dia': np.random.randint(4, 24, n_samples),
                    'horas_totales': np.random.randint(100, 10000, n_samples),
                    'temperatura': np.random.uniform(30, 100, n_samples),
                    'vibracion': np.random.uniform(1.0, 10.0, n_samples),
                    'presion': np.random.uniform(50, 200, n_samples),
                    'carga_porcentual': np.random.uniform(30, 110, n_samples),
                    'humedad': np.random.uniform(20, 90, n_samples),
                }
                
                df = pd.DataFrame(data)
                
                # Crear variable objetivo basada en reglas
                df['falla'] = (
                    (df['temperatura'] > 85) |
                    (df['vibracion'] > 7.0) |
                    (df['horas_totales'] > 8000) |
                    (df['carga_porcentual'] > 95)
                ).astype(int)
                
                X = df[self.features]
                y = df['falla']
                
                return X, y
                
        except Exception as e:
            print(f"Error generando datos: {e}")
            return None, None
    
    def predecir_equipo(self, datos_operativos):
        """Predice probabilidad de falla para un equipo"""
        if not self.model:
            return {'error': 'Modelo no disponible', 'probabilidad': 0.5}
        
        try:
            # CORREGIDO: Convertir todos los valores a float
            X = pd.DataFrame([[
                float(datos_operativos.get('horas_operadas_dia', 8)),
                float(datos_operativos.get('horas_totales', 1000)),
                float(datos_operativos.get('temperatura', 50)),
                float(datos_operativos.get('vibracion', 3.0)),
                float(datos_operativos.get('presion', 100)),
                float(datos_operativos.get('carga_porcentual', 80)),
                float(datos_operativos.get('humedad', 60)),
            ]], columns=self.features)
            
            # Escalar
            X_scaled = self.scaler.transform(X)
            
            # Predecir
            probabilidad = self.model.predict_proba(X_scaled)[0][1] * 100
            prediccion = self.model.predict(X_scaled)[0]
            
            return {
                'probabilidad_falla': round(float(probabilidad), 2),
                'prediccion_binaria': bool(prediccion),
                'confianza_modelo': round(self.metricas.get('accuracy', 0.5) * 100, 1),
                'recall_modelo': round(self.metricas.get('recall', 0.5) * 100, 1)
            }
            
        except Exception as e:
            print(f"Error en predicción: {e}")
            return {'error': str(e), 'probabilidad': 50.0}
    
    def predecir_lote(self, lista_datos):
        """Predice múltiples equipos a la vez"""
        resultados = []
        
        for datos in lista_datos:
            resultado = self.predecir_equipo(datos)
            resultados.append(resultado)
        
        return resultados
    
    def obtener_metricas(self):
        """Obtiene métricas del modelo"""
        return {
            'entrenado': self.model is not None,
            'accuracy': self.metricas.get('accuracy', 0) if self.metricas else 0,
            'precision': self.metricas.get('precision', 0) if self.metricas else 0,
            'recall': self.metricas.get('recall', 0) if self.metricas else 0,
            'f1': self.metricas.get('f1', 0) if self.metricas else 0,
            'features': self.features or [],
            'modelo': 'Random Forest'
        }
    
    def importancia_variables(self):
        """Obtiene importancia de cada variable"""
        if not self.model:
            return {}
        
        importances = self.model.feature_importances_
        importancia_dict = dict(zip(self.features, importances))
        
        return {
            'variables': list(importancia_dict.keys()),
            'importancias': list(importancia_dict.values()),
            'total_variables': len(self.features)
        }