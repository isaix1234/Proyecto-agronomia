# MANUAL DE DESARROLLO, ONBOARDING Y COLABORACIÓN
## Sistema AgroVision E9 — Laboratorio de Agronomía
**Tecnológico Nacional de México — Instituto Tecnológico de Tizimín**  
**Asignatura:** Desarrollo de Aplicaciones para Dispositivos Móviles  
**Versión del Manual:** 1.0 (Octubre 2026)  

---

## 📌 Contenido del Manual
1. [Información General del Repositorio y Equipo](#1-información-general-del-repositorio-y-equipo)
2. [Descarga e Instalación del Repositorio (Clonado)](#2-descarga-e-instalación-del-repositorio-clonado)
3. [Configuración de la Base de Datos (Supabase Nube vs. PostgreSQL Local)](#3-configuración-de-la-base-de-datos)
4. [Entorno de Desarrollo Backend (Python & Flask API)](#4-entorno-de-desarrollo-backend-python--flask-api)
5. [Entorno de Desarrollo Móvil (Flutter App)](#5-entorno-de-desarrollo-móvil-flutter-app)
6. [Flujo de Trabajo Diario con Git (Git Flow & Scrum)](#6-flujo-de-trabajo-diario-con-git-git-flow--scrum)
7. [Reglas para Modificación de Esquema y Datos](#7-reglas-para-modificación-de-esquema-y-datos)
8. [Catálogo de Comandos Rápidos ("Chuleta" de Terminal)](#8-catálogo-de-comandos-rápidos)

---

## 1. Información General del Repositorio y Equipo

* **Repositorio Remoto Oficial:** `https://github.com/isaix1234/Proyecto-agronomia.git`
* **Rama Principal Estable:** `master`
* **Rama de Integración Activa:** `develop`
* **Integrantes del Equipo y Módulos Asignados:**
  * **Keeyli Ek Mas** (*Product Owner*): Dashboard de aforo en vivo (`HU2`) y registro de movimientos de inventario/merma (`HU5`).
  * **Andrés Pech Dzul** (*Scrum Master*): Catálogo de insumos con filtros (`HU3`) y centro de alertas de bioseguridad (`HU6`).
  * **Russell Méndez Lugo** (*Lead Developer*): Arquitectura Flutter, autenticación/credencial digital (`HU1`) y semaforización de caducidades (`HU4`).
  * **Nefy Canché Puc** (*Developer Colaborador*): Auditoría visual/zoom de evidencias (`HU7`) y pruebas en dispositivos Android físicos.

---

## 2. Descarga e Instalación del Repositorio (Clonado)

Cada integrante del equipo debe ejecutar los siguientes pasos en su computadora por única vez:

### Paso 2.1: Aceptar la invitación en GitHub
1. Revisa tu correo o entra a `https://github.com/isaix1234/Proyecto-agronomia`.
2. Acepta la invitación de colaborador (*Accept invitation*).

### Paso 2.2: Clonar el repositorio
Abre una terminal (PowerShell, Git Bash o CMD) en la carpeta donde guardas tus proyectos:
```bash
git clone https://github.com/isaix1234/Proyecto-agronomia.git
cd Proyecto-agronomia
```

### Paso 2.3: Cambiarse a la rama `develop`
```bash
git checkout develop
git pull origin develop
```

---

## 3. Configuración de la Base de Datos

El sistema soporta dos modos de base de datos. Cada desarrollador puede elegir la que mejor se adapte a su situación:

```text
┌─────────────────────────────────────────────────────────────┐
│                    ARCHIVO .env EN LA RAÍZ                 │
├──────────────────────────────┬──────────────────────────────┤
│  MODO A: SUPABASE (NUBE)     │  MODO B: POSTGRESQL LOCAL    │
│  • Cero instalaciones        │  • Funciona sin internet     │
│  • Datos sincronizados vivos │  • Ideal para pruebas solas  │
└──────────────────────────────┴──────────────────────────────┘
```

### ☁️ MODO A: Conexión Compartida en la Nube (Supabase) — *¡Recomendado!*
No necesitas instalar PostgreSQL en tu equipo. Todos comparten la misma base de datos en tiempo real.

1. En la raíz de tu proyecto, crea un archivo llamado `.env` (puedes copiar [.env.example](file:///.env.example)).
2. Agrega exactamente esta configuración:
```env
# =============================================================================
# BASE DE DATOS EN LA NUBE (SUPABASE POSTGRESQL - EQUIPO E9)
# =============================================================================
DATABASE_URL=postgresql+psycopg2://postgres.vjndwlqkvkxlfdtotknu:Wt695SvgI81jU8FE@aws-0-us-east-1.pooler.supabase.com:5432/postgres

DB_USER=postgres.vjndwlqkvkxlfdtotknu
DB_PASSWORD=Wt695SvgI81jU8FE
DB_HOST=aws-0-us-east-1.pooler.supabase.com
DB_PORT=5432
DB_NAME=postgres

# Cámara Tapo C200
CAMERA_USER=isaix1234
CAMERA_PASSWORD=56t78.89H
CAMERA_IP=192.168.43.233
CAMERA_PORT=554
CAMERA_STREAM=stream2
RTSP_URL=rtsp://isaix1234:56t78.89H@192.168.43.233:554/stream2
```

3. **Verificar conexión:**
```bash
python backend/database.py
```
Debe responder: `[OK] Conexión establecida exitosamente con PostgreSQL!` con 8 tablas encontradas.

---

### 💻 MODO B: Base de Datos Local (PostgreSQL en tu propia PC)
Úsala si no tienes internet o si quieres hacer pruebas destructivas sin alterar los datos del equipo.

1. Abre tu terminal de PostgreSQL (`psql`) o **pgAdmin** y crea la base de datos:
```sql
CREATE DATABASE laboratorio_agronomia;
```

2. En tu archivo `.env`, configura tus credenciales locales:
```env
DB_USER=postgres
DB_PASSWORD=tu_contraseña_local_de_postgres
DB_HOST=localhost
DB_PORT=5432
DB_NAME=laboratorio_agronomia
DATABASE_URL=postgresql+psycopg2://postgres:tu_contraseña_local_de_postgres@localhost:5432/laboratorio_agronomia
```

3. **Cargar automáticamente todas las tablas y datos semilla:**
Ejecuta el script automatizado:
```bash
python backend/init_db.py
```
¡Listo! El script creará todas las tablas, roles, reactivos agrícolas, zonas y usuario de prueba.

---

## 4. Entorno de Desarrollo Backend (Python & Flask API)

El backend expone la API REST que consume la aplicación móvil y la interfaz web.

### Paso 4.1: Crear y activar el entorno virtual
En la raíz del proyecto:
```bash
# En Windows (PowerShell):
python -m venv venv
.\venv\Scripts\Activate.ps1

# En Linux / Mac:
python3 -m venv venv
source venv/bin/activate
```

### Paso 4.2: Instalar dependencias
```bash
pip install -r requirements.txt
```

### Paso 4.3: Iniciar el servidor backend
```bash
python backend/app.py
```
El servidor arrancará en: `http://localhost:5000` (o `http://127.0.0.1:5000`).

### Endpoints principales de prueba:
* `GET http://localhost:5000/api/resumen`: Retorna aforo actual, estado de cámaras y métricas de seguridad.
* `GET http://localhost:5000/api/insumos`: Retorna el catálogo con cálculo de semaforización de caducidades.
* `POST http://localhost:5000/api/insumos/movimientos`: Registra entradas/salidas de reactivos.
* `GET http://localhost:5000/api/alertas`: Retorna incidentes de bioseguridad y zonas vulneradas.
* `GET http://localhost:5000/api/usuarios`: Consulta usuarios y niveles de acreditación.

---

## 5. Entorno de Desarrollo Móvil (Flutter App)

La aplicación móvil está ubicada en la subcarpeta `mobile_flutter/`.

### Paso 5.1: Requisitos previos
* Tener instalado el **Flutter SDK** (versión 3.x o superior).
* Tener configurado un emulador Android (Android Studio) o un teléfono físico con depuración USB activada.

### Paso 5.2: Instalar dependencias de Flutter
```bash
cd mobile_flutter
flutter pub get
```

### Paso 5.3: Configurar la dirección del backend
Abre el archivo `mobile_flutter/lib/services/api_service.dart`:
* Si ejecutas la app en **Windows Desktop o Web**: Usa `http://localhost:5000`.
* Si ejecutas en un **Emulador Android**: Usa `http://10.0.2.2:5000` (es el alias que Android da a la PC anfitriona).
* Si ejecutas en un **Celular físico**: Pon la IP local de tu PC (ejemplo: `http://192.168.1.XX:5000`), asegurándote de que el teléfono y la PC estén en el mismo Wi-Fi.

### Paso 5.4: Ejecutar la aplicación
```bash
# Para correr en el emulador o dispositivo conectado:
flutter run

# O en Windows escritorio para pruebas ultra-rápidas:
flutter run -d windows
```

---

## 6. Flujo de Trabajo Diario con Git (Git Flow & Scrum)

Para trabajar en equipo de manera profesional y evitar sobrescribir código ajeno:

### Regla 1: NUNCA programes directamente en `master` ni en `develop`
Cada quien debe trabajar en su rama de característica (*feature branch*).

### Nombre de ramas según tu tarea:
* **Russell:** `feature/HU1-credencial-digital` o `feature/HU4-semaforo-caducidades`
* **Keeyli:** `feature/HU2-dashboard-aforo` o `feature/HU5-movimientos-stock`
* **Andrés:** `feature/HU3-catalogo-insumos` o `feature/HU6-alertas-seguridad`
* **Nefy:** `feature/HU7-auditoria-capturas`

---

### Ciclo Diario de 5 Pasos:

#### 1. Antes de iniciar a programar (Estar actualizado):
```bash
git checkout develop
git pull origin develop
git checkout feature/mi-rama
git merge develop
```

#### 2. Programar y guardar tus cambios:
Realiza tus modificaciones de código y luego confirma tus avances:
```bash
git status
git add .
git commit -m "feat(mobile): agregar buscador en tiempo real en insumos_screen"
```

> **Formato de commits:**
> * `feat:` Nueva funcionalidad o pantalla.
> * `fix:` Corrección de un error o bug.
> * `docs:` Cambios en manuales o reportes.
> * `style:` Ajustes visuales, colores o CSS/Flutter themes.

#### 3. Subir tu rama a GitHub:
```bash
git push -u origin feature/mi-rama
```

#### 4. Abrir un Pull Request (PR) en GitHub:
1. Entra a `https://github.com/isaix1234/Proyecto-agronomia`.
2. Verás el botón amarillo: **"Compare & pull request"**.
3. Selecciona:
   * **Base:** `develop` $\leftarrow$ **Compare:** `feature/mi-rama`.
4. Escribe qué cambios hiciste y solicita la revisión de tu compañero.

#### 5. Aprobación y Fusión:
El Scrum Master (Andrés) o la Product Owner (Keeyli) revisan el PR y presionan **"Merge pull request"**. ¡Listo! El código queda integrado en `develop` para todos.

---

## 7. Reglas para Modificación de Esquema y Datos

Como ahora todos compartimos la base de datos de **Supabase**:

1. **NO borrar tablas:** Queda estrictamente prohibido ejecutar `DROP TABLE` en Supabase.
2. **Si necesitas una nueva columna o tabla:**
   * Primero define la clase o columna en [backend/models/oltp_models.py](file:///backend/models/oltp_models.py).
   * Comunícalo en el grupo de WhatsApp o en la reunión diaria Scrum.
   * Ejecuta la sincronización controlada mediante el backend.
3. **Imágenes y Archivos Grandes:**
   * Las capturas pesadas y fotos de prueba no deben subirse a Git si pesan más de 5 MB. El archivo [.gitignore](file:///.gitignore) ya protege el repositorio contra archivos basura.

---

## 8. Catálogo de Comandos Rápidos ("Chuleta" de Terminal)

| ¿Qué quiero hacer? | Comando |
|:---|:---|
| **Ver en qué rama estoy y qué archivos modifiqué** | `git status` |
| **Descargar lo más nuevo que subieron mis compañeros** | `git checkout develop && git pull origin develop` |
| **Crear una rama nueva para mi tarea** | `git checkout -b feature/nombre-de-mi-tarea` |
| **Cambiarme a una rama existente** | `git checkout nombre-de-la-rama` |
| **Guardar y subir mis cambios** | `git add .`<br>`git commit -m "feat: descripcion"`<br>`git push origin mi-rama` |
| **Deshacer mis cambios locales si me equivoqué** | `git restore .` |
| **Verificar si la base de datos responde** | `python backend/database.py` |
| **Poblar la base de datos desde cero** | `python backend/init_db.py` |
| **Iniciar el servidor Flask** | `python backend/app.py` |
| **Iniciar la app móvil Flutter** | `cd mobile_flutter && flutter run` |

---
*Manual elaborado para el equipo AgroVision E9. Ante cualquier duda o impedimento técnico, acudir con el Scrum Master o el Lead Developer.*
