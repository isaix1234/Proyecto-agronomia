import os
import docx
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

def set_cell_background(cell, hex_color):
    shading_elm = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    cell._tc.get_or_add_tcPr().append(shading_elm)

def set_cell_margins(cell, top=100, bottom=100, left=150, right=150):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement('w:tcMar')
    for m, val in [('top', top), ('bottom', bottom), ('left', left), ('right', right)]:
        node = OxmlElement(f'w:{m}')
        node.set(qn('w:w'), str(val))
        node.set(qn('w:type'), 'dxa')
        tcMar.append(node)
    tcPr.append(tcMar)

def add_header_styled(doc, text, level):
    h = doc.add_heading(text, level=level)
    h.paragraph_format.keep_with_next = True
    h.paragraph_format.space_before = Pt(14 if level==1 else (10 if level==2 else 6))
    h.paragraph_format.space_after = Pt(4)
    run = h.runs[0]
    run.font.name = 'Arial'
    if level == 1:
        run.font.size = Pt(16)
        run.bold = True
        run.font.color.rgb = RGBColor(15, 23, 42) # Slate 900
    elif level == 2:
        run.font.size = Pt(13)
        run.bold = True
        run.font.color.rgb = RGBColor(15, 118, 110) # Teal Corporativo #0F766E
    elif level == 3:
        run.font.size = Pt(11)
        run.bold = True
        run.font.color.rgb = RGBColor(51, 65, 85) # Slate 700
    return h

def add_p(doc, text="", bold_prefix="", italic=False, space_after=5):
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = 1.15
    p.paragraph_format.space_after = Pt(space_after)
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    if bold_prefix:
        r_pre = p.add_run(bold_prefix)
        r_pre.font.name = 'Arial'
        r_pre.font.size = Pt(10)
        r_pre.bold = True
        r_pre.font.color.rgb = RGBColor(15, 23, 42)
    if text:
        r_text = p.add_run(text)
        r_text.font.name = 'Arial'
        r_text.font.size = Pt(10)
        r_text.italic = italic
        r_text.font.color.rgb = RGBColor(51, 65, 85)
    return p

def add_callout(doc, title, text, bg_color="F0FDFA", border_color="0F766E"):
    table = doc.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = table.cell(0, 0)
    set_cell_background(cell, bg_color)
    set_cell_margins(cell, top=140, bottom=140, left=200, right=200)
    
    tcPr = cell._tc.get_or_add_tcPr()
    borders = parse_xml(f'<w:tcBorders {nsdecls("w")}><w:left w:val="single" w:sz="24" w:space="0" w:color="{border_color}"/><w:top w:val="none"/><w:right w:val="none"/><w:bottom w:val="none"/></w:tcBorders>')
    tcPr.append(borders)
    
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(3)
    r1 = p.add_run(title + "\n")
    r1.font.name = 'Arial'
    r1.font.size = Pt(10.5)
    r1.bold = True
    r1.font.color.rgb = RGBColor(15, 118, 110)
    
    r2 = p.add_run(text)
    r2.font.name = 'Arial'
    r2.font.size = Pt(9.5)
    r2.font.color.rgb = RGBColor(30, 41, 59)
    doc.add_paragraph().paragraph_format.space_after = Pt(4)

def add_image_box(doc, img_path, caption, width=Inches(3.8)):
    if os.path.exists(img_path):
        p_img = doc.add_paragraph()
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.paragraph_format.space_before = Pt(8)
        p_img.paragraph_format.space_after = Pt(3)
        p_img.add_run().add_picture(img_path, width=width)
        
        p_cap = doc.add_paragraph()
        p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cap.paragraph_format.space_after = Pt(10)
        r_cap = p_cap.add_run(caption)
        r_cap.font.name = 'Arial'
        r_cap.font.size = Pt(9)
        r_cap.italic = True
        r_cap.font.color.rgb = RGBColor(100, 116, 139)

