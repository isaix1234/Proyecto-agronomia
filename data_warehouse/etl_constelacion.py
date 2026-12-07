"""
=============================================================================
PIPELINE ETL: ESQUEMA DE CONSTELACIÓN (DATA WAREHOUSE — LABORATORIO E9)
Motor: PostgreSQL 18.x
Esquema de Destino: dw
=============================================================================
Extrae los eventos atómicos de la capa OLTP (esquema public), los transforma
en dimensiones conformadas y tablas de hechos, y los carga en el esquema dw.
Permite ejecución independiente vía CLI o importación programática.
"""

import sys
import os
from pathlib import Path
from datetime import datetime, date

# Configurar stdout para caracteres UTF-8 en consolas Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Agregar raíz al PYTHONPATH
directorio_raiz = Path(__file__).resolve().parent.parent
if str(directorio_raiz) not in sys.path:
    sys.path.insert(0, str(directorio_raiz))

from sqlalchemy import text
from backend.database import engine


def aplicar_ddl_constelacion():
    """Ejecuta el script SQL DDL para asegurar el esquema dw y todas las tablas."""
    ddl_path = Path(__file__).resolve().parent / "schema_constelacion_dw.sql"
    if not ddl_path.exists():
        print(f"[!] Archivo DDL no encontrado: {ddl_path}")
        return False

    print(f"[*] Aplicando DDL del Esquema Constelación desde {ddl_path.name}...")
    with open(ddl_path, "r", encoding="utf-8") as f:
        sql_content = f.read()

    with engine.begin() as conn:
        conn.connection.cursor().execute(sql_content)
    print("[OK] Esquema 'dw' y tablas dimensionales aseguradas en PostgreSQL.")
    return True


def poblar_dimension_tiempo(anio: int = 2026):
    """
    Genera la dimensión tiempo (dw.dim_tiempo) para el año especificado con granularidad horaria.
    Incluye semestres académicos, trimestres, turnos matutino/vespertino y fines de semana.
    """
    print(f"[*] Poblando dimensión tiempo para el ciclo académico {anio}...")
    sql_tiempo = f"""
    INSERT INTO dw.dim_tiempo (
        id_tiempo, fecha, anio, semestre_academico, trimestre, mes, nombre_mes,
        dia, dia_semana, es_fin_de_semana, hora, turno
    )
    SELECT 
        TO_CHAR(ts, 'YYYYMMDDHH24')::INT AS id_tiempo,
        ts::DATE AS fecha,
        EXTRACT(YEAR FROM ts)::INT AS anio,
        CASE 
            WHEN EXTRACT(MONTH FROM ts) BETWEEN 1 AND 6 THEN TO_CHAR(ts, 'YYYY') || '-I'
            ELSE TO_CHAR(ts, 'YYYY') || '-II'
        END AS semestre_academico,
        EXTRACT(QUARTER FROM ts)::INT AS trimestre,
        EXTRACT(MONTH FROM ts)::INT AS mes,
        TO_CHAR(ts, 'TMMonth') AS nombre_mes,
        EXTRACT(DAY FROM ts)::INT AS dia,
        TO_CHAR(ts, 'TMDay') AS dia_semana,
        CASE WHEN EXTRACT(ISODOW FROM ts) IN (6, 7) THEN TRUE ELSE FALSE END AS es_fin_de_semana,
        EXTRACT(HOUR FROM ts)::INT AS hora,
        CASE 
            WHEN EXTRACT(HOUR FROM ts) BETWEEN 7 AND 12 THEN 'Matutino'
            WHEN EXTRACT(HOUR FROM ts) BETWEEN 13 AND 18 THEN 'Vespertino'
            ELSE 'Nocturno'
        END AS turno
    FROM generate_series(
        '{anio}-01-01 00:00:00'::timestamp,
        '{anio}-12-31 23:00:00'::timestamp,
        '1 hour'::interval
    ) AS ts
    ON CONFLICT (id_tiempo) DO NOTHING;
    """
    with engine.begin() as conn:
        res = conn.execute(text(sql_tiempo))
    print("[OK] Dimensión tiempo actualizada con éxito.")


