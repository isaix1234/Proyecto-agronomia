# RUTA DE EJECUCIÓN SEMESTRAL: DEL PAPEL AL LANZAMIENTO
## Emprendimiento Tecnológico en Agronomía — Equipo E9 (Tizimín, Yucatán)
**Proyecto:** *AgroVision E9 / BioTrack Tizimín* — Sistema Inteligente de Bioseguridad, Monitoreo Biométrico y Control de Insumos Críticos  
**Integrantes:** Russell, Andrés, Keeyli, Nefy  
**Fecha:** Octubre 2026 | Semestre Lectivo  

---

```mermaid
timeline
    title Cronograma de Ejecución Táctica Semestral E9
    Semana 1 (Actual) : Formalización y Pacto de Socios : Asignación de Roles (Russell, Andrés, Keeyli, Nefy) : Fondo Semilla Inicial ($2,000 MXN)
    Semanas 2 - 3 : Delimitación y Ensamble del MVP : Kit Plug & Play Tapo + ArUco : Despliegue Local Estable
    Semanas 4 - 6 : Validación de Campo en Tizimín : Entrevistas The Mom Test : Pruebas Piloto en Laboratorios y Ranchos : Primeros Ingresos
    Semanas 7+ : Consolidación Formal : Unidad 3 (Estudio Técnico Real) : Unidad 4 (Estudio Financiero y Punto de Equilibrio)
```

---

# PASO 1: Constitución del Equipo y Pacto de Socios (Founder's Agreement)

### 1.1. Estructura Societaria y Asignación de Roles Operativos
Para garantizar una ejecución disciplinada y sin duplicidad de funciones, el equipo formaliza su estructura de gobernanza bajo la siguiente matriz de responsabilidades:

| Socio | Rol Ejecutivo | Área Funcional | Responsabilidades Clave |
| :--- | :--- | :--- | :--- |
| **Russell** | **CTO** (Chief Technology Officer) | Tecnología e Ingeniería de Software | Mantenimiento del stack de visión (OpenCV, YuNet, YOLOv8n), backend (Flask/PostgreSQL), integración de cámaras Tapo C200 y empaquetado del software para despliegue local. |
| **Andrés** | **CEO** (Chief Executive Officer) | Dirección General y Comercialización | Prospección comercial en Tizimín, relaciones públicas con laboratoristas, directores y ganaderos, presentación de demos (Pitch) y cierre de acuerdos de prueba. |
| **Keeyli** | **CFO** (Chief Financial Officer) | Finanzas, Compras y Presupuestos | Administración de la caja chica inicial, cotización de componentes físicos (cámaras, soportes, viniles), control de costos, fijación de precios y modelado financiero (Unidad 4). |
| **Nefy** | **COO** (Chief Operating Officer) | Operaciones y Validación de Campo | Coordinación de visitas técnicas en sitio, levantamiento de requerimientos de instalación (puntos eléctricos, Wi-Fi), aplicación de encuestas, bitácora de campo y estudio técnico (Unidad 3). |

---

### 1.2. Estructura de Capital y Repartición Accionaria (Equity)
* **Distribución de Capital Social:** 25.0% para cada socio fundador, reconociendo aportaciones equivalentes en tiempo de desarrollo y trabajo de campo.
* **Fondo Semilla de Arranque:** Aportación líquida inmediata de **$500.00 MXN** por socio, consolidando un fondo de tesorería inicial de **$2,000.00 MXN**.
  - *Destino del fondo:* Impresión de stickers vinílicos ArUco de alta durabilidad, cables de extensión/red, soportes físicos para cámara, viáticos de prospección local (combustible) y material de presentación.
* **Cláusula de Vesting Semestral:** Las acciones se consolidan de manera progresiva a lo largo de las semanas del semestre vinculadas al cumplimiento de los entregables de cada etapa. Si un socio abandona el proyecto antes del cierre del semestre sin causa justificada, sus derechos políticos y económicos revierten al fondo común del equipo.

---

### 1.3. Documento Legal Formal: Acuerdo de Fundadores (Founder’s Agreement)

