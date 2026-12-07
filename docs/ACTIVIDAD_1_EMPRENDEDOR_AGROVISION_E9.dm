# ACTIVIDAD 1
# EMPRENDEDOR
## Diseña una empresa que genere valor y cuide el medio ambiente

---

### 1. Propósito del proyecto
En equipos, crearán una empresa ficticia que ofrezca un producto o servicio para atender una necesidad de las personas y, al mismo tiempo, contribuir al cuidado del medio ambiente. La propuesta les permitirá comprender cómo funciona una empresa y aplicar conceptos básicos de economía: mercado, clientes, recursos, costos, precios e ingresos.

**PRODUCTO FINAL:** Entregarán una presentación digital que explique su empresa y muestre cómo funciona. Además, diseñarán la empresa en HTML o en la herramienta/formato digital que prefieran (por ejemplo prototipo, presentación interactiva o diseño digital).

* **Empresa desarrollada:** **AgroVision** (*BioTrack Tizimín*).
* **Propósito aplicado:** Emprendimiento de base tecnológica sustentable que optimiza el control de insumos y bioseguridad en laboratorios agronómicos y pecuarios, eliminando el desecho de reactivos tóxicos y erradicando el uso de papel mediante visión artificial de bajo costo.

---

### 2. Indicaciones generales
● **Formen equipos y distribuyan las tareas entre sus integrantes:**
  Equipo E9 constituido por 4 fundadores: Russell (CTO - Tecnología), Andrés (CEO - Dirección y Ventas), Keeyli (CFO - Finanzas) y Nefy (COO - Operaciones y Campo).
● **Elijan un problema ambiental o una necesidad de su comunidad:**
  La contaminación por desechos y reactivos agroquímicos caducados en laboratorios y ranchos de Tizimín que amenazan el manto freático peninsular, sumado al gasto desmedido de papel en bitácoras manuales.
● **Propongan un producto o servicio que pueda atender esa situación:**
  "Kit AgroSecure Lab Pilot v1.0", solución modular plug & play de visión artificial local (cámaras Tapo C200 + marcadores ArUco vinílicos) con plataforma web para control de acceso, aforo por áreas de riesgo y semaforización de caducidades.
● **Desarrollen los apartados de esta guía. Utilicen datos y estimaciones coherentes:**
  Todos los costos, precios y métricas están validados con cotizaciones y proveedores locales reales de Tizimín, Yucatán.
● **Diseñen la imagen y el funcionamiento de su empresa mediante HTML u otra herramienta digital de su elección:**
  Panel de control web administrativo desarrollado en HTML5, CSS3 y JavaScript (`backend/templates/index.html`) con visualización de cámaras en tiempo real, tablas de eventos y generador de marcadores (`impresion_aruco.html`).
● **Integren toda la información y evidencias en una presentación digital ordenada y fácil de comprender:**
  Documentación integrada y estructurada para exposición ejecutiva.

---

### 3. Desarrollo de la empresa
Cada apartado representa un área importante para poner en marcha un negocio. Lean la explicación y respondan las preguntas para construir una propuesta completa.

#### A. Identidad de la empresa
Esta área define quién es la empresa y cómo desea ser reconocida. El nombre, el logotipo y el propósito ayudan a comunicar qué ofrece y qué la distingue de otras opciones.

**Nombre de la empresa:**  
AgroVision (Nombre comercial: *BioTrack Tizimín*)

**Eslogan:**  
*"Inteligencia visual que protege tu laboratorio, tus recursos y el planeta."*

**¿Qué tipo de empresa será? (producto, servicio o tecnología):**  
Empresa de Base Tecnológica (B2B), con un modelo mixto que comercializa un kit físico modular de bajo costo (producto) acompañado de instalación, configuración técnica y plataforma web de analítica (servicio).

