# TECNOLÓGICO NACIONAL DE MÉXICO
## INSTITUTO TECNOLÓGICO DE TIZIMÍN
### DEPARTAMENTO DE SISTEMAS Y COMPUTACIÓN

**Asignatura:** Desarrollo de Aplicaciones para Dispositivos Móviles  
**Unidad 2:** Arquitecturas y entornos de desarrollo  
**Actividad 1:** Planeación del proyecto: Metodología ágil con enfoque SCRUM  
**Fecha de entrega:** Martes 6 de octubre de 2026, 12:00 pm  

---

# I. Portada

1. **Nombre del proyecto:**  
   **AgroVision E9 — Sistema Móvil de Bioseguridad, Trazabilidad de Insumos y Monitoreo Biométrico en Laboratorios de Agronomía**

2. **Integrantes del equipo y rol Scrum asignado:**
   - **Keeyli Ek Mas** — *Product Owner* / Desarrolladora
   - **Andrés Pech Dzul** — *Scrum Master* / Desarrollador
   - **Russell Méndez Lugo** — *Lead Developer* / Desarrollador
   *(Integrante colaborador adicional: Nefy Canché Puc — Developer)*

3. **Fecha de elaboración:**  
   05 de octubre de 2026

4. **Asignatura:**  
   Desarrollo de Aplicaciones para Dispositivos Móviles

5. **Nombre del docente:**  
   *[Nombre del Docente de la Asignatura]*

---

# II. Introducción

La aplicación móvil **AgroVision E9** es una solución digital desarrollada en Flutter para la gestión integral de bioseguridad, inventario crítico y aforo en laboratorios de agronomía, dirigida a laboratoristas, docentes investigadores y alumnos de la carrera. El proyecto resuelve la falta de trazabilidad en el uso de reactivos químicos y fitopatológicos de alto costo, el descontrol en fechas de caducidad que derivan en mermas económicas y experimentos fallidos, y la carencia de alertas inmediatas ante accesos indebidos a zonas de riesgo biológico (Zona Roja/Microbiología). Mediante la sincronización con un servidor central y cámaras de supervisión, la app móvil permite consultar aforo en tiempo real, portar una credencial digital fiduciaria, escanear reactivos con semaforización automática de vencimiento y recibir notificaciones de intrusión o sabotaje al instante.

*(Extensión: 8 líneas, cumpliendo el rango de 5 a 8 líneas).*

---

# III. Roles Scrum

A continuación se detalla la asignación de roles dentro del equipo de trabajo y sus responsabilidades esenciales para el ciclo de vida del proyecto móvil:

| N° | Nombre del integrante | Rol Scrum | Responsabilidades principales |
|:---:|:---|:---:|:---|
| **1** | **Keeyli Ek Mas** | **Product Owner** | • Define y prioriza los elementos del *Product Backlog* según las necesidades operativas del laboratorio agronómico.<br>• Valida los criterios de aceptación de cada historia de usuario antes de darlas por terminadas.<br>• Garantiza la alineación entre los requerimientos de bioseguridad/normativa y las pantallas de la app.<br>• Participa activamente en el diseño de interfaces y programación de vistas en Flutter. |
| **2** | **Andrés Pech Dzul** | **Scrum Master** | • Facilita las ceremonias Scrum (*Sprint Planning*, reuniones diarias, *Sprint Review* y Retrospectiva).<br>• Remueve impedimentos técnicos y de coordinación entre los integrantes del equipo.<br>• Monitorea el flujo de trabajo en el tablero virtual Kanban/Scrum y vela por el cumplimiento de los tiempos.<br>• Desarrolla módulos de integración cliente-servidor (servicios HTTP/REST) y autenticación. |
| **3** | **Russell Méndez Lugo** | **Developer (Lead)** | • Diseña la arquitectura móvil en Flutter (árbol de widgets, modelos DTO y consumo de APIs con Dart).<br>• Implementa la lógica de semaforización de caducidades, gestión de inventario y renderizado de credencial digital.<br>• Configura el servicio de notificaciones en tiempo real ante eventos de intrusión y sabotaje.<br>• Conduce las pruebas de integración en dispositivos físicos Android y emuladores. |

> **Nota Metodológica:** Aunque dentro del marco Scrum el *Product Owner* y el *Scrum Master* tienen funciones primordiales de gestión de requerimientos y facilitación del proceso, para los fines académicos y técnicos de este proyecto **todos los integrantes participan activamente como desarrolladores de software** en la construcción del código de la aplicación móvil y servicios auxiliares.

---

# IV. Product Backlog Inicial

El *Product Backlog* consolidado prioriza las necesidades de los usuarios del laboratorio agronómico (alumnos, docentes, laboratoristas y administradores) siguiendo el formato estándar de historias de usuario:

| ID | Historia de usuario | Prioridad | Criterios de aceptación | Complejidad | Responsable |
|:---:|:---|:---:|:---|:---:|:---:|
| **HU1** | **Como laboratorista o alumno**, quiero autenticarme con mis credenciales institucionales y visualizar mi credencial digital con código QR/ArUco, para validar mi identidad y nivel de acceso autorizado en las puertas del laboratorio. | **Alta** | • Validar usuario y contraseña contra el backend vía API REST.<br>• Almacenar token de sesión de forma segura.<br>• Mostrar en pantalla: nombre, matrícula, rol, foto/avatar y código fiduciario renderizado dinámicamente.<br>• Indicar badge de bioseguridad (Acreditado / No Acreditado). | **6/10** | Russell Méndez Lugo |
| **HU2** | **Como laboratorista en turno**, quiero visualizar un dashboard general con el aforo actual de personas y estado de las cámaras de monitoreo, para garantizar que no se supere la capacidad nominal de seguridad. | **Alta** | • Presentar indicador numérico de ocupación en tiempo real (personas presentes vs. aforo máximo).<br>• Mostrar tarjeta con estado de conexión de las cámaras IP (Online/Offline).<br>• Desplegar accesos directos al módulo de insumos, alertas y usuarios. | **5/10** | Keeyli Ek Mas |
| **HU3** | **Como laboratorista o docente**, quiero consultar el catálogo de insumos y reactivos agrícolas con filtros por categoría y búsqueda por código SKU, para conocer las existencias disponibles antes de iniciar una práctica. | **Alta** | • Listar insumos con nombre, código SKU, tipo (Reactivo, Instrumental, Vidriería) y cantidad disponible.<br>• Permitir búsqueda reactiva por texto o filtro por categoría.<br>• Incluir indicador de zona asignada (Verde, Amarilla, Roja). | **5/10** | Andrés Pech Dzul |
| **HU4** | **Como laboratorista**, quiero que la app semaforice automáticamente los reactivos químicos según su fecha de caducidad y número de lote, para evitar el uso accidental de sustancias vencidas en los análisis de suelo y fitopatología. | **Alta** | • Etiquetar en verde reactivos con vigencia > 60 días.<br>• Etiquetar en amarillo/ámbar reactivos próximos a vencer (≤ 60 días).<br>• Etiquetar en rojo e inhabilitar despacho de insumos vencidos (`CADUCADO`).<br>• Registrar número de lote en cada registro de material. | **7/10** | Russell Méndez Lugo |
| **HU5** | **Como laboratorista o alumno autorizado**, quiero registrar movimientos de insumos (entradas, salidas, consumo en práctica o merma), para mantener actualizado el inventario en tiempo real a pie de mesa. | **Media** | • Formulario con selección de insumo, tipo de movimiento, cantidad y motivo de uso.<br>• Validación de stock disponible antes de autorizar salidas.<br>• Envío asíncrono con confirmación visual de guardado exitoso.<br>• Registro del ID de usuario responsable en la bitácora. | **6/10** | Keeyli Ek Mas |
| **HU6** | **Como laboratorista o jefe de laboratorio**, quiero recibir notificaciones y visualizar un centro de alertas ante intrusiones a la Zona Roja o sabotaje de marcadores fiduciarios, para actuar oportunamente ante incidentes de bioseguridad. | **Alta** | • Listar alertas con estampa de tiempo, nivel de severidad (Crítica, Advertencia, Info) y zona afectada.<br>• Mostrar descripción del evento (ej. "Acceso no acreditado a Microbiología" o "Pérdida de señal ArUco").<br>• Botón para marcar alerta como revisada o atendida. | **8/10** | Andrés Pech Dzul |
| **HU7** | **Como laboratorista**, quiero previsualizar las capturas fotográficas de eventos y el estado de delimitación de zonas de trabajo, para auditar anomalías reportadas en el laboratorio. | **Media** | • Cargar imagen de evidencia asociada a la alerta desde la API.<br>• Indicar la cámara origen y coordenadas/zona del evento.<br>• Permitir hacer zoom a la fotografía para inspección forense visual. | **7/10** | Russell Méndez Lugo |

---

# V. Cronograma de Sprints

El desarrollo de la aplicación móvil se organiza en **3 Sprints de dos semanas** cada uno, estructurando el trabajo desde la arquitectura base hasta la integración funcional y pruebas de campo:

| Sprint | Duración | Historias de usuario asignadas | Actividades principales | Responsable | Entregable esperado |
|:---|:---:|:---:|:---|:---:|:---|
| **Sprint 1**<br>*(Arquitectura base, Credencial Digital y Dashboard)* | Semanas 1 y 2 | **HU1, HU2** | • Configuración del entorno Flutter (SDK 3.x), estructura de carpetas, temas y dependencias (`http`, `google_fonts`, `intl`).<br>• Diseño responsivo de pantalla de Login e integración con servicio de autenticación REST.<br>• Creación del módulo de Credencial Digital con visualización de datos de alumno/laboratorista y renderizado de código QR/ArUco.<br>• Maquetación del Dashboard principal con widgets de aforo y estado del laboratorio.<br>• Pruebas unitarias de consumo de endpoints de usuario y sesión. | **Russell Méndez Lugo** *(Líder)*,<br>Andrés Pech Dzul,<br>Keeyli Ek Mas | **Versión 0.1:**<br>Aplicación móvil funcional con flujo de acceso seguro, Credencial Digital interactiva y panel de métricas de aforo en vivo. |
| **Sprint 2**<br>*(Gestión de Insumos, Trazabilidad y Caducidades)* | Semanas 3 y 4 | **HU3, HU4, HU5** | • Desarrollo de la pantalla de Insumos (`insumos_screen.dart`) con buscador y filtrado por categorías.<br>• Implementación de la lógica de semaforización de reactivos (> 60 días verde, ≤ 60 días preventivo, caducado en rojo).<br>• Diseño del formulario modal para registro de movimientos (Entrada, Salida, Uso en práctica, Merma).<br>• Integración con endpoints transaccionales del backend PostgreSQL.<br>• Validación de reglas de negocio para impedir el despacho de reactivos caducados. | **Keeyli Ek Mas** *(Líder)*,<br>Russell Méndez Lugo,<br>Andrés Pech Dzul | **Versión 0.2:**<br>Módulo completo de control de insumos y reactivos agrícolas con semaforización de caducidades y captura de movimientos. |
| **Sprint 3**<br>*(Centro de Alertas, Auditoría Visual y Cierre)* | Semanas 5 y 6 | **HU6, HU7** | • Implementación de la pantalla de Alertas de Bioseguridad (`alertas_screen.dart`).<br>• Manejo de eventos de sabotaje ArUco y cruce no autorizado a Zona Roja.<br>• Creación de la vista de detalle y visor de fotografías de evidencia forense.<br>• Optimización de interfaz con componentes estilo Glassmorphism y Dark Mode profesional.<br>• Pruebas de integración extremo a extremo en dispositivo Android físico.<br>• Documentación técnica final y empaquetado del archivo APK instalable. | **Andrés Pech Dzul** *(Líder)*,<br>Todo el equipo E9 | **Versión 1.0:**<br>App móvil completa y estabilizada (APK instalable), lista para su despliegue y presentación formal ante el docente. |

---

# VI. Herramienta de Seguimiento (Tablero Kanban / Scrum)

Para el control visual, asignación y seguimiento ágil de las tareas se utiliza un tablero virtual en **GitHub Projects / Trello** configurado con las columnas estándar de Scrum:

### 1. Enlace / Acceso al Tablero Virtual
* **Plataforma seleccionada:** GitHub Projects (Integrado al repositorio `proyecto_agronomia_e9`) / Trello.
* **Nombre del Tablero:** `AgroVision E9 — Mobile Scrum Board (Unidad 2)`
* **Enlace público / institucional:** `https://github.com/users/isaix/projects/1` *(o tablero equivalente en Trello/Notion de la materia)*.

### 2. Estructura y Flujo de Columnas del Tablero

```text
┌─────────────────┐   ┌─────────────────┐   ┌─────────────────┐   ┌─────────────────┐   ┌─────────────────┐
│ Product Backlog │ → │ Sprint Backlog  │ → │   In Progress   │ → │ Testing / Review│ → │      Done       │
│  (Historias no  │   │  (Compromiso    │   │  (En desarrollo │   │ (Pruebas de API │   │ (Aceptado por   │
│  priorizadas)   │   │   del Sprint)   │   │     activo)     │   │   y emulador)   │   │ Product Owner)  │
└─────────────────┴   └─────────────────┴   └─────────────────┴   └─────────────────┴   └─────────────────┘
```

* **Product Backlog:** Contenedor de todas las historias de usuario del proyecto (HU1 a HU7) con sus criterios de aceptación y puntuación de complejidad estimada.
* **Sprint Backlog (To Do):** Historias de usuario y tareas técnicas seleccionadas durante el *Sprint Planning* para el ciclo en curso.
* **In Progress:** Tareas en las que un miembro del equipo se encuentra programando activamente código Dart o integrando componentes.
* **Testing / Code Review:** Pantallas o servicios listos que están siendo probados en emulador/dispositivo móvil y cuyo código pasa por revisión entre pares (*peer review*).
* **Done:** Ítems que cumplen estrictamente con su *Definition of Done* (criterios de aceptación satisfechos, probados sin excepciones de runtime y aprobados por la Product Owner).

### 3. Dinámica de Trabajo y Ceremonias
* **Sprint Planning:** Se realiza al inicio de cada sprint de 2 semanas para seleccionar las HU a abordar y estimar subtareas.
* **Daily Scrum (Reunión diaria de 10 min):** Se evalúa qué se hizo ayer, qué se hará hoy y qué impedimentos existen.
* **Sprint Review & Retrospective:** Se demuestra el entregable funcional (*incremento*) y se identifican mejoras en el proceso de desarrollo.
