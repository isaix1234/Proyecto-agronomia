# Contexto Técnico y Arquitectura Maestra del Proyecto — Equipo E9
## Plataforma Centralizada para el Control Biométrico de Acceso, Monitoreo de Video en Vivo, Colorimetría de Áreas Críticas y Gestión Analítica Multidimensional con Power BI en Laboratorios de Agronomía

---

### 1. Resumen Ejecutivo y Alcance del Sistema
El sistema proporciona una solución integral para la gestión física, bioseguridad y analítica de datos en el Laboratorio de Agronomía. El ecosistema consta de cuatro frentes operativos:
1. **Motor de Visión Computacional:** Procesamiento de dos flujos RTSP (Tapo C200), reconocimiento facial en acceso, delimitación de áreas por marcadores ArUco (colorimetría) y algoritmo de tolerancia a sabotaje/oclusión.
2. **Backend Central (Flask/PostgreSQL):** API RESTful, transaccionalidad OLTP, control de aforo en memoria y gestión de eventos de seguridad.
3. **Clientes de Monitoreo:**
   - *Plataforma Web Administrativa:* Centro de control para laboratoristas y jefatura con streaming de video, auditoría y dashboards embebidos.
   - *Aplicación Móvil en Flutter (Dart):* Recepción inmediata de notificaciones push ante intrusiones, escaneo de insumos a pie de mesa y credencial digital.
4. **Ecosistema Formal de Inteligencia de Negocios (BI):** Integración estricta de Data Warehouse, Data Marts departamentales, modelado multidimensional, minería de datos, administración del conocimiento, aplicaciones analíticas y sistemas de reportes ejecutivos.

---

### 2. Los Componentes Formales de Inteligencia de Negocios (BI)

#### 2.1. Data Warehouse (EDW) y Data Marts Especializados
* **Base Transaccional (OLTP):** Recibe datos continuos de visión, logs de acceso y cambios en existencias en la base de datos `laboratorio_agronomia`.
* **Data Warehouse Central:** Repositorio histórico consolidado y depurado que almacena todas las interacciones físicas, operativas y de seguridad del laboratorio a lo largo de los semestres.
* **Data Marts Departamentales (Subconjuntos Analíticos Especializados):**
  - **Data Mart 1: Bioseguridad y Accesos (Seguridad):** Enfocado en cumplimiento perimetral, eventos de aforo, accesos no autorizados a la Zona Roja de microbiología y alertas de sabotaje de marcadores ArUco.
  - **Data Mart 2: Gestión de Insumos y Reactivos (Inventario):** Centrado en tasas de consumo, mermas de reactivos agrícolas, vida útil de instrumental sensible (medidores de pH, balanzas de humedad) y trazabilidad por práctica docente.

#### 2.2. Multidimensionalidad (Esquema en Estrella y Cubos OLAP)
El análisis histórico se estructura mediante un modelo dimensional (*Star Schema*) en PostgreSQL que permite operaciones OLAP (Slice, Dice, Drill-down, Roll-up):
* **Tabla de Hechos Central (`Fact_Eventos_Laboratorio`):**
  - Métricas numéricas: `duracion_minutos`, `nivel_confianza_ia_pct`, `alerta_intrusion_bin`, `evento_sabotaje_bin`, `cantidad_consumida`, `costo_merma_estimado`.
* **Tablas de Dimensiones:**
  - `Dim_Tiempo:` fecha_completa, año, semestre_academico, mes, dia_semana, hora, turno (matutino/vespertino).
  - `Dim_Usuario:` id_usuario, matricula, nombre, rol (Alumno, Docente, Laboratorista, Investigador), semestre_cursado, estado_acreditacion.
  - `Dim_Espacio_Zona:` id_zona, nombre_zona, codigo_color (Verde_Teoria, Amarillo_Suelos, Rojo_Microbiologia), id_aruco_ancla, nivel_riesgo.
  - `Dim_Insumo:` id_insumo, codigo_sku, nombre, categoria (Reactivo_Quimico, Instrumental_Digital, Vidrieria), unidad_medida, costo_unitario.
  - `Dim_Dispositivo:` id_camara, modelo, ubicacion_fisica, tipo_lente, protocolo_stream.

#### 2.3. Minería de Datos (Data Mining)
Extracción de patrones y conocimiento no evidente a partir de los datos históricos consolidados:
* **Detección de Anomalías:** Identificación de patrones atípicos de presencia en zonas críticas fuera de horarios lectivos o picos de movimiento sospechoso en anaqueles de reactivos controlados.
* **Reglas de Asociación y Secuencia:** Análisis de correlación entre tipos específicos de prácticas agronómicas (ej. fitopatología de suelos) y la tasa de desgaste acelerado o merma de instrumental de precisión.
* **Agrupamiento (Clustering):** Segmentación de perfiles de uso por grupos académicos para predecir saturación del laboratorio y optimizar calendarios de prácticas.