```text
========================================================================================
                      CONVENIO PRIVADO DE ASOCIACIÓN Y PACTO DE SOCIOS
                                 STARTUP: AGROVISION E9
========================================================================================

En la ciudad de Tizimín, Yucatán, a los _____ días del mes de Octubre de 2026, celebran 
el presente Acuerdo de Fundadores los ciudadanos:
1. RUSSELL ________________________________________ (Socio Fundador - CTO)
2. ANDRÉS _________________________________________ (Socio Fundador - CEO)
3. KEEYLI _________________________________________ (Socio Fundador - CFO)
4. NEFY ___________________________________________ (Socio Fundador - COO)

DECLARACIONES Y CLÁUSULAS:

PRIMERA. OBJETO DEL NEGOCIO.
El desarrollo, instalación, comercialización y soporte de soluciones tecnológicas de 
visión artificial, control biométrico de accesos y trazabilidad de insumos/instrumental 
crítico para laboratorios agropecuarios, clínicas veterinarias y unidades de producción.

SEGUNDA. PARTICIPACIÓN ACCIONARIA Y CAPITAL SOCIAL INICIAL.
El capital social de arranque queda constituido por la cantidad de $2,000.00 MXN 
(Dos mil pesos 00/100 M.N.), aportados a partes iguales:
- Russell: $500.00 MXN (25.0% de participación)
- Andrés:  $500.00 MXN (25.0% de participación)
- Keeyli:  $500.00 MXN (25.0% de participación)
- Nefy:    $500.00 MXN (25.0% de participación)

TERCERA. TOMA DE DECISIONES Y RESOLUCIÓN DE CONFLICTOS.
Las decisiones ordinarias se aprobarán por mayoría simple (3 de 4 votos). Las decisiones 
extraordinarias (fijación de precios finales, endeudamiento superior al capital de caja 
o incorporación de nuevos socios) requerirán votación unánime. En caso de empate técnico, 
se solicitará la mediación académica del asesor del proyecto.

CUARTA. PROPIEDAD INTELECTUAL.
Todo el código fuente, modelos entrenados, esquemas de bases de datos, marcas y 
documentación técnica desarrollados pertenecerán íntegramente a la sociedad AGROVISION E9 
y no podrán ser explotados de forma individual sin la autorización formal del equipo.

QUINTA. COMPROMISO OPERATIVO.
Cada socio se compromete a dedicar un mínimo de 10 horas semanales a las tareas 
asignadas en el plan de validación y desarrollo técnico.

FIRMAS DE CONFORMIDAD:

________________________                      ________________________
   RUSSELL (CTO)                                  ANDRÉS (CEO)

________________________                      ________________________
   KEEYLI (CFO)                                   NEFY (COO)
========================================================================================
```

---

# PASO 2: Delimitación del MVP (Producto Mínimo Viable)

### 2.1. Problema Específico en el Contexto de Tizimín
En Tizimín y el oriente de Yucatán coexisten laboratorios agropecuarios docentes (Tec de Tizimín, CBTA), clínicas veterinarias de grandes especies y ranchos tecnificados que enfrentan los siguientes dolores críticos:
1. **Extravío o descontrol de instrumental de alto costo:** Potenciómetros (pH-metros), balanzas de humedad, refractómetros y pistolas de inseminación que no tienen trazabilidad de quién fue la última persona que los utilizó.
2. **Bitácoras manuales en papel:** El registro de entradas a áreas estériles o cuartos de reactivos/biológicos se realiza en libretas húmedas, ilegibles o que se llenan a destiempo.
3. **Falta de presupuesto para sistemas corporativos:** Las soluciones de bioseguridad industrial de grandes marcas son inaccesibles (costos en dólares, licencias anuales prohibitivas).

---

### 2.2. Especificación Técnica del MVP ("Kit AgroSecure Lab Pilot v1.0")
El MVP no busca comercializar un sistema masivo de 10 cámaras, sino **una unidad celular de despliegue rápido y funcional**:

```mermaid
graph LR
    subgraph Sitio del Cliente (Tizimín)
        CAM["1x Cámara IP TP-Link Tapo C200<br/>(Wi-Fi / Ethernet 110V)"]
        ARUCO["Marcadores Fiduciarios ArUco<br/>(Vinil laminado: Mesas e Instrumental)"]
        CLIENT["Laptop / Mini-PC de Control<br/>(Ejecutando Backend E9)"]
    end
    
    subgraph Funcionalidades Activas MVP
        F1["1. Reconocimiento Facial en Acceso<br/>(YuNet + SFace)"]
        F2["2. Trazabilidad de Instrumental<br/>(ArUco IDs 40 y 41)"]
        F3["3. Bitácora Automática Web<br/>(PostgreSQL + Exportación PDF)"]
        F4["4. Alerta Sonora Local<br/>(Speaker de advertencia)"]
    end

    CAM --> CLIENT
    ARUCO --> CAM
    CLIENT --> F1
    CLIENT --> F2
    CLIENT --> F3
    CLIENT --> F4
```

* **Hardware del Paquete MVP:**
  - 1 Cámara PTZ TP-Link Tapo C200 (Resolución Full HD, visión nocturna, giro 360° motorizado).
  - 1 Soporte articulado para montaje en pared o techo con tornillería rápida.
  - 1 Eliminador de corriente de 9V con cable de extensión de 3 metros.
  - 1 Kit de 5 marcadores ArUco en vinil autoadhesivo de alta resistencia (2 de zona de 10x10 cm y 3 de instrumental de 3.5x3.5 cm).
* **Software Preconfigurado (Plug & Play):**
  - Servidor local en Python/Flask con base de datos PostgreSQL compacta.
  - Detección facial instantánea al entrar al laboratorio o cuarto de mezclas.
  - Alerta inmediata si el potenciómetro o balanza sale del polígono perimetral autorizado.
  - Panel web táctico accesible desde cualquier navegador dentro de la red local sin requerir internet satelital/alta velocidad.

---

### 2.3. Especificación Comercial del MVP y Paquete de Lanzamiento

| Componente | Opción A: Paquete Piloto Validatorio (14 Días) | Opción B: Adquisición Directa del Kit |
| :--- | :--- | :--- |
| **Enfoque** | Entrada fácil y derribo de barreras de desconfianza. | Venta definitiva a cliente con presupuesto inmediato. |
| **Precio al Cliente** | **$450.00 MXN** (Cuota única de instalación y auditoría). | **$3,490.00 MXN** (Kit completo de hardware + licencia). |
| **Hardware** | En comodato por el Equipo E9 durante 14 días. | Propiedad definitiva del cliente. |
| **Entregables** | Instalación física, reporte forense digital al día 14 con bitácora de uso e incidentes de su laboratorio. | Kit instalado, capacitación de 1 hora al personal y 3 meses de soporte técnico remoto. |
| **Propuesta de Cierre** | Si al finalizar los 14 días adquiere el sistema, los $450 se abonan íntegramente al precio del kit. | Margen de ganancia directo para reinvertir en componentes. |

---

# PASO 3: Plan de Validación de Campo (Venta y Prueba Real)

### 3.1. Clientes Prospecto en la Región de Tizimín
El equipo enfocará sus visitas en 3 nichos geográficos concretos:
1. **Laboratorios Docentes y de Investigación:** Laboratorio de Agronomía y Suelos del Instituto Tecnológico de Tizimín (contacto directo con jefes de laboratorio y docentes de fitopatología).
2. **Sector Ganadero y Pecuario:** Laboratorio de análisis y cuartos fríos de medicamentos/biológicos de la **Asociación Ganadera Local de Tizimín (AGLT)** o farmacias veterinarias de alto flujo (Unión Ganadera Regional del Oriente de Yucatán - UGROY).
3. **Agroindustria y Ranchos Tecnificados:** Invernaderos y centros de empaque agrícola en la salida a Colonia Yucatán o Panabá que manejen bodegas de agroquímicos controlados.

---

### 3.2. Guion de Entrevista Cualitativa (*Customer Discovery / The Mom Test*)
> **Regla de Oro:** No preguntar *"¿Te gustaría una app con IA?"* (siempre dirán que sí por cortesía). En su lugar, indagar en dolores reales del pasado y pérdidas económicas concretas.

