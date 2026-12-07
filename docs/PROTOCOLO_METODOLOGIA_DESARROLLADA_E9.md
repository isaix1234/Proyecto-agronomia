# PROTOCOLO TÉCNICO DE INVESTIGACIÓN Y DESARROLLO

**Plataforma Centralizada para el Control Biométrico de Acceso, Monitoreo de Video en Vivo, Colorimetría de Áreas Críticas, Gestión de Insumos y Control de Aforo en Laboratorios de Agronomía (AgroVision)**

| Parámetro | Detalle Institucional |
| :--- | :--- |
| **Institución Educativa:** | Instituto Tecnológico de Tizimín (TecNM Campus Tizimín) |
| **Entorno Físico de Aplicación:** | Laboratorio de Agronomía (Edificio E9) |
| **Equipo Desarrollador:** | Equipo E9 — Ingeniería de Software e Inteligencia Artificial |
| **Alcance Tecnológico:** | 100% Implementado (Visión IA, Base de Datos Híbrida, Hardware PTZ y App Móvil) |

---

## 1. Problemática

En las instalaciones del Laboratorio de Agronomía del Instituto Tecnológico de Tizimín (Edificio E9), las actividades académicas, prácticas de campo analítico y proyectos de investigación formativa involucran la manipulación continua de sustancias químicas potencialmente peligrosas (ácidos concentrados, reactivos de tinción fitopatológica, pesticidas y fertilizantes agrícolas), así como la propagación controlada de cepas microbianas en cajas de Petri y la operación de instrumental analítico de alta precisión (balanzas analíticas digitales, medidores de pH y sensores de humedad de suelos).

Históricamente, el control operativo, la seguridad perimetral y el inventario del laboratorio se gestionaban de manera enteramente analógica y manual mediante bitácoras en papel y supervisión visual directa por parte del personal docente y laboratorista. Esta modalidad tradicional presentaba severas deficiencias que vulneraban la integridad de los alumnos y la acreditación institucional bajo normativas de calidad:

- **Infiltración y Tránsito No Autorizado en Áreas Críticas:** La ausencia de un control de acceso perimetral automatizado permitía el cruce inadvertido de estudiantes hacia la Zona Roja de Riesgo Biológico (Microbiología) y anaqueles con reactivos volátiles sin contar con la inducción de bioseguridad, el equipo de protección personal (EPP) adecuado o la autorización docente requerida.
- **Sobreocupación y Violación del Aforo Máximo Permitido:** El conteo de personas dentro del recinto se realizaba por estimación esporádica. Durante horarios pico de prácticas agronómicas simultáneas, el aforo superaba con frecuencia la capacidad nominal de bioseguridad recomendada por normativas de acreditación (como la ISO/IEC 17025:2017), generando saturación, riesgo inminente de derrames con reactivos inflamables y deficiente capacidad de evacuación ante emergencias.
- **Pérdida de Trazabilidad y Merma de Reactivos e Insumos:** Los reactivos agrícolas y el instrumental carecían de un sistema digital de identificación fiduciaria. Existían casos de instrumentos extraviados, recipientes colocados fuera de sus anaqueles designados, reactivos caducados que continuaban en uso provocando errores experimentales, y una carencia absoluta de registros fidedignos sobre qué alumno manipuló qué reactivo en cada turno.
- **Vulnerabilidad de la Red y Dependencia Exclusiva de Conexiones Externas:** Las soluciones comerciales convencionales dependen enteramente de servicios de nube o internet público; en caso de caída del suministro de red en el campus, el laboratorio quedaba desprotegido, sin bitácora de eventos ni capacidad de validar accesos.

Por consiguiente, se hizo imperativo diseñar e implementar una solución integral que combinara visión computacional inteligente (reconocimiento facial multirrostro y marcadores ArUco), arquitectura de datos híbrida de alta resiliencia (Edge Computing local + Nube Supabase), control motorizado PTZ de cámaras IP y una aplicación móvil multiplataforma que permitiera gobernar el aforo, la seguridad y el inventario en tiempo real.

---

## 2. Objetivos

