import os
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.enum.shapes import MSO_SHAPE

def add_run_to_p(p, text):
    r = p.add_run()
    r.text = text
    return r

def create_presentation():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank_layout = prs.slide_layouts[6]

    # Paleta Corporativa Deep Teal / Peacock Blue (Inspirada fielmente en la nueva referencia)
    C_WHITE = RGBColor(255, 255, 255)
    C_BG_LIGHT = RGBColor(248, 250, 252)       # #F8FAFC
    C_TEAL_DARK = RGBColor(12, 74, 110)        # #0C4A6E Azul/Teal Marino Profundo
    C_TEAL_MAIN = RGBColor(15, 118, 110)       # #0F766E Teal Principal
    C_TEAL_MEDIUM = RGBColor(2, 132, 199)      # #0284C7 Ocean Cyan
    C_CYAN = RGBColor(6, 182, 212)             # #06B6D4 Cyan Vivo
    C_TEAL_PALE = RGBColor(204, 251, 241)      # #CCFBF1 Teal Muy Pálido
    C_CYAN_LIGHT = RGBColor(186, 230, 253)     # #BAE6FD
    C_BORDER = RGBColor(226, 232, 240)         # #E2E8F0
    C_BORDER_TEAL = RGBColor(153, 246, 228)    # #99F6E4
    
    # Colores de Texto
    C_TXT_MAIN = RGBColor(15, 23, 42)          # #0F172A Título Oscuro
    C_TXT_BODY = RGBColor(51, 65, 85)          # #334155 Cuerpo
    C_TXT_MUTED = RGBColor(100, 116, 139)      # #64748B Secundario
    C_TXT_WHITE = RGBColor(255, 255, 255)

    def apply_white_bg(slide):
        bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(13.333), Inches(7.5))
        bg.fill.solid()
        bg.fill.fore_color.rgb = C_WHITE
        bg.line.fill.background()
        return bg

    def add_nested_chevrons_top_right(slide):
        # Triángulos / listones diagonales concéntricos en la esquina superior derecha (estilo referencia)
        # Capa 1: Externa (Teal oscuro)
        t1 = slide.shapes.add_shape(MSO_SHAPE.RIGHT_TRIANGLE, Inches(10.5), 0, Inches(2.833), Inches(2.833))
        t1.rotation = 90
        t1.fill.solid()
        t1.fill.fore_color.rgb = C_TEAL_DARK
        t1.line.fill.background()

        # Capa 2: Media (Ocean Cyan)
        t2 = slide.shapes.add_shape(MSO_SHAPE.RIGHT_TRIANGLE, Inches(11.3), 0, Inches(2.033), Inches(2.033))
        t2.rotation = 90
        t2.fill.solid()
        t2.fill.fore_color.rgb = C_TEAL_MEDIUM
        t2.line.fill.background()

        # Capa 3: Interna (Cyan claro)
        t3 = slide.shapes.add_shape(MSO_SHAPE.RIGHT_TRIANGLE, Inches(12.0), 0, Inches(1.333), Inches(1.333))
        t3.rotation = 90
        t3.fill.solid()
        t3.fill.fore_color.rgb = C_CYAN
        t3.line.fill.background()

    def add_nested_chevrons_bottom_left(slide):
        # Triángulos concéntricos en la esquina inferior izquierda (estilo Products & Services)
        b1 = slide.shapes.add_shape(MSO_SHAPE.RIGHT_TRIANGLE, 0, Inches(4.5), Inches(3.0), Inches(3.0))
        b1.rotation = 270
        b1.fill.solid()
        b1.fill.fore_color.rgb = C_TEAL_DARK
        b1.line.fill.background()

        b2 = slide.shapes.add_shape(MSO_SHAPE.RIGHT_TRIANGLE, 0, Inches(5.3), Inches(2.2), Inches(2.2))
        b2.rotation = 270
        b2.fill.solid()
        b2.fill.fore_color.rgb = C_TEAL_MEDIUM
        b2.line.fill.background()

        b3 = slide.shapes.add_shape(MSO_SHAPE.RIGHT_TRIANGLE, 0, Inches(6.1), Inches(1.4), Inches(1.4))
        b3.rotation = 270
        b3.fill.solid()
        b3.fill.fore_color.rgb = C_CYAN
        b3.line.fill.background()

    def add_slide_header(slide, title_text, category_text="AGROVISION • ADMINISTRACIÓN DE DATOS EN DISPOSITIVOS MÓVILES"):
        add_nested_chevrons_top_right(slide)
        
        tx_cat = slide.shapes.add_textbox(Inches(0.8), Inches(0.4), Inches(9.5), Inches(0.3))
        tf_cat = tx_cat.text_frame
        tf_cat.word_wrap = True
        p_c = tf_cat.paragraphs[0]
        p_c.text = category_text.upper()
        p_c.font.name = 'Arial'
        p_c.font.size = Pt(10)
        p_c.font.bold = True
        p_c.font.color.rgb = C_TEAL_MAIN

        tx_t = slide.shapes.add_textbox(Inches(0.8), Inches(0.68), Inches(9.5), Inches(0.65))
        tf_t = tx_t.text_frame
        tf_t.word_wrap = True
        p_t = tf_t.paragraphs[0]
        p_t.text = title_text
        p_t.font.name = 'Arial'
        p_t.font.size = Pt(22)
        p_t.font.bold = True
        p_t.font.color.rgb = C_TXT_MAIN

        # Línea divisoria elegante
        line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.8), Inches(1.35), Inches(11.733), Inches(0.025))
        line.fill.solid()
        line.fill.fore_color.rgb = C_BORDER_TEAL
        line.line.fill.background()

    def add_clean_card(slide, left, top, width, height, title="", border_color=C_BORDER, bg_color=C_WHITE):
        box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, width, height)
        box.fill.solid()
        box.fill.fore_color.rgb = bg_color
        if border_color:
            box.line.color.rgb = border_color
            box.line.width = Pt(1.2)
        else:
            box.line.fill.background()
            
        if title:
            tx = slide.shapes.add_textbox(left + Inches(0.2), top + Inches(0.12), width - Inches(0.4), Inches(0.38))
            p = tx.text_frame.paragraphs[0]
            p.text = title
            p.font.name = 'Arial'
            p.font.size = Pt(12)
            p.font.bold = True
            p.font.color.rgb = C_TEAL_DARK
        return box

    def add_pill_card(slide, left, top, width, height, letter, title, desc):
        # Tarjeta horizontal estilo "Overview & Objectives" con insignia redondeada [ A ]
        card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, width, height)
        card.fill.solid()
        card.fill.fore_color.rgb = C_WHITE
        card.line.color.rgb = C_BORDER
        card.line.width = Pt(1.2)

        # Insignia cuadrada redondeada izquierda
        badge = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left + Inches(0.15), top + Inches(0.15), Inches(0.7), height - Inches(0.3))
        badge.fill.solid()
        badge.fill.fore_color.rgb = C_TEAL_MAIN
        badge.line.fill.background()
        tf_b = badge.text_frame
        p_b = tf_b.paragraphs[0]
        p_b.text = letter
        p_b.alignment = PP_ALIGN.CENTER
        p_b.font.name = 'Arial'
        p_b.font.size = Pt(18)
        p_b.font.bold = True
        p_b.font.color.rgb = C_WHITE

        # Texto de la tarjeta
        tx = slide.shapes.add_textbox(left + Inches(1.0), top + Inches(0.1), width - Inches(1.15), height - Inches(0.2))
        tf = tx.text_frame
        tf.word_wrap = True
        p_t = tf.paragraphs[0]
        p_t.text = title
        p_t.font.name = 'Arial'
        p_t.font.size = Pt(12)
        p_t.font.bold = True
        p_t.font.color.rgb = C_TEAL_DARK
        p_t.space_after = Pt(3)

        p_d = tf.add_paragraph()
        p_d.text = desc
        p_d.font.name = 'Arial'
        p_d.font.size = Pt(10)
        p_d.font.color.rgb = C_TXT_BODY

    # ==========================================
    # SLIDE 1: PORTADA (BUSINESS PLAN STYLE)
    # ==========================================
    s1 = prs.slides.add_slide(blank_layout)
    apply_white_bg(s1)

    # Panel lateral izquierdo en Teal Oscuro Sólido
    p_left = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(7.5), Inches(7.5))
    p_left.fill.solid()
    p_left.fill.fore_color.rgb = C_TEAL_DARK
    p_left.line.fill.background()

    # Listones diagonales de transición en el centro
    tri_c1 = s1.shapes.add_shape(MSO_SHAPE.RIGHT_TRIANGLE, Inches(7.5), 0, Inches(2.2), Inches(7.5))
    tri_c1.rotation = 90
    tri_c1.fill.solid()
    tri_c1.fill.fore_color.rgb = C_TEAL_DARK
    tri_c1.line.fill.background()

    tri_c2 = s1.shapes.add_shape(MSO_SHAPE.RIGHT_TRIANGLE, Inches(9.0), 0, Inches(1.5), Inches(7.5))
    tri_c2.rotation = 90
    tri_c2.fill.solid()
    tri_c2.fill.fore_color.rgb = C_TEAL_MEDIUM
    tri_c2.line.fill.background()

    # Contenido de la portada
    tx1 = s1.shapes.add_textbox(Inches(0.9), Inches(1.0), Inches(6.8), Inches(5.5))
    tf1 = tx1.text_frame
    tf1.word_wrap = True

    p0 = tf1.paragraphs[0]
    p0.text = "TECNOLÓGICO NACIONAL DE MÉXICO\nINSTITUTO TECNOLÓGICO DE TIZIMÍN"
    p0.font.name = 'Arial'
    p0.font.size = Pt(11)
    p0.font.bold = True
    p0.font.color.rgb = C_CYAN_LIGHT
    p0.space_after = Pt(16)

    p1 = tf1.add_paragraph()
    p1.text = "ADMINISTRACIÓN DE DATOS EN DISPOSITIVOS MÓVILES"
    p1.font.name = 'Arial'
    p1.font.size = Pt(12)
    p1.font.bold = True
    p1.font.color.rgb = C_TEAL_PALE

    p2 = tf1.add_paragraph()
    p2.text = "AgroVision"
    p2.font.name = 'Arial'
    p2.font.size = Pt(40)
    p2.font.bold = True
    p2.font.color.rgb = C_WHITE
    p2.space_before = Pt(8)
    p2.space_after = Pt(6)

    p3 = tf1.add_paragraph()
    p3.text = "Plataforma Integral de Visión Artificial, Control Biométrico de Aforo\ny Trazabilidad Digital de Insumos bajo Norma ISO/IEC 17025"
    p3.font.name = 'Arial'
    p3.font.size = Pt(13)
    p3.font.color.rgb = C_CYAN_LIGHT
    p3.space_after = Pt(20)

    p4 = tf1.add_paragraph()
    p4.text = "Demostración en Dispositivo Físico: Xiaomi Redmi Pad SE (Android 15)"
    p4.font.name = 'Arial'
    p4.font.size = Pt(12)
    p4.font.bold = True
    p4.font.color.rgb = C_WHITE

    p5 = tf1.add_paragraph()
    p5.text = "Equipo E9: Russell • Andrés • Keeyli • Nefy\n23 y 24 de Noviembre de 2026"
    p5.font.name = 'Arial'
    p5.font.size = Pt(11)
    p5.font.color.rgb = C_TEAL_PALE
    p5.space_before = Pt(8)

    # Dispositivo físico enmarcado a la derecha
    img_cov = "docs/capturas_dispositivo/disp_01_login.png"
    if os.path.exists(img_cov):
        # Marco de tableta
        frame = s1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(10.2), Inches(1.2), Inches(2.6), Inches(5.0))
        frame.fill.solid()
        frame.fill.fore_color.rgb = C_WHITE
        frame.line.color.rgb = C_TEAL_MEDIUM
        frame.line.width = Pt(2.0)
        s1.shapes.add_picture(img_cov, Inches(10.25), Inches(1.25), width=Inches(2.5))

    # ==========================================
    # SLIDE 2: RESUMEN EJECUTIVO Y PROBLEMA
    # ==========================================
    s2 = prs.slides.add_slide(blank_layout)
    apply_white_bg(s2)
    add_slide_header(s2, "Contexto y Problemática en Laboratorios de Agronomía")

    add_clean_card(s2, Inches(0.8), Inches(1.6), Inches(5.6), Inches(5.3), "Riesgos Críticos en Laboratorios", border_color=RGBColor(254, 202, 202), bg_color=RGBColor(255, 241, 242))
    tx2_1 = s2.shapes.add_textbox(Inches(1.0), Inches(2.1), Inches(5.2), Inches(4.6))
    tf2_1 = tx2_1.text_frame
    tf2_1.word_wrap = True
    items2_1 = [
        ("Bitácoras Físicas en Papel:", "Registros manuales propensos a pérdidas, falsificación de firmas y sin auditoría electrónica."),
        ("Riesgo Biológico en Zona Roja:", "Ingreso de personal a mesas de fitopatología y microbiología sin certificación de inducción."),
        ("Reactivos Agronómicos Vencidos:", "Uso no detectado de sustancias químicas expiradas que alteran ensayos y ponen en riesgo el manto freático."),
        ("Sobrecupo y Falta de Control de Aforo:", "Aglomeraciones imprevistas que rompen protocolos de seguridad y protección civil.")
    ]
    for idx, (pre, txt) in enumerate(items2_1):
        p = tf2_1.add_paragraph() if idx > 0 else tf2_1.paragraphs[0]
        p.space_after = Pt(11)
        r1 = add_run_to_p(p, "• " + pre + " ")
        r1.font.bold = True
        r1.font.size = Pt(11)
        r1.font.color.rgb = RGBColor(225, 29, 72)
        r2 = add_run_to_p(p, txt)
        r2.font.size = Pt(10.5)
        r2.font.color.rgb = C_TXT_BODY

    add_clean_card(s2, Inches(6.8), Inches(1.6), Inches(5.7), Inches(5.3), "Solución Tecnológica AgroVision", border_color=C_BORDER_TEAL, bg_color=C_TEAL_PALE)
    tx2_2 = s2.shapes.add_textbox(Inches(7.0), Inches(2.1), Inches(5.3), Inches(4.6))
    tf2_2 = tx2_2.text_frame
    tf2_2.word_wrap = True
    items2_2 = [
        ("Visión Artificial de Bajo Costo:", "Detección facial y zonas delimitadas por marcadores ArUco 4x4 sobre cámaras Tapo C200."),
        ("App Móvil en Dispositivo Físico:", "Desplegada en Xiaomi Redmi Pad SE con semáforo dinámico de aforo y alertas hápticas."),
        ("Bloqueo de Insumos ISO 17025:", "Inhabilitación automática de reactivos caducados; forzado obligatorio a canalización de Merma."),
        ("Arquitectura Híbrida Resiliente:", "Edge SQLite local para latencia <45ms y sincronización transaccional continua a Supabase.")
    ]
    for idx, (pre, txt) in enumerate(items2_2):
        p = tf2_2.add_paragraph() if idx > 0 else tf2_2.paragraphs[0]
        p.space_after = Pt(11)
        r1 = add_run_to_p(p, "✔ " + pre + " ")
        r1.font.bold = True
        r1.font.size = Pt(11)
        r1.font.color.rgb = C_TEAL_MAIN
        r2 = add_run_to_p(p, txt)
        r2.font.size = Pt(10.5)
        r2.font.color.rgb = C_TXT_BODY

    # ==========================================
    # SLIDE 3: OBJETIVOS Y ARQUITECTURA (OVERVIEW & OBJECTIVES)
    # ==========================================
    s3 = prs.slides.add_slide(blank_layout)
    apply_white_bg(s3)
    add_slide_header(s3, "Arquitectura del Sistema: Edge Computing, Visión y Móvil")

    add_pill_card(s3, Inches(0.8), Inches(1.6), Inches(11.733), Inches(1.6), 
                  "A", "Capa de Sensado y Visión Artificial (Cámaras Tapo C200)",
                  "Transmisión continua RTSP 1080p vía H.264; reconocimiento facial biométrico con modelo YuNet y delimitación perimetral por marcadores ArUco 4x4 con resistencia a sabotajes y oclusiones transitorias.")

    add_pill_card(s3, Inches(0.8), Inches(3.45), Inches(11.733), Inches(1.6), 
                  "B", "Backend Híbrido Resiliente y Auto-Descubrimiento de Red",
                  "Servidor Flask en Python orquestando persistencia dual: SQLite local ultrarrápido (<45 ms) y Supabase PostgreSQL en la nube; demonio de sincronización asíncrona y barrido dinámico de subred.")

    add_pill_card(s3, Inches(0.8), Inches(5.3), Inches(11.733), Inches(1.6), 
                  "C", "Cliente Móvil Nativo en Tableta Física Xiaomi Redmi Pad SE",
                  "Aplicación Flutter compilada nativamente en Android 15; consumo eficiente de API REST JSON/XML, alertas hápticas pesadas ante sobrecupo (>80%), visor forense HD con zoom 6x y credencial digital QR.")

    # ==========================================
    # SLIDE 4: CRITERIO 1 - DISPOSITIVO FISICO (PRODUCTS & SERVICES)
    # ==========================================
    s4 = prs.slides.add_slide(blank_layout)
    apply_white_bg(s4)
    add_slide_header(s4, "Criterio 1: Despliegue en Dispositivo Físico Xiaomi Redmi Pad SE (20%)")
    add_nested_chevrons_bottom_left(s4)

    # Lado izquierdo: Especificaciones y Criterios
    add_clean_card(s4, Inches(0.8), Inches(1.6), Inches(7.5), Inches(5.3), "Validación Técnica en Dispositivo Físico Real")
    tx4 = s4.shapes.add_textbox(Inches(1.0), Inches(2.1), Inches(7.1), Inches(4.6))
    tf4 = tx4.text_frame
    tf4.word_wrap = True
    items4 = [
        ("Dispositivo Oficial de Pruebas:", "Xiaomi Redmi Pad SE (Modelo 23073RPBFG) ejecutando Android 15 con interfaz Xiaomi HyperOS 2."),
        ("Resolución Nativa y Desempeño:", "Pantalla IPS de 1200x1920 píxeles a 60 FPS estables; navegación táctil fluida sin degradación de memoria."),
        ("Instalación Física Directa vía ADB:", "Despliegue formal del binario 'app-debug.apk' por puente USB de depuración: 'adb install -r'."),
        ("Aprovechamiento de Hardware Físico:", "Motor de vibración háptica para alertas de sobrecupo, conectividad Wi-Fi dual y cámara para lectura de códigos."),
        ("Gestión Eficiente de Recursos:", "Consumo de RAM optimizado (<85 MB) con desecho estructurado de controladores en dispose().")
    ]
    for idx, (pre, txt) in enumerate(items4):
        p = tf4.add_paragraph() if idx > 0 else tf4.paragraphs[0]
        p.space_after = Pt(9)
        r1 = add_run_to_p(p, "✔ " + pre + " ")
        r1.font.bold = True
        r1.font.size = Pt(11)
        r1.font.color.rgb = C_TEAL_MAIN
        r2 = add_run_to_p(p, txt)
        r2.font.size = Pt(10.5)
        r2.font.color.rgb = C_TXT_BODY

    # Imagen capturada en Xiaomi Redmi Pad SE (Login)
    img_login = "docs/capturas_dispositivo/disp_01_login.png"
    if os.path.exists(img_login):
        frame4 = s4.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(8.8), Inches(1.6), Inches(3.7), Inches(5.3))
        frame4.fill.solid()
        frame4.fill.fore_color.rgb = C_BG_LIGHT
        frame4.line.color.rgb = C_TEAL_MAIN
        frame4.line.width = Pt(1.5)
        s4.shapes.add_picture(img_login, Inches(8.95), Inches(1.7), width=Inches(3.4))

    # ==========================================
    # SLIDE 5: CRITERIO 2 - NAVEGACION Y DASHBOARD
    # ==========================================
    s5 = prs.slides.add_slide(blank_layout)
    apply_white_bg(s5)
    add_slide_header(s5, "Criterio 2: Navegación Fluida y Centro de Mando (25%)")

    # Imagen Xiaomi Redmi Pad SE (Dashboard) a la izquierda
    img_dash = "docs/capturas_dispositivo/disp_02_dashboard.png"
    if os.path.exists(img_dash):
        frame5 = s5.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8), Inches(1.6), Inches(3.7), Inches(5.3))
        frame5.fill.solid()
        frame5.fill.fore_color.rgb = C_BG_LIGHT
        frame5.line.color.rgb = C_TEAL_MAIN
        frame5.line.width = Pt(1.5)
        s5.shapes.add_picture(img_dash, Inches(0.95), Inches(1.7), width=Inches(3.4))

    # Contenido de navegación a la derecha
    add_clean_card(s5, Inches(4.8), Inches(1.6), Inches(7.7), Inches(5.3), "Rutas y Flujo de Interacción Coherente")
    tx5 = s5.shapes.add_textbox(Inches(5.0), Inches(2.1), Inches(7.3), Inches(4.6))
    tf5 = tx5.text_frame
    tf5.word_wrap = True

    rutas = [
        ("1. Autenticación y Auto-Descubrimiento:", "Validación de credenciales por rol (Docente/Laboratorista/Alumno) con detección automática de IP de servidor."),
        ("2. Centro de Mando (Dashboard):", "Semáforo dinámico de aforo, porcentaje de ocupación en vivo y botón manual de sincronización híbrida."),
        ("3. Monitoreo de Cámaras Duales:", "Visualización simultánea de streaming RTSP en Cámara 1 (Acceso) y Cámara 2 (Mesas de Reactivos)."),
        ("4. Catálogo y Trazabilidad de Insumos:", "Navegación segmentada con TabBar para Catálogo, Formulario de Alta y Auditoría ISO 17025."),
        ("5. HU7 Visor Forense de Evidencias:", "Navegación modal táctil con soporte interactivo de acercamiento (zoom hasta 6x)."),
        ("6. Credencial Digital Institucional QR:", "Carnet biométrico con código QR para control rápido de acceso peatonal.")
    ]
    for idx, (pre, txt) in enumerate(rutas):
        p = tf5.add_paragraph() if idx > 0 else tf5.paragraphs[0]
        p.space_after = Pt(7)
        r1 = add_run_to_p(p, "➔ " + pre + " ")
        r1.font.bold = True
        r1.font.size = Pt(10.5)
        r1.font.color.rgb = C_TEAL_DARK
        r2 = add_run_to_p(p, txt)
        r2.font.size = Pt(9.5)
        r2.font.color.rgb = C_TXT_BODY

    # ==========================================
    # SLIDE 6: CRITERIO 2 - WIDGETS ESENCIALES (SWOT STYLE)
    # ==========================================
    s6 = prs.slides.add_slide(blank_layout)
    apply_white_bg(s6)
    add_slide_header(s6, "Criterio 2: Implementación de Widgets Esenciales de Flutter")

    w_cols = [
        ("WIDGETS DE ENTRADA", "• TextFormField con validación\n• DropdownButtonFormField\n• DatePicker (showDatePicker)\n• SwitchListTile activo\n• Slider (Umbral de aforo)", C_TEAL_DARK),
        ("WIDGETS DE INTERFAZ", "• Scaffold estructurado\n• Container con BoxDecoration\n• Card con sombreado suave\n• ListView.builder optimizado\n• Row y Column flexibles", C_TEAL_MAIN),
        ("WIDGETS DE ACCIÓN", "• ElevatedButton.icon formal\n• FloatingActionButton.extended\n• InkWell con efecto ripple\n• IconButton para refresco\n• SnackBar reactivo", C_TEAL_MEDIUM),
        ("WIDGETS DE NAVEGACIÓN", "• BottomNavigationBar\n• Navigator.push / pop\n• showModalBottomSheet\n• InteractiveViewer (zoom 6x)\n• Hero animations", C_CYAN)
    ]
    for idx, (wtit, wdesc, col) in enumerate(w_cols):
        wx = Inches(0.8 + idx * 2.95)
        # Cabecera de color sólido
        h_box = s6.shapes.add_shape(MSO_SHAPE.RECTANGLE, wx, Inches(1.6), Inches(2.8), Inches(0.7))
        h_box.fill.solid()
        h_box.fill.fore_color.rgb = col
        h_box.line.fill.background()
        tf_h = h_box.text_frame
        p_h = tf_h.paragraphs[0]
        p_h.text = wtit
        p_h.alignment = PP_ALIGN.CENTER
        p_h.font.name = 'Arial'
        p_h.font.size = Pt(10.5)
        p_h.font.bold = True
        p_h.font.color.rgb = C_WHITE

        # Cuerpo de la columna
        c_box = s6.shapes.add_shape(MSO_SHAPE.RECTANGLE, wx, Inches(2.3), Inches(2.8), Inches(4.6))
        c_box.fill.solid()
        c_box.fill.fore_color.rgb = C_BG_LIGHT
        c_box.line.color.rgb = C_BORDER
        c_box.line.width = Pt(1.0)
        tf_c = c_box.text_frame
        tf_c.word_wrap = True
        for l_idx, line in enumerate(wdesc.split("\n")):
            p = tf_c.add_paragraph() if l_idx > 0 else tf_c.paragraphs[0]
            p.text = line
            p.font.name = 'Arial'
            p.font.size = Pt(10)
            p.font.color.rgb = C_TXT_BODY
            p.space_after = Pt(8)

    # ==========================================
    # SLIDE 7: CRITERIO 3 - VALIDACION DE FORMULARIOS
    # ==========================================
    s7 = prs.slides.add_slide(blank_layout)
    apply_white_bg(s7)
    add_slide_header(s7, "Criterio 3: Validación Rigurosa de Datos en Formularios (25%)")

    add_clean_card(s7, Inches(0.8), Inches(1.6), Inches(7.5), Inches(5.3), "Reglas de Validación y Manejo de Errores")
    tx7 = s7.shapes.add_textbox(Inches(1.0), Inches(2.1), Inches(7.1), Inches(4.6))
    tf7 = tx7.text_frame
    tf7.word_wrap = True
    items7 = [
        ("Campos Obligatorios Auditados:", "Nombre de reactivo (mínimo 3 caracteres alfabéticos), lote del fabricante y categoría química obligatoria."),
        ("Validación Numérica y Rangos:", "Stock inicial entero positivo (>0 y <100,000 unidades); temperatura de almacenamiento validada entre -20 °C y 45 °C."),
        ("Validación Temporal (ISO/IEC 17025):", "Bloqueo estricto de fechas pasadas en DatePicker; exige vencimiento posterior al registro actual."),
        ("Autogeneración de SKU Institucional:", "Código alfanumérico único estandarizado (ej. AGRO-REA-7842) para impedir registros duplicados."),
        ("Mensajería de Error Amigable y Clara:", "Validadores reactivos que muestran advertencias en color rojo y activan vibración háptica al pulsar Guardar.")
    ]
    for idx, (pre, txt) in enumerate(items7):
        p = tf7.add_paragraph() if idx > 0 else tf7.paragraphs[0]
        p.space_after = Pt(9)
        r1 = add_run_to_p(p, "✔ " + pre + " ")
        r1.font.bold = True
        r1.font.size = Pt(11)
        r1.font.color.rgb = C_TEAL_MAIN
        r2 = add_run_to_p(p, txt)
        r2.font.size = Pt(10.5)
        r2.font.color.rgb = C_TXT_BODY

    # Imagen formulario capturado en Xiaomi Redmi Pad SE
    img_form = "docs/capturas_dispositivo/disp_07_formulario_insumo.png"
    if os.path.exists(img_form):
        frame7 = s7.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(8.8), Inches(1.6), Inches(3.7), Inches(5.3))
        frame7.fill.solid()
        frame7.fill.fore_color.rgb = C_BG_LIGHT
        frame7.line.color.rgb = C_TEAL_MAIN
        frame7.line.width = Pt(1.5)
        s7.shapes.add_picture(img_form, Inches(8.95), Inches(1.7), width=Inches(3.4))

    # ==========================================
    # SLIDE 8: CRITERIO 3 - PERSISTENCIA HIBRIDA Y AUTO-DETECCION
    # ==========================================
    s8 = prs.slides.add_slide(blank_layout)
    apply_white_bg(s8)
    add_slide_header(s8, "Criterio 3: Persistencia Híbrida y Auto-Detección de Servidor")

    add_clean_card(s8, Inches(0.8), Inches(1.6), Inches(5.6), Inches(5.3), "Arquitectura Edge SQLite + Supabase Sync", border_color=C_BORDER_TEAL, bg_color=C_WHITE)
    tx8_1 = s8.shapes.add_textbox(Inches(1.0), Inches(2.1), Inches(5.2), Inches(4.6))
    tf8_1 = tx8_1.text_frame
    tf8_1.word_wrap = True
    items8_1 = [
        ("Auto-Descubrimiento en Cualquier Wi-Fi:", "Al arrancar, la app sondea candidatos concurrentemente (ADB USB 127.0.0.1, subred Wi-Fi 192.168.0.x y gateways), conectándose automáticamente."),
        ("Persistencia Local en el Borde:", "Base SQLite local asegura latencia menor a 45 ms, incluso si falla la conexión a internet del laboratorio."),
        ("Sondeo TCP con Timeout de 1.8s:", "Comprueba la disponibilidad del puerto 5432 antes de conmutar, evitando congelamiento de la app."),
        ("Demonio en Segundo Plano (SyncDaemon):", "Revisa conectividad periódicamente y replica transacciones acumuladas hacia Supabase mediante UPSERT.")
    ]
    for idx, (pre, txt) in enumerate(items8_1):
        p = tf8_1.add_paragraph() if idx > 0 else tf8_1.paragraphs[0]
        p.space_after = Pt(9)
        r1 = add_run_to_p(p, "• " + pre + " ")
        r1.font.bold = True
        r1.font.size = Pt(11)
        r1.font.color.rgb = C_TEAL_DARK
        r2 = add_run_to_p(p, txt)
        r2.font.size = Pt(10)
        r2.font.color.rgb = C_TXT_BODY

    # Tarjeta derecha: Catálogo con semáforo capturado en Xiaomi Redmi Pad SE
    img_ins = "docs/capturas_dispositivo/disp_04_insumos.png"
    if os.path.exists(img_ins):
        frame8 = s8.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(6.8), Inches(1.6), Inches(5.7), Inches(5.3))
        frame8.fill.solid()
        frame8.fill.fore_color.rgb = C_BG_LIGHT
        frame8.line.color.rgb = C_TEAL_MAIN
        frame8.line.width = Pt(1.5)
        s8.shapes.add_picture(img_ins, Inches(7.9), Inches(1.7), width=Inches(3.4))

    # ==========================================
    # SLIDE 9: CAMARAS DUALES Y ARUCO
    # ==========================================
    s9 = prs.slides.add_slide(blank_layout)
    apply_white_bg(s9)
    add_slide_header(s9, "Monitoreo Dual Tapo C200 y Visión ArUco Anti-Sabotaje")

    add_clean_card(s9, Inches(0.8), Inches(1.6), Inches(7.5), Inches(5.3), "Supervisión Visual y Delimitación Perimetral")
    tx9 = s9.shapes.add_textbox(Inches(1.0), Inches(2.1), Inches(7.1), Inches(4.6))
    tf9 = tx9.text_frame
    tf9.word_wrap = True
    items9 = [
        ("Cámara 1 (Puerta de Acceso):", "Streaming RTSP 1080p en vivo; detección de rostros mediante YuNet para control de aforo y bienvenida por voz TTS."),
        ("Cámara 2 (Mesa de Reactivos):", "Supervisión perimetral de estantes químicos con zonificación cromática (Verde, Amarilla, Roja)."),
        ("Marcadores Físicos ArUco 4x4:", "Uso del diccionario DICT_4X4_50 adheridos a las esquinas de mesas para delimitar áreas críticas."),
        ("Algoritmo Anti-Sabotaje en SQLite:", "Las coordenadas poligonales calibradas se almacenan en base de datos; tolerancia matemática ante oclusión de hasta 120 cuadros."),
        ("Decodificación Desacoplada a 25 FPS:", "Procesamiento en segundo plano en el servidor central para servir fotogramas optimizados sin sobrecargar la tableta.")
    ]
    for idx, (pre, txt) in enumerate(items9):
        p = tf9.add_paragraph() if idx > 0 else tf9.paragraphs[0]
        p.space_after = Pt(8)
        r1 = add_run_to_p(p, "✔ " + pre + " ")
        r1.font.bold = True
        r1.font.size = Pt(11)
        r1.font.color.rgb = C_TEAL_MAIN
        r2 = add_run_to_p(p, txt)
        r2.font.size = Pt(10)
        r2.font.color.rgb = C_TXT_BODY

    # Imagen capturada en Xiaomi Redmi Pad SE (Cámaras)
    img_cam = "docs/capturas_dispositivo/disp_03_camaras.png"
    if os.path.exists(img_cam):
        frame9 = s9.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(8.8), Inches(1.6), Inches(3.7), Inches(5.3))
        frame9.fill.solid()
        frame9.fill.fore_color.rgb = C_BG_LIGHT
        frame9.line.color.rgb = C_TEAL_MAIN
        frame9.line.width = Pt(1.5)
        s9.shapes.add_picture(img_cam, Inches(8.95), Inches(1.7), width=Inches(3.4))

    # ==========================================
    # SLIDE 10: BIOSEGURIDAD ISO 17025
    # ==========================================
    s10 = prs.slides.add_slide(blank_layout)
    apply_white_bg(s10)
    add_slide_header(s10, "Bioseguridad ISO/IEC 17025: Bloqueo de Reactivos Caducados")

    add_clean_card(s10, Inches(0.8), Inches(1.6), Inches(7.5), Inches(5.3), "Garantía Metrológica y Protección Ambiental")
    tx10 = s10.shapes.add_textbox(Inches(1.0), Inches(2.1), Inches(7.1), Inches(4.6))
    tf10 = tx10.text_frame
    tf10.word_wrap = True
    items10 = [
        ("Punto 6.4 de la Norma ISO/IEC 17025:", "Exige control riguroso sobre la vigencia de patrones y reactivos para evitar distorsión de resultados en ensayos agronómicos."),
        ("Bloqueo Inviolable en la App Móvil:", "Al expirar la fecha de caducidad, la app bloquea automáticamente los botones 'USO EN PRÁCTICA' y 'REGISTRAR SALIDA'."),
        ("Canalización Obligatoria a MERMA:", "La única acción autorizada en el sistema es reclasificar el insumo a 'Merma' para confinamiento y neutralización controlada (NOM-005-STPS-1998)."),
        ("Protección del Manto Freático:", "Previene el vertido indebido de sustancias químicas peligrosas en las tarjas del laboratorio de Tizimín."),
        ("Pista de Auditoría Electrónica:", "Cada baja de reactivo registra fecha, hora, responsable y motivo en la base de datos inmutable.")
    ]
    for idx, (pre, txt) in enumerate(items10):
        p = tf10.add_paragraph() if idx > 0 else tf10.paragraphs[0]
        p.space_after = Pt(8)
        r1 = add_run_to_p(p, "⛔ " + pre + " ")
        r1.font.bold = True
        r1.font.size = Pt(11)
        r1.font.color.rgb = RGBColor(225, 29, 72)
        r2 = add_run_to_p(p, txt)
        r2.font.size = Pt(10)
        r2.font.color.rgb = C_TXT_BODY

    # Imagen capturada en Xiaomi Redmi Pad SE (Insumos)
    if os.path.exists(img_ins):
        frame10 = s10.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(8.8), Inches(1.6), Inches(3.7), Inches(5.3))
        frame10.fill.solid()
        frame10.fill.fore_color.rgb = C_BG_LIGHT
        frame10.line.color.rgb = C_TEAL_MAIN
        frame10.line.width = Pt(1.5)
        s10.shapes.add_picture(img_ins, Inches(8.95), Inches(1.7), width=Inches(3.4))

    # ==========================================
    # SLIDE 11: HU7 VISOR FORENSE HD
    # ==========================================
    s11 = prs.slides.add_slide(blank_layout)
    apply_white_bg(s11)
    add_slide_header(s11, "HU7 Visor Forense HD con Zoom 6x y Telemetría")

    add_clean_card(s11, Inches(0.8), Inches(1.6), Inches(7.5), Inches(5.3), "Supervisión Perimetral e Inspección Táctil")
    tx11 = s11.shapes.add_textbox(Inches(1.0), Inches(2.1), Inches(7.1), Inches(4.6))
    tf11 = tx11.text_frame
    tf11.word_wrap = True
    items11 = [
        ("Detección de Intrusión en Zona Roja:", "La Cámara 2 captura al instante a cualquier usuario no autorizado sobre mesas de fitopatología o microbiología."),
        ("Telemetría Forense con HUD:", "Foto guardada con timestamp, identificador de cámara (CAM-01 / CAM-02), caja delimitadora y nivel de severidad."),
        ("Zoom Multitáctil de 6x (InteractiveViewer):", "Permite al profesor o laboratorista pellizcar la pantalla de la tableta para ampliar rostros, credenciales y etiquetas."),
        ("Vibración Háptica y Alarma Sonora:", "Alerta de bolsillo inmediata en el teléfono para impedir accidentes biológicos en tiempo real."),
        ("Firma Digital de Atención:", "Permite marcar la incidencia como resuelta con trazabilidad directa en la bitácora.")
    ]
    for idx, (pre, txt) in enumerate(items11):
        p = tf11.add_paragraph() if idx > 0 else tf11.paragraphs[0]
        p.space_after = Pt(8)
        r1 = add_run_to_p(p, "🔍 " + pre + " ")
        r1.font.bold = True
        r1.font.size = Pt(11)
        r1.font.color.rgb = C_TEAL_MAIN
        r2 = add_run_to_p(p, txt)
        r2.font.size = Pt(10)
        r2.font.color.rgb = C_TXT_BODY

    # Imagen capturada en Xiaomi Redmi Pad SE (Visor Forense)
    img_forense = "docs/capturas_dispositivo/disp_08_visor_forense.png"
    if os.path.exists(img_forense):
        frame11 = s11.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(8.8), Inches(1.6), Inches(3.7), Inches(5.3))
        frame11.fill.solid()
        frame11.fill.fore_color.rgb = C_BG_LIGHT
        frame11.line.color.rgb = C_TEAL_MAIN
        frame11.line.width = Pt(1.5)
        s11.shapes.add_picture(img_forense, Inches(8.95), Inches(1.7), width=Inches(3.4))

    # ==========================================
    # SLIDE 12: CREDENCIAL DIGITAL QR
    # ==========================================
    s12 = prs.slides.add_slide(blank_layout)
    apply_white_bg(s12)
    add_slide_header(s12, "Credencial Digital QR y Control Biométrico de Acceso")

    add_clean_card(s12, Inches(0.8), Inches(1.6), Inches(7.5), Inches(5.3), "Identificación Digital y Erradicación del Papel")
    tx12 = s12.shapes.add_textbox(Inches(1.0), Inches(2.1), Inches(7.1), Inches(4.6))
    tf12 = tx12.text_frame
    tf12.word_wrap = True
    items12 = [
        ("Carnet Digital Institucional:", "Muestra fotografía del usuario, nombre completo, matrícula oficial y rol asignado (Docente, Laboratorista, Alumno)."),
        ("Estatus de Acreditación de Bioseguridad:", "Badge de color que valida si el alumno cuenta con el curso de inducción para ingreso a Zona Roja."),
        ("Código QR Dinámico Cifrado:", "Permite validación rápida frente a la lente de la Cámara 1 o en quioscos/torniquetes del laboratorio."),
        ("Cero Papel en Bitácoras:", "Elimina totalmente el uso de libretas físicas de registro de entradas y salidas."),
        ("Conmutación Rápida de Perfiles:", "Diseñada para auditorías y evaluaciones docentes directas en un toque.")
    ]
    for idx, (pre, txt) in enumerate(items12):
        p = tf12.add_paragraph() if idx > 0 else tf12.paragraphs[0]
        p.space_after = Pt(9)
        r1 = add_run_to_p(p, "✔ " + pre + " ")
        r1.font.bold = True
        r1.font.size = Pt(11)
        r1.font.color.rgb = C_TEAL_MAIN
        r2 = add_run_to_p(p, txt)
        r2.font.size = Pt(10.5)
        r2.font.color.rgb = C_TXT_BODY

    # Imagen capturada en Xiaomi Redmi Pad SE (Credencial)
    img_cred = "docs/capturas_dispositivo/disp_06_credencial.png"
    if os.path.exists(img_cred):
        frame12 = s12.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(8.8), Inches(1.6), Inches(3.7), Inches(5.3))
        frame12.fill.solid()
        frame12.fill.fore_color.rgb = C_BG_LIGHT
        frame12.line.color.rgb = C_TEAL_MAIN
        frame12.line.width = Pt(1.5)
        s12.shapes.add_picture(img_cred, Inches(8.95), Inches(1.7), width=Inches(3.4))

    # ==========================================
    # SLIDE 13: RETOS TECNICOS ENFRENTADOS
    # ==========================================
    s13 = prs.slides.add_slide(blank_layout)
    apply_white_bg(s13)
    add_slide_header(s13, "Retos Técnicos Enfrentados y Soluciones de Ingeniería")

    retos = [
        ("Reto 1: Bloqueo de Puertos Cloud en Redes Celulares", 
         "Problema: Los puntos de acceso celular bloquean los puertos 5432 y 6543 de Supabase.\nSolución: Implementación de arquitectura híbrida con SQLite local en el borde y sondeo TCP con fallback instantáneo a cero latencia.", C_TEAL_DARK),
        ("Reto 2: Saturación de Memoria por Streaming Dual RTSP", 
         "Problema: Decodificar dos flujos RTSP 1080p simultáneamente en el smartphone saturaba la memoria RAM de la app.\nSolución: Procesamiento desacoplado en el servidor central mediante hilos daemon y servicio de snapshots optimizados a 25 FPS.", C_TEAL_MAIN),
        ("Reto 3: Asignación Dinámica de IP al Cambiar de Red Wi-Fi", 
         "Problema: Al alternar entre redes Wi-Fi, la IP del servidor cambiaba, provocando desconexiones en el cliente móvil.\nSolución: Implementación de rutina asíncrona de auto-descubrimiento concorrente que sondea interfaces y resuelve la IP activa en <1.4 segundos.", C_TEAL_MEDIUM)
    ]
    for idx, (rtit, rtxt, rcol) in enumerate(retos):
        ry = Inches(1.6 + idx * 1.8)
        add_clean_card(s13, Inches(0.8), ry, Inches(11.733), Inches(1.6), rtit, border_color=C_BORDER_TEAL, bg_color=C_WHITE)
        
        bar_r = s13.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.8), ry, Inches(0.1), Inches(1.6))
        bar_r.fill.solid()
        bar_r.fill.fore_color.rgb = rcol
        bar_r.line.fill.background()

        tx = s13.shapes.add_textbox(Inches(1.05), ry + Inches(0.42), Inches(11.25), Inches(1.1))
        tf = tx.text_frame
        tf.word_wrap = True
        for l_idx, line in enumerate(rtxt.split("\n")):
            p = tf.add_paragraph() if l_idx > 0 else tf.paragraphs[0]
            p.text = line
            p.font.name = 'Arial'
            p.font.size = Pt(10.5)
            p.font.color.rgb = C_TXT_BODY
            p.space_after = Pt(2)

    # ==========================================
    # SLIDE 14: PROTOCOLO DEMOSTRACION EN VIVO (STEP CHEVRON FLOW)
    # ==========================================
    s14 = prs.slides.add_slide(blank_layout)
    apply_white_bg(s14)
    add_slide_header(s14, "Protocolo de Demostración en Vivo en Dispositivo Físico (5 Min)")

    # Banners de pasos estilo Step Chevron Flow de la referencia
    steps_bar = [
        ("PASO 1", "Conexión", C_TEAL_DARK),
        ("PASO 2", "Aforo", C_TEAL_MAIN),
        ("PASO 3", "Cámaras", C_TEAL_MEDIUM),
        ("PASO 4", "Insumos", C_CYAN),
        ("PASO 5", "Visor HU7", RGBColor(14, 165, 233))
    ]
    for s_idx, (s_num, s_nom, s_col) in enumerate(steps_bar):
        sx = Inches(0.8 + s_idx * 2.35)
        s_box = s14.shapes.add_shape(MSO_SHAPE.CHEVRON, sx, Inches(1.6), Inches(2.25), Inches(0.65))
        s_box.fill.solid()
        s_box.fill.fore_color.rgb = s_col
        s_box.line.fill.background()
        tf_s = s_box.text_frame
        p_s = tf_s.paragraphs[0]
        p_s.text = f"{s_num}: {s_nom}"
        p_s.alignment = PP_ALIGN.CENTER
        p_s.font.name = 'Arial'
        p_s.font.size = Pt(10.5)
        p_s.font.bold = True
        p_s.font.color.rgb = C_WHITE

    # Contenedor con el guión detallado
    add_clean_card(s14, Inches(0.8), Inches(2.4), Inches(11.733), Inches(4.5), "Secuencia Operativa para la Evaluación Docente")
    tx14 = s14.shapes.add_textbox(Inches(1.0), Inches(2.85), Inches(11.3), Inches(3.9))
    tf14 = tx14.text_frame
    tf14.word_wrap = True

    demo_guion = [
        ("Minuto 1: Inicio de Sesión y Auto-Detección:", "Abrir la app en Xiaomi Redmi Pad SE; demostrar la conexión automática al servidor y pulsar 'Sincronizar' para evidenciar el badge híbrido 🟢/🟠 en tiempo real."),
        ("Minuto 2: Control de Aforo Dinámico y Alerta Háptica:", "Simular acceso peatonal en Cámara 1; demostrar el incremento en barra de aforo y la vibración pesada en la tableta al superar el 80%."),
        ("Minuto 3: Monitoreo Dual Tapo C200 y Zonas ArUco:", "Cambiar a pestaña Cámaras; demostrar la detección facial en Cámara 1 y los polígonos perimetrales ArUco calibrados en Cámara 2."),
        ("Minuto 4: Alta de Insumo y Bloqueo ISO 17025 de Caducados:", "Registrar un reactivo con SKU automático y DatePicker; luego consultar un lote vencido para evidenciar el bloqueo total de despacho y el forzado a Merma."),
        ("Minuto 5: HU7 Visor Forense HD y Credencial Digital QR:", "Abrir una alerta crítica; demostrar el zoom táctil 6x sobre la fotografía forense y cerrar con el despliegue del carnet digital QR.")
    ]
    for idx, (pre, txt) in enumerate(demo_guion):
        p = tf14.add_paragraph() if idx > 0 else tf14.paragraphs[0]
        p.space_after = Pt(8)
        r1 = add_run_to_p(p, "⏱ " + pre + " ")
        r1.font.bold = True
        r1.font.size = Pt(10.5)
        r1.font.color.rgb = C_TEAL_MAIN
        r2 = add_run_to_p(p, txt)
        r2.font.size = Pt(10)
        r2.font.color.rgb = C_TXT_BODY

    # ==========================================
    # SLIDE 15: CONCLUSIONES (SPLIT LAYOUT STYLE)
    # ==========================================
    s15 = prs.slides.add_slide(blank_layout)
    apply_white_bg(s15)

    # Lado izquierdo: Tarjeta de conclusiones
    add_clean_card(s15, Inches(0.8), Inches(1.0), Inches(7.5), Inches(5.8), "Resultados y Visión del Proyecto AgroVision", border_color=C_BORDER_TEAL)
    tx15_l = s15.shapes.add_textbox(Inches(1.0), Inches(1.6), Inches(7.1), Inches(5.0))
    tf15_l = tx15_l.text_frame
    tf15_l.word_wrap = True

    conclusiones = [
        ("Erradicación Total del Papel:", "100% de digitalización en bitácoras de laboratorio, control de aforo y trazabilidad de inventarios."),
        ("Protección Ambiental de Tizimín:", "Cero tolerancia a sustancias agroquímicas caducadas vertidas al manto freático de la península."),
        ("Tecnología Accesible y Escalable:", "Integración de hardware comercial económico (Tapo C200 + Dispositivos Android) con software de grado industrial."),
        ("Formación Integral de Ingeniería:", "Articulación práctica de visión artificial, desarrollo móvil en Flutter, backend distribuido y norma ISO/IEC 17025.")
    ]
    for idx, (pre, txt) in enumerate(conclusiones):
        p = tf15_l.add_paragraph() if idx > 0 else tf15_l.paragraphs[0]
        p.space_after = Pt(12)
        r1 = add_run_to_p(p, "🌱 " + pre + " ")
        r1.font.bold = True
        r1.font.size = Pt(11)
        r1.font.color.rgb = C_TEAL_MAIN
        r2 = add_run_to_p(p, txt)
        r2.font.size = Pt(10.5)
        r2.font.color.rgb = C_TXT_BODY

    # Lado derecho: Panel Teal Sólido (estilo Financial Analysis de la referencia)
    p_r15 = s15.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(8.7), 0, Inches(4.633), Inches(7.5))
    p_r15.fill.solid()
    p_r15.fill.fore_color.rgb = C_TEAL_DARK
    p_r15.line.fill.background()

    tx15_r = s15.shapes.add_textbox(Inches(9.0), Inches(2.2), Inches(4.0), Inches(4.0))
    tf15_r = tx15_r.text_frame
    tf15_r.word_wrap = True

    pr_end1 = tf15_r.paragraphs[0]
    pr_end1.text = "¡GRACIAS POR SU ATENCIÓN!"
    pr_end1.font.name = 'Arial'
    pr_end1.font.size = Pt(22)
    pr_end1.font.bold = True
    pr_end1.font.color.rgb = C_WHITE
    pr_end1.space_after = Pt(14)

    pr_end2 = tf15_r.add_paragraph()
    pr_end2.text = "Sesión de Preguntas y Demostración en Dispositivo Físico"
    pr_end2.font.name = 'Arial'
    pr_end2.font.size = Pt(14)
    pr_end2.font.bold = True
    pr_end2.font.color.rgb = C_CYAN_LIGHT
    pr_end2.space_after = Pt(20)

    pr_end3 = tf15_r.add_paragraph()
    pr_end3.text = "AgroVision\nTecNM • Instituto Tecnológico de Tizimín\nNoviembre 2026"
    pr_end3.font.name = 'Arial'
    pr_end3.font.size = Pt(11)
    pr_end3.font.color.rgb = C_TEAL_PALE

    out_pptx = 'docs/Presentacion_Final_AgroVision_E9.pptx'
    prs.save(out_pptx)
    print(f"[OK] Presentación PowerPoint generada exitosamente en: {out_pptx}")

if __name__ == '__main__':
    create_presentation()