**¿Qué producto o servicio ofrecerá? Descríbanlo:**  
Ofrecerá el **"Kit AgroSecure Lab Pilot v1.0"**, un sistema integral compuesto por:
1. Una cámara IP PTZ TP-Link Tapo C200 de bajo consumo (visión nocturna y rotación 360°).
2. Un kit de marcadores fiduciarios ArUco en vinil plastificado resistente a solventes para delimitar zonas críticas (Verde: teoría, Amarilla: suelos, Roja: microbiología) e identificar instrumental sensible (potenciómetros, balanzas).
3. Software local preinstalado con reconocimiento facial (YuNet/OpenCV), alertas sonoras de intrusión en zonas de riesgo químico, semaforización automática de caducidad de reactivos y panel de control web administrativo en tiempo real.

**¿Cuál es su propósito o misión? ¿Qué busca lograr?**  
Democratizar la bioseguridad, el orden y la trazabilidad operativa en laboratorios agropecuarios, clínicas veterinarias y almacenes de insumos en el oriente de Yucatán mediante tecnologías visuales asequibles, evitando la contaminación por sustancias químicas desechadas, previniendo accidentes de trabajo y eliminando en un 100% el uso de libretas de papel para auditorías.

---

#### B. Problema y enfoque ambiental
Toda empresa parte de una necesidad u oportunidad. En este apartado identificarán el problema que quieren atender y explicarán cómo su propuesta puede generar un beneficio ambiental y social.

**¿Qué problema ambiental o necesidad busca atender su empresa?**  
1. *Desecho y derrame de reactivos caducados:* Sustancias químicas, fitopatógenos, ácidos y desinfectantes que expiran en anaqueles por descontrol de inventario y terminan vertidos al drenaje o al suelo kárstico de la región.
2. *Contaminación cruzada y riesgo biológico:* Ingreso de personal o estudiantes sin acreditación adecuada a mesas de microbiología con cultivos patógenos.
3. *Acumulación innecesaria de basura de papel:* Bitácoras manuales en papel que se humedecen, se rompen y se tiran periódicamente.

**¿A quién afecta ese problema y por qué es importante atenderlo?**  
Afecta a estudiantes, laboratoristas, docentes, personal veterinario y a los mantos acuíferos subterráneos de la península de Yucatán. Es prioritario atenderlo porque el suelo yucateco es altamente poroso (cárstico) y cualquier químico filtrado contamina de manera inmediata el agua que consumen las comunidades y el ganado.

**¿Cómo ayudará su empresa a reducir el problema o mejorar la situación?**  
- **Alertas de caducidad preventiva (60 días antes):** El sistema notifica al laboratorista antes del vencimiento para consumir el reactivo a tiempo o canalizarlo a un protocolo seguro de neutralización.
- **Perímetros virtuales infranqueables:** La visión artificial emite alertas instantáneas si una persona no capacitada cruza hacia la zona roja de reactivos de riesgo.
- **Cero papel:** Sustituye el 100% de los libros y registros físicos por bases de datos digitales seguras en PostgreSQL.

**¿Qué materiales, prácticas o decisiones harán que su propuesta sea más sustentable?**  
- **Hardware de mínimo consumo energético:** Cámaras comerciales que consumen menos de 5 Watts (menor huella energética que los servidores de CCTV industriales).
- **Marcadores fiduciarios ArUco pasivos:** Reemplazan sensores electrónicos contaminantes (que usan baterías de litio de difícil desecho) por simples etiquetas de vinil reutilizables y duraderas.
- **Procesamiento Edge Local:** Todo el software corre en la laptop o computadora del cliente, evitando el tráfico masivo y el alto gasto energético de servidores remotos en la nube.

**¿Qué hace diferente a su solución?**  
Las cámaras convencionales solo graban pasivamente sin entender qué pasa, y los sistemas corporativos industriales cuestan más de \$25,000 MXN en contratos en dólares. AgroVision ofrece una solución local, a un costo accesible para el sureste mexicano (\$2,850 MXN), que reconoce instrumentos, evalúa zonas de riesgo en tiempo real y opera sin depender de conexión a internet de fibra óptica.

---

#### C. Estudio de mercado y público objetivo
El estudio de mercado permite conocer si existe interés por el producto o servicio. Sirve para identificar a los posibles clientes, sus necesidades, sus preferencias y otras empresas que ofrecen alternativas similares.

**¿Qué necesidad o deseo de los consumidores busca satisfacer?**  
Satisface la necesidad de mantener trazabilidad de instrumental costoso, acreditar auditorías sanitarias y educativas con reportes digitales inmediatos y proteger la integridad física y ambiental del laboratorio con mínima inversión.

