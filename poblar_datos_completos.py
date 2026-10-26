"""
Script de generación y población masiva de datos agronómicos (OLTP y DW)
Inserta al menos 100 registros en cada tabla pertinente y ejecuta el ETL.
"""

import random
from datetime import datetime, date, timedelta
from decimal import Decimal
from sqlalchemy import text
from backend.database import engine
from data_warehouse.etl_constelacion import ejecutar_etl_completo

# Semilla para reproducibilidad consistente si se requiere
random.seed(42)

# =============================================================================
# 1. GENERADOR DE USUARIOS (Alumnos, Docentes, Laboratoristas, Investigadores)
# =============================================================================
NOMBRES = [
    "Alejandro", "Sofía", "Mateo", "Valentina", "Santiago", "Camila", "Leonardo", "Valeria",
    "Sebastián", "Mariana", "Matías", "Gabriela", "Emiliano", "Daniela", "Diego", "Natalia",
    "Nicolás", "Lucía", "Samuel", "Fernanda", "Joaquín", "Andrea", "Benjamín", "Elena",
    "Felipe", "Victoria", "Ángel", "Paula", "Adrián", "Sara", "Gabriel", "Miranda",
    "Julián", "Jimena", "Tomás", "Renata", "Rodrigo", "Regina", "Mauricio", "Carolina",
    "Fernando", "Romina", "Emilio", "Melissa", "Alonso", "Abril", "Damián", "Ximena",
    "Iván", "Paulina", "Manuel", "Estefanía", "Ricardo", "Vanessa", "Hugo", "Aranza",
    "Francisco", "Aitana", "Guillermo", "Fabiola", "Arturo", "Diana", "Héctor", "Claudia"
]

APELLIDOS = [
    "Hernández", "García", "Martínez", "López", "González", "Pérez", "Rodríguez", "Sánchez",
    "Ramírez", "Cruz", "Flores", "Gómez", "Morales", "Vázquez", "Jiménez", "Reyes",
    "Díaz", "Torres", "Gutiérrez", "Ruiz", "Mendoza", "Aguilar", "Ortiz", "Moreno",
    "Castillo", "Romero", "Álvarez", "Méndez", "Chávez", "Rivera", "Juárez", "Ramos",
    "Domínguez", "Herrera", "Medina", "Castro", "Vargas", "Guzmán", "Velázquez", "Ríos",
    "Contreras", "Salas", "Pacheco", "Navarro", "Soto", "Delgado", "Vega", "Peña"
]

def poblar_usuarios(cantidad=110):
    print(f"\n[*] Insertando {cantidad} usuarios realistas en public.usuarios...")
    with engine.begin() as conn:
        # Obtener matrículas existentes para no repetir
        existentes = set(r[0] for r in conn.execute(text("SELECT matricula FROM public.usuarios")).fetchall())
        
        insertados = 0
        idx = 101
        while insertados < cantidad:
            nom = random.choice(NOMBRES)
            ape1 = random.choice(APELLIDOS)
            ape2 = random.choice(APELLIDOS)
            nombre_completo = f"{nom} {ape1} {ape2}"
            
            # Roles: 1=Admin, 2=Docente, 3=Alumno Agronomía, 4=Laboratorista
            # 75% alumnos, 15% docentes, 10% laboratoristas
            rnd_rol = random.random()
            if rnd_rol < 0.75:
                id_rol = 3
                semestre = random.randint(1, 10)
                prefijo = f"AGRO-202{random.randint(1, 5)}"
            elif rnd_rol < 0.90:
                id_rol = 2
                semestre = None
                prefijo = "DOC"
            else:
                id_rol = 4
                semestre = None
                prefijo = "LAB"
                
            matricula = f"{prefijo}-{idx:04d}"
            idx += 1
            if matricula in existentes:
                continue
            existentes.add(matricula)
            
            # Correo
            correo = f"{nom.lower()}.{ape1.lower()}{random.randint(10, 99)}@agronomia.edu.mx"
            
            # Estado de acreditación
            if id_rol in (2, 4):
                estado_acred = "Acreditado"
            else:
                estado_acred = random.choices(["Acreditado", "Pendiente", "Suspendido"], weights=[70, 25, 5])[0]
                
            conn.execute(text("""
                INSERT INTO public.usuarios (
                    matricula, nombre_completo, correo, id_rol,
                    activo, semestre_cursado, estado_acreditacion, created_at
                ) VALUES (
                    :matricula, :nombre_completo, :correo, :id_rol,
                    true, :semestre_cursado, :estado_acreditacion,
                    NOW() - (INTERVAL '1 day' * :dias_atras)
                )
            """), {
                "matricula": matricula,
                "nombre_completo": nombre_completo,
                "correo": correo,
                "id_rol": id_rol,
                "semestre_cursado": semestre,
                "estado_acreditacion": estado_acred,
                "dias_atras": random.randint(30, 280)
            })
            insertados += 1
            
    print(f"[OK] {cantidad} usuarios creados con éxito.")