#### 2.4. Administración del Conocimiento (Knowledge Management)
Transformación sistemática de datos operativos en políticas institucionales mediante la **Matriz de Decisiones**:
* *Dato:* 12 eventos de cruce a Zona Roja sin acreditación en el mes.
* *Información:* Estudiantes de 4to semestre ingresan a la mesa de microbiología sin contar con la inducción de bioseguridad aprobada.
* *Conocimiento:* El protocolo de capacitación presencial previo al inicio del semestre está fallando en el control de acceso inicial.
* *Acción/Decisión Estratégica:* Automatizar el bloqueo de acceso en la app móvil para alumnos no certificados e instalar bloqueo electromagnético coordinado con la detección facial.

#### 2.5. Aplicaciones Analíticas
* **RStudio + Paquetes Especializados (`dplyr`, `tidyr`, `summarytools`):** Ejecución de scripts analíticos para limpieza de datos, transformaciones estadísticas, cálculo de varianzas operativas y preparación de datasets para auditoría de calidad bajo la norma ISO/IEC 17025:2017.
* **Modelado en Python (Pandas/Scikit-learn):** Pipelines ETL automatizados para procesar registros crudos de visión artificial y volcarlos a las tablas dimensionales.

#### 2.6. Sistemas de Reportes Ejecutivos
* **Microsoft Power BI Desktop:** Tableros multidimensionales interactivos que consumen el Data Warehouse y los Data Marts. Incluye indicadores clave de desempeño (KPIs):
  - *Índice de Infracción Perimetral (IIP)*.
  - *Porcentaje de Utilización de Instrumental Crítico*.
  - *Tasa de Merma de Reactivos por Práctica*.
  - *Aforo Promedio vs. Capacidad Nominal de Bioseguridad*.
* **Portal Web Administrativo:** Dashboards ejecutivos con reportes en tiempo real embebidos para la toma rápida de decisiones por parte de la jefatura de departamento.

---

### 3. Especificación del Stack Tecnológico Verificado
* **Backend:** Python con Flask / FastAPI, SQLAlchemy 2.x, psycopg2-binary, Flask-CORS.
* **Base de Datos:** PostgreSQL 18.x (`localhost:5432`, base de datos: `laboratorio_agronomia`).
* **Visión Artificial:** OpenCV (`cv2` con `opencv-contrib-python` para `cv2.aruco`).
  - Detección/Reconocimiento facial: OpenCV DNN/YuNet o Haar Cascades para inferencia nativa estable.
* **Frontend Web:** HTML5, CSS3, JavaScript moderno (Fetch API, WebSockets para stream y eventos).
* **Móvil:** Flutter SDK (Dart), arquitectura limpia con `http`/`dio` para API REST y servicio de notificaciones.
* **Analítica & BI:** R Base + RStudio Desktop (`dplyr`, `ggplot2`), Microsoft Power BI Desktop.
* **Hardware:** 2 cámaras IP TP-Link Tapo C200 vía streaming RTSP sobre red local.

### 3.1. Detección de Insumos e Instrumental por IA (YOLO)
* **Modelo Base:** `ultralytics.YOLO("yolov8n.pt")` (descarga automática liviana).
* **Clases Principales de Laboratorio:** `class 0` (personas/alumnos), `class 39` (frascos y botellas de reactivos), `class 41` (vasos y recipientes).
* **Instrumental de Precisión Crítico (pH-metros, balanzas):** Identificación fiduciaria directa mediante mini marcadores ArUco adheridos al equipo (IDs 40 y 41) para evitar falsos positivos y prescindir de entrenamiento pesado.
* **Lógica Espacial:** Intersección punto-polígono (`cv2.pointPolygonTest`) entre el centroide del objeto y la zona delimitada por el ArUco de la mesa.
---

### 4. Lógica de Visión Artificial, Colorimetría y Robustez Perimetral
* **Diccionario ArUco:** `cv2.aruco.DICT_4X4_50`.
* **Codificación de Zonas:**
  - *Verde_Teoria (IDs 1-10):* Libre tránsito y trabajo teórico.
  - *Amarilla_Suelos (IDs 11-20):* Área técnica de análisis de suelos y pH (Requiere rol de agronomía activo).
  - *Roja_Microbiologia (IDs 21-30):* Área de riesgo biológico y reactivos tóxicos (Acceso estrictamente restringido).