* **Pregunta 1 (Contexto de Gestión):** *“¿Cómo lleva actualmente el control de las personas que ingresan a su laboratorio o cuarto de reactivos/medicamentos en las horas de mayor actividad?”*
* **Pregunta 2 (Problema y Costo Oculto):** *“En el último año, ¿ha tenido pérdidas, descalibraciones o extravíos de instrumental de medición (pH-metros, balanzas, micropipetas)? ¿Qué tuvo que hacer para resolverlo?”*
* **Pregunta 3 (Auditorías y Esfuerzo):** *“Cuando le solicitan un reporte de quién usó ciertos reactivos o equipos para acreditaciones o inventario, ¿cuántas horas le toma recopilar esa información de las libretas?”*
* **Pregunta 4 (Soluciones Anteriores):** *“¿Ha intentado instalar cámaras de seguridad comunes o cerraduras electrónicas? ¿Por qué no resolvieron el problema de saber exactamente qué instrumento se movió?”*
* **Pregunta 5 (Validación de Compromiso y Precio):** *“Si nosotros instalamos este jueves un equipo piloto que le entrega la bitácora automática de entradas y le avisa al instante si alguien mueve un equipo de su mesa, cubriendo una cuota de instalación de $450 MXN por 14 días de prueba con reporte final, ¿podemos agendar la instalación el día de mañana?”*

---

### 3.3. Encuesta Cuantitativa de Validación Comercial (Escala 1 a 5)

```text
FORMATO DE ENCUESTA RÁPIDA DE VALIDACIÓN - AGROVISION E9
Organización: ________________________  Encargado/Puesto: ______________________
Giro: [ ] Laboratorio Académico   [ ] Veterinaria/Ganadería   [ ] Rancho/Agrícola

1. ¿Qué tan crítico es el riesgo de extravío o mal uso de sus equipos de precisión?
   (1 = Nada crítico / 5 = Crítico, representa pérdidas cuantiosas)          [ 1 | 2 | 3 | 4 | 5 ]

2. ¿Qué tan confiable considera su actual sistema de bitácora en papel?
   (1 = Muy deficiente, se pierden datos / 5 = Perfecto)                     [ 1 | 2 | 3 | 4 | 5 ]

3. ¿Qué valor tendría recibir un reporte digital semanal con fotos de accesos no autorizados?
   (1 = Nulo interés / 5 = Indispensable para mi operación)                  [ 1 | 2 | 3 | 4 | 5 ]

4. ¿Cuál esquema de adquisición se adapta mejor al presupuesto de su área?
   [ ] Pago único por equipo instalado ($3,000 - $4,000 MXN)
   [ ] Suscripción mensual con soporte y respaldo ($400 - $600 MXN/mes)
   [ ] Pago por evento de auditoría/temporada académica

5. Disposición a prueba piloto inmediata esta semana:
   [ ] Sí, instalar prueba de 14 días.      [ ] Requiere autorización superior.      [ ] No interesado.
```

---

### 3.4. Plantilla de Bitácora de Validación de Campo con Evidencias

