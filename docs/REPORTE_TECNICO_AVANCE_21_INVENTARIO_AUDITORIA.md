# Módulo de Inventario, Generador ArUco, Detección de Instrumental y Auditoría Forense

**Laboratorio de Agronomía (E9)**  
**Fecha de Implementación:** 25 de Septiembre, 2026  
**Entorno de Datos:** PostgreSQL 18 (`laboratorio_agronomia`) | Flask 3.1 + SQLAlchemy ORM | OpenCV 4.13 + YOLOv8n + ArUco 4x4

---

## 1. Resumen Ejecutivo

Se completó con éxito la expansión de la plataforma administrativa web y el backend de supervisión del laboratorio antes del despliegue en Flutter. El sistema integra de punta a punta:

1. **Modelos de Datos y Migración en PostgreSQL 18**: Nuevas entidades `Insumo` y `MovimientoInsumo` con control estricto de integridad referencial, tipos clasificados (`REACTIVO`, `INSTRUMENTO_DIGITAL`, `VIDRIERIA`) y trazabilidad de stock.
2. **Generador e Imprimible de Marcadores ArUco**: Generación dinámica en tiempo real (`DICT_4X4_50`) con vista optimizada para impresión física (`@media print`, escala exacta de 10×10 cm para mesas y 3.5×3.5 cm para instrumentos con rotulación SKU).
3. **Motor de Detección de Instrumental y Reactivos (`vision/detector_insumos.py`)**: Fusión sensorial de ArUco de alta frecuencia (IDs $\ge 40$) y modelo neuronal YOLOv8n (clase `bottle`). Evaluación geométrica con `cv2.pointPolygonTest` y emisión de alertas por desplazamiento no autorizado o sustracción de instrumentos críticos.
4. **Panel Web de Inventario y Auditoría Forense**: Dos nuevas pestañas dinámicas con diseño Glassmorphism oscuro en Tailwind CSS:
   - **Inventario**: Monitoreo de stock en tiempo real, estado de visión fiduciaria en vivo, modales para nuevo insumo y registro de movimientos (Entrada/Salida/Uso/Merma).
   - **Auditoría**: Bitácora histórica con filtros multicriterio (fecha, usuario, tipo), visualización de confianza biométrica facial, galería de evidencias fotográficas de intrusión y trazabilidad de movimientos de material.

---

## 2. Arquitectura de Base de Datos (PostgreSQL 18)

Se extendió el modelo relacional en [`backend/models/oltp_models.py`](file:///c:/Users/isaix/Downloads/proyecto/proyecto_agronomia_e9/backend/models/oltp_models.py) y se ejecutó la migración automática en [`backend/init_db.py`](file:///c:/Users/isaix/Downloads/proyecto/proyecto_agronomia_e9/backend/init_db.py):

- **Tabla `insumos`**: Migrada y sincronizada con las columnas:
  - `id` (SERIAL PK)
  - `codigo_sku` (VARCHAR(50) UNIQUE)
  - `nombre` (VARCHAR(150))
  - `tipo` (VARCHAR(30): 'REACTIVO', 'INSTRUMENTO_DIGITAL', 'VIDRIERIA')
  - `stock_actual` (FLOAT)
  - `unidad_medida` (VARCHAR(20))
  - `id_zona_origen` (INTEGER FK `zonas.id`)
  - `id_aruco_asociado` (INTEGER NULL UNIQUE)
  - `activo` (BOOLEAN)
  - `created_at` (TIMESTAMP WITH TIME ZONE)
- **Tabla `movimientos_insumo`**: Creada con:
  - `id` (SERIAL PK)
  - `id_insumo` (INTEGER FK `insumos.id`)
  - `id_usuario` (INTEGER FK `usuarios.id` ON DELETE SET NULL)
  - `tipo_movimiento` (VARCHAR(30): 'ENTRADA', 'SALIDA', 'USO_PRACTICA', 'MERMA')
  - `cantidad` (FLOAT)
  - `fecha_hora` (TIMESTAMP WITH TIME ZONE)
  - `motivo` (TEXT)

---

## 3. Generador e Imprimible de Etiquetas ArUco

Implementado en [`backend/routes/aruco_generator.py`](file:///c:/Users/isaix/Downloads/proyecto/proyecto_agronomia_e9/backend/routes/aruco_generator.py) y [`backend/templates/impresion_aruco.html`](file:///c:/Users/isaix/Downloads/proyecto/proyecto_agronomia_e9/backend/templates/impresion_aruco.html):

- **Ruta `/api/aruco/marker/<id>.png`**: Renderizado binario de 400x400 px con 1 módulo de borde sobre `DICT_4X4_50`.
- **Ruta `/api/aruco/generar_hoja_impresion`**:
  - **Etiquetas de Mesa (10x10 cm)**: ID 1 (Verde), ID 11 (Amarillo), ID 21 (Rojo) con marcas de corte perimetrales.
  - **Etiquetas Miniatura de Instrumental (3.5x3.5 cm)**: ID 40 (Potenciómetro Hanna), ID 41 (Balanza de Humedad) y cualquier instrumental adicional registrado en base de datos.
  - Regla milimétrica de $10\text{ cm}$ para verificación de escala real al imprimir en papel normal o papel adhesivo vinílico.

---

## 4. Motor de Detección en Supervisión (`vision/detector_insumos.py`)

- **Ultralytics YOLOv8n**: Identifica botellas y frascos de reactivos químicos en el campo de visión.
- **ArUco DICT_4X4_50 (IDs $\ge 40$)**: Identifica la posición de instrumental costoso.
- **Validación Topológica**: `cv2.pointPolygonTest` evalúa la permanencia del instrumental en el polígono perimetral de su mesa autorizada. Emite eventos con captura automática ante retiros no autorizados.

---

## 5. Endpoints REST Integrados

- `GET /api/insumos`: Catálogo con filtros y estados de stock.
- `POST /api/insumos`: Registro de nuevo insumo o instrumental.
- `PUT /api/insumos/<id>`: Actualización de datos de insumo.
- `DELETE /api/insumos/<id>`: Baja lógica (`activo=False`).
- `POST /api/insumos/movimiento`: Registro de transacción (Entrada/Salida/Uso/Merma) con validación automática de existencias.
- `GET /api/insumos/movimientos`: Histórico de movimientos por insumo o tipo.
- `GET /api/insumos/vision_status`: Telemetría en tiempo real de instrumental y reactivos observados por la cámara de supervisión.
- `GET /api/auditoria/accesos`: Bitácora histórica de reconocimiento facial y accesos.
- `GET /api/auditoria/alertas`: Histórico de intrusiones con evidencia fotográfica.
- `GET /api/auditoria/movimientos`: Historial consolidado de movimientos de inventario con filtros de fecha y usuario.
- `GET /api/auditoria/resumen`: KPIs ejecutivos globales del laboratorio.