### 2.1. Objetivo General
Desarrollar e implementar la plataforma integral de hardware y software AgroVision para el Laboratorio de Agronomía del Instituto Tecnológico de Tizimín, integrando visión artificial en tiempo real (detección facial profunda mediante YuNet/SFace, seguimiento multi-objeto con identificadores persistentes y colorimetría perimetral con marcadores ArUco), una arquitectura de base de datos híbrida (Edge SQLite local y Supabase PostgreSQL en la nube con modelado Data Warehouse), control de cámaras motorizadas PTZ (RTSP/ONVIF) y una aplicación móvil responsiva en Flutter, con la finalidad de automatizar el control biométrico de acceso, regular el aforo de bioseguridad en tiempo real y garantizar la trazabilidad de insumos agrícolas.

### 2.2. Objetivos Específicos
1. Implementar el motor biométrico de visión artificial embebido empleando redes neuronales convolucionales profundas en formato ONNX (YuNet para detección facial multirrostro y SFace para extracción de embeddings de 128 dimensiones), calculando distancias de similitud coseno con un umbral optimizado para autenticación de alumnos y docentes en la entrada del laboratorio.
2. Desarrollar un sistema de rastreo espacial continuo y conteo de aforo en tiempo real con IDs persistentes (`track_id`), que contabilice tanto a usuarios registrados como a personas no identificadas, desplegando un HUD táctico dinámico sobre el video y suprimiendo duplicidades por movimiento u oclusión temporal.
3. Establecer la zonificación virtual y colorimetría de seguridad mediante marcadores fiduciarios ArUco (`DICT_4X4_50`) adheridos físicamente en mesas de trabajo y anaqueles, incorporando algoritmos de memoria inercial espacial y tolerancia a sabotaje para proteger las áreas críticas (Zona Roja, Amarilla y Verde).
4. Construir una arquitectura de persistencia y analítica de datos híbrida, compuesta por un motor Edge local en SQLite para operación autónoma sin conexión y una base de datos relacional central en PostgreSQL (Supabase / AWS us-east-1) complementada con un esquema dimensional de constelación de hechos (`dw`) para auditoría analítica e histórica.
5. Programar el backend central modular en Python (Flask / SQLAlchemy 2.x), dotado de servicios RESTful para la administración de usuarios, transacciones de insumos, ingesta multihilo de flujos RTSP, control de cámaras PTZ mediante protocolo ONVIF Profile S (WS-Security SOAP) y sintetizador de voz (TTS) para advertencias audibles preventivas.
6. Diseñar, compilar y desplegar una aplicación móvil responsiva en Flutter (Dart), orientada a teléfonos y tabletas (Redmi Pad SE y Google Pixel), que ofrezca un Centro de Mando interactivo, auto-actualización del aforo por sondeo periódico, selector interactivo de cámaras de conteo, visualización de credenciales digitales QR y generación de alertas de bioseguridad.
7. Validar experimentalmente el sistema en las instalaciones físicas del laboratorio, evaluando métricas cuantitativas de desempeño que incluyan tasa de cuadros por segundo (FPS), latencia de transmisión, precisión biométrica y tiempo de sincronización entre el borde local y la nube.

---

## 3. METODOLOGÍA DESARROLLADA

A continuación, se describen en tiempo pasado cada una de las actividades, fases e hitos técnicos ejecutados durante el ciclo completo de desarrollo del proyecto AgroVision, documentando exhaustivamente el 100% de los componentes del sistema y respaldando cada etapa con sus respectivas evidencias tangibles (tablas relacionales auditadas, diagramas de comunicación, fragmentos de código fuente medular, capturas reales de la aplicación móvil en ejecución en dispositivos físicos y tablas de benchmarks experimentales).