def sincronizar_dimensiones():
    """Sincroniza las dimensiones conformadas y específicas desde las tablas maestras de public."""
    print("[*] Sincronizando dimensiones conformadas y específicas hacia 'dw'...")
    with engine.begin() as conn:
        # 1. Dimensión Usuario
        conn.execute(text("""
            INSERT INTO dw.dim_usuario (
                id_usuario_oltp, matricula, nombre_completo, correo, rol,
                semestre_cursado, estado_acreditacion, activo
            )
            SELECT 
                u.id AS id_usuario_oltp,
                u.matricula,
                u.nombre_completo,
                u.correo,
                COALESCE(r.nombre, 'Sin Rol') AS rol,
                u.semestre_cursado,
                COALESCE(u.estado_acreditacion, 'Pendiente') AS estado_acreditacion,
                u.activo
            FROM public.usuarios u
            LEFT JOIN public.roles r ON u.id_rol = r.id
            ON CONFLICT (id_usuario_oltp) DO UPDATE SET
                matricula = EXCLUDED.matricula,
                nombre_completo = EXCLUDED.nombre_completo,
                correo = EXCLUDED.correo,
                rol = EXCLUDED.rol,
                semestre_cursado = EXCLUDED.semestre_cursado,
                estado_acreditacion = EXCLUDED.estado_acreditacion,
                activo = EXCLUDED.activo,
                updated_at = CURRENT_TIMESTAMP;
        """))

        # 2. Dimensión Zona
        conn.execute(text("""
            INSERT INTO dw.dim_zona (
                id_zona_oltp, nombre_zona, codigo_color, id_aruco_ancla,
                nivel_riesgo, aforo_maximo, requiere_acreditacion
            )
            SELECT 
                id_zona AS id_zona_oltp,
                nombre_zona,
                codigo_color,
                id_aruco_ancla,
                nivel_riesgo,
                aforo_maximo,
                requiere_acreditacion
            FROM public.zonas
            ON CONFLICT (id_zona_oltp) DO UPDATE SET
                nombre_zona = EXCLUDED.nombre_zona,
                codigo_color = EXCLUDED.codigo_color,
                id_aruco_ancla = EXCLUDED.id_aruco_ancla,
                nivel_riesgo = EXCLUDED.nivel_riesgo,
                aforo_maximo = EXCLUDED.aforo_maximo,
                requiere_acreditacion = EXCLUDED.requiere_acreditacion;
        """))

        # 3. Dimensión Cámara
        conn.execute(text("""
            INSERT INTO dw.dim_camara (
                id_camara_oltp, nombre_camara, ip_camara, ubicacion_zona,
                funcion, tipo_stream, activa
            )
            SELECT 
                id AS id_camara_oltp,
                nombre AS nombre_camara,
                ip_camara,
                ubicacion_zona,
                funcion,
                tipo_stream,
                activa
            FROM public.camaras
            ON CONFLICT (id_camara_oltp) DO UPDATE SET
                nombre_camara = EXCLUDED.nombre_camara,
                ip_camara = EXCLUDED.ip_camara,
                ubicacion_zona = EXCLUDED.ubicacion_zona,
                funcion = EXCLUDED.funcion,
                tipo_stream = EXCLUDED.tipo_stream,
                activa = EXCLUDED.activa;
        """))

        # 4. Dimensión Insumo (con cálculo de caducidades)
        conn.execute(text("""
            INSERT INTO dw.dim_insumo (
                id_insumo_oltp, codigo_sku, nombre_insumo, tipo,
                unidad_medida, costo_unitario, id_aruco_asociado,
                numero_lote, temperatura_almacen, estado_caducidad, protocolo_iso17025
            )
            SELECT 
                i.id AS id_insumo_oltp,
                i.codigo_sku,
                i.nombre AS nombre_insumo,
                i.tipo,
                i.unidad_medida,
                COALESCE(i.costo_unitario, 0.00) AS costo_unitario,
                i.id_aruco_asociado,
                COALESCE(i.numero_lote, 'S/L') AS numero_lote,
                COALESCE(i.temperatura_almacen, 'Ambiente') AS temperatura_almacen,
                CASE 
                    WHEN i.fecha_caducidad IS NULL THEN 'VIGENTE'
                    WHEN i.fecha_caducidad < CURRENT_DATE THEN 'CADUCADO'
                    WHEN i.fecha_caducidad <= CURRENT_DATE + INTERVAL '60 days' THEN 'POR_VENCER'
                    ELSE 'VIGENTE'
                END AS estado_caducidad,
                CASE 
                    WHEN i.fecha_caducidad < CURRENT_DATE THEN 
                        '⛔ PROTOCOLO DE RETIRO INMEDIATO (ISO 17025): Cuarentena y baja contable por MERMA. Disposición como residuo químico según FDS.'
                    WHEN i.fecha_caducidad <= CURRENT_DATE + INTERVAL '60 days' THEN 
                        '⚠️ PROTOCOLO DE PREVENCIÓN (Método PEPS): Consumo prioritario en prácticas inmediatas. No abrir frascos nuevos del lote.'
                    ELSE 
                        '✅ ESTADO CONFORME: Almacenamiento estándar según compatibilidad química. Apto para docencia e investigación.'
                END AS protocolo_iso17025
            FROM public.insumos i
            ON CONFLICT (id_insumo_oltp) DO UPDATE SET
                codigo_sku = EXCLUDED.codigo_sku,
                nombre_insumo = EXCLUDED.nombre_insumo,
                tipo = EXCLUDED.tipo,
                unidad_medida = EXCLUDED.unidad_medida,
                costo_unitario = EXCLUDED.costo_unitario,
                id_aruco_asociado = EXCLUDED.id_aruco_asociado,
                numero_lote = EXCLUDED.numero_lote,
                temperatura_almacen = EXCLUDED.temperatura_almacen,
                estado_caducidad = EXCLUDED.estado_caducidad,
                protocolo_iso17025 = EXCLUDED.protocolo_iso17025;
        """))

    print("[OK] Todas las dimensiones (Usuario, Zona, Cámara, Insumo) sincronizadas.")


