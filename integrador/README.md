# SITRE - Sistema Inteligente de Triaje y Recursos de Emergencia
**Prototipo Academico de Grado para Hospitales Publicos de Bolivia**
*Soporte a la Decision Clinica, Estimacion rPPG y Gestion de Capacidad Hospitalaria en Tiempo Real*

---

## 1. Descripcion del Proyecto
Prototipo integral disenado para optimizar el triaje y la asignacion de recursos criticos en salas de emergencias de hospitales publicos de Bolivia. El sistema combina:
- Estimacion sin contacto de frecuencia cardiaca (rPPG) mediante procesamiento facial en video capturado por celular.
- Motor de triaje estructurado en tres capas: Reglas de riesgo vital inmediato, escala parametrizable NEWS2 y modelo predictivo Gradient Boosting (con regla estricta de no degradacion de urgencia).
- Cola priorizada y tablero de sala de emergencias reactivo en tiempo real via WebSockets (Flask-SocketIO).
- Deteccion proactiva de deterioro clinico, alertas sonoras/visuales y control de tiempos maximos de espera.
- Tablero de disponibilidad y capacidad hospitalaria en vivo (camas de emergencia, observacion, UTI, quirofanos y equipamiento biomedico critico).

### Declaracion y Limites Operativos Obligatorios
- **Naturaleza Academica**: No es un dispositivo medico ni emite diagnosticos clinicos concluyentes. El sistema sugiere un nivel de urgencia que debe ser validado por personal de enfermeria o medicina.
- **Poblacion Objetivo**: Exclusivamente pacientes adultos (mayores o iguales a 18 anos).
- **Datos Sinteticos**: El 100% de la informacion clinica y de recursos es sintetica (`is_synthetic = True`), con avisos explícitos en interfaz y registros.
- **Parametrizacion Completa**: Ningun umbral clinico (NEWS2, signos extremos) ni operativo (saturacion de camas, tiempos objetivo) esta fijado en codigo; todos se gestionan desde la base de datos (`config_threshold`).
- **Accesibilidad**: Principio de redundancia informativa (texto explicito en cada estado y nivel, sin depender exclusivamente del color) y diseno adaptable para una sola mano en dispositivos moviles.

---

## 2. Pila Tecnologica (Stack)
- **Backend**: Python 3.11+, Flask 3.1, Flask-SocketIO 5.7 (Eventlet), SQLAlchemy 2.0, Alembic (Flask-Migrate), Flask-Login.
- **Procesamiento de Senales y Machine Learning**: OpenCV 5.0 (Haar Cascade, ROI facial, extraccion temporal RGB), SciPy 1.18 (filtros Butterworth pasabanda 0.7-3.5 Hz y 0.15-0.5 Hz, FFT), NumPy 2.5, scikit-learn 1.9 (GradientBoostingClassifier).
- **Base de Datos**: PostgreSQL 15 (compatible con Docker Compose) / SQLite para pruebas y desarrollo rapido.
- **Frontend**: Jinja2, CSS3 responsive accesible con alto contraste, JavaScript nativo modular (sin frameworks pesados), cliente Socket.IO 4.7.
- **Calidad y Pruebas**: pytest 9.1 (48 pruebas automatizadas de cobertura integral).

---

## 3. Cuentas de Acceso por Rol (RBAC)

| Rol | Usuario | Contrasena | Descripcion del Perfil |
| :--- | :--- | :--- | :--- |
| **nurse** | `nurse1` | `nurse123` | Enfermera de triaje (admision, rPPG, signos manuales, confirmacion de nivel) |
| **doctor** | `doctor1` | `doctor123` | Medico de emergencia (tomar caso, evolucion, telemetria, alta/derivacion) |
| **area_manager** | `manager1` | `manager123` | Responsable de area (gestion de estados de camas y equipos biomedicos) |
| **director** | `director1` | `director123` | Direccion hospitalaria (tablero de indicadores, KPIs de espera y ocupacion) |
| **admin** | `admin1` | `admin123` | Administrador total (usuarios, umbrales clinicos, catalogos, bitacora de auditoria) |

---

## 4. Instalacion y Puesta en Marcha

### Opcion A: Ejecucion Local con Python

1. **Clonar el repositorio o situarse en el directorio del proyecto**:
   ```bash
   cd integrador
   ```

2. **Instalar dependencias**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Configurar variables de entorno** (opcional, utiliza valores por omision seguros):
   ```bash
   cp .env.example .env
   ```

4. **Inicializar y poblar la base de datos con ~200 casos sinteticos y recursos**:
   ```bash
   python scripts/seed_database.py
   ```

5. **Entrenar y serializar el modelo de Gradient Boosting**:
   ```bash
   python scripts/train_ml_model.py
   ```

6. **Iniciar el servidor de la aplicacion**:
   ```bash
   python run.py
   ```
   Acceder desde el navegador a: `http://localhost:5000`

---

### Opcion B: Ejecucion con Docker Compose

1. **Iniciar el servicio PostgreSQL**:
   ```bash
   docker compose up -d
   ```

2. **Ejecutar migraciones y servidor**:
   ```bash
   python -m flask --app run:app db upgrade
   python scripts/seed_database.py
   python run.py
   ```

---

## 5. Scripts de Validacion y Demostracion

### 5.1. Escenario de Demostracion en Vivo
Ejecuta el flujo interactivo donde todas las camas de UTI se saturan, un paciente se deteriora agudamente, el sistema lo eleva en tiempo real a Nivel 1 y despacha una alerta critica sugiriendo derivacion medica:
```bash
python scripts/run_demo_scenario.py
```

### 5.2. Validacion Cientifica del Modulo de Camara (rPPG)
Compara los metodos POS y CHROM frente a frecuencias de referencia en 40 ensayos, calculando MAE, RMSE, correlacion de Pearson y limites de acuerdo de Bland-Altman:
```bash
python scripts/rppg_validation.py
```
El reporte detallado se genera en `data/models/rppg_validation_report.txt`.

### 5.3. Suite Completa de Pruebas Unitarias e Integracion
Ejecuta las 48 pruebas automatizadas de validacion de logica clinica, reglas de seguridad de IA, RBAC, auditoria y WebSockets:
```bash
pytest tests/
```

---

## 6. Estructura de Modulos
1. **Admision y Casos**: Registro de adultos identificados o anonimos (NN), generacion de codigo `CASO-YYYYMMDD-XXXX`.
2. **rPPG por Camara**: Captura facial de 25s, algoritmo POS/CHROM, filtro paso banda, pico FFT para pulso y analisis SNR con rechazo automatico.
3. **Motor de Triaje**:
   - Capa 1: Banderas rojas y signos extremos (Nivel 1 directo).
   - Capa 2: Puntaje NEWS2 configurable (7 parametros).
   - Capa 3: Modelo Gradient Boosting entrenado con 10,000 registros sinteticos (Garantia: Nunca degrada la urgencia clinica).
4. **Cola Priorizada y Tablero**: Socket.IO, latencia menor a 2 segundos, ordenamiento por severidad y tiempo objetivo.
5. **Reevaluaciones y Deterioro**: Control de tiempos excedidos y simulador de flujo de monitores multiparametricos.
6. **Recursos y Capacidad**: 10 camas de emergencia, 8 de UTI, 4 quirofanos y 30 equipos biomedicos. Alerta de saturacion (>= 85%) y sugerencia de derivacion.
7. **Analitica de Direccion**: Tiempos promedio puerta-triaje, puerta-medico, tasa de override humano y estado de salas.
8. **Administracion**: Modificacion de umbrales clinicos en caliente y bitacora de auditoria inmutable.