def generate_document():
    doc = Document()
    
    for section in doc.sections:
        section.top_margin = Inches(1)
        section.bottom_margin = Inches(1)
        section.left_margin = Inches(1)
        section.right_margin = Inches(1)
        
    print("[*] Escribiendo Portada Oficial...")
    p_inst = doc.add_paragraph()
    p_inst.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p_inst.add_run("TECNOLÓGICO NACIONAL DE MÉXICO\nINSTITUTO TECNOLÓGICO DE TIZIMÍN\n")
    r.font.name = 'Arial'
    r.font.size = Pt(14)
    r.bold = True
    r.font.color.rgb = RGBColor(15, 23, 42)
    
    r_sub = p_inst.add_run("DEPARTAMENTO DE SISTEMAS Y COMPUTACIÓN\nINGENIERÍA EN TECNOLOGÍAS DE LA INFORMACIÓN Y COMUNICACIONES\n")
    r_sub.font.name = 'Arial'
    r_sub.font.size = Pt(11)
    r_sub.font.color.rgb = RGBColor(71, 85, 105)
    
    p_div = doc.add_paragraph()
    p_div.paragraph_format.space_before = Pt(25)
    p_div.paragraph_format.space_after = Pt(15)
    p_div.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_mat = p_div.add_run("ADMINISTRACIÓN DE DATOS EN DISPOSITIVOS MÓVILES\nUNIDAD 4: INTEGRACIÓN Y OPTIMIZACIÓN FINAL\n")
    r_mat.font.name = 'Arial'
    r_mat.font.size = Pt(13)
    r_mat.bold = True
    r_mat.font.color.rgb = RGBColor(15, 118, 110)
    
    p_tit = doc.add_paragraph()
    p_tit.paragraph_format.space_before = Pt(15)
    p_tit.paragraph_format.space_after = Pt(15)
    p_tit.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_tit = p_tit.add_run("DOCUMENTACIÓN TÉCNICA Y MANUAL DE USUARIO\nAgroVision\n")
    r_tit.font.name = 'Arial'
    r_tit.font.size = Pt(22)
    r_tit.bold = True
    r_tit.font.color.rgb = RGBColor(15, 23, 42)
    
    r_subtit = p_tit.add_run("Plataforma Integral de Visión Artificial, Control Biométrico de Aforo\ny Trazabilidad Digital de Insumos bajo Norma ISO/IEC 17025")
    r_subtit.font.name = 'Arial'
    r_subtit.font.size = Pt(11)
    r_subtit.italic = True
    r_subtit.font.color.rgb = RGBColor(100, 116, 139)
    
    p_comp = doc.add_paragraph()
    p_comp.paragraph_format.space_before = Pt(30)
    p_comp.paragraph_format.space_after = Pt(10)
    p_comp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_comp = p_comp.add_run("DESPLIEGUE EN DISPOSITIVO FÍSICO: XIAOMI REDMI PAD SE (ANDROID 15 / HYPEROS 2)\nVOLUMEN INTEGRADO: MANUAL TÉCNICO Y MANUAL DE USUARIO")
    r_comp.font.name = 'Arial'
    r_comp.font.size = Pt(11)
    r_comp.bold = True
    r_comp.font.color.rgb = RGBColor(30, 41, 59)
    
    p_aut = doc.add_paragraph()
    p_aut.paragraph_format.space_before = Pt(40)
    p_aut.paragraph_format.space_after = Pt(5)
    p_aut.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_aut = p_aut.add_run("EQUIPO DE DESARROLLO E9:\nRussell • Andrés • Keeyli • Nefy\n\nFecha de Entrega: 23 y 24 de Noviembre de 2026\nTizimín, Yucatán, México")
    r_aut.font.name = 'Arial'
    r_aut.font.size = Pt(10)
    r_aut.font.color.rgb = RGBColor(71, 85, 105)
    
    doc.add_page_break()
    
    # INDICE
    print("[*] Escribiendo Índice...")
    add_header_styled(doc, "ÍNDICE GENERAL DE CONTENIDO", level=1)
    
    indice_items = [
        ("SECCIÓN 1: MANUAL TÉCNICO DE INSTALACIÓN, ARQUITECTURA Y DESPLIEGUE", ""),
        ("1.1 Introducción y Arquitectura General del Sistema", "3"),
        ("1.2 Topología de Red y Comunicación del Ecosistema", "4"),
        ("1.3 Requerimientos de Hardware y Software del Entorno", "5"),
        ("1.4 Configuración y Despliegue del Servidor Backend Flask", "6"),
        ("1.5 Compilación de la Aplicación Móvil en Flutter (APK Nativo)", "7"),
        ("1.6 Despliegue e Instalación en Dispositivo Físico Xiaomi Redmi Pad SE", "8"),
        ("1.7 Persistencia Híbrida y Sincronización en Segundo Plano", "9"),
        ("1.8 Catálogo de Endpoints de la API REST y Serialización JSON/XML", "10"),
        ("1.9 Análisis Exhaustivo de Widgets Esenciales de Flutter Empleados", "11"),
        ("1.10 Sistema de Validaciones Rigurosas de Datos y Manejo de Errores", "13"),
        ("SECCIÓN 2: MANUAL DE USUARIO OPERATIVO EN DISPOSITIVO FÍSICO", ""),
        ("2.1 Introducción y Perfiles de Usuario del Sistema", "14"),
        ("2.2 Inicio de Sesión y Auto-Detección de Servidor en la Red", "15"),
        ("2.3 Centro de Mando / Dashboard: KPIs, Aforo y Estado Híbrido", "16"),
        ("2.4 Protocolo de Alerta Crítica de Aforo (>80%) con Alarma Sonora y Háptica", "18"),
        ("2.5 Monitoreo Dual de Cámaras en Vivo (Tapo C200 y Visión ArUco)", "19"),
        ("2.6 Gestión de Insumos: Formulario de Alta con Autogeneración de SKU", "21"),
        ("2.7 Bloqueo de Bioseguridad ISO/IEC 17025 para Reactivos Caducados", "22"),
        ("2.8 Trazabilidad Histórica de Insumos (Prácticas, Salidas, Mermas, Entradas)", "23"),
        ("2.9 Visor Forense de Evidencias Fotográficas (HU7 con Zoom Interactivo)", "24"),
        ("2.10 Credencial Digital QR de Acceso para Quioscos y Torniquetes", "25"),
        ("2.11 Panel de Configuración, Diagnóstico y Escáner de Cámaras", "26"),
        ("2.12 Solución de Problemas Frecuentes (Troubleshooting) y Buenas Prácticas", "27"),
        ("SECCIÓN 3: CONCLUSIONES, RETOS DE INGENIERÍA Y TRABAJO FUTURO", "28")
    ]
    
    t_ind = doc.add_table(rows=len(indice_items), cols=2)
    t_ind.alignment = WD_TABLE_ALIGNMENT.CENTER
    for idx, (tit, pag) in enumerate(indice_items):
        r0 = t_ind.rows[idx].cells[0].paragraphs[0].add_run(tit)
        r0.font.name = 'Arial'
        r0.font.size = Pt(9.5)
        if "SECCIÓN" in tit:
            r0.bold = True
            r0.font.color.rgb = RGBColor(15, 118, 110)
            set_cell_background(t_ind.rows[idx].cells[0], "F0FDFA")
            set_cell_background(t_ind.rows[idx].cells[1], "F0FDFA")
        else:
            r0.font.color.rgb = RGBColor(51, 65, 85)
            
        r1 = t_ind.rows[idx].cells[1].paragraphs[0].add_run(pag)
        r1.font.name = 'Arial'
        r1.font.size = Pt(9.5)
        r1.font.color.rgb = RGBColor(100, 116, 139)
        t_ind.rows[idx].cells[1].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.RIGHT
        
    doc.add_page_break()
    
    # SECCIÓN 1: MANUAL TÉCNICO
    print("[*] Redactando Sección 1: Manual Técnico...")
    add_header_styled(doc, "SECCIÓN 1: MANUAL TÉCNICO: ARQUITECTURA, INSTALACIÓN Y DESPLIEGUE", level=1)
    
    add_header_styled(doc, "1.1 Introducción y Arquitectura General del Sistema", level=2)
    add_p(doc, "El presente manual técnico detalla la arquitectura de software, la topología de red y los procedimientos de compilación, despliegue físico y administración de datos de la plataforma AgroVision. Diseñada como una solución de base tecnológica para el Laboratorio de Docencia e Investigación Agronómica del Instituto Tecnológico de Tizimín, la plataforma resuelve la necesidad crítica de automatizar la seguridad biológica, el control de aforo perimetral y la trazabilidad de sustancias químicas bajo normas internacionales como la ISO/IEC 17025:2017.")
    add_p(doc, "La arquitectura se compone de tres capas desacopladas pero estrechamente integradas: 1) La Capa de Sensado y Visión Artificial basada en cámaras IP Wi-Fi (Tapo C200) que transmiten video en tiempo real vía protocolo RTSP y ejecutan algoritmos de reconocimiento facial (YuNet/SFace) y detección de cuadriláteros fiduciales (ArUco 4x4) con tolerancia a sabotajes y oclusión; 2) La Capa Central de Servicios y Persistencia Híbrida desarrollada en Python con Flask, orquestando una base de datos local SQLite en el borde (Edge Computing) y sincronización transaccional hacia PostgreSQL en Supabase; y 3) La Capa de Cliente Móvil desarrollada en el framework Flutter (Dart), compilada nativamente para teléfonos y tabletas Android físicos (desplegada en Xiaomi Redmi Pad SE con Android 15 / Xiaomi HyperOS 2).")

    add_callout(doc, "PRINCIPIO ARQUITECTÓNICO DE RESILIENCIA EN EL BORDE (EDGE-FIRST)", 
                "A diferencia de soluciones comerciales dependientes al 100% de la nube, AgroVision prioriza la ejecución de lógica de negocio y persistencia en la red local. Si el punto de acceso móvil o la conexión a internet fallan, la aplicación móvil y el servidor continúan registrando aforos, intrusiones y salidas de reactivos en SQLite con latencia inferior a 45 milisegundos. Al reanudarse la red, un demonio en segundo plano replica automáticamente los datos hacia Supabase.",
                bg_color="F8FAFC", border_color="0F766E")

    add_header_styled(doc, "1.2 Topología de Red y Comunicación del Ecosistema", level=2)
    add_p(doc, "La comunicación entre los nodos del sistema se estructura bajo una Red de Área Local (WLAN) de 2.4 GHz provista por un router local o un punto de acceso móvil institucional. La siguiente tabla sintetiza la matriz de direcciones IP, puertos y protocolos asignados:")

    t_top = doc.add_table(rows=5, cols=4)
    t_top.alignment = WD_TABLE_ALIGNMENT.CENTER
    headers = ["Componente", "Dirección IP / Host", "Puerto / Protocolo", "Función Operativa"]
    for i, h in enumerate(headers):
        cell = t_top.rows[0].cells[i]
        set_cell_background(cell, "0F172A")
        set_cell_margins(cell, top=100, bottom=100, left=120, right=120)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(h)
        r.bold = True
        r.font.name = 'Arial'
        r.font.size = Pt(9)
        r.font.color.rgb = RGBColor(255, 255, 255)
        
    filas_top = [
        ("Servidor Central (Laptop / Estación)", "192.168.0.52 (o 127.0.0.1)", "5000 / HTTP (REST)", "API Central Flask, Motor ArUco, SQLite Local"),
        ("Cámara 1 (Puerta de Acceso)", "192.168.0.233 (Tapo C200)", "554 / RTSP H.264", "Conteo dinámico de aforo y reconocimiento facial"),
        ("Cámara 2 (Mesa de Reactivos)", "192.168.0.223 (Tapo C200)", "554 / RTSP H.264", "Supervisión de zonas ArUco y estantes químicos"),
        ("Dispositivo Físico (Xiaomi Redmi Pad SE)", "192.168.0.x (DHCP / USB ADB)", "Salida HTTP hacia :5000", "App Flutter cliente con recepción de alertas y visor")
    ]
    for r_idx, f_data in enumerate(filas_top):
        for c_idx, val in enumerate(f_data):
            cell = t_top.rows[r_idx+1].cells[c_idx]
            set_cell_background(cell, "F8FAFC" if r_idx%2==0 else "FFFFFF")
            set_cell_margins(cell, top=80, bottom=80, left=100, right=100)
            p = cell.paragraphs[0]
            r = p.add_run(val)
            r.font.name = 'Arial'
            r.font.size = Pt(8.5)
            r.font.color.rgb = RGBColor(51, 65, 85)

    doc.add_paragraph().paragraph_format.space_after = Pt(8)

    add_header_styled(doc, "1.3 Requerimientos de Hardware y Software del Entorno", level=2)
    add_p(doc, "Para asegurar un desempeño óptimo sin latencia en la transmisión de video ni degradación de cuadros por segundo en la aplicación móvil, se han estandarizado los siguientes requerimientos técnicos:")
    add_p(doc, "• Estación de Control / Servidor Local: Computadora con procesador Intel Core i3 (10ma generación) o AMD Ryzen 3 en adelante; mínimo 8 GB de memoria RAM; sistema operativo Windows 10/11 o Linux Ubuntu 22.04 LTS; adaptador de red Wi-Fi 802.11 b/g/n a 2.4 GHz.")
    add_p(doc, "• Dispositivo Móvil Físico para Demostración: Tableta Xiaomi Redmi Pad SE (Modelo 23073RPBFG) ejecutando Android 15 con Xiaomi HyperOS 2 (versión OS2.0.209.0.VMUMIXM), procesador Qualcomm Snapdragon 680 octa-core, 8 GB de memoria RAM y pantalla IPS de 1200x1920 píxeles.")
    add_p(doc, "• Cámaras de Videovigilancia IP: Cámaras Tapo C200 Full HD 1080p con soporte para protocolo estándar RTSP (Real Time Streaming Protocol) y autenticación mediante cuenta de usuario de cámara configurada en la aplicación oficial de Tapo.")
    add_p(doc, "• Herramientas de Desarrollo Requeridas: Flutter SDK versión 3.22.x o superior; Dart SDK versión 3.4.x o superior; Android SDK Platform-Tools con ejecutable adb configurado en el PATH; Python 3.10 o 3.11 con módulos de OpenCV, SQLAlchemy, Flask y Pillow.")

    add_header_styled(doc, "1.4 Configuración y Despliegue del Servidor Backend Flask", level=2)
    add_p(doc, "El backend se ejecuta mediante la arquitectura de blueprints modular. Para poner en marcha el servidor en un entorno local o de demostración, siga los siguientes pasos de ingeniería:")
    add_p(doc, "Paso 1: Validar el archivo de variables de entorno (.env) con los parámetros de red y credenciales de streaming:")
    add_callout(doc, "ARCHIVO DE CONFIGURACIÓN (.env)", 
                "FLASK_ENV=development\nFLASK_DEBUG=1\nSERVER_HOST=0.0.0.0\nSERVER_PORT=5000\nTAPO_USER=tu_usuario_tapo\nTAPO_PASSWORD=tu_password_tapo\nCAM1_RTSP_URL=rtsp://user:pass@192.168.0.233:554/stream1\nCAM2_RTSP_URL=rtsp://user:pass@192.168.0.223:554/stream1\nSUPABASE_DB_URL=postgresql://postgres.vjndwlqkvkxlfdtotknu:...@aws-0-us-east-1.pooler.supabase.com:5432/postgres\nSQLITE_LOCAL_PATH=backend/laboratorio_agronomia.db",
                bg_color="F8FAFC", border_color="64748B")

    add_p(doc, "Paso 2: Instalación de dependencias del backend: pip install -r requirements.txt", bold_prefix="Comando: ", italic=True)
    add_p(doc, "Paso 3: Inicialización de la base de datos híbrida y tablas dimensionales: python backend/init_db.py", bold_prefix="Comando: ", italic=True)
    add_p(doc, "Paso 4: Puesta en marcha del servidor en modo abierto a la red local (0.0.0.0:5000 para escuchar peticiones de dispositivos físicos externos): python backend/app.py", bold_prefix="Comando: ", italic=True)

    add_header_styled(doc, "1.5 Compilación de la Aplicación Móvil en Flutter (APK Nativo)", level=2)
    add_p(doc, "La aplicación móvil se compila de manera anticipada (Ahead-Of-Time - AOT) para arquitectura ARM64 mediante el SDK de Flutter:")
    add_p(doc, "1. Acceder a la carpeta del proyecto móvil: Set-Location mobile_flutter")
    add_p(doc, "2. Limpieza de dependencias: flutter clean && flutter pub get")
    add_p(doc, "3. Verificación de análisis estático del código (0 advertencias y 0 errores): flutter analyze")
    add_p(doc, "4. Compilación del binario Android de depuración: flutter build apk --debug (Generado en: mobile_flutter/build/app/outputs/flutter-apk/app-debug.apk).")

    add_header_styled(doc, "1.6 Despliegue e Instalación en Dispositivo Físico Xiaomi Redmi Pad SE", level=2)
    add_p(doc, "Para dar cumplimiento obligatorio al Criterio 1 de la Rúbrica de Evaluación (Ejecución fluida en un dispositivo Android real), se emplea el Android Debug Bridge (ADB):")
    add_p(doc, "Paso 1: Habilitar en el dispositivo Xiaomi Redmi Pad SE las Opciones de Desarrollador y activar la casilla 'Depuración por USB' e 'Instalar aplicaciones vía USB'.")
    add_p(doc, "Paso 2: Conectar la tableta mediante cable USB a la computadora. Validar la conexión en terminal ejecutando: adb devices. La salida esperada confirma el identificador del dispositivo (ej. 'a84708ea device').")
    add_p(doc, "Paso 3: Instalar o actualizar el binario en el dispositivo físico:")
    add_p(doc, 'adb install -r "mobile_flutter/build/app/outputs/flutter-apk/app-debug.apk"', bold_prefix="Comando: ", italic=True)

    add_header_styled(doc, "1.7 Persistencia Híbrida y Sincronización en Segundo Plano", level=2)
    add_p(doc, "El Motor Híbrido de Persistencia implementado en backend/database.py y backend/services/sync_service.py garantiza la operación continua del laboratorio ante contingencias de red:")
    add_p(doc, "Mecanismo de Detección de Conectividad: Al arrancar el backend o recibir una transacción, una rutina ligera realiza un sondeo TCP con timeout de 1.8 segundos hacia el puerto 5432 de Supabase. Si el puerto responde, el sistema opera en MODO NUBE (Supabase PostgreSQL). Si el socket se cierra o agota el tiempo de espera, conmuta de inmediato y de forma transparente a MODO LOCAL EDGE (SQLite local en backend/laboratorio_agronomia.db).")
    add_p(doc, "Demonio de Sincronización Asíncrona (SyncDaemon): Un hilo independiente en segundo plano monitorea periódicamente la disponibilidad de red. Cuando el laboratorio recupera conectividad sin restricciones, el demonio extrae todos los registros acumulados en SQLite y ejecuta transacciones UPSERT en Supabase, garantizando CERO pérdida de datos.")

    add_header_styled(doc, "1.8 Catálogo de Endpoints de la API REST y Serialización JSON/XML", level=2)
    add_p(doc, "La aplicación móvil consume y transmite datos en formatos estructurados estándar JSON y XML. A continuación se resume la matriz de endpoints del servidor Flask:")

    t_end = doc.add_table(rows=8, cols=4)
    t_end.alignment = WD_TABLE_ALIGNMENT.CENTER
    h_end = ["Método", "Ruta / Endpoint", "Formato de Datos", "Propósito en la App Móvil"]
    for i, h in enumerate(h_end):
        cell = t_end.rows[0].cells[i]
        set_cell_background(cell, "0F172A")
        set_cell_margins(cell, top=100, bottom=100, left=100, right=100)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(h)
        r.bold = True
        r.font.name = 'Arial'
        r.font.size = Pt(9)
        r.font.color.rgb = RGBColor(255, 255, 255)
        
    filas_end = [
        ("GET", "/api/hibrido/estado", "JSON", "Retorna estado de conexión (Nube vs Local) y pendientes"),
        ("POST", "/api/hibrido/sincronizar", "JSON", "Dispara la sincronización manual inmediata desde la app"),
        ("GET", "/api/aforo/actual", "JSON", "Consulta el aforo dinámico en vivo y porcentaje de ocupación"),
        ("POST", "/api/aforo/registrar_evento", "JSON", "Registra entradas/salidas detectadas por la cámara de acceso"),
        ("GET", "/api/insumos", "JSON", "Catálogo completo de reactivos con semáforo de caducidad"),
        ("POST", "/api/insumos/nuevo", "JSON", "Alta de nuevo insumo con validación de lote y fecha futura"),
        ("GET", "/api/alertas/recientes", "JSON", "Listado de intrusiones con URL de fotografía forense")
    ]
    for r_idx, f_data in enumerate(filas_end):
        for c_idx, val in enumerate(f_data):
            cell = t_end.rows[r_idx+1].cells[c_idx]
            set_cell_background(cell, "F8FAFC" if r_idx%2==0 else "FFFFFF")
            set_cell_margins(cell, top=70, bottom=70, left=80, right=80)
            p = cell.paragraphs[0]
            r = p.add_run(val)
            r.font.name = 'Arial'
            r.font.size = Pt(8.5)
            if c_idx == 0:
                r.bold = True
                r.font.color.rgb = RGBColor(15, 118, 110) if val=="GET" else RGBColor(16, 185, 129)
            else:
                r.font.color.rgb = RGBColor(51, 65, 85)

    doc.add_paragraph().paragraph_format.space_after = Pt(8)

    add_header_styled(doc, "1.9 Análisis Exhaustivo de Widgets Esenciales de Flutter", level=2)
    add_p(doc, "Dando estricto cumplimiento al Criterio 2 de la Rúbrica (Navegación e Interfaz de Usuario mediante Widgets Esenciales), la aplicación hace un uso funcional, limpio y estéticamente armónico de las cuatro categorías de widgets evaluados:")
    add_p(doc, "1. Widgets de Entrada: TextFormField en pantallas de Login y Formulario de Insumo con validadores integrados (validate); DropdownButtonFormField para selección de categoría química y rol de usuario; DatePicker nativo invocado vía showDatePicker() para selección estricta de caducidad; SwitchListTile para control de estado activo y CheckboxListTile en filtros de auditoría.")
    add_p(doc, "2. Widgets de Interfaz: Container con decoración BoxDecoration, bordes redondeados y sombreado elevation; Card para cada registro de insumo e incidente forense; Row y Column con distribución MainAxisAlignment.spaceBetween para datos estructurados; ListView.builder optimizado para reciclaje eficiente de memoria con colecciones dinámicas; AppBar personalizado con iconografía de estado y badges dinámicos.")
    add_p(doc, "3. Widgets de Acción: ElevatedButton con iconos integrados (.icon) para confirmación de transacciones; FloatingActionButton.extended en la pantalla de insumos para desplegar el modal de registro; InkWell con retroalimentación táctil ripple en tarjetas de navegación rápida; IconButton para recarga forzada de streams y sincronización.")
    add_p(doc, "4. Widgets de Navegación: Scaffold como estructura principal; BottomNavigationBar / NavigationBar interactiva conectada a un PageView/IndexedStack para navegación instantánea entre las 5 áreas clave; Navigator.push() y Navigator.pop() para apertura y cierre fluido de modales y visores forenses a pantalla completa.")

    add_header_styled(doc, "1.10 Sistema de Validaciones Rigurosas de Datos y Excepciones", level=2)
    add_p(doc, "En cumplimiento al Criterio 3 de la Rúbrica, el sistema no permite el ingreso de datos incompletos o inconsistentes. Las validaciones implementadas en el cliente Flutter y reforzadas en el backend Flask incluyen:")
    add_p(doc, "• Formato y Existencia de Campos Obligatorios: Nombre del reactivo (mínimo 3 caracteres alfanuméricos), número de lote (estructura estandarizada LOT-AAAA-XXX) y selección forzosa de categoría.")
    add_p(doc, "• Validación de Rangos Numéricos: El stock inicial debe ser mayor a cero y menor a 100,000 unidades; la temperatura de almacenamiento debe oscilar en el rango térmico válido para reactivos agronómicos (-20 °C a 45 °C).")
    add_p(doc, "• Validación Temporal de Caducidades (Regla ISO 17025): No se permite dar de alta un insumo con fecha de caducidad pasada o idéntica al día actual. El DatePicker bloquea fechas pasadas mediante firstDate: DateTime.now().add(const Duration(days: 1)).")
    add_p(doc, "• Mensajería de Error Intuitiva: Cada campo defectuoso despliega una etiqueta en color rojo con texto de auxilio claro (ej. 'Por favor ingrese un número de lote válido conforme a norma') y retroalimentación háptica leve en el dispositivo físico.")

    doc.add_page_break()

    # SECCIÓN 2: MANUAL DE USUARIO EN DISPOSITIVO FÍSICO
    print("[*] Redactando Sección 2: Manual de Usuario en Dispositivo Físico...")
    add_header_styled(doc, "SECCIÓN 2: MANUAL DE USUARIO OPERATIVO EN DISPOSITIVO FÍSICO", level=1)
    
    add_header_styled(doc, "2.1 Introducción y Perfiles de Usuario del Sistema", level=2)
    add_p(doc, "Bienvenido a la Guía Operativa de Usuario de AgroVision. Esta aplicación móvil ha sido diseñada para brindarle a los docentes, laboratoristas, directivos y estudiantes un entorno amigable, intuitivo y con respuesta inmediata para el control de la seguridad física, aforo e inventario de reactivos en laboratorios agronómicos.")
    add_p(doc, "El sistema cuenta con tres perfiles de usuario preconfigurados con diferentes niveles de privilegios:")
    add_p(doc, "• Perfil Docente / Investigador: Acceso total al Centro de Mando, supervisión de aforo, recepción de alertas perimetrales sonoras/hápticas, visualización de cámaras duales y autorización de despacho de reactivos para prácticas escolares.")
    add_p(doc, "• Perfil Laboratorista / Técnico de Calidad: Gestión de inventario de reactivos bajo ISO 17025, registro de nuevos insumos, ejecución de bajas por merma de sustancias caducadas y consulta de trazabilidad histórica.")
    add_p(doc, "• Perfil Estudiante: Consulta de credencial digital QR de acceso, estado de acreditación de bioseguridad para ingreso a Zona Roja y consulta de saldo de reactivos permitidos para su brigada de trabajo.")

    add_header_styled(doc, "2.2 Inicio de Sesión y Auto-Detección Dinámica de Servidor", level=2)
    add_p(doc, "Al iniciar la aplicación en la tableta Xiaomi Redmi Pad SE, el sistema ejecuta de manera transparente una rutina asíncrona de auto-descubrimiento en la red local:")
    add_p(doc, "1. La aplicación sondea en paralelo candidatos de red (enlace USB ADB en 127.0.0.1:5000, subred local Wi-Fi 192.168.0.x:5000 y gateways de red), auto-asignando el endpoint activo sin necesidad de que el usuario configure direcciones IP manualmente.")
    add_p(doc, "2. Seleccione el perfil institucional o introduzca la matrícula oficial (ejemplo: DOC-0107 para Docente Fitopatología o isaix1234@gmail.com para Administrador).")
    add_p(doc, "3. Ingrese la contraseña y presione 'INGRESAR AL SISTEMA'. El dispositivo emite confirmación y navega de inmediato al Centro de Mando.")

    add_image_box(doc, "docs/capturas_dispositivo/disp_01_login.png", "Figura 1: Pantalla de Inicio de Sesión y Autenticación Institucional desplegada en tableta física Xiaomi Redmi Pad SE (Android 15 / Xiaomi HyperOS 2).", width=Inches(3.2))

    add_header_styled(doc, "2.3 Centro de Mando / Dashboard: KPIs, Aforo y Estado Híbrido", level=2)
    add_p(doc, "El Centro de Mando es la vista principal donde el docente o evaluador puede supervisar en un solo vistazo el estado integral de las instalaciones:")
    add_p(doc, "• Badge Dinámico de Modo Híbrido: Muestra el estado del enlace con la nube (Supabase) o conmutación hacia el modo Edge local en SQLite, acompañado del botón interactivo 'Sincronizar'.")
    add_p(doc, "• Aforo Dinámico en Tiempo Real: Despliega el conteo exacto de personas dentro del laboratorio y el porcentaje de ocupación respecto al límite máximo autorizado (25 personas).")
    add_p(doc, "• Tarjetas de Supervisión: Indicadores de zonas activas, reactivos bajo norma ISO 17025 y alertas perimetrales detectadas.")

    add_image_box(doc, "docs/capturas_dispositivo/disp_02_dashboard.png", "Figura 2: Centro de Mando en vivo capturado en Xiaomi Redmi Pad SE, reflejando el conteo de aforo, telemetría de bioseguridad y controles de sincronización.", width=Inches(3.2))

    add_header_styled(doc, "2.4 Protocolo de Alerta Crítica de Aforo (>80%) con Alarma Sonora y Háptica", level=2)
    add_p(doc, "Para garantizar el cumplimiento de los protocolos de protección civil y bioseguridad, la aplicación cuenta con un centinela de sobrecupo:")
    add_p(doc, "• Disparo de la Alarma: Cuando el aforo detectado supera el 80% de la capacidad máxima autorizada (más de 20 estudiantes de 25 permitidos), la barra de aforo cambia instantáneamente a color rojo carmesí.")
    add_p(doc, "• Retroalimentación Háptica y Acústica: La tableta ejecuta una vibración pesada (HapticFeedback.heavyImpact) repetitiva y reproduce una alerta sonora del sistema, notificando al docente en su bolsillo aunque no esté mirando fijamente la pantalla.")
    add_p(doc, "• Alerta Visual Perimetral: Se despliega un banner de advertencia emergente (SnackBar persistente) indicando: '¡AFORO CRÍTICO SUPERADO (>80%)! Redistribuya al alumnado hacia áreas de invernadero'.")

    add_header_styled(doc, "2.5 Monitoreo Dual de Cámaras en Vivo (Tapo C200 y Visión ArUco)", level=2)
    add_p(doc, "La pestaña de 'Cámaras' ofrece la supervisión visual continua de los dos puntos estratégicos del laboratorio agronómico:")
    add_p(doc, "• Cámara 1 (Acceso Peatonal): Supervisa el torniquete y puerta principal. Sobre el video se proyecta el reconocimiento facial en vivo con YuNet, verificando al alumno o docente acreditado.")
    add_p(doc, "• Cámara 2 (Mesa de Reactivos y Zonas ArUco): Supervisa las mesas de trabajo y anaqueles. Esta vista renderiza los cuadriláteros poligonales de colorimetría: Zona Verde (Área de Teoría), Zona Amarilla (Análisis de Suelos) y Zona Roja (Mesa de Microbiología y Fitopatología). Gracias al algoritmo anti-sabotaje, si un marcador es parcialmente cubierto, la zona permanece calibrada.")

    add_image_box(doc, "docs/capturas_dispositivo/disp_03_camaras.png", "Figura 3: Interfaz de Monitoreo de Cámaras Duales en vivo capturada en Xiaomi Redmi Pad SE con controles de streaming RTSP y delimitación perimetral.", width=Inches(3.2))

    add_header_styled(doc, "2.6 Gestión de Insumos: Formulario de Alta con Autogeneración de SKU", level=2)
    add_p(doc, "En el módulo de Insumos, los laboratoristas registran y auditan reactivos químicos e instrumental agronómico:")
    add_p(doc, "1. Presione el botón flotante '+ Nuevo Insumo' ubicado en la esquina inferior derecha.")
    add_p(doc, "2. Se abrirá una ventana modal de registro formal. El sistema generará automáticamente un código SKU institucional único e irrepetible (ej. AGRO-REA-7842).")
    add_p(doc, "3. Complete los campos obligatorios: Nombre comercial/químico del insumo, Categoría (Reactivo Químico, Instrumental o Material de Vidrio), Número de Lote del fabricante y Stock inicial.")
    add_p(doc, "4. Selección de Caducidad: Pulse sobre el campo 'Fecha de Caducidad' para abrir el DatePicker. Seleccione la fecha de vencimiento garantizada. El sistema validará que sea una fecha futura.")
    add_p(doc, "5. Asignación de Temperatura y Marcador: Defina la temperatura óptima de almacenamiento (ej. 18.5 °C) y seleccione el código de marcador ArUco que se adherirá al frasco físico.")
    add_p(doc, "6. Pulse 'GUARDAR INSUMO EN BD'. Los datos se almacenarán en la base de datos local y se sincronizarán con la nube.")

    add_image_box(doc, "docs/capturas_dispositivo/disp_04_insumos.png", "Figura 4: Catálogo de Insumos y Reactivos capturado en Xiaomi Redmi Pad SE, mostrando el semáforo cromático de caducidad conforme a norma ISO/IEC 17025.", width=Inches(3.2))

    add_image_box(doc, "docs/capturas_dispositivo/disp_07_formulario_insumo.png", "Figura 5: Formulario modal de Alta de Insumo con validadores reactivos y selector temporal DatePicker desplegado en Xiaomi Redmi Pad SE.", width=Inches(3.2))

    add_header_styled(doc, "2.7 Bloqueo de Bioseguridad ISO/IEC 17025 para Reactivos Caducados", level=2)
    add_p(doc, "En estricto apego al punto 6.4 de la norma internacional ISO/IEC 17025:2017 (Control de reactivos y patrones caducados para evitar la alteración de resultados en ensayos agronómicos y riesgos de toxicidad), la aplicación implementa una regla de bloqueo inviolable:")
    add_p(doc, "• Detección Automática: El sistema evalúa diariamente las fechas de caducidad contra el reloj de tiempo real del dispositivo. Aquellos reactivos cuya fecha límite haya expirado son marcados con un borde rojo y etiqueta 'CADUCADO'.")
    add_p(doc, "• Inhabilitación de Despacho: Al consultar un reactivo vencido (ejemplo: Ácido Sulfúrico 98%, Lote LOT-2025-SULF-01), los botones 'REGISTRAR SALIDA' y 'USO EN PRÁCTICA' quedan completamente deshabilitados y bloqueados.")
    add_p(doc, "• Reclasificación Forzosa a Merma: La única acción permitida por la interfaz es presionar el botón rojo 'RECLASIFICAR A MERMA', lo cual exige al laboratorista ingresar la cantidad confinada para su posterior neutralización y desecho conforme a la NOM-005-STPS-1998, previniendo la contaminación de mantos acuíferos.")

    add_header_styled(doc, "2.8 Trazabilidad Histórica de Insumos (ISO/IEC 17025)", level=2)
    add_p(doc, "En la parte superior del módulo de Insumos, el usuario puede alternar hacia la vista 'Trazabilidad (ISO)':")
    add_p(doc, "• Filtros Segmentados: Permite filtrar instantáneamente los movimientos por: 1) Prácticas Docentes (consumos asociados a grupos escolares y asignaturas); 2) Salidas Regulares; 3) Mermas (bajas por vencimiento o daño físico); y 4) Entradas de Almacén.")
    add_p(doc, "• Tarjetas de Auditoría Inmutable: Cada registro expone el nombre de la práctica, usuario responsable, fecha y hora exacta, cantidad debitada y saldo remanente en anaquel, asegurando una pista de auditoría completa para evaluaciones de acreditación académica.")

    add_header_styled(doc, "2.9 Visor Forense de Evidencias Fotográficas (HU7)", level=2)
    add_p(doc, "Cuando se suscita una violación perimetral (por ejemplo, un cruce no autorizado hacia la Zona Roja de Microbiología o la manipulación indebida de un marcador ArUco), el motor de visión artificial captura una fotografía forense en alta definición:")
    add_p(doc, "• Acceso al Visor: Desde la pestaña 'Alertas', pulse sobre cualquier incidente registrado para abrir la pantalla forense a resolución completa.")
    add_p(doc, "• Zoom Interactivo Multitáctil (Pinch-to-Zoom): El visor integra el widget InteractiveViewer de Flutter, permitiendo al usuario pellizcar la pantalla con dos dedos para realizar acercamientos de hasta 6x aumentos, permitiendo inspeccionar a detalle el rostro del infractor o la etiqueta del reactivo manipulado.")
    add_p(doc, "• HUD de Metadatos Forenses: Sobre la imagen se superpone una barra de telemetría con el identificador de la cámara (CAM-01 / CAM-02), nivel de severidad (CRÍTICA / ALTA), fecha, hora y dictamen pericial generado por la IA.")
    add_p(doc, "• Resolución de Incidencias: El docente a cargo puede presionar el botón 'MARCAR ALERTA COMO ATENDIDA', registrando su firma digital de resolución.")

    add_image_box(doc, "docs/capturas_dispositivo/disp_05_alertas.png", "Figura 6: Centro de Alertas Perimetrales e Incidentes Críticos en Xiaomi Redmi Pad SE con clasificación de severidad y accesos rápidos.", width=Inches(3.2))

    add_image_box(doc, "docs/capturas_dispositivo/disp_08_visor_forense.png", "Figura 7: Visor Forense Interactivo a resolución completa capturado en Xiaomi Redmi Pad SE con soporte para zoom táctil 6x y telemetría HUD.", width=Inches(3.2))

    add_header_styled(doc, "2.10 Credencial Digital QR de Acceso para Quioscos y Torniquetes", level=2)
    add_p(doc, "En la pestaña 'Carnet', cada usuario dispone de su credencial institucional digitalizada:")
    add_p(doc, "• Elementos de la Credencial: Fotografía del usuario, nombre completo, matrícula oficial, rol institucional y badge de estatus de acreditación (ej. 'ACREDITACIÓN VIGENTE: ZONA ROJA').")
    add_p(doc, "• Código QR Dinámico: Genera un código QR cifrado que puede ser presentado frente a la lente de la Cámara 1 o en torniquetes electrónicos para validar el ingreso físico al laboratorio sin necesidad de portar credenciales plásticas ni firmar bitácoras de papel.")

    add_image_box(doc, "docs/capturas_dispositivo/disp_06_credencial.png", "Figura 8: Credencial Digital Institucional con código QR biométrico capturada en la pantalla de la tableta Xiaomi Redmi Pad SE.", width=Inches(3.2))

    add_header_styled(doc, "2.11 Panel de Configuración, Diagnóstico y Escáner de Cámaras", level=2)
    add_p(doc, "Pulsando el icono de engranaje ubicado en el extremo derecho del AppBar principal, se accede al Panel de Diagnóstico del Sistema:")
    add_p(doc, "• Diagnóstico de Red y Base de Datos: Evalúa en tiempo real el tiempo de respuesta (ping) hacia el servidor Flask y hacia Supabase PostgreSQL, informando la latencia en milisegundos.")
    add_p(doc, "• Auto-Descubrimiento Dinámico de Red: Incluye la función de rastreo concurrente que barre las interfaces de red para encontrar la máquina del servidor independientemente del router Wi-Fi asignado.")
    add_p(doc, "• Ajuste de Umbral de Aforo (Slider): Permite al jefe de laboratorio regular el límite máximo de ocupación (de 10 a 50 personas) según el tipo de práctica agendada.")

    add_header_styled(doc, "2.12 Solución de Problemas Frecuentes (Troubleshooting)", level=2)
    add_p(doc, "A continuación se resuelven los incidentes operacionales más comunes:")
    add_p(doc, "Problema 1: 'El servidor asignó una nueva IP por cambio de Wi-Fi o Hotspot celular'", bold_prefix="• ")
    add_p(doc, "Solución: La versión más reciente de AgroVision cuenta con auto-descubrimiento en segundo plano. Al abrir la app o presionar 'Guardar' en el Login, el sistema rastrea y localiza el servidor automáticamente. También puede pulsar en 'Auto-detectar en la red' en los Ajustes del Servidor.")
    add_p(doc, "Problema 2: 'El badge indica Modo Local (Edge) y deseo que se sincronice en la nube'", bold_prefix="• ")
    add_p(doc, "Solución: Asegúrese de que la red tenga salida a internet sin bloqueo de puertos. Una vez verificada la red, presione el botón 'Sincronizar' en el Centro de Mando; el badge conmutará a color verde de inmediato.")
    add_p(doc, "Problema 3: 'El video de la cámara Tapo se muestra en negro o no inicia'", bold_prefix="• ")
    add_p(doc, "Solución: Compruebe que las credenciales de usuario y contraseña creadas en la app oficial de Tapo (en Ajustes Avanzados > Cuenta de Cámara) estén correctamente escritas en el archivo .env del servidor.")

    doc.add_page_break()

    # SECCIÓN 3: CONCLUSIONES
    print("[*] Redactando Sección 3: Conclusiones y Retos...")
    add_header_styled(doc, "SECCIÓN 3: CONCLUSIONES, RETOS DE INGENIERÍA Y TRABAJO FUTURO", level=1)
    add_p(doc, "El desarrollo de la plataforma AgroVision durante la Unidad 4 representó una experiencia integral de ingeniería de software móvil y arquitectura de datos. Los principales retos técnicos superados por el equipo incluyeron:")
    add_p(doc, "1. Superación del Filtrado de Redes Móviles: Se diagnosticó que los operadores de telefonía móvil bloquean los puertos tradicionales de bases de datos remotas (5432 y 6543) al usar puntos de acceso celular. Esto impulsó el diseño de la Arquitectura Híbrida con Edge SQLite y demonio de sincronización asíncrona, otorgando al sistema una resiliencia superior a la de aplicaciones convencionales.")
    add_p(doc, "2. Procesamiento de Video en Tiempo Real sin Pérdida de Cuadros: El desacoplamiento del streaming RTSP de las cámaras Tapo C200 mediante hilos independientes en Python permitió procesar reconocimiento facial y marcadores ArUco a 25 FPS estables, sirviendo los fotogramas procesados a la app móvil sin sobrecargar el procesador del smartphone.")
    add_p(doc, "3. Rigor Normativo Internacional: La incorporación de las directrices de la norma ISO/IEC 17025:2017 transformó una aplicación de inventario común en un sistema de grado metrológico y de bioseguridad, garantizando que ninguna sustancia caducada pueda ser empleada en prácticas docentes ni desechada irresponsablemente al entorno.")
    add_p(doc, "Como trabajo futuro, se proyecta la integración de actuadores físicos mediante relevadores IoT (ESP32) para el bloqueo electromagnético de puertas y anaqueles de reactivos controlado directamente desde la app móvil, consolidando al Instituto Tecnológico de Tizimín a la vanguardia de la innovación agronómica digital.")

    output_path = 'docs/manual de usuario.docx'
    doc.save(output_path)
    print(f"[OK] Documento generado exitosamente en: {output_path}")

if __name__ == '__main__':
    generate_document()