# =============================================================================
# 2. GENERADOR DE INSUMOS (Catálogo Agronómico de Precisión)
# =============================================================================
CATALOGO_INSUMOS = [
    # Reactivos Químicos y Soluciones
    ("Ácido Sulfúrico Concentrado 98% P.A.", "REACTIVO", "L", 3, 580.00, "Ambiente"),
    ("Ácido Nítrico 65% Grado Analítico", "REACTIVO", "L", 3, 620.00, "Ambiente"),
    ("Hidróxido de Sodio en Lentejas 99%", "REACTIVO", "kg", 2, 280.00, "Ambiente"),
    ("Sulfato de Cobre Pentahidratado Agrícola", "REACTIVO", "kg", 2, 195.00, "Ambiente"),
    ("Nitrato de Amonio y Calcio Soluble", "REACTIVO", "kg", 2, 85.00, "Ambiente"),
    ("Reactivo de Bray para Fósforo Asimilable", "REACTIVO", "L", 2, 850.00, "Ambiente"),
    ("Solución Tampón Buffer pH 4.01", "REACTIVO", "frascos", 2, 340.00, "Ambiente"),
    ("Solución Tampón Buffer pH 7.00", "REACTIVO", "frascos", 2, 340.00, "Ambiente"),
    ("Solución Tampón Buffer pH 10.01", "REACTIVO", "frascos", 2, 360.00, "Ambiente"),
    ("Reactivo de Nessler para Amonio", "REACTIVO", "ml", 3, 920.00, "Ambiente"),
    ("Reactivo de Fehling Solución A y B", "REACTIVO", "frascos", 2, 480.00, "Ambiente"),
    ("Yodo Lugol Concentrado Grado Histológico", "REACTIVO", "ml", 2, 290.00, "Ambiente"),
    ("Sulfato de Zinc Heptahidratado Filiar", "REACTIVO", "kg", 2, 140.00, "Ambiente"),
    ("Quelato de Hierro EDDHA 6% Fe", "REACTIVO", "kg", 2, 450.00, "Ambiente"),
    ("Ácido Bórico Cristalino 99.5%", "REACTIVO", "kg", 2, 210.00, "Ambiente"),
    ("Molibdato de Sodio Dihidratado P.A.", "REACTIVO", "g", 3, 1150.00, "Ambiente"),
    ("Alcohol Etílico Desnaturalizado 96°", "REACTIVO", "L", 1, 65.00, "Ambiente"),
    ("Hipoclorito de Sodio al 6% Grado Laboratorio", "REACTIVO", "L", 1, 45.00, "Ambiente"),
    ("Agua Desionizada y Desmineralizada", "REACTIVO", "L", 1, 15.00, "Ambiente"),
    ("Solución de Conductividad 1413 µS/cm", "REACTIVO", "frascos", 2, 390.00, "Ambiente"),
    ("Cloruro de Potasio 3M para Electrodos pH", "REACTIVO", "frascos", 2, 420.00, "Ambiente"),
    ("Acetato de Amonio 1N pH 7.0 (CIC Suelos)", "REACTIVO", "L", 2, 780.00, "Ambiente"),
    ("Dicromato de Potasio P.A. (Materia Orgánica)", "REACTIVO", "kg", 3, 1600.00, "Ambiente"),
    ("Floroglucinol al 1% para Lignina", "REACTIVO", "ml", 3, 680.00, "Ambiente"),
    ("Azul de Metileno Solución al 1%", "REACTIVO", "ml", 1, 180.00, "Ambiente"),

    # Material Biológico, Medios de Cultivo y Fitorreguladores
    ("Agar Papa Dextrosa (PDA) Bioxon", "MATERIAL_BIOLOGICO", "frascos", 3, 1450.00, "Ambiente"),
    ("Agar Nutritivo Grado Microbiológico", "MATERIAL_BIOLOGICO", "frascos", 3, 1320.00, "Ambiente"),
    ("Agar Rosa de Bengala con Cloranfenicol", "MATERIAL_BIOLOGICO", "frascos", 3, 1890.00, "Ambiente"),
    ("Cepa Biofertilizante Trichoderma harzianum", "MATERIAL_BIOLOGICO", "frascos", 3, 650.00, "4°C Refrigeración"),
    ("Cepa Antagonista Bacillus subtilis QST", "MATERIAL_BIOLOGICO", "frascos", 3, 720.00, "4°C Refrigeración"),
    ("Inóculo Micorrícico Glomus intraradices", "MATERIAL_BIOLOGICO", "kg", 2, 380.00, "Ambiente"),
    ("Ácido Indolbutírico (AIB) Hormona Enraizador", "MATERIAL_BIOLOGICO", "g", 3, 1250.00, "4°C Refrigeración"),
    ("Ácido Giberélico GA3 al 90% Pureza", "MATERIAL_BIOLOGICO", "g", 3, 980.00, "4°C Refrigeración"),
    ("Bencilaminopurina (BAP) Citoquinina Pura", "MATERIAL_BIOLOGICO", "g", 3, 1400.00, "4°C Refrigeración"),
    ("Semilla Certificada Maíz Criollo Híbrido", "MATERIAL_BIOLOGICO", "kg", 1, 95.00, "Ambiente"),
    ("Semilla Certificada Frijol Negro Jamapa", "MATERIAL_BIOLOGICO", "kg", 1, 110.00, "Ambiente"),
    ("Semilla Certificada Tomate Saladette F1", "MATERIAL_BIOLOGICO", "g", 1, 850.00, "Ambiente"),
    ("Semilla Certificada Chile Serrano Tampiqueño", "MATERIAL_BIOLOGICO", "g", 1, 560.00, "Ambiente"),
    ("Sustrato Profesional Peat Moss Klasmann", "MATERIAL_BIOLOGICO", "kg", 1, 42.00, "Ambiente"),
    ("Perlita Agrícola Expandida Grado Medio", "MATERIAL_BIOLOGICO", "kg", 1, 35.00, "Ambiente"),
    ("Vermiculita Hortícola Grado Fino", "MATERIAL_BIOLOGICO", "kg", 1, 48.00, "Ambiente"),
    ("Cajas Petri Desechables Estériles 90x15 mm", "MATERIAL_BIOLOGICO", "cajas", 3, 380.00, "Ambiente"),
    ("Asas Bacteriológicas Calibradas 10 µL", "MATERIAL_BIOLOGICO", "piezas", 3, 45.00, "Ambiente"),
    ("Bolsas para Autoclave con Cinta Testigo", "MATERIAL_BIOLOGICO", "cajas", 3, 520.00, "Ambiente"),

    # Instrumental Digital y de Medición Sensible
    ("Conductímetro Portátil Hanna HI98304", "INSTRUMENTO_DIGITAL", "unidad", 2, 2850.00, "Ambiente"),
    ("Refractómetro Óptico Brix 0-32% ATC", "INSTRUMENTO_DIGITAL", "unidad", 2, 1450.00, "Ambiente"),
    ("Termohigrómetro Digital con Sonda Externa", "INSTRUMENTO_DIGITAL", "unidad", 1, 750.00, "Ambiente"),
    ("Luxómetro Digital con Sensor Fotosensible", "INSTRUMENTO_DIGITAL", "unidad", 1, 1680.00, "Ambiente"),
    ("Sensor Cuántico de Radiación PAR Apogee", "INSTRUMENTO_DIGITAL", "unidad", 2, 12400.00, "Ambiente"),
    ("Penetrómetro Digital de Frutos y Firmeza", "INSTRUMENTO_DIGITAL", "unidad", 2, 4900.00, "Ambiente"),
    ("Colorímetro Medidor de Clorofila SPAD-502", "INSTRUMENTO_DIGITAL", "unidad", 2, 38500.00, "Ambiente"),
    ("Medidor de Humedad de Grano Draminski GMD", "INSTRUMENTO_DIGITAL", "unidad", 2, 19200.00, "Ambiente"),
    ("Balanza Granataria Digital 0.01g Ohaus", "INSTRUMENTO_DIGITAL", "unidad", 2, 7800.00, "Ambiente"),
    ("Agitador Magnético con Calefacción 380°C", "INSTRUMENTO_DIGITAL", "unidad", 2, 6900.00, "Ambiente"),
    ("Centrífuga Clínica Digital 4000 RPM", "INSTRUMENTO_DIGITAL", "unidad", 3, 9400.00, "Ambiente"),
    ("Microscopio Binocular Óptico 1000x LED", "INSTRUMENTO_DIGITAL", "unidad", 3, 14200.00, "Ambiente"),
    ("Estereomicroscopio Trilocular con Zoom", "INSTRUMENTO_DIGITAL", "unidad", 3, 18600.00, "Ambiente"),
    ("Termómetro Infrarrojo Láser Fluke 62 Max", "INSTRUMENTO_DIGITAL", "unidad", 1, 3100.00, "Ambiente"),
    ("Bomba Dosificadora Peristáltica 100 ml/min", "INSTRUMENTO_DIGITAL", "unidad", 2, 5400.00, "Ambiente"),
    ("Tamizadora Eléctrica para Textura de Suelos", "INSTRUMENTO_DIGITAL", "unidad", 2, 15900.00, "Ambiente"),
    ("Mufla Digital de Alta Temperatura 1200°C", "INSTRUMENTO_DIGITAL", "unidad", 3, 32000.00, "Ambiente"),
    ("Extractor Soxhlet para Grasas en Semillas", "INSTRUMENTO_DIGITAL", "unidad", 3, 11800.00, "Ambiente"),

    # Vidriería y Accesorios de Laboratorio
    ("Probeta Graduada de Vidrio Borosilicato 100 ml", "VIDRIERIA", "piezas", 1, 145.00, "Ambiente"),
    ("Probeta Graduada de Vidrio Borosilicato 500 ml", "VIDRIERIA", "piezas", 1, 290.00, "Ambiente"),
    ("Matraz Erlenmeyer Boca Angosta 250 ml", "VIDRIERIA", "piezas", 1, 120.00, "Ambiente"),
    ("Matraz Erlenmeyer Boca Angosta 500 ml", "VIDRIERIA", "piezas", 1, 185.00, "Ambiente"),
    ("Vaso de Precipitados Griffin 250 ml", "VIDRIERIA", "piezas", 1, 95.00, "Ambiente"),
    ("Vaso de Precipitados Griffin 600 ml", "VIDRIERIA", "piezas", 1, 150.00, "Ambiente"),
    ("Pipeta Volumétrica de Vidrio 5 ml Clase A", "VIDRIERIA", "piezas", 1, 110.00, "Ambiente"),
    ("Pipeta Volumétrica de Vidrio 10 ml Clase A", "VIDRIERIA", "piezas", 1, 130.00, "Ambiente"),
    ("Pipeta Volumétrica de Vidrio 25 ml Clase A", "VIDRIERIA", "piezas", 1, 175.00, "Ambiente"),
    ("Bureta Graduada con Llave de Teflón 50 ml", "VIDRIERIA", "piezas", 2, 490.00, "Ambiente"),
    ("Embudo de Vidrio Vástago Largo 75 mm", "VIDRIERIA", "piezas", 1, 85.00, "Ambiente"),
    ("Embudo Büchner de Porcelana 90 mm", "VIDRIERIA", "piezas", 2, 320.00, "Ambiente"),
    ("Kitasato para Filtración al Vacío 1000 ml", "VIDRIERIA", "piezas", 2, 440.00, "Ambiente"),
    ("Desecador de Vidrio con Placa de Porcelana", "VIDRIERIA", "piezas", 2, 2800.00, "Ambiente"),
    ("Frasco Gotero Ámbar con Pipeta 60 ml", "VIDRIERIA", "piezas", 1, 45.00, "Ambiente"),
    ("Cápsula de Porcelana Fondo Plano 100 ml", "VIDRIERIA", "piezas", 2, 95.00, "Ambiente"),
    ("Crisol de Porcelana con Tapa 30 ml", "VIDRIERIA", "piezas", 2, 115.00, "Ambiente"),
    ("Mortero de Ágata con Mano 75 mm", "VIDRIERIA", "piezas", 2, 1450.00, "Ambiente"),
    ("Tubos de Ensayo 16x150 mm Vidrio Neutro", "VIDRIERIA", "cajas", 1, 260.00, "Ambiente"),
    ("Gradilla Metálica para 40 Tubos de Ensayo", "VIDRIERIA", "piezas", 1, 190.00, "Ambiente"),
    ("Portaobjetos y Cubreobjetos para Microscopio", "VIDRIERIA", "cajas", 1, 140.00, "Ambiente"),
    ("Varilla de Agitación de Vidrio 20 cm", "VIDRIERIA", "piezas", 1, 25.00, "Ambiente"),
    ("Pinzas para Crisol de Acero Inoxidable", "VIDRIERIA", "piezas", 2, 160.00, "Ambiente"),
    ("Soporte Universal con Nuez y Pinza", "VIDRIERIA", "piezas", 1, 380.00, "Ambiente"),
    ("Piseta Plástica de Polietileno 500 ml", "VIDRIERIA", "piezas", 1, 60.00, "Ambiente")
]