def sincronizar_hechos_accesos_seguridad():
    """
    Carga el Data Mart 1 (dw.fact_accesos_seguridad) unificando:
    1. Eventos biométricos de public.bitacora_accesos.
    2. Incidentes perimetrales de public.alertas_seguridad.
    """
    print("[*] Sincronizando hechos de Seguridad y Accesos (Data Mart 1)...")
    with engine.begin() as conn:
        # A. Carga desde bitacora_accesos
        conn.execute(text("""
            INSERT INTO dw.fact_accesos_seguridad (
                id_tiempo, id_dim_usuario, id_dim_zona, id_dim_camara,
                origen_evento, id_evento_origen, duracion_minutos,
                nivel_confianza_ia_pct, es_acceso_permitido, es_acceso_denegado,
                es_alerta_intrusion, es_sabotaje_aruco, es_aforo_excedido, alerta_resuelta
            )
            SELECT 
                COALESCE(TO_CHAR(ba.fecha_hora, 'YYYYMMDDHH24')::INT, 0) AS id_tiempo,
                COALESCE(du.id_dim_usuario, 1) AS id_dim_usuario,
                COALESCE(dz.id_dim_zona, 1) AS id_dim_zona,
                COALESCE(dc.id_dim_camara, 1) AS id_dim_camara,
                'BITACORA_ACCESO' AS origen_evento,
                ba.id AS id_evento_origen,
                0.00 AS duracion_minutos,
                COALESCE(ba.nivel_confianza, 0.00) AS nivel_confianza_ia_pct,
                CASE WHEN ba.tipo_evento = 'ENTRADA' THEN 1 ELSE 0 END AS es_acceso_permitido,
                CASE WHEN ba.tipo_evento = 'ACCESO_DENEGADO' THEN 1 ELSE 0 END AS es_acceso_denegado,
                0 AS es_alerta_intrusion,
                0 AS es_sabotaje_aruco,
                0 AS es_aforo_excedido,
                1 AS alerta_resuelta
            FROM public.bitacora_accesos ba
            LEFT JOIN dw.dim_usuario du ON du.id_usuario_oltp = COALESCE(ba.id_usuario, 0)
            LEFT JOIN dw.dim_camara dc ON dc.id_camara_oltp = ba.id_camara
            LEFT JOIN public.camaras c ON c.id = ba.id_camara
            LEFT JOIN dw.dim_zona dz ON dz.nombre_zona = c.ubicacion_zona
            ON CONFLICT (origen_evento, id_evento_origen) DO UPDATE SET
                nivel_confianza_ia_pct = EXCLUDED.nivel_confianza_ia_pct,
                es_acceso_permitido = EXCLUDED.es_acceso_permitido,
                es_acceso_denegado = EXCLUDED.es_acceso_denegado;
        """))

        # B. Carga desde alertas_seguridad
        conn.execute(text("""
            INSERT INTO dw.fact_accesos_seguridad (
                id_tiempo, id_dim_usuario, id_dim_zona, id_dim_camara,
                origen_evento, id_evento_origen, duracion_minutos,
                nivel_confianza_ia_pct, es_acceso_permitido, es_acceso_denegado,
                es_alerta_intrusion, es_sabotaje_aruco, es_aforo_excedido, alerta_resuelta
            )
            SELECT 
                COALESCE(TO_CHAR(a.timestamp_alerta, 'YYYYMMDDHH24')::INT, 0) AS id_tiempo,
                COALESCE(du.id_dim_usuario, 1) AS id_dim_usuario,
                COALESCE(dz.id_dim_zona, 1) AS id_dim_zona,
                COALESCE(dc.id_dim_camara, 1) AS id_dim_camara,
                'ALERTA_SEGURIDAD' AS origen_evento,
                a.id_alerta AS id_evento_origen,
                0.00 AS duracion_minutos,
                0.00 AS nivel_confianza_ia_pct,
                0 AS es_acceso_permitido,
                1 AS es_acceso_denegado,
                CASE WHEN UPPER(a.tipo_alerta) LIKE '%INTRUSION%' THEN 1 ELSE 0 END AS es_alerta_intrusion,
                CASE WHEN UPPER(a.tipo_alerta) LIKE '%SABOTAJE%' THEN 1 ELSE 0 END AS es_sabotaje_aruco,
                CASE WHEN UPPER(a.tipo_alerta) LIKE '%AFORO%' THEN 1 ELSE 0 END AS es_aforo_excedido,
                CASE WHEN a.resuelta THEN 1 ELSE 0 END AS alerta_resuelta
            FROM public.alertas_seguridad a
            LEFT JOIN dw.dim_usuario du ON du.id_usuario_oltp = COALESCE(a.id_usuario, 0)
            LEFT JOIN dw.dim_zona dz ON dz.id_zona_oltp = COALESCE(a.id_zona, 0)
            LEFT JOIN dw.dim_camara dc ON dc.nombre_camara = a.id_camara
            ON CONFLICT (origen_evento, id_evento_origen) DO UPDATE SET
                es_alerta_intrusion = EXCLUDED.es_alerta_intrusion,
                es_sabotaje_aruco = EXCLUDED.es_sabotaje_aruco,
                es_aforo_excedido = EXCLUDED.es_aforo_excedido,
                alerta_resuelta = EXCLUDED.alerta_resuelta;
        """))

    print("[OK] Tabla dw.fact_accesos_seguridad poblada y sincronizada.")