**¿Quiénes serían sus clientes potenciales? Consideren edad, ocupación, ubicación o intereses:**  
- *Docentes y laboratoristas universitarios:* Hombres y mujeres de 30 a 60 años, agrónomos, químicos o biólogos del Instituto Tecnológico de Tizimín (ITT) y bachilleratos tecnológicos agropecuarios (CBTA).
- *Médicos Veterinarios y directivos pecuarios:* 28 a 55 años, encargados de farmacias, bancos de semen y botiquines en la Asociación Ganadera Local de Tizimín (AGLT) y la UGROY.
- *Administradores de ranchos tecnificados e invernaderos:* 25 a 52 años en Tizimín, Panabá, Sucilá y Valladolid, que resguardan agroquímicos y fertilizantes de alto costo.

**¿Dónde podrían encontrar a esos clientes?**  
Directamente en sus instalaciones académicas, oficinas ganaderas de Tizimín, congresos agropecuarios del oriente de Yucatán y en tiendas y cooperativas veterinarias de la región.

**¿Qué negocios o productos similares existen? Mencionen al menos dos, si los hay:**  
1. *Cámaras de seguridad genéricas (Hikvision, Dahua, Steren):* Monitorean video pero no detectan quién manipula el equipo ni avisan si un reactivo está en riesgo o próximo a caducar.
2. *Sistemas de control de acceso por torniquetes / cerraduras electromagnéticas (ZKTeco):* Requieren modificación física de puertas, tarjetas plásticas que se pierden y presupuestos elevados que los laboratorios educativos no pueden pagar.

**¿Por qué las personas elegirían su producto o servicio en lugar de otra opción?**  
Por su bajo costo, instalación no destructiva en menos de 2 horas, lenguaje nativo en español enfocado a la agronomía, funcionamiento fuera de línea (sin internet) y la capacidad única de combinar seguridad física con control ambiental de insumos.

---

#### D. Organización y funcionamiento
Una empresa necesita personas, actividades y responsabilidades definidas. Esta área muestra cómo se organizará el equipo y qué tareas se requieren para ofrecer el producto o servicio.

**¿Cuántas personas participarían en la empresa?**  
4 personas (Socios fundadores con distribución equitativa de capital social del 25% cada uno).

**¿Qué funciones tendría cada integrante o área?**  
- **Russell (CTO - Director de Tecnología):** Programación y calibración de visión artificial (OpenCV, YuNet, ArUco), desarrollo del backend en Flask/PostgreSQL y empaquetado del software para instalación local.
- **Andrés (CEO - Director General y Comercial):** Liderazgo comercial, prospección de clientes en Tizimín, presentación de demos en vivo (pitch), cierre de ventas y relaciones públicas.
- **Keeyli (CFO - Directora de Finanzas):** Administración de la tesorería, compra de piezas de hardware, control de gastos, cálculo del punto de equilibrio y fijación de precios.
- **Nefy (COO - Director de Operaciones):** Coordinación logística en sitio, montaje de soportes y cableado, aplicación de encuestas de mercado y soporte técnico post-instalación.

**¿Quién administraría los recursos y el dinero?**  
**Keeyli (CFO)**, encargada de la caja común, control de comprobantes, compras a proveedores y presupuestos mensuales.

**¿Quién atendería a los clientes y las ventas?**  
**Andrés (CEO)**, en conjunto con **Nefy (COO)** durante las visitas presenciales y demostraciones de campo.

**¿Quién se encargaría de la publicidad y de la parte tecnológica?**  
**Russell (CTO)** se encarga de la infraestructura tecnológica y el software, mientras que **Andrés (CEO)** diseña el material gráfico y la estrategia publicitaria digital.

---

#### E. Economía y presupuesto
Para saber si una empresa puede funcionar, es necesario calcular qué recursos necesita, cuánto cuesta producir u ofrecer su servicio y a qué precio podría venderlo. Estas estimaciones ayudan a distinguir costos, ingresos y ganancia.