def poblar_insumos(minimo=105):
    print(f"\n[*] Generando e insertando catálogo de {minimo} insumos agrícolas en public.insumos...")
    with engine.begin() as conn:
        existentes_sku = set(r[0] for r in conn.execute(text("SELECT codigo_sku FROM public.insumos")).fetchall())
        
        insertados = 0
        idx = 1
        
        # Iterar sobre el catálogo base y generar variantes si se requieren más de 100
        while insertados < minimo:
            item_base = CATALOGO_INSUMOS[(idx - 1) % len(CATALOGO_INSUMOS)]
            nom_base, tipo, u_med, zona_orig, costo_base, temp_alm = item_base
            
            lote_num = idx // len(CATALOGO_INSUMOS)
            if lote_num == 0:
                sku = f"INS-AGR-{idx:03d}"
                nombre = nom_base
            else:
                sku = f"INS-AGR-{idx:03d}"
                nombre = f"{nom_base} (Grado Técnico Lote-{lote_num + 1})"
                
            idx += 1
            if sku in existentes_sku:
                continue
            existentes_sku.add(sku)
            
            # Stock y costos con pequeña variación
            stock = round(random.uniform(5.0, 150.0), 1)
            costo = round(Decimal(costo_base) * Decimal(random.uniform(0.9, 1.25)), 2)
            
            # Fechas de caducidad
            dias_venc = random.randint(-40, 720) # Algunos vencidos, algunos por vencer, mayoría vigentes
            f_ingreso = date.today() - timedelta(days=random.randint(60, 360))
            f_caducidad = date.today() + timedelta(days=dias_venc) if tipo in ("REACTIVO", "MATERIAL_BIOLOGICO") else None
            
            num_lote = f"LOT-2026-X{random.randint(100, 999)}" if f_caducidad else "S/L"
            
            conn.execute(text("""
                INSERT INTO public.insumos (
                    codigo_sku, nombre, tipo, stock_actual, unidad_medida,
                    id_zona_origen, numero_lote, fecha_ingreso, fecha_caducidad,
                    temperatura_almacen, costo_unitario, activo, created_at, updated_at
                ) VALUES (
                    :sku, :nombre, :tipo, :stock, :unidad_medida,
                    :zona_orig, :num_lote, :f_ingreso, :f_caducidad,
                    :temp_alm, :costo, true, NOW(), NOW()
                )
            """), {
                "sku": sku,
                "nombre": nombre,
                "tipo": tipo,
                "stock": stock,
                "unidad_medida": u_med,
                "zona_orig": zona_orig,
                "num_lote": num_lote,
                "f_ingreso": f_ingreso,
                "f_caducidad": f_caducidad,
                "temp_alm": temp_alm,
                "costo": costo
            })
            insertados += 1
            
    print(f"[OK] {insertados} insumos agrícolas registrados correctamente.")