def sincronizar_hechos_inventario_insumos():
    """
    Carga el Data Mart 2 (dw.fact_inventario_insumos) desde public.movimientos_insumo
    vinculado con public.insumos para métricas de cantidades, costos y tipos de merma/uso.
    """
    print("[*] Sincronizando hechos de Inventario y Reactivos (Data Mart 2)...")
    with engine.begin() as conn:
        conn.execute(text("""
            INSERT INTO dw.fact_inventario_insumos (
                id_tiempo, id_dim_usuario, id_dim_zona, id_dim_insumo,
                id_movimiento_origen, tipo_movimiento, cantidad_movimiento,
                costo_total_movimiento, es_entrada_stock, es_consumo_practica,
                es_merma_desperdicio, es_reactivo_caducado
            )
            SELECT 
                COALESCE(TO_CHAR(m.fecha_hora, 'YYYYMMDDHH24')::INT, 0) AS id_tiempo,
                COALESCE(du.id_dim_usuario, 1) AS id_dim_usuario,
                COALESCE(dz.id_dim_zona, 1) AS id_dim_zona,
                COALESCE(di.id_dim_insumo, 1) AS id_dim_insumo,
                m.id AS id_movimiento_origen,
                m.tipo_movimiento,
                m.cantidad AS cantidad_movimiento,
                (m.cantidad * COALESCE(i.costo_unitario, 0.00)) AS costo_total_movimiento,
                CASE WHEN UPPER(m.tipo_movimiento) = 'ENTRADA' THEN 1 ELSE 0 END AS es_entrada_stock,
                CASE WHEN UPPER(m.tipo_movimiento) = 'USO_PRACTICA' THEN 1 ELSE 0 END AS es_consumo_practica,
                CASE WHEN UPPER(m.tipo_movimiento) = 'MERMA' THEN 1 ELSE 0 END AS es_merma_desperdicio,
                CASE WHEN i.fecha_caducidad IS NOT NULL AND i.fecha_caducidad <= CURRENT_DATE THEN 1 ELSE 0 END AS es_reactivo_caducado
            FROM public.movimientos_insumo m
            JOIN public.insumos i ON m.id_insumo = i.id
            LEFT JOIN dw.dim_usuario du ON du.id_usuario_oltp = COALESCE(m.id_usuario, 0)
            LEFT JOIN dw.dim_insumo di ON di.id_insumo_oltp = m.id_insumo
            LEFT JOIN dw.dim_zona dz ON dz.id_zona_oltp = COALESCE(i.id_zona_origen, 0)
            ON CONFLICT (id_movimiento_origen) DO UPDATE SET
                cantidad_movimiento = EXCLUDED.cantidad_movimiento,
                costo_total_movimiento = EXCLUDED.costo_total_movimiento,
                es_consumo_practica = EXCLUDED.es_consumo_practica,
                es_merma_desperdicio = EXCLUDED.es_merma_desperdicio;
        """))

    print("[OK] Tabla dw.fact_inventario_insumos poblada y sincronizada.")