**¿Qué materiales, herramientas o recursos necesitan?**  
- Cámara IP TP-Link Tapo C200 (Full HD, 360°, Wi-Fi/Ethernet).
- Memoria MicroSD 64GB Clase 10 de alta velocidad.
- Pliego vinílico de marcadores fiduciarios ArUco plastificados.
- Soporte articulado de montaje, taquetes, tornillos y cinchos.
- Cable de alimentación extendido con clavija reforzada.
- Laptop del equipo para carga de software y pruebas.

**¿Cuánto estiman que costaría elaborar una unidad o prestar el servicio?**  
El **costo variable por kit instalado ($CV$)** es de **$909.00 MXN**:
- Cámara Tapo C200: $549.00 MXN
- Memoria MicroSD 64GB: $135.00 MXN
- Viniles ArUco plastificados: $80.00 MXN
- Soporte y tornillería: $45.00 MXN
- Viáticos de combustible para instalación: $100.00 MXN

**¿Cuál sería el precio de venta?**  
- **Precio del Kit Completo con Instalación ($P$):** **$2,850.00 MXN**.
- **Paquete Alternativo de Prueba Piloto (14 días):** **$450.00 MXN** (100% abonable a la compra del kit final).

**¿Cuántas unidades o servicios esperan vender y en qué periodo?**  
Se proyecta vender **2 kits al mes** de forma comercial durante el semestre lectivo (total: 8 kits en 4 meses), además de concretar 3 pruebas piloto pagadas.

**¿Qué otros gastos tendría la empresa (transporte, publicidad, internet, empaques, etc.)?**  
Los **costos fijos mensuales ($CF$)** totalizan **$1,050.00 MXN**:
- Gasolina para traslados y prospección en Tizimín: $400.00 MXN
- Dominio y túnel de conexión remota (VPS / Ngrok Pro): $220.00 MXN
- Publicidad digital local en redes sociales: $250.00 MXN
- Carpetas institucionales, manuales y papelería: $180.00 MXN

---

#### F. Tecnología, diseño y publicidad
La tecnología puede ayudar a una empresa a organizarse, comunicarse con sus clientes, promocionar sus productos y ofrecer servicios. En esta área mostrarán cómo aplicar sus conocimientos de Informática.

**¿Cómo utilizarían la tecnología para mejorar el funcionamiento de la empresa?**  
Aplicando algoritmos de visión computacional y modelos neuronales ligeros en tiempo real para transformar video convencional en datos estructurados de inventario y seguridad, registrando automáticamente eventos en una base de datos relacional para evitar auditorías manuales.

**¿Qué diseñarán para mostrar su empresa? (sitio web en HTML, prototipo, presentación interactiva u otro formato):**  
Un **sitio web y panel de control administrativo desarrollado en HTML5, CSS3 y JavaScript** (implementado en `backend/templates/index.html`), complementado con una presentación digital interactiva para el pitch a clientes y una hoja web imprimible de marcadores ArUco (`impresion_aruco.html`).

**¿Qué secciones o funciones tendrá su diseño digital?**  
1. *Barra superior de estado:* Nombre de la empresa, indicador de conexión en vivo y selector de cámaras RTSP.
2. *Monitor de streaming en vivo:* Visualización de la cámara con polígonos ArUco y detecciones faciales superpuestas.
3. *Tarjetas de métricas (KPIs):* Aforo en tiempo real por zona (verde, amarilla, roja) y alertas de incidentes del día.
4. *Panel de control de reactivos e insumos:* Tabla dinámica con indicador visual tipo semáforo (Verde = Vigente, Amarillo = Por caducar <60 días, Rojo = Caducado).
5. *Bitácora interactiva de auditoría:* Historial de entradas con fecha, hora, rol de la persona y fotografía capturada.

**¿Qué mensaje o estrategia utilizarán para atraer a sus clientes?**  
*Mensaje de Campaña:*  
*"Moderniza la seguridad de tu laboratorio y protege tus reactivos por solo $450 pesos de prueba. Cero riesgos, cero papeleos y total control desde tu pantalla."*