# =============================================================================
# 3. GENERADOR DE MOVIMIENTOS DE INVENTARIO
# =============================================================================
MOTIVOS_MOVIMIENTO = {
    "ENTRADA": [
        "Recepción de pedido ordinario semestral",
        "Donación de insumos para proyecto de investigación CONAHCYT",
        "Reposición de stock crítico de laboratorio",
        "Ingreso de nuevo instrumental certificado",
        "Compra directa para prácticas de fitopatología y suelos"
    ],
    "USO_PRACTICA": [
        "Práctica docente: Análisis químico de fertilidad de suelos y CIC",
        "Práctica de campo: Medición de conductividad y pH en solución nutritiva",
        "Ensayo experimental: Aislamiento e inoculación de cepas fúngicas",
        "Práctica de Fisiología Vegetal: Determinación de clorofila y radiación PAR",
        "Práctica de Botánica Agrícola: Tinción celular y microscopía óptica",
        "Evaluación de calidad de grano en laboratorio de poscosecha",
        "Práctica de Propagación: Enraizamiento de estacas leñosas con hormonas"
    ],
    "SALIDA": [
        "Préstamo temporal para toma de muestras en invernadero 4",
        "Uso en campo experimental El Huerto para medición in situ",
        "Préstamo a brigada estudiantil para muestreo de suelos ejidales"
    ],
    "MERMA": [
        "Rotura accidental durante lavado en tarja de zona teórica",
        "Descarte por vencimiento de reactivo hidroscópico",
        "Fisura por choque térmico en matraz durante calentamiento",
        "Contaminación biológica cruzada de placa Petri",
        "Derrame accidental durante titulación ácido-base"
    ]
}