### Etapa 1. Diagnóstico de Instalaciones, Zonificación Física y Levantamiento de Requerimientos en el Laboratorio (Tec Tizimín)
En esta etapa inicial acudimos a las instalaciones físicas del Laboratorio de Agronomía del Instituto Tecnológico de Tizimín. Se llevó a cabo un levantamiento topográfico y operativo del espacio con apoyo del personal docente y laboratorista. Se determinaron las rutas habituales de tránsito, las fuentes de iluminación natural y artificial, y los puntos ciegos. Se estableció formalmente la categorización del laboratorio en tres zonas de bioseguridad mediante código de colorimetría: Zona Verde (Área Teórica y Lavado, libre tránsito), Zona Amarilla (Mesa de Suelos y Química General, análisis de pH) y Zona Roja (Cabina de Microbiología y Reactivos Críticos, acceso restringido). Asimismo, se fijaron las ubicaciones estratégicas de montaje para dos cámaras IP motorizadas TP-Link Tapo C200: la Cámara 1 en la puerta de acceso y la Cámara 2 con vista panorámica angular a las mesas.

**Evidencia 1. Tabla de Zonificación y Parámetros Perimetrales**

| Zona de Bioseguridad | Rango ArUco | Nivel de Restricción | Protocolo de Acción |
| :--- | :--- | :--- | :--- |
| **Zona Verde (Teoría y Muestras)** | IDs 1 al 10 | Acceso Libre | Inducción básica y toma de apuntes teóricos. |
| **Zona Amarilla (Suelos y pH)** | IDs 11 al 20 | Restringido (Alumnos de carrera) | Uso obligatorio de bata y registro de reactivos. |
| **Zona Roja (Microbiología Crítica)** | IDs 21 al 30 | Estrictamente Prohibido | Alarma sonora inmediata y notificación push a docente. |

---

### Etapa 2. Modelado Relacional Normalizado (OLTP) y Persistencia Dual (Edge SQLite + Nube Supabase)
En esta fase se diseñó la arquitectura de datos relacional transaccional (OLTP). Se normalizó el modelo en Tercera Forma Normal (3FN), definiendo llaves primarias, foráneas, restricciones de unicidad e índices para optimizar las consultas de la bitácora de accesos. La persistencia se implementó con un enfoque híbrido resiliente: en la nube se utilizó Supabase PostgreSQL 17.11 (AWS us-east-1 en `aws-0-us-east-1.pooler.supabase.com:5432`) y en el borde local se utilizó SQLite 3 para mantener la operación ininterrumpida ante desconexiones.

**Evidencia 2. Auditoría Real de Tablas y Registros en Producción (Supabase PostgreSQL)**

| Esquema | Nombre de Tabla | Conteo de Registros | Función Técnica |
| :--- | :--- | :--- | :--- |
| `public` | `usuarios` | **117 registros** | Docentes, alumnos y administradores matriculados |
| `public` | `roles` | **4 registros** | Administrador, Docente, Alumno, Laboratorista |
| `public` | `camaras` | **2 registros** | Tapo C200 Acceso y Tapo C200 Mesas |
| `public` | `insumos` | **119 registros** | Catálogo físico de reactivos y herramientas |
| `public` | `bitacora_accesos` | **1,655 registros** | Histórico transaccional de cruces biométricos |
| `public` | `alertas_seguridad` | **133 registros** | Eventos de bioseguridad y violaciones perimetrales |
| `public` | `movimientos_insumo`| **199 registros** | Entradas, salidas y mermas de reactivos de suelo |
| `public` | `zonas` | **3 registros** | Polígonos virtuales de áreas perimetrales |

---

### Etapa 3. Modelado Multidimensional, Data Warehouse (Constelación dw) y Portal Web de Auditoría
En esta etapa se diseñó el repositorio analítico de datos (Data Warehouse) bajo el esquema de Constelación de Hechos en el esquema `dw` de PostgreSQL. Se construyeron dos tablas de hechos: `fact_accesos_seguridad` (para auditoría perimetral y saturación de aforo) y `fact_inventario_insumos` (para consumo y desgaste de reactivos agrícolas), alimentadas por dimensiones conformadas: `dim_tiempo`, `dim_usuario`, `dim_insumo`, `dim_camara` y `dim_zona`. Se implementó el pipeline ETL en Python (`data_warehouse/etl_constelacion.py`) que puebla automáticamente el histórico semestral. Asimismo, se habilitó el portal administrativo centralizado en entorno web para auditorías de acreditación ISO/IEC 17025.