def diagnostico_data_warehouse():
    """Imprime el estado de las tablas dimensionales y hechos, ejecutando consultas ROLAP."""
    print("\n" + "=" * 75)
    print("   ESTADO DEL DATA WAREHOUSE — ESQUEMA DE CONSTELACIÓN (dw)")
    print("=" * 75)
    
    tablas_dw = [
        ("dw.dim_tiempo", "Dimensiones"),
        ("dw.dim_usuario", "Dimensiones"),
        ("dw.dim_zona", "Dimensiones"),
        ("dw.dim_camara", "Dimensiones"),
        ("dw.dim_insumo", "Dimensiones"),
        ("dw.fact_accesos_seguridad", "Tablas de Hechos (Data Mart 1)"),
        ("dw.fact_inventario_insumos", "Tablas de Hechos (Data Mart 2)"),
    ]

    with engine.connect() as conn:
        for tabla, tipo in tablas_dw:
            try:
                cnt = conn.execute(text(f"SELECT COUNT(*) FROM {tabla};")).scalar()
                print(f" [+] {tabla:<30} ({tipo:<28}) -> {cnt:>5} registros")
            except Exception as e:
                print(f" [!] {tabla:<30} -> ERROR: {e}")

        print("-" * 75)
        print(" [i] Demostración de Consulta Analítica ROLAP (Métricas por Zona y Turno):")
        query_rolap = text("""
            SELECT 
                COALESCE(z.nombre_zona, 'Total General') AS zona,
                COALESCE(t.turno, 'Todos los Turnos') AS turno,
                SUM(f.es_acceso_permitido) AS accesos_permitidos,
                SUM(f.es_acceso_denegado) AS accesos_denegados,
                SUM(f.es_alerta_intrusion) AS intrusiones_roja,
                ROUND(AVG(f.nivel_confianza_ia_pct), 1) AS confianza_prom_ia
            FROM dw.fact_accesos_seguridad f
            JOIN dw.dim_zona z ON f.id_dim_zona = z.id_dim_zona
            JOIN dw.dim_tiempo t ON f.id_tiempo = t.id_tiempo
            GROUP BY ROLLUP (z.nombre_zona, t.turno)
            ORDER BY z.nombre_zona NULLS LAST, t.turno NULLS LAST;
        """)
        filas = conn.execute(query_rolap).fetchall()
        print(f" {'Zona':<32} | {'Turno':<12} | {'Permitidos':<10} | {'Denegados':<10} | {'Intrusiones':<11} | {'Confianza':<9}")
        print(" " + "-" * 98)
        for r in filas[:10]:
            print(f" {str(r[0])[:32]:<32} | {str(r[1]):<12} | {r[2]:>10} | {r[3]:>10} | {r[4]:>11} | {str(r[5]) + '%':>9}")
    print("=" * 75 + "\n")


def ejecutar_etl_completo():
    """Secuencia maestra de ejecución del ETL."""
    print("=============================================================================")
    print(" INICIANDO PROCESO ETL: DATA WAREHOUSE CONSTELACIÓN (EQUIPO E9)")
    print("=============================================================================")
    aplicar_ddl_constelacion()
    poblar_dimension_tiempo(2026)
    sincronizar_dimensiones()
    sincronizar_hechos_accesos_seguridad()
    sincronizar_hechos_inventario_insumos()
    diagnostico_data_warehouse()
    print("[OK] Proceso ETL completado exitosamente.")


if __name__ == "__main__":
    ejecutar_etl_completo()