def poblar_movimientos_insumo(cantidad=160):
    print(f"\n[*] Generando {cantidad} movimientos en public.movimientos_insumo...")
    with engine.begin() as conn:
        insumos = conn.execute(text("SELECT id, costo_unitario FROM public.insumos")).fetchall()
        usuarios = conn.execute(text("SELECT id FROM public.usuarios")).fetchall()
        
        if not insumos:
            print("[!] No hay insumos registrados para generar movimientos.")
            return

        id_usuarios = [u[0] for u in usuarios] if usuarios else [None]
        
        for i in range(cantidad):
            insumo_id, costo = random.choice(insumos)
            user_id = random.choice(id_usuarios)
            
            tipo = random.choices(["ENTRADA", "USO_PRACTICA", "SALIDA", "MERMA"], weights=[20, 60, 10, 10])[0]
            motivo = random.choice(MOTIVOS_MOVIMIENTO[tipo])
            
            if tipo == "ENTRADA":
                cant = round(random.uniform(5.0, 50.0), 1)
            elif tipo == "USO_PRACTICA":
                cant = round(random.uniform(0.5, 12.0), 1)
            elif tipo == "SALIDA":
                cant = round(random.uniform(1.0, 3.0), 0)
            else: # MERMA
                cant = round(random.uniform(0.2, 2.0), 1)
                
            # Fecha distribuida en 2026
            dias_atras = random.randint(1, 260)
            horas_offset = random.randint(7, 19)
            fecha_mov = datetime.now() - timedelta(days=dias_atras, hours=horas_offset)
            
            conn.execute(text("""
                INSERT INTO public.movimientos_insumo (
                    id_insumo, id_usuario, tipo_movimiento, cantidad, fecha_hora, motivo
                ) VALUES (
                    :id_insumo, :id_usuario, :tipo_movimiento, :cantidad, :fecha_hora, :motivo
                )
            """), {
                "id_insumo": insumo_id,
                "id_usuario": user_id,
                "tipo_movimiento": tipo,
                "cantidad": cant,
                "fecha_hora": fecha_mov,
                "motivo": motivo
            })
            
    print(f"[OK] {cantidad} movimientos de inventario registrados exitosamente.")