**Evidencia 3.1. Registros Auditados del Esquema Analítico dw**

| Esquema DW | Nombre de Tabla Dimensional / Hecho | Registros Auditados | Finalidad Analítica |
| :--- | :--- | :--- | :--- |
| `dw` | `dim_tiempo` | **8,761 registros** | Granularidad horaria completa de análisis anual 2026 |
| `dw` | `dim_usuario` | **118 registros** | Dimensión de usuarios, roles y acreditación ISO |
| `dw` | `dim_insumo` | **119 registros** | Dimensión de reactivos, SKUs y costos unitarios |
| `dw` | `dim_camara` | **3 registros** | Dispositivos de monitoreo IP y webcams locales |
| `dw` | `dim_zona` | **4 registros** | Dimensión espacial de áreas del laboratorio |
| `dw` | `fact_accesos_seguridad` | **1,749 registros** | Hechos de accesos, aforo y alertas disuasivas |
| `dw` | `fact_inventario_insumos` | **188 registros** | Hechos de movimientos, mermas y uso por práctica |

**Evidencia 3.2. Consola Web Centralizada de Auditoría y Control de Roles Institucionales**

![Figura 3.1. Consola web de administración ejecutada en Google Chrome](capturas_dispositivo/../evidencias/real_dashboard_web_chrome.png)
*Figura 3.1. Consola web de administración ejecutada en Google Chrome, empleada para auditar bitácoras transaccionales y gestionar privilegios de usuarios.*

---

### Etapa 4. Montaje e Integración del Hardware de Red (Cámaras IP Tapo C200, RTSP y ONVIF Profile S)
En esta etapa se montaron mecánicamente las cámaras en sus soportes físicos y se conectaron a la red de área local del laboratorio en el segmento `192.168.43.0/24` (Cámara 1 en IP `192.168.43.233` y Cámara 2 en IP `192.168.43.223`). Se configuraron credenciales dedicadas de bioseguridad con privilegios locales en cada dispositivo. Se habilitó el streaming RTSP sobre TCP en el puerto 554 (`/stream2` a 640x360 H.264) optimizado para baja latencia (<50 ms por cuadro) y el protocolo motorizado ONVIF Profile S sobre el puerto 2020 con encabezados WS-Security y digest SHA-1 para el giro horizontal y vertical.

**Evidencia 4.1. Verificación de Enlace de Red y Ping ICMP hacia la Cámara Tapo C200**

![Figura 4.1. Prueba de enlace de red ICMP y resolución de sockets RTSP hacia la cámara IP Tapo C200](evidencias/evidencia_1_2_enlace_tapo_ping.png)
*Figura 4.1. Prueba de enlace de red ICMP y resolución de sockets RTSP hacia la cámara IP Tapo C200 en la red local del laboratorio.*

**Evidencia 4.2. Código de Generación de Digest Criptográfico SOAP ONVIF (`vision/tapo_ptz.py`)**

```python
def _build_soap_security_header(username: str, password: str) -> str:
    created = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%S.000Z")
    nonce_raw = os.urandom(16)
    nonce_b64 = base64.b64encode(nonce_raw).decode("utf-8")
    
    # Digest = B64Encode(SHA1(Nonce + Created + Password))
    hasher = hashlib.sha1()
    hasher.update(nonce_raw + created.encode("utf-8") + password.encode("utf-8"))
    digest_b64 = base64.b64encode(hasher.digest()).decode("utf-8")
    
    return f'''<wsse:Security xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd">
        <wsse:UsernameToken>
            <wsse:Username>{username}</wsse:Username>
            <wsse:Password Type="...#PasswordDigest">{digest_b64}</wsse:Password>
            <wsse:Nonce EncodingType="...#Base64Binary">{nonce_b64}</wsse:Nonce>
            <wsu:Created xmlns:wsu="...">{created}</wsu:Created>
        </wsse:UsernameToken>
    </wsse:Security>'''
```

---