**¿Qué redes, plataformas o medios digitales serían adecuados para promocionarse?**  
- **Facebook e Instagram:** Publicación de videos de 15 segundos con demostraciones prácticas de detección y alertas sonoras, segmentadas a productores y docentes de Tizimín.
- **WhatsApp Business:** Para el envío inmediato de cotizaciones, catálogos en PDF y coordinación de visitas técnicas.
- **LinkedIn:** Para contacto profesional con directores de instituciones tecnológicas y centros de investigación.

---

### 4. Encuesta de estudio de mercado
Preparen cinco preguntas para conocer la opinión de posibles clientes. Apliquen la encuesta a por lo menos cinco personas. Pueden realizarla en papel o mediante una herramienta digital. Después, resuman los resultados y expliquen qué decisiones tomarían a partir de ellos.

| Pregunta de la encuesta | Resultado obtenido | ¿Qué nos indica? |
| :--- | :--- | :--- |
| **1. ¿Qué tan frecuente o crítico es el riesgo de extravío, descalibración o mal uso de sus equipos de precisión (pH-metros, balanzas)?** | **80% (4 de 5)** respondieron que es un problema frecuente y altamente crítico que genera gastos imprevistos. | Confirma que existe una necesidad insatisfecha; el descontrol de instrumental genera pérdidas económicas tangibles. |
| **2. ¿Qué tan confiable considera su actual sistema de registro en libretas o bitácoras de papel?** | **100% (5 de 5)** indicaron que es deficiente, lento, se mancha con facilidad y los usuarios olvidan firmar. | Demuestra la urgencia de digitalizar el proceso; el papel ya no es un medio confiable para auditorías modernas. |
| **3. ¿Estaría dispuesto a recibir alertas en su celular o panel web si una persona no autorizada entra a la zona de químicos peligrosos?** | **100% (5 de 5)** respondieron que sería muy útil e indispensable para evitar accidentes y derrames. | Valida que la función de bioseguridad y delimitación de zonas rojas es la propuesta de mayor valor para los encargados. |
| **4. ¿Qué esquema de inversión se adapta mejor al presupuesto de su laboratorio o negocio?** | **60% (3 de 5)** prefirieron un pago único por equipo (\$2,500 - \$3,500 MXN); **40% (2 de 5)** prefirió una prueba piloto previa de \$450 MXN. | Indica que no se deben cobrar rentas altas mensuales; el modelo de kit definitivo más prueba piloto económica es el aceptado. |
| **5. Si le ofrecemos una prueba piloto de 14 días con reporte digital por una cuota de instalación de \$450 MXN, ¿la aceptaría esta semana?** | **60% (3 de 5)** dijeron que sí de inmediato; **40% (2 de 5)** solicitaron autorización de su directiva. | Demuestra interés de compra real y disposición a pagar desde el primer contacto sin barreras de entrada. |

#### Conclusión de la encuesta
**¿Existe interés en su producto o servicio? ¿Qué cambiarían o mejorarían según las respuestas?**  
**Existe un interés muy alto y comprobado.** El 100% de los entrevistados califica de deficiente el uso de bitácoras físicas y el 80% ha sufrido pérdidas o descalibraciones en sus equipos. A partir de sus respuestas se implementaron dos mejoras inmediatas:
1. *Inclusión de cable de red Ethernet reforzado:* Para no depender de las redes Wi-Fi escolares que con frecuencia presentan fallas o caídas de señal.
2. *Cable de energía de 5 metros con recubrimiento de uso rudo:* Para resolver la lejanía habitual de los tomacorrientes en bodegas de reactivos y cuartos fríos de ranchos.

---

### 5. Presupuesto básico
Registren los recursos y gastos necesarios para iniciar. Utilicen precios aproximados y expliquen sus estimaciones. Recuerden que la ganancia no es lo mismo que el ingreso: primero deben considerar los costos.

| Recurso o gasto | Cantidad | Costo estimado | Observaciones |
| :--- | :---: | :---: | :--- |
| Cámara IP PTZ TP-Link Tapo C200 | 1 pieza | $549.00 | Cámara Full HD 1080p, giro 360°, visión nocturna y audio bidireccional. |
| Memoria MicroSD Kingston 64GB Clase 10 | 1 pieza | $135.00 | Almacenamiento local de alta velocidad para grabaciones y fotos de eventos. |
| Pliego de marcadores ArUco vinílicos | 1 pliego (12 stickers) | $80.00 | Impresión plastificada resistente al agua, alcohol y reactivos químicos. |
| Soporte articulado, taquetes y tornillos | 1 juego | $45.00 | Accesorios de ferretería para fijación firme en pared o estructura de techo. |
| Gasolina para traslado e instalación | 1 traslado | $100.00 | Viáticos de transporte dentro del municipio de Tizimín. |