# =============================================================================
# 4. GENERADOR DE ALERTAS DE SEGURIDAD (Data Mart 1)
# =============================================================================
ALERTAS_TIPOS = [
    ("INTRUSION_ZONA_ROJA", "CRITICA", 3, "Intrusión no autorizada detectada en Cabina de Bioseguridad (Zona Roja) sin acreditar protocolo."),
    ("INTRUSION_ZONA_ROJA", "ALTA", 3, "Acceso a zona de reactivos peligrosos fuera del horario autorizado."),
    ("AFORO_EXCEDIDO", "MEDIA", 2, "Aforo máximo excedido en Mesa de Suelos: 14 personas detectadas (límite 12)."),
    ("AFORO_EXCEDIDO", "MEDIA", 3, "Aforo de seguridad excedido en Zona Roja: 6 personas en área de cultivo (límite 4)."),
    ("AFORO_EXCEDIDO", "BAJA", 1, "Aforo transitorio excedido en área de casilleros y teoría."),
    ("SABOTAJE_ARUCO", "ALTA", 2, "Oclusión visual detectada en Marcador ArUco ID-11 (Mesa de Suelos) por más de 10 segundos."),
    ("SABOTAJE_ARUCO", "CRITICA", 3, "Desplazamiento físico o giro irregular de Marcador ArUco ID-21 (Cabina Bioseguridad)."),
    ("SABOTAJE_ARUCO", "MEDIA", 2, "Intento de remoción de marcador adherido a instrumental de precisión ID-40."),
    ("DESGASTE_ANOMALO", "BAJA", 1, "Baja reflectancia detectada en marcador de entrada por polvo acumulado."),
    ("MOVIMIENTO_SOSPECHOSO", "MEDIA", 2, "Permanencia prolongada sin actividad de laboratorio frente a vitrina de reactivos."),
    ("ACCESO_NO_AUTORIZADO", "ALTA", 3, "Intento de ingreso con credencial digital con estado 'Suspendido' o 'Pendiente'.")
]

