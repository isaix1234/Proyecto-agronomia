# Módulo de Trazabilidad de Lotes, Caducidades y Semaforización de Reactivos

**Laboratorio de Agronomía (E9)**  
**Fecha de Implementación:** 25 de Septiembre, 2026  
**Regla de Negocio:** Sección 4.2 de `PROJECT_CONTEXT.md` (Inventario Crítico y Trazabilidad de Caducidades)  
**Entorno de Datos:** PostgreSQL 18 (`laboratorio_agronomia`) | Flask 3.1 + SQLAlchemy ORM

---

## 1. Resumen de Implementación

En cumplimiento con los requerimientos de la Sección 4.2 de `PROJECT_CONTEXT.md`, se extendió el módulo de inventario tanto a nivel de persistencia relacional en PostgreSQL 18 como en la capa REST y la interfaz gráfica de usuario.

El sistema garantiza el cumplimiento de la **normativa de bioseguridad del laboratorio agrícola**:
1. **Trazabilidad Integral por Lotes**: Cada reactivo químico y biológico cuenta con asignación de número de lote, fecha de ingreso, fecha de caducidad, fecha de apertura y temperatura de conservación requerida.
2. **Semaforización Dinámica**:
   - `🔴 CADUCADO`: Días restantes $< 0$. Se bloquea automáticamente el despacho para prácticas o salidas no autorizadas.
   - `🟡 POR VENCER`: $0 \le \text{Días restantes} \le 60$. Alerta preventiva en catálogo y emisión de advertencia de consumo prioritario en despachos.
   - `🟢 VIGENTE`: Días restantes $> 60$, o insumos que no aplican caducidad (material de vidriería o instrumentos digitales).
3. **Bloqueo Estricto de Bioseguridad en Salidas/Prácticas**:
   - Se deniegan transacciones de `USO_PRACTICA` o `SALIDA` sobre insumos caducados (HTTP 400).
   - Se habilita exclusivamente el registro de transacciones de tipo `MERMA` para dar de baja de forma segura los reactivos obsoletos.
4. **Alertas en Tiempo Real**:
   - Endpoint `/api/insumos/alertas_caducidad` para la app móvil en Flutter y el panel web.
   - Notificación visual en cabecera ("X reactivos caducados").
   - Banner de bioseguridad para el laboratorista con botón de acceso directo.

---

## 2. Esquema Relacional en PostgreSQL 18

En [`backend/models/oltp_models.py`](file:///c:/Users/isaix/Downloads/proyecto/proyecto_agronomia_e9/backend/models/oltp_models.py) y migrado mediante [`backend/init_db.py`](file:///c:/Users/isaix/Downloads/proyecto/proyecto_agronomia_e9/backend/init_db.py):

| Columna | Tipo | Restricción / Default | Propósito |
| :--- | :--- | :--- | :--- |
| `numero_lote` | `VARCHAR(50)` | Nullable | Número o código de lote del fabricante / proveedor |
| `fecha_ingreso` | `DATE` | `DEFAULT CURRENT_DATE` | Fecha de recepción en almacén |
| `fecha_caducidad` | `DATE` | Nullable | Fecha límite de caducidad informada en la etiqueta |
| `fecha_apertura` | `DATE` | Nullable | Fecha en la que se rompió el sello de hermeticidad |
| `temperatura_almacen` | `VARCHAR(50)` | `DEFAULT 'Ambiente'` | Ambiente (15-25°C), Refrigeración (2-8°C), Congelación (-20°C) |
| `hoja_seguridad_url` | `VARCHAR(255)` | Nullable | Enlace a la Ficha de Datos de Seguridad (MSDS / FDS) |

---

## 3. Endpoints de la Capa REST (`backend/routes/insumos_routes.py`)

Se modularizó la lógica de inventario en [`backend/routes/insumos_routes.py`](file:///c:/Users/isaix/Downloads/proyecto/proyecto_agronomia_e9/backend/routes/insumos_routes.py):

- **`GET /api/insumos`**:
  - Calcula dinámicamente `dias_restantes` y `estado_caducidad`.
  - Soporta el parámetro `filtro_caducidad` (`'todos'`, `'caducados'`, `'por_vencer'`, `'vigentes'`).
  - Retorna `resumen_caducidad` con los conteos de `total_caducados`, `total_por_vencer_60d` y `total_vigentes`.
- **`GET /api/insumos/alertas_caducidad`**:
  - Filtra reactivos caducados ($< 0\text{ días}$) y próximos a vencer en $\le 30\text{ días}$.
  - Ordenados por urgencia de retiro (los más vencidos primero).
- **`POST /api/insumos/movimiento`**:
  - Valida existencias y estado de bioseguridad.
  - Si el insumo está `CADUCADO` e intenta un movimiento de `USO_PRACTICA` o `SALIDA`:
    - Responde HTTP 400 con `"bloqueado_por_caducidad": true`.
  - Si el movimiento es `MERMA`:
    - Se procesa normalmente (HTTP 201), actualizando el stock y generando la trazabilidad en auditoría.