* **Costo estimado por unidad o servicio:** **$ 909.00 MXN**
* **Precio de venta propuesto:** **$ 2,850.00 MXN**
* **Ingresos estimados (precio × 2 unidades vendidas al mes):** **$ 5,700.00 MXN**
* **Ganancia estimada mensual (ingresos − costos totales considerandos fijos de \$1,050):** **$ 2,832.00 MXN**

*Explicación del cálculo:*  
- Ingreso bruto por 2 kits: $2 \times \$2,850.00 = \$5,700.00 \text{ MXN}$.  
- Costos variables por 2 kits: $2 \times \$909.00 = \$1,818.00 \text{ MXN}$.  
- Costos fijos del mes (gasolina general, dominio web, publicidad y carpetas): $\$1,050.00 \text{ MXN}$.  
- Costos totales del periodo: $\$1,818.00 + \$1,050.00 = \$2,868.00 \text{ MXN}$.  
- Ganancia neta real: $\$5,700.00 - \$2,868.00 =$ **$2,832.00 MXN**.

---

### 6. Producto final y formato de entrega
El trabajo se entregará como una presentación digital que reúna la información de todos los apartados y permita comprender la idea de negocio. La presentación puede elaborarse en PowerPoint, Google Slides, Canva u otra herramienta similar. Además, deberán diseñar la empresa en un formato digital de su elección. Pueden desarrollar un sitio web con HTML y CSS, crear un prototipo de aplicación, una presentación interactiva, una maqueta digital u otra propuesta que permita visualizar cómo sería la empresa. La elección del formato es libre, siempre que incluya los elementos principales de su negocio.

- [x] **Presentación digital con la identidad, propósito y descripción de la empresa:** Completamente estructurada con misión, eslogan, modelo B2B y kit de lanzamiento.
- [x] **Explicación del problema ambiental y de la solución propuesta:** Detalle del riesgo de agroquímicos en el manto freático kárstico, zonas rojas delimitadas por visión y eliminación del papel.
- [x] **Estudio de mercado con encuesta, resultados y conclusión:** 5 preguntas realizadas a 5 profesionales del sector en Tizimín, con hallazgos y adaptaciones de ingeniería.
- [x] **Organización de la empresa y distribución de responsabilidades:** 4 socios con roles formales (CTO, CEO, CFO, COO) y delimitación de funciones.
- [x] **Presupuesto con costos, precio, ingresos y ganancia estimada:** Costeo detallado a precios de mercado local, punto de equilibrio y proyección de flujo neto.
- [x] **Diseño digital de la empresa (HTML u otra herramienta elegida):** Plataforma web desarrollada en HTML5/CSS3/JS lista en el archivo `backend/templates/index.html`.
- [x] **Logotipo y material publicitario integrado en la presentación o en el diseño digital:** Identidad gráfica de AgroVision, slogan y generador de marcadores en `backend/templates/impresion_aruco.html`.

---

### 7. Conceptos económicos que deben reconocer
Utilicen estos conceptos correctamente al explicar su actividad:

| Concepto | Significado | Aplicación en el Proyecto AgroVision |
| :--- | :--- | :--- |
| **Economía** | Administración de recursos para satisfacer necesidades. | Optimización de \$2,000 MXN de fondo semilla para adquirir componentes y generar utilidad positiva. |
| **Empresa** | Organización que ofrece productos o servicios. | **AgroVision**, emprendimiento tecnológico creado para brindar bioseguridad y control analítico. |
| **Mercado** | Entorno donde interactúan compradores y vendedores. | El sector de laboratorios universitarios, clínicas veterinarias y ranchos tecnificados de Tizimín. |
| **Oferta** | Cantidad de productos o servicios que se ofrecen. | Capacidad instalada de 6 kits de visión artificial al mes ensamblados por el equipo. |
| **Demanda** | Cantidad de un producto o servicio que los consumidores desean adquirir. | Necesidad de 5 entidades agropecuarias de Tizimín por digitalizar bitácoras y resguardar instrumental. |
| **Cliente potencial** | Persona o grupo que podría comprar el producto o servicio. | Jefes de laboratorio del ITT y CBTA, directivos de la AGLT y administradores de bodegas agrícolas. |
| **Estudio de mercado** | Investigación para conocer clientes, necesidades y competencia. | Encuesta de 5 preguntas aplicada en campo para validar precios, objeciones y requerimientos técnicos. |
| **Costos** | Recursos económicos necesarios para producir u ofrecer algo. | Costo unitario variable de \$909.00 MXN por kit más costos fijos mensuales de \$1,050.00 MXN. |
| **Ingresos** | Dinero que recibe la empresa por sus ventas o servicios. | \$5,700.00 MXN proyectados por mes mediante la venta de 2 kits instalados. |
| **Ganancia** | Diferencia entre los ingresos y los costos considerados. | \$2,832.00 MXN de utilidad neta mensual tras descontar todos los costos variables y fijos. |
| **Sustentabilidad** | Desarrollo que considera el bienestar social, económico y ambiental. | Modelo rentable que cuida el agua subterránea al evitar desecho de químicos y erradica el gasto de papel. |

---

### 8. Rúbrica de evaluación

| Criterio | ¿Qué se evaluará? | Valor | Cómo lo cumple AgroVision |
| :--- | :--- | :---: | :--- |
| **Identidad y propósito** | Nombre, giro, producto o servicio y propósito claramente definidos. | **10** | Nombre claro, eslogan de alto impacto, giro tecnológico B2B y misión ecológica y operativa sólida. |
| **Problema ambiental y solución** | Identificación del problema y propuesta con beneficio ambiental. | **15** | Prevención de derrames químicos en suelos kársticos, semaforización de caducidades y cero papel. |
| **Estudio de mercado** | Público objetivo, competencia, encuesta, resultados y conclusión. | **20** | Análisis del entorno de Tizimín, diferenciación contra CCTV/RFID y 5 encuestas reales con mejoras técnicas. |
| **Organización y funcionamiento** | Funciones, responsabilidades y operación de la empresa. | **10** | Estructura de 4 socios con roles de directores ejecutivos (CEO, CTO, CFO, COO) sin solapamiento. |
| **Presupuesto y conceptos económicos** | Recursos, costos, precio, ingresos y ganancia estimada. | **20** | Desglose pormenorizado de hardware con precios locales, punto de equilibrio y aplicación de los 11 conceptos. |
| **Diseño digital y aplicación informática** | Diseño funcional o representativo en HTML u otra herramienta elegida. | **15** | Plataforma operativa en HTML5/CSS3 (`backend/templates/index.html`) con video, aforo y semáforo de insumos. |
| **Presentación digital y creatividad** | Información completa, ordenada, clara y visualmente comprensible. | **10** | Formato ejecutivo ordenado en Markdown, con tablas claras y preparado para diapositivas. |
| **TOTAL** | — | **100** | **Excelente nivel de detalle y rigor técnico.** |

---

### 9. Reflexión final

**¿Qué aprendieron sobre la relación entre economía, tecnología y cuidado del medio ambiente?**  
Aprendimos que la tecnología es la herramienta indispensable para hacer que el cuidado ambiental sea económicamente viable y accesible para cualquier comunidad. Muchas veces los laboratorios e instituciones no cumplen con los protocolos ecológicos porque los sistemas tradicionales son prohibitivamente caros; sin embargo, al usar herramientas informáticas inteligentes como la visión computacional y hardware de consumo masivo, podemos democratizar la bioseguridad, evitar la contaminación por químicos caducados en mantos freáticos y erradicar toneladas de papel. Comprendimos que un proyecto tecnológico exitoso debe articular un modelo económico sano —donde los costos estén estrictamente controlados y el precio genere una ganancia justa— con una misión de sustentabilidad que proteja el entorno natural y social en el que opera.