RESOLUCIONES = [
    "Personal laboratorista verificó y desalojó a los alumnos no acreditados.",
    "Se reacomodó al grupo de práctica respetando el aforo de 12 personas.",
    "El marcador fiduciario fue despejado de mochilas y prendas que lo cubrían.",
    "Se calibró nuevamente el sensor y se confirmó autenticidad del marcador.",
    "El alumno acreditó su identidad con el encargado de turno y se registró acceso manual.",
    "Falsa alarma provocada por sombra de equipo de medición portátil.",
    "Se notificó al docente titular para apercibir al alumno sobre el protocolo de bioseguridad."
]

def poblar_alertas_seguridad(cantidad=115):
    print(f"\n[*] Insertando {cantidad} alertas de seguridad en public.alertas_seguridad...")
    with engine.begin() as conn:
        usuarios = conn.execute(text("SELECT id FROM public.usuarios")).fetchall()
        id_usuarios = [u[0] for u in usuarios] if usuarios else [None]
        
        # Buscar laboratoristas o administradores para 'atendida_por'
        admins = conn.execute(text("SELECT id FROM public.usuarios WHERE id_rol IN (1, 4)")).fetchall()
        id_admins = [a[0] for a in admins] if admins else id_usuarios
        
        for _ in range(cantidad):
            tipo, severidad, zona, desc_base = random.choice(ALERTAS_TIPOS)
            user_id = random.choice(id_usuarios) if random.random() > 0.15 else None
            admin_id = random.choice(id_admins) if id_admins else None
            
            dias_atras = random.randint(1, 270)
            hora_alerta = random.randint(7, 21)
            ts_alerta = datetime.now() - timedelta(days=dias_atras, hours=hora_alerta, minutes=random.randint(0, 59))
            
            resuelta = random.random() < 0.88 # 88% de alertas resueltas
            if resuelta:
                ts_res = ts_alerta + timedelta(minutes=random.randint(2, 45))
                nota_res = random.choice(RESOLUCIONES)
            else:
                ts_res = None
                nota_res = None
                admin_id = None
                
            camara = "CAM_02_AREAS" if zona in (2, 3) else "CAM_01_ACCESO"
            
            conn.execute(text("""
                INSERT INTO public.alertas_seguridad (
                    tipo_alerta, nivel_severidad, id_zona, id_usuario, id_camara,
                    timestamp_alerta, descripcion, resuelta, atendida_por,
                    fecha_resolucion, notas_resolucion, created_at
                ) VALUES (
                    :tipo_alerta, :nivel_severidad, :id_zona, :id_usuario, :id_camara,
                    :timestamp_alerta, :descripcion, :resuelta, :atendida_por,
                    :fecha_resolucion, :notas_resolucion, :created_at
                )
            """), {
                "tipo_alerta": tipo,
                "nivel_severidad": severidad,
                "id_zona": zona,
                "id_usuario": user_id,
                "id_camara": camara,
                "timestamp_alerta": ts_alerta,
                "descripcion": f"{desc_base} (Ref #{random.randint(1000, 9999)})",
                "resuelta": resuelta,
                "atendida_por": admin_id,
                "fecha_resolucion": ts_res,
                "notas_resolucion": nota_res,
                "created_at": ts_alerta
            })
            
    print(f"[OK] {cantidad} alertas de seguridad registradas correctamente.")


# =============================================================================
# EJECUCIÓN PRINCIPAL
# =============================================================================
if __name__ == "__main__":
    print("=" * 75)
    print("  POBLACIÓN MASIVA DE DATOS PARA PROYECTO AGRONOMÍA E9")
    print("=" * 75)
    
    poblar_usuarios(cantidad=115)
    poblar_insumos(minimo=110)
    poblar_movimientos_insumo(cantidad=180)
    poblar_alertas_seguridad(cantidad=125)
    
    print("\n" + "=" * 75)
    print("  EJECUTANDO PIPELINE ETL HACIA EL DATA WAREHOUSE (dw)")
    print("=" * 75)
    ejecutar_etl_completo()
    print("\n[ÉXITO TOTAL] Todas las tablas han sido pobladas con más de 100 registros.")