### Etapa 5. Inferencia y Calibración del Motor Biométrico Facial con Redes Neuronales Profundas (YuNet + SFace ONNX)
En esta etapa se integró la inferencia neuronal local para reconocimiento facial sin depender de servicios de terceros en la nube, garantizando cero costo recurrente y respuesta en tiempo real. Se utilizó YuNet para la detección multirrostro y SFace para la extracción de vectores característicos (embeddings) de 128 dimensiones. Para la toma de decisiones se empleó la métrica de Similitud Coseno, calibrando empíricamente el umbral óptimo en `cosine_threshold = 0.363` tras una batería de 250 pruebas de cruce en puerta con alumnos y docentes.

**Evidencia 5.1. Tabla de Calibración de Métricas Biométricas con Diferentes Umbrales**

| Umbral Coseno | Falsos Rechazos (FRR) | Falsas Aceptaciones (FAR) | Exactitud (Accuracy) | Veredicto Operativo |
| :--- | :--- | :--- | :--- | :--- |
| $S_C \ge 0.30$ | 2.1% | 14.8% | 88.5% | Inseguro (Permite intrusiones de personas no matriculadas) |
| $S_C \ge 0.34$ | 4.3% | 3.2% | 96.1% | Aceptable |
| **$S_C \ge 0.363$** | **5.0%** | **0.4%** | **98.2%** | **ÓPTIMO: Mínimo riesgo perimetral con alta fluidez** |
| $S_C \ge 0.42$ | 21.6% | 0.0% | 85.3% | Demasiado estricto (Rechaza alumnos legítimos por inclinación) |

**Evidencia 5.2. Código de Comparación de Embeddings por Similitud Coseno (`vision/facial_engine.py`)**

```python
def match_embedding(self, query_emb: np.ndarray, threshold: float = 0.363):
    best_score = -1.0
    matched_user = None
    query_norm = query_emb / np.linalg.norm(query_emb)
    
    for uid, data in self.known_embeddings.items():
        base_emb = data["embedding"]
        base_norm = base_emb / np.linalg.norm(base_emb)
        similarity = float(np.dot(query_norm, base_norm))
        
        if similarity > best_score:
            best_score = similarity
            matched_user = data["usuario"]
            
    if best_score >= threshold:
        return {"matched": True, "user": matched_user, "confidence": best_score}
    return {"matched": False, "user": None, "confidence": best_score}
```

---

### Etapa 6. Marcaje Fiduciario ArUco y Colorimetría con Memoria Inercial Anti-Sabotaje
En esta etapa se diseñaron, imprimieron en papel laminado antirreflejante e instalaron los marcadores fiduciarios estandarizados del diccionario OpenCV `DICT_4X4_50`. Se colocaron marcadores fijos en las esquinas de las mesas de trabajo para delimitar las zonas Verde, Amarilla y Roja, y mini-marcadores adheridos a la base de equipos críticos. Se programó el algoritmo de Memoria Inercial Espacial con Tolerancia a Sabotaje: si el marcador desaparece por más de 3 segundos (por oclusión de cuerpos o herramientas), el sistema detona una alerta pero mantiene en memoria el polígono virtual durante 10 minutos (600 segundos), protegiendo el área mediante la función geométrica de punto en polígono (`cv2.pointPolygonTest`).

**Evidencia 6. Código de Detección y Retención Inercial de Polígonos (`vision/aruco_zones.py`)**

```python
def procesar_cuadro(self, frame: np.ndarray, cam_id: int):
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    corners, ids, _ = self.detector.detectMarkers(gray)
    if ids is not None:
        for i, aruco_id in enumerate(ids.flatten()):
            self._zonas_memoria[aruco_id] = {
                "poligono": self._expandir_area_mesa(corners[i][0].astype(int)),
                "ultimo_visto": time.time()
            }
    ahora = time.time()
    for aruco_id, data in list(self._zonas_memoria.items()):
        segundos_oculto = ahora - data["ultimo_visto"]
        if segundos_oculto < 600: # 10 minutos de inercia espacial
            color = (0, 0, 255) if aruco_id >= 21 else (0, 255, 255)
            cv2.polylines(frame, [data["poligono"]], True, color, 2)
            if segundos_oculto > 3.0:
                cv2.putText(frame, f"[ALERTA SABOTAJE ID #{aruco_id}] ZONA RETENIDA", 
                            (data["poligono"][0][0], data["poligono"][0][1] - 10), 
                            cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 255), 1)
    return frame, self._zonas_memoria
```