* **Mecanismos de Protección contra Sabotaje y Oclusión:**
  1. *Heartbeat de Marcador:* Si la cámara orientada hacia la zona deja de detectar el marcador ArUco por más de $N$ cuadros (ej. 3 segundos), detona `Alerta_Sabotaje = 1`.
  2. *Caché de Coordenadas ROI (Inercia Espacial):* El polígono virtual de la zona permanece activo en memoria durante 10 minutos aunque la estampa física sea tapada o removida. Cualquier intrusión sobre esa área virtual persistente se registra y alerta de inmediato.
  3. *Trazabilidad Cruzada:* La identidad de la persona capturada por la Cámara 1 (acceso) se asocia al evento si se detecta movimiento frente al marcador en el momento de la pérdida de señal.

### 4.1. Conexión y Adquisición de Video (TP-Link Tapo C200 y Webcam)
* **Protocolo de Red:** RTSP sobre TCP/UDP (Puerto estándar 554).
* **Estructura de URL RTSP Tapo:**
  - Stream 1 (1080p): `rtsp://<usuario_camara>:<password>@<ip_camara>:554/stream1`
  - Stream 2 (360p - bajo consumo): `rtsp://<usuario_camara>:<password>@<ip_camara>:554/stream2`
* **Manejo de Fallback (Desarrollo Local):**
  - Si la variable `RTSP_URL_CAM1` o `RTSP_URL_CAM2` está vacía o no responde, el motor debe conmutar automáticamente a `cv2.VideoCapture(0)` (webcam local) para pruebas inmediatas en laboratorio/laptop sin depender del router.
* **Optimización de Latencia en OpenCV:**
  - Usar backend `cv2.CAP_FFMPEG`.
  - Establecer buffer mínimo: `cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)`.
  - Implementar lectura en hilo independiente (`ThreadedCamera`) que descarte cuadros viejos para garantizar inferencia en tiempo real a 30 FPS.
  ### 4.2. Módulo de Inventario Crítico y Trazabilidad de Caducidades
* **Gestión de Lotes:** Cada insumo químico/biológico registra número de lote y fecha límite de caducidad.
* **Regla de Negocio (Semaforización de Reactivos):**
  - Vigente: > 60 días restantes.
  - Alerta Preventiva: <= 60 días restantes.
  - Caducado: Fecha actual > fecha_caducidad (Estado automático: `CADUCADO`, bloquea despacho).
* **Conexión con BI:** El Data Mart de Inventario analiza la tasa de merma por insumos caducados sin utilizar vs. insumos consumidos por práctica.
---

### 5. Estructura Completa del Repositorio de Código
```text
proyecto_agronomia_e9/
├── backend/
│   ├── app.py                 # Punto de entrada de la API Flask
│   ├── config.py              # Variables de configuración y cadenas de conexión a PostgreSQL
│   ├── database.py            # Sesión de SQLAlchemy y engine
│   ├── models/
│   │   ├── oltp_models.py     # Modelos de tablas operacionales
│   │   └── dw_models.py       # Modelos del Data Warehouse y Data Marts
│   └── routes/
│       ├── auth_routes.py     # Login y emisión de tokens
│       ├── camera_routes.py   # Registro y streaming de cámaras
│       ├── insumos_routes.py  # CRUD y movimientos de inventario
│       └── alertas_routes.py  # Notificaciones e incidentes de seguridad
├── vision/
│   ├── rtsp_stream.py         # Adquisición multi-hilo de flujos RTSP
│   ├── aruco_zones.py         # Detección ArUco, polígonos y protección contra sabotaje
│   └── face_detector.py       # Detección facial y control de aforo en puerta
├── mobile_flutter/            # Proyecto móvil en Dart
│   ├── lib/
│   │   ├── models/            # DTOs y serialización JSON
│   │   ├── services/          # Cliente HTTP API y notificaciones
│   │   ├── screens/           # Vistas (Alertas, Escáner Insumos, Aforo)
│   │   └── main.dart          # Entrypoint de Flutter
├── data_warehouse/
│   ├── schema_oltp.sql        # DDL completo de base de datos transaccional
│   ├── schema_star.sql        # DDL del Data Warehouse y Data Marts
│   ├── etl_pipeline.py        # Proceso ETL Python para consolidar datos crudos
│   └── analytics_bi.R         # Scripts de análisis con dplyr y visualizaciones ggplot2
├── docs/                      # Documentación académica, matrices y manuales
└── PROJECT_CONTEXT.md         # Especificación técnica maestra del sistema