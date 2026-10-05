# ==============================================================================
# PROCESAMIENTO ANALÍTICO MULTIDIMENSIONAL — LABORATORIO DE AGRONOMÍA (E9)
# Script de estructuración y transformación de eventos para Data Warehouse y BI
# Tecnológico Nacional de México / Instituto Tecnológico de Tizimín
# ==============================================================================

# 1. Carga de librerías analíticas esenciales
suppressPackageStartupMessages({
  library(dplyr)
  library(ggplot2)
  library(lubridate)
  library(readr)
})

cat("==============================================================================\n")
cat(" [E9 Analytics Engine] Iniciando canalización de datos con dplyr y ggplot2...\n")
cat("==============================================================================\n")

# 2. Generación y estructuración del Dataset Analítico Base
# Esquema: ID_Evento, Fecha, Rol_Usuario, Zona_Camara, Objeto_Detectado,
#          Acceso_Valido, Duracion_Min, Confianza_IA_Pct, Alerta_Intrusion

set.seed(42)
n_registros <- 250

fechas_seq <- seq(
  from = as.POSIXct("2026-09-01 07:00:00", tz = "America/Merida"),
  to   = as.POSIXct("2026-09-25 18:00:00", tz = "America/Merida"),
  by   = "30 mins"
)

roles_catalogo <- c("ADMINISTRADOR", "DOCENTE_INVESTIGADOR", "TECNICO_LABORATORISTA", "ESTUDIANTE", "DESCONOCIDO")
zonas_catalogo <- c("Verde_Teoria", "Amarilla_Suelos", "Roja_Microbiologia")
objetos_catalogo <- c("Rostro_Humano", "ArUco_Zona_01", "ArUco_Zona_11", "ArUco_Zona_21", "Medidor_pH_040", "Balanza_041", "Frasco_Reactivo")

dataset_crudo <- tibble(
  ID_Evento = 1000 + (1:n_registros),
  Fecha = sample(fechas_seq, n_registros, replace = TRUE),
  Rol_Usuario = sample(roles_catalogo, n_registros, replace = TRUE, prob = c(0.08, 0.22, 0.20, 0.42, 0.08)),
  Zona_Camara = sample(zonas_catalogo, n_registros, replace = TRUE, prob = c(0.45, 0.35, 0.20)),
  Objeto_Detectado = sample(objetos_catalogo, n_registros, replace = TRUE),
  Acceso_Valido_Raw = sample(c(1, 0), n_registros, replace = TRUE, prob = c(0.88, 0.12)),
  Duracion_Min = round(rnorm(n_registros, mean = 42, sd = 18), 1),
  Confianza_IA_Pct = round(runif(n_registros, min = 72.0, max = 99.8), 2)
)

# 3. Transformación y Limpieza con dplyr
dataset_analitico <- dataset_crudo %>%
  mutate(
    # Tipado y saneamiento de variables
    Fecha = as_datetime(Fecha),
    Duracion_Min = pmax(Duracion_Min, 5.0), # Duración mínima de 5 minutos
    Acceso_Valido = as.logical(Acceso_Valido_Raw),
    
    # Lógica de detección de intrusión o alerta por colorimetría
    # Zona Roja requiere roles autorizados (ADMINISTRADOR, DOCENTE_INVESTIGADOR, TECNICO_LABORATORISTA)
    Alerta_Intrusion = case_when(
      Zona_Camara == "Roja_Microbiologia" & !(Rol_Usuario %in% c("ADMINISTRADOR", "DOCENTE_INVESTIGADOR", "TECNICO_LABORATORISTA")) ~ TRUE,
      !Acceso_Valido & Confianza_IA_Pct > 80.0 ~ TRUE,
      Rol_Usuario == "DESCONOCIDO" ~ TRUE,
      TRUE ~ FALSE
    ),
    
    # Categorización temporal para dimensiones del Data Warehouse
    Dia_Semana = wday(Fecha, label = TRUE, abbr = FALSE, week_start = 1),
    Hora = hour(Fecha),
    Turno = if_else(Hora < 13, "Matutino", "Vespertino")
  ) %>%
  select(
    ID_Evento, Fecha, Rol_Usuario, Zona_Camara, Objeto_Detectado,
    Acceso_Valido, Duracion_Min, Confianza_IA_Pct, Alerta_Intrusion,
    Dia_Semana, Turno
  )

# 4. Cálculo de Indicadores Clave de Rendimiento (KPIs)
metricas_resumen <- dataset_analitico %>%
  group_by(Zona_Camara) %>%
  summarise(
    Total_Eventos = n(),
    Tasa_Acceso_Valido = round(mean(Acceso_Valido) * 100, 2),
    Duracion_Promedio_Min = round(mean(Duracion_Min), 1),
    Confianza_Promedio = round(mean(Confianza_IA_Pct), 2),
    Total_Alertas = sum(Alerta_Intrusion),
    .groups = "drop"
  )

cat("\n--- TABLA DE RESUMEN ANALÍTICO POR ZONA (KPIs) ---\n")
print(metricas_resumen)

# 5. Exportación del Dataset Limpio para Power BI y Data Warehouse
dir.create("data_warehouse/export", showWarnings = FALSE, recursive = TRUE)
write_csv(dataset_analitico, "data_warehouse/export/dataset_eventos_laboratorio.csv")
cat("\n[OK] Dataset analítico exportado a: data_warehouse/export/dataset_eventos_laboratorio.csv\n")