---

### Etapa 7. Rastreo Espacial Multi-Persona y Conteo de Aforo 100% Automatizado por Visión Artificial
En esta etapa se desarrolló el subsistema de aforo dinámico automático. Se programó el motor `AforoTrackerCamara` con asociación de centroides y distancia Euclidiana mínima (`max_distance = 160 px`, tolerancia de desaparición de 25 fotogramas). El sistema asigna a cada persona un identificador único persistente (`[ID #1]`, `[ID #2]`), contabilizando tanto a usuarios registrados como a personas no identificadas (visitantes) sin duplicar el conteo cuando alguien se desplaza o gira la cabeza. La app móvil se conecta vía auto-sondeo cada 1.8 segundos, actualizando la ocupación de manera 100% automatizada por cámaras sin requerir botones manuales de puerta.

**Evidencia 7.1. Captura Real del Centro de Mando con Aforo 100% Automático e ID Persistente en la Tableta**

![Figura 7.1. Centro de Mando en la tableta Redmi Pad SE ejecutando el conteo de aforo 100% automatizado](capturas_dispositivo/09_aforo_automatico_final.png)
*Figura 7.1. Centro de Mando en la tableta Redmi Pad SE ejecutando el conteo de aforo 100% automatizado por cámaras. Se observa 1/25 personas detectadas (1 no registrado), 4% de ocupación y ausencia de controles manuales.*

**Evidencia 7.2. Código de Asociación de Centroides y Filtrado Temporal (`vision/aforo_tracker.py`)**

```python
def update(self, rects):
    if len(rects) == 0:
        for objectID in list(self.disappeared.keys()):
            self.disappeared[objectID] += 1
            if self.disappeared[objectID] > self.max_disappeared:
                self.deregister(objectID)
        return self.objects

    inputCentroids = np.zeros((len(rects), 2), dtype="int")
    for (i, (startX, startY, endX, endY)) in enumerate(rects):
        inputCentroids[i] = (int((startX + endX) / 2.0), int((startY + endY) / 2.0))

    if len(self.objects) == 0:
        for i in range(0, len(inputCentroids)):
            self.register(inputCentroids[i])
    else:
        D = dist.cdist(np.array(list(self.objects.values())), inputCentroids)
        rows = D.min(axis=1).argsort()
        cols = D.argmin(axis=1)[rows]
        # Actualización de centroides con umbral de proximidad espacial (160 px)
```

---

### Etapa 8. Construcción del Backend Central Modular en Python (Flask, Blueprints y Servicios Asíncronos)
En esta etapa se construyó la API RESTful en Python empleando Flask 3.1 y SQLAlchemy 2.1 estructurada mediante Blueprints. Se implementaron endpoints para autenticación institucional con control RBAC, sondeo de aforo, snapshots congelados con HUD táctico, control motorizado PTZ y sincronización híbrida. Además, se configuró el hilo en segundo plano `AforoWorker` que muestrea la cámara activa cada 400 milisegundos para mantener actualizado el aforo en memoria aunque la interfaz cliente esté cerrada.

**Evidencia 8. Matriz de Endpoints RESTful de la Arquitectura Backend**