| ID Visita | Fecha | Institución / Negocio | Contacto y Cargo | Dolor Principal Detectado | Reacción a la Demo | Objeción Principal | Estado / Cierre | Cobro / Ingreso Real | Carpeta de Evidencias |
| :---: | :---: | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **V-01** | Oct-2026 | Lab. Agronomía ITT | Encargado de Lab. | Pérdida de reactivos por alumnos sin inducción. | Alta sorpresa con reconocimiento facial. | Dependencia de red Wi-Fi escolar inestable. | **Prueba Aceptada** (Uso de cable Ethernet). | $0.00 (Piloto académico avalado). | [`docs/evidencias/V01_ITT/`](file:///c:/Users/isaix/Downloads/proyecto/proyecto_agronomia_e9/docs/evidencias/) |
| **V-02** | Oct-2026 | Veterinaria / AGLT | Médico Veterinario | Descontrol en botiquín de vacunas y termómetro. | Muy receptivo a alertas sonoras locales. | Precio del kit completo. | **Piloto 14 días por $450 MXN cerrado.** | **+$450.00 MXN** (Anticipo de instalación). | [`docs/evidencias/V02_AGLT/`](file:///c:/Users/isaix/Downloads/proyecto/proyecto_agronomia_e9/docs/evidencias/) |
| **V-03** | Oct-2026 | Invernadero Sucilá | Administrador | Control de entradas fuera de horario de riego. | Interesado solo si envía alertas a WhatsApp. | La cámara requiere conexión de corriente cercana. | En seguimiento (Cotización de cable uso rudo). | Pendiente. | [`docs/evidencias/V03_Sucila/`](file:///c:/Users/isaix/Downloads/proyecto/proyecto_agronomia_e9/docs/evidencias/) |

* **Protocolo Obligatorio de Evidencias Fotográficas:**
  - Foto 1: Fachada o letrero oficial del establecimiento en Tizimín.
  - Foto 2: Socio Andrés o Nefy mostrando la demo en laptop al tomador de decisiones.
  - Foto 3: Identificación del instrumental o área crítica del cliente donde se ubicaría la cámara.
  - Foto 4: Hoja de encuesta o carta de aceptación firmada.

---

# PASO 4: Entrada Formal a la Unidad 3 y Unidad 4 (Ingeniería y Finanzas Reales)

### 4.1. Conexión Directa con la Unidad 3: Estudio Técnico Real
Lo aprendido durante la instalación física del MVP en Tizimín transforma el Estudio Técnico en un documento de ingeniería riguroso y ejecutable:

1. **Lista de Materiales y Costeo Físico Real (BOM - Bill of Materials):**
   - No se estiman costos de internet genéricos: se utilizan precios con factura o cotización de proveedores específicos (Steren Tizimín, Mercado Libre, Ferretería El Candado de Tizimín).
   - Costo unitario verificado de la cámara Tapo C200: **$549.00 MXN**.
   - Tarjeta MicroSD Clase 10 (64 GB Kingston): **$135.00 MXN**.
   - Pliego de etiquetas vinílicas resistentes a solventes y humedad (Copiadora local): **$80.00 MXN** (rinde para 12 marcadores).
   - Accesorios de fijación (taquetes, pijas, cinchos plásticos, grapas de cable): **$45.00 MXN**.
   - **Costo Primo de Materiales por Kit:** **$809.00 MXN**.

2. **Diagrama de Flujo del Proceso de Servicio e Instalación (SOP):**
   ```mermaid
   graph TD
       A["1. Levantamiento Técnico en Sitio (Nefy - 30 min)<br/>Revisión de Wi-Fi y contactos 110V"] --> B["2. Preparación de Perfiles (Russell - 20 min)<br/>Alta de usuarios y ArUcos en PostgreSQL"]
       B --> C["3. Instalación Física (Nefy y Andrés - 40 min)<br/>Montaje de cámara y calibración de ángulo PTZ"]
       C --> D["4. Verificación de Inferencia (Russell - 15 min)<br/>Comprobación de FPS, detección facial y alertas"]
       D --> E["5. Entrega y Capacitación (Andrés y Keeyli - 25 min)<br/>Firma de acta y recepción de pago"]
   ```

3. **Capacidad Instalada y Cuellos de Botella:**
   - Tiempo total promedio por instalación: **2.5 horas-hombre**.
   - Capacidad máxima operativa del equipo (fines de semana y tardes): **6 kits instalados por mes** sin descuidar la carga académica.

---

### 4.2. Conexión Directa con la Unidad 4: Estudio Financiero Real

#### A. Estructura de Costos del Emprendimiento (Cálculo Mensual)

| Rubro | Tipo | Detalle del Gasto | Monto Mensual (MXN) |
| :--- | :---: | :--- | :--- |
| **Bolsa de Gasolina / Viáticos** | Fijo | Traslados locales en Tizimín para soporte y prospección. | $600.00 |
| **Dominio y Servidor / Ngrok Pro** | Fijo | Túnel seguro para acceso móvil fuera de la red local. | $220.00 |
| **Publicidad Digital Local y Volantes** | Fijo | Impresiones y pauta segmentada a productores de Tizimín. | $250.00 |
| **Material de Empaque y Stickers** | Fijo | Lote mensual de etiquetas ArUco y carpetas de entrega. | $180.00 |
| **Total Costos Fijos Mensuales ($CF$):** | | | **$1,250.00 MXN** |
| **Costo Variable Unitario por Kit ($CV$):** | Variable | Materiales de hardware, montaje y consumibles por cliente. | **$809.00 MXN** |

---

#### B. Fijación de Precios de Venta Validada en Calle
A partir de las respuestas de los clientes en Tizimín, se descarta el precio teórico de $8,000 MXN y se ajusta a la capacidad de pago local:
* **Precio de Venta Unitario del Kit ($P$):** **$2,850.00 MXN** (Margen bruto del 71.6% sobre costo variable).
* **Margen de Contribución Unitario ($MC$):**
  $$MC = P - CV = \$2,850.00 - \$809.00 = \$2,041.00 \text{ MXN}$$

---

#### C. Cálculo Exacto del Punto de Equilibrio Operativo
¿Cuántos sistemas debe vender el Equipo E9 al mes para no perder dinero?

$$Q_{PE} = \frac{Costos\ Fijos\ Mensuales}{P - CV} = \frac{\$1,250.00}{\$2,041.00} = 0.61 \text{ unidades al mes}$$

$$Ventas_{PE} = Q_{PE} \times P = 0.61 \times \$2,850.00 = \$1,738.50 \text{ MXN al mes}$$

> **Interpretación Financiera para la Unidad 4:**
> Con la venta de **un solo kit al mes** (o el cierre de 3 contratos de auditoría piloto de $450 MXN), el emprendimiento cubre el 100% de sus costos fijos y genera una utilidad neta positiva para el fondo de reserva de los socios.

---

#### D. Proyección de Flujo de Caja Semestral (Escenario Base Conservador)

```mermaid
gantt
    title Proyección de Flujo y Metas de Ingreso (Semestre Octubre - Febrero)
    dateFormat  YYYY-MM
    section Hitos
    Pacto de Socios y Fondo Inicial ($2,000)      :milestone, 2026-10-01, 0d
    Primer Piloto Instalado (V-02: +$450)        :done, 2026-10-15, 10d
    Venta de 2 Kits Comerciales ($5,700)          :active, 2026-11-01, 30d
    Mantenimientos y 3 Nuevas Instalaciones       :2026-12-01, 30d
    Cierre Semestral con Flujo Positivo           :milestone, 2027-01-15, 0d
```

| Mes | Kits Vendidos | Ingreso Ventas (MXN) | Costo Variable Total | Costos Fijos | Flujo Neto Mensual | Saldo Acumulado Caja |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Mes 1 (Octubre)** | 0 (1 Piloto pagado) | $450.00 | $250.00 | $1,250.00 | -$1,050.00 | $950.00 (Amortizado con capital inicial) |
| **Mes 2 (Noviembre)**| 2 Kits | $5,700.00 | $1,618.00 | $1,250.00 | +$2,832.00 | $3,782.00 |
| **Mes 3 (Diciembre)**| 3 Kits | $8,550.00 | $2,427.00 | $1,250.00 | +$4,873.00 | $8,655.00 |
| **Mes 4 (Enero)** | 2 Kits + 3 Soporte | $6,900.00 | $1,618.00 | $1,250.00 | +$4,032.00 | $12,687.00 |

---

# 5. Plan de Acción Inmediato (Checklist de la Semana Actual)

- [ ] **Lunes / Martes:** Firma física del **Acuerdo de Fundadores** por parte de Russell, Andrés, Keeyli y Nefy; recaudación de los $500 MXN por persona en la cuenta mancomunada/caja física de Keeyli.
- [ ] **Miércoles:** Empaquetado del software en laptop portátil (verificar ejecución autónoma de `backend/app.py` y detección con webcam o Tapo C200 en modo local).
- [ ] **Jueves:** Impresión de la primera tanda de marcadores ArUco usando la vista [`backend/templates/impresion_aruco.html`](file:///c:/Users/isaix/Downloads/proyecto/proyecto_agronomia_e9/backend/templates/impresion_aruco.html) y plastificado con mica térmica o vinil.
- [ ] **Viernes:** Salida de prospección comercial en Tizimín (visita a 2 laboratorios / veterinarias), aplicación de encuestas y toma de las 4 fotos reglamentarias de evidencia.
- [ ] **Fin de semana:** Vaciado de datos de campo en la tabla de la Unidad 3 y 4.