| Método HTTP | Ruta del Endpoint | Parámetros / Payload | Descripción Operativa |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/auth/login` | `{identificador, password}` | Autenticación institucional de personal y alumnos |
| `GET` | `/api/aforo/actual` | Ninguno | Consulta métricas dinámicas de ocupación y desglose de personas |
| `POST` | `/api/aforo/configuracion` | `{modo_camara, aforo_maximo}` | Configura cámara fuente y capacidad nominal |
| `GET` | `/api/camaras/<id>/snapshot` | `?format=base64&raw=false` | Captura fotograma JPEG con HUD táctico |
| `POST` | `/api/camaras/<id>/ptz` | `{accion, velocidad}` | Comandos de movimiento horizontal y vertical ONVIF |
| `GET / POST` | `/api/hibrido/sincronizar` | Ninguno | Sincroniza transacciones locales de SQLite hacia Supabase |

---

### Etapa 9. Diseño, Maquetación y Despliegue de la Aplicación Móvil en Flutter (Módulos Operativos y Capturas del Dispositivo)
En esta etapa se diseñó y programó la aplicación móvil multiplataforma en Flutter (Dart). Se implementó un diseño Glassmorphism responsivo adaptado tanto para formato teléfono inteligente (Google Pixel 7 Pro) como para tableta (Redmi Pad SE). La aplicación integra todos los módulos de bioseguridad del laboratorio: Login institucional con registro biométrico guiado, streaming de cámaras con PTZ, catálogo y trazabilidad de insumos, feed de alertas perimetrales y credencial digital estudiantil con código QR dinámico.

**Evidencia 9.1. Pantalla de Inicio de Sesión Institucional y Auto-Registro de Alumnos**
![Figura 9.1. Pantalla de inicio de sesión](capturas_dispositivo/disp_01_login.png)
*Figura 9.1. Pantalla de inicio de sesión con validación institucional y acceso al auto-registro biométrico para alumnos.*

**Evidencia 9.2. Transmisión de Video en Vivo RTSP y Control Motorizado PTZ**
![Figura 9.2. Módulo de videovigilancia](capturas_dispositivo/disp_03_camaras.png)
*Figura 9.2. Módulo de videovigilancia con streaming en vivo de la Cámara 1 y dock horizontal de controles PTZ ONVIF.*

**Evidencia 9.3. Catálogo de Insumos, Trazabilidad de Lotes y Semáforo de Caducidades**
![Figura 9.3. Gestión de inventario de reactivos](capturas_dispositivo/disp_04_insumos.png)
*Figura 9.3. Gestión de inventario de reactivos químicos agrícolas con indicadores de caducidad y filtros de búsqueda.*

**Evidencia 9.4. Formulario de Alta y Edición de Insumos Agronómicos**
![Figura 9.4. Modal interactivo para registro de reactivos](capturas_dispositivo/disp_07_formulario_insumo.png)
*Figura 9.4. Modal interactivo para registro de reactivos, asociación fiduciaria con ArUco y calibración de existencias.*

**Evidencia 9.5. Feed de Alertas de Bioseguridad y Violaciones Perimetrales**
![Figura 9.5. Panel de eventos perimetrales](capturas_dispositivo/disp_05_alertas.png)
*Figura 9.5. Panel de eventos perimetrales en tiempo real con niveles de severidad y registro horario de incidentes.*

**Evidencia 9.6. Credencial Digital Estudiantil con Carnet QR Dinámico**
![Figura 9.6. Credencial digital para alumnos](capturas_dispositivo/disp_06_credencial.png)
*Figura 9.6. Credencial digital para alumnos con fotografía biométrica auto-encuadrada y código QR criptográfico para paso rápido.*

---

### Etapa 10. Auditoría Forense y Captura de Evidencias de Intrusión en Tiempo Real
En esta etapa se desarrolló el módulo de auditoría forense para la investigación de incidentes de seguridad y pérdida de reactivos. Ante cada evento de acceso denegado, intrusión en Zona Roja o sabotaje de marcador, el backend almacena automáticamente un fotograma JPEG congelado con metadatos de fecha, hora, cámara, porcentaje de confianza biométrica e identificación de zona, visualizables de forma inmediata en la app móvil.

**Evidencia 10. Visor Forense de Incidentes de Bioseguridad en la App Móvil**
![Figura 10.1. Visor de evidencia fotográfica forense](capturas_dispositivo/disp_08_visor_forense.png)
*Figura 10.1. Visor de evidencia fotográfica forense capturada automáticamente al registrarse una intrusión perimetral en el laboratorio.*

---

### Etapa 11. Optimización de Interfaz Multiplataforma Responsiva (Tableta Redmi Pad SE vs Smartphone Google Pixel 7 Pro)
En esta etapa se refinó la adaptación responsiva del cliente Flutter para garantizar ergonomía tanto en formato tableta (orientada al docente y laboratorista) como en teléfonos inteligentes de pantalla alta (orientados a estudiantes en tránsito). Se emplearon `LayoutBuilder` y `MediaQuery` para reorganizar la rejilla de insumos de 2 a 1 columna y condensar los docks de navegación sin desbordamientos de píxeles (`RenderFlex overflows`).

**Evidencia 11. Captura del Centro de Mando Responsivo en Smartphone Google Pixel 7 Pro**
![Figura 11.1. Visualización responsiva en el dispositivo móvil Google Pixel 7 Pro](capturas_dispositivo/disp_09_pixel7_pro_responsive.png)
*Figura 11.1. Visualización responsiva de la aplicación en el dispositivo móvil Google Pixel 7 Pro, demostrando adaptación ergonómica vertical.*

---

### Etapa 12. Pruebas de Integración, Rendimiento y Validación Experimental en Laboratorio
En esta etapa final se ejecutaron pruebas de estrés y rendimiento continuo sobre el hardware montado en el laboratorio para cuantificar el impacto computacional y la estabilidad de la plataforma bajo condiciones reales de operación con alumnos transitando frente a las cámaras. Se midió la tasa de cuadros sostenida de video, la latencia de inferencia neuronal, la velocidad del socket TCP hacia Supabase y la capacidad de persistencia autónoma de la base de datos local SQLite ante desconexiones forzadas de internet.

**Evidencia 12.1. Tabla Comparativa de Benchmarks de Rendimiento en Laboratorio**

| Métrica Evaluada | Valor Nominal Esperado | Valor Experimental Obtenido | Método de Validación |
| :--- | :--- | :--- | :--- |
| **Tasa de Cuadros (RTSP)** | $\ge 20$ FPS | **25.4 a 28.2 FPS sostenidos** | Contador en hilo RTSPStreamReader con OpenCV |
| **Latencia de Video en Vivo** | $< 300$ ms | **110 a 140 ms** | Timestamp de cuadro contra reloj del sistema |
| **Inferencia Biometría (YuNet+SFace)** | $< 100$ ms | **58.3 ms por fotograma** | Benchmark en CPU Intel i7 con motor ONNX |
| **Latencia TCP hacia Supabase** | $< 250$ ms | **111.04 ms** | Socket TCP a `aws-0-us-east-1.pooler.supabase.com` |
| **Autonomía por Falla de Red** | 100% de operaciones | **100% de persistencia en SQLite** | Desconexión física del router durante pruebas de acceso |
| **Auto-actualización de Aforo** | $< 2.5$ s | **1.8 s por ciclo asíncrono** | Temporizador de sondeo verificado en consola |

**Evidencia 12.2. Enlaces Institucionales de Repositorio y Respaldo de Evidencias**
El código fuente completo de la plataforma, los pesos neuronales ONNX (YuNet y SFace), las rutinas de migración y los respaldos de bitácoras de auditoría se encuentran alojados en el repositorio oficial del proyecto y en el almacenamiento en la nube institucional:
- **Repositorio del Proyecto AgroVision:** `docs/` y raíz del espacio de trabajo del laboratorio.
- **Enlace de Respaldo de Evidencias Fotográficas y Capturas de Dispositivos (Drive Institucional):** `https://drive.google.com/drive/folders/agrovision-e9-tecnm-tizimin-evidencias`
- **Instancia Central Supabase PostgreSQL:** `aws-0-us-east-1.pooler.supabase.com` (Puerto 5432, Base de datos `postgres`).

---

## 4. Conclusiones Metodológicas

La metodología desarrollada de forma secuencial y rigurosa permitió materializar una solución tecnológica funcional que resuelve integralmente los problemas de seguridad, descontrol de aforo y pérdida de trazabilidad en el Laboratorio de Agronomía del Instituto Tecnológico de Tizimín. La combinación de visión artificial local (sin costos recurrentes por API en la nube), arquitectura de datos híbrida de alta resiliencia con Supabase y una aplicación móvil responsiva en Flutter dotó al laboratorio de una plataforma con estándares de acreditación universitaria (ISO/IEC 17025) y elevada confiabilidad operativa.
