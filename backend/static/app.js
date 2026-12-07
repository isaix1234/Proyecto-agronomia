/**
 * AgroVision — Lógica Frontend Interactiva, Biometría Facial y Feedback por Voz
 * Compatible con escritorio y dispositivos móviles.
 */

// Estado global de la aplicación
const AppState = {
    tabActual: 'monitoreo',
    camaras: [],
    usuarios: [],
    roles: [],
    insumos: [],
    movimientos: [],
    auditoriaSubTab: 'accesos', // 'accesos' | 'alertas' | 'movimientos'
    filtrosAuditoria: { desde: '', hasta: '', usuario: '', tipo: '' },
    modoFoto: 'camara', // 'archivo' | 'camara' | 'tapo'
    tipoCaptura: 'rafaga', // 'rafaga' (5 poses multi-vector) | 'unica'
    webcamStream: null,
    capturedBase64: null,
    serverIp: '127.0.0.1',
    audioDestino: 'estacion', // 'estacion' (Bocina física en puerta) | 'silencio'
    ultimoTimestampHablado: 0,
    ultimoSujetoHablado: '',
    vmsModoPanel: 'vivo', // 'vivo' | 'hoy'
    vmsPresentes: [],
    vmsIdentificadosHoy: [],
    vmsAforoInfo: null,
    
    // Configuración y estado de la Ráfaga Guiada (5 Poses)
    poseActual: 0,
    posesCapturadas: [],
    rafagaEnProgreso: false,
    intervalAnalisisPosicion: null,
    posesConfig: [
        { id: 0, nombre: "Frente", titulo: "Paso 1 de 5: Mira directo al frente", voz: "Por favor, mira directo a la cámara", instruccion: "Rostro neutro de frente" },
        { id: 1, nombre: "Giro Izq", titulo: "Paso 2 de 5: Gira suavemente a la izquierda", voz: "Gira lentamente la cabeza a la izquierda", instruccion: "Giro sutil a la izquierda" },
        { id: 2, nombre: "Giro Der", titulo: "Paso 3 de 5: Gira suavemente a la derecha", voz: "Ahora gira lentamente a la derecha", instruccion: "Giro sutil a la derecha" },
        { id: 3, nombre: "Ángulo", titulo: "Paso 4 de 5: Inclina suavemente la cabeza", voz: "Inclina suavemente la cabeza hacia arriba", instruccion: "Inclinación vertical" },
        { id: 4, nombre: "Distancia", titulo: "Paso 5 de 5: Acércate un poco a la cámara", voz: "Acércate un paso a la cámara", instruccion: "Acercamiento a la lente" }
    ]
};

// =============================================================================
// 1. INICIALIZACIÓN
// =============================================================================
document.addEventListener('DOMContentLoaded', () => {
    obtenerInfoServidor();
    cargarRolesSelect();
    cambiarTab('monitoreo');

    // Polling del último reconocimiento facial en puerta cada 1.5 segundos
    setInterval(consultarUltimoAccesoBiometrico, 1500);

    // Polling de presencia por ID (VMS lateral) cada 1.8s y consolidado del día cada 5s
    cargarPanelVmsVivo();
    cargarPanelVmsHoy();
    setInterval(() => {
        if (AppState.tabActual === 'monitoreo') {
            cargarPanelVmsVivo();
        }
    }, 1800);
    setInterval(() => {
        if (AppState.tabActual === 'monitoreo') {
            cargarPanelVmsHoy();
        }
    }, 5000);

    // Polling continuo de alertas críticas perimetrales cada 2.5 segundos
    cargarAlertasRecientes();
    setInterval(() => {
        if (AppState.tabActual === 'monitoreo') {
            cargarAlertasRecientes();
        }
    }, 2500);

    // Auto-refresco de estado de visión de insumos cuando esté en pestaña inventario
    setInterval(() => {
        if (AppState.tabActual === 'inventario') {
            actualizarVisionInsumosStatus();
        }
    }, 3000);

    // Auto-refresco de métricas generales cada 10 segundos
    setInterval(() => {
        if (AppState.tabActual === 'monitoreo') {
            actualizarMetricasGenerales();
        }
    }, 10000);

    // Verificación periódica de caducidades críticas y reactivos por vencer (Regla 4.2)
    cargarAlertasCaducidad();
    setInterval(cargarAlertasCaducidad, 8000);
});



async function obtenerInfoServidor() {
    try {
        const res = await fetch('/api/info');
        const data = await res.json();
        if (data.success) {
            AppState.serverIp = data.ip_local;
            const ipDisplay = `${data.ip_local}:${data.puerto}`;
            const headerIp = document.getElementById('header-ip-text');
            const desktopIp = document.getElementById('desktop-server-ip');
            if (headerIp) headerIp.textContent = ipDisplay;
            if (desktopIp) desktopIp.textContent = ipDisplay;
        }
    } catch (e) {
        console.warn('No se pudo obtener información del servidor:', e);
    }
}

// =============================================================================
// 2. NAVEGACIÓN Y CAMBIO DE PESTAÑAS
// =============================================================================
function cambiarTab(tabName) {
    AppState.tabActual = tabName;

    const tabs = ['monitoreo', 'inventario', 'auditoria', 'camaras', 'usuarios', 'roles'];
    tabs.forEach(t => {
        const sec = document.getElementById(`tab-${t}`);
        if (sec) {
            if (t === tabName) sec.classList.remove('hidden');
            else sec.classList.add('hidden');
        }
    });

    // Botones Desktop
    tabs.forEach(t => {
        const btn = document.getElementById(`nav-btn-${t}`);
        if (btn) {
            if (t === tabName) {
                btn.className = "nav-item-btn w-full flex items-center gap-3.5 px-3.5 py-3 rounded-xl text-sm font-semibold transition-all duration-200 bg-emerald-500/15 text-emerald-400 border border-emerald-500/30";
            } else {
                btn.className = "nav-item-btn w-full flex items-center gap-3.5 px-3.5 py-3 rounded-xl text-sm font-medium transition-all duration-200 text-slate-300 hover:text-white hover:bg-slate-800/60 border border-transparent";
            }
        }
    });

    // Botones Móvil
    tabs.forEach(t => {
        const mobBtn = document.getElementById(`mob-nav-${t}`);
        if (mobBtn) {
            if (t === tabName) {
                mobBtn.className = "mob-item-btn flex flex-col items-center text-emerald-400 py-1 px-1.5 transition";
            } else {
                mobBtn.className = "mob-item-btn flex flex-col items-center text-slate-400 hover:text-slate-200 py-1 px-1.5 transition";
            }
        }
    });

    const titles = {
        monitoreo: { title: "Monitoreo en Vivo", subtitle: "Transmisión en tiempo real de áreas críticas y control perimetral" },
        inventario: { title: "Inventario del Laboratorio", subtitle: "Gestión de reactivos, trazabilidad de existencias y anclaje fiduciario ArUco" },
        auditoria: { title: "Registros y Auditoría Forense", subtitle: "Historial de accesos biométricos, alertas críticas y movimientos de material" },
        camaras: { title: "Gestión de Cámaras", subtitle: "Configuración de cámaras Tapo C200, clasificación por función y PTZ" },
        usuarios: { title: "Registro de Personal", subtitle: "Directorio de estudiantes, docentes y biometría facial" },
        roles: { title: "Roles y Permisos", subtitle: "Matriz de control de acceso por colorimetría de zonas ArUco" }
    };

    const headerTitle = document.getElementById('header-title');
    const headerSubtitle = document.getElementById('header-subtitle');
    if (headerTitle && titles[tabName]) headerTitle.textContent = titles[tabName].title;
    if (headerSubtitle && titles[tabName]) headerSubtitle.textContent = titles[tabName].subtitle;

    if (tabName === 'monitoreo') {
        cargarGridMonitoreo();
        cargarAlertasRecientes();
        cargarPanelVmsVivo();
        cargarPanelVmsHoy();
    }
    else if (tabName === 'inventario') {
        cargarInsumos();
        actualizarVisionInsumosStatus();
    }
    else if (tabName === 'auditoria') {
        cargarAuditoriaResumen();
        cambiarSubTabAuditoria(AppState.auditoriaSubTab || 'accesos');
    }
    else if (tabName === 'camaras') {
        cargarTablaCamaras();
        cargarInfoRedCamaras();
    }
    else if (tabName === 'usuarios') {
        cargarUsuarios();
        cargarRolesSelect();
        cargarSelectorCamarasTapo();
        setModoFoto(AppState.modoFoto);
        setTipoCaptura(AppState.tipoCaptura);
    }
    else if (tabName === 'roles') cargarRolesCards();

    if (tabName !== 'usuarios') {
        detenerWebcam();
        detenerMonitoreoPosicion();
        detenerAutoTrackingPTZ();
    }
}


function recargarDatosTabActual() {
    cambiarTab(AppState.tabActual);
    mostrarToast("Datos actualizados", "info");
}

// =============================================================================
// 3. PESTAÑA: MONITOREO EN VIVO Y FEEDBACK BIOMÉTRICO
// =============================================================================
async function cargarGridMonitoreo() {
    const grid = document.getElementById('grid-camaras');
    if (!grid) return;

    try {
        const res = await fetch('/api/camaras');
        const json = await res.json();
        if (!json.success) throw new Error(json.error);

        AppState.camaras = json.data;
        renderizarGridCamaras(json.data);
        actualizarMetricasGenerales();
    } catch (e) {
        console.error('Error cargando cámaras:', e);
        grid.innerHTML = `
            <div class="col-span-full py-12 text-center text-rose-400 glass-card rounded-2xl">
                <p class="font-semibold">Error al cargar las cámaras</p>
                <p class="text-xs text-slate-400 mt-1">${e.message}</p>
                <button onclick="cargarGridMonitoreo()" class="mt-3 px-3 py-1.5 rounded-lg bg-slate-800 text-xs text-white">Reintentar</button>
            </div>
        `;
    }
}

function renderizarGridCamaras(camaras) {
    const grid = document.getElementById('grid-camaras');
    const contador = document.getElementById('contador-cuadricula');
    if (!grid) return;

    grid.className = camaras.length > 1
        ? 'grid grid-cols-1 xl:grid-cols-2 gap-5'
        : 'grid grid-cols-1 gap-5';

    if (contador) contador.textContent = `${camaras.length} fuente(s)`;

    if (camaras.length === 0) {
        grid.innerHTML = `
            <div class="col-span-full py-16 text-center text-slate-400 glass-card rounded-2xl border border-dashed border-slate-800">
                <div class="inline-flex p-3 rounded-full bg-slate-900 mb-3 text-emerald-400">
                    <svg class="w-8 h-8" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 10l4.553-2.276A1 1 0 0121 8.618v6.764a1 1 0 01-1.447.894L15 14M5 18h8a2 2 0 002-2V8a2 2 0 00-2-2H5a2 2 0 00-2 2v8a2 2 0 002 2z"></path>
                    </svg>
                </div>
                <h4 class="text-base font-bold text-white mb-1">No hay cámaras registradas</h4>
                <p class="text-xs text-slate-400 max-w-sm mx-auto mb-4">Agrega tu cámara Tapo C200 mediante RTSP para iniciar el monitoreo de laboratorio en vivo.</p>
                <button onclick="abrirModalCamara()" class="px-4 py-2 rounded-xl bg-emerald-500 hover:bg-emerald-600 text-slate-950 font-bold text-xs transition">
                    + Configurar Primera Cámara
                </button>
            </div>
        `;
        return;
    }

    grid.innerHTML = camaras.map(cam => {
        const baseStreamUrl = `/api/camaras/stream/${cam.id}`;
        const streamUrl = `${baseStreamUrl}?t=${Date.now()}`;
        const esAcceso = (cam.funcion === "ACCESO_PUERTA");

        const funcionBadge = esAcceso
            ? `<span class="text-[10px] px-2 py-0.5 rounded-full font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">🚪 Acceso Biométrico</span>`
            : `<span class="text-[10px] px-2 py-0.5 rounded-full font-bold bg-amber-500/20 text-amber-300 border border-amber-500/30">🔬 Supervisión / ArUco</span>`;

        const modeSelector = `
            <div class="flex items-center gap-1 bg-slate-950/80 p-0.5 rounded-lg border border-slate-700/80">
                <button onclick="cambiarModoCamara(${cam.id}, 'dual')" id="btn-mode-dual-${cam.id}" title="Modo Dual: Reconocimiento Facial + ArUco Mesas" class="px-2 py-0.5 rounded text-[10px] font-bold bg-teal-500/20 text-teal-300 border border-teal-500/30 transition hover:bg-teal-500 hover:text-slate-950 active:scale-95">✨ Dual</button>
                <button onclick="cambiarModoCamara(${cam.id}, 'aruco')" id="btn-mode-aruco-${cam.id}" title="Modo ArUco: Supervisión de Mesas y Colorimetría" class="px-2 py-0.5 rounded text-[10px] font-bold bg-slate-800 text-amber-300 border border-slate-700 transition hover:bg-amber-500 hover:text-slate-950 active:scale-95">🔬 ArUco</button>
                <button onclick="cambiarModoCamara(${cam.id}, 'acceso')" id="btn-mode-acceso-${cam.id}" title="Modo Acceso: Reconocimiento Facial Biométrico" class="px-2 py-0.5 rounded text-[10px] font-bold bg-slate-800 text-emerald-300 border border-slate-700 transition hover:bg-emerald-500 hover:text-slate-950 active:scale-95">🚪 Facial</button>
            </div>
        `;

        return `
            <div class="glass-card rounded-2xl overflow-hidden border border-slate-800 flex flex-col transition hover:border-slate-700 shadow-xl">
                <!-- Encabezado de la Tarjeta de Video -->
                <div class="px-4 py-3 bg-slate-900/90 border-b border-slate-800 flex items-center justify-between gap-2 flex-wrap">
                    <div class="flex items-center space-x-2.5 truncate">
                        <span class="flex h-2.5 w-2.5 relative shrink-0">
                            <span class="${cam.activa ? 'animate-ping' : ''} absolute inline-flex h-full w-full rounded-full ${cam.activa ? 'bg-emerald-400' : 'bg-slate-600'} opacity-75"></span>
                            <span class="relative inline-flex rounded-full h-2.5 w-2.5 ${cam.activa ? 'bg-emerald-500' : 'bg-slate-600'}"></span>
                        </span>
                        <span class="font-bold text-sm text-white truncate">${cam.nombre}</span>
                        ${funcionBadge}
                    </div>
                    ${modeSelector}
                </div>

                <!-- Visor de Streaming con Bounding Boxes In-Stream -->
                <div class="relative bg-black aspect-video flex items-center justify-center overflow-hidden group">
                    <!-- Chip HUD superior de modo activo -->
                    <div class="absolute top-2 left-2 z-10 flex items-center gap-1.5 px-2 py-0.5 rounded-md bg-slate-950/85 backdrop-blur-md border border-slate-700/80 text-[10px] text-white">
                        <span class="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span>
                        <span id="chip-mode-${cam.id}" class="font-mono text-emerald-400 font-semibold">ARUCO + BIOMETRÍA</span>
                    </div>

                    ${cam.activa ? `
                        <img 
                            id="stream-cam-${cam.id}"
                            src="${streamUrl}" 
                            alt="${cam.nombre}" 
                            class="w-full h-full object-contain transition-opacity duration-300"
                            onerror="this.style.opacity='0.4'; setTimeout(() => { this.src = '${baseStreamUrl}?t=' + Date.now(); this.style.opacity='1'; }, 2000);"
                        />
                    ` : `
                        <div class="text-center p-6 text-slate-500">
                            <svg class="w-10 h-10 mx-auto mb-2 opacity-50" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M18.364 18.364A9 9 0 005.636 5.636m12.728 12.728A9 9 0 015.636 5.636m12.728 12.728L5.636 5.636"></path>
                            </svg>
                            <p class="text-xs font-semibold">Cámara Desactivada</p>
                        </div>
                    `}

                    <!-- Controles PTZ Rápidos sobre el video -->
                    <div class="absolute bottom-2 left-2 flex items-center gap-1 bg-slate-950/85 p-1.5 rounded-xl backdrop-blur-md border border-slate-700/80 shadow-lg z-10 transition">
                        <button onclick="controlarPTZ(${cam.id}, 'left')" title="Girar Izquierda" class="p-1 px-2 rounded-lg bg-slate-800 hover:bg-emerald-600 hover:text-slate-950 text-slate-200 text-xs font-bold transition active:scale-95">◀</button>
                        <div class="flex flex-col gap-0.5">
                            <button onclick="controlarPTZ(${cam.id}, 'up')" title="Inclinar Arriba" class="p-0.5 px-2 rounded-md bg-slate-800 hover:bg-emerald-600 hover:text-slate-950 text-slate-200 text-[10px] font-bold transition active:scale-95">▲</button>
                            <button onclick="controlarPTZ(${cam.id}, 'down')" title="Inclinar Abajo" class="p-0.5 px-2 rounded-md bg-slate-800 hover:bg-emerald-600 hover:text-slate-950 text-slate-200 text-[10px] font-bold transition active:scale-95">▼</button>
                        </div>
                        <button onclick="controlarPTZ(${cam.id}, 'reset')" title="Centrar / Reset" class="p-1 px-2 rounded-lg bg-slate-800 hover:bg-teal-600 hover:text-slate-950 text-slate-200 text-xs font-bold transition active:scale-95">●</button>
                        <button onclick="controlarPTZ(${cam.id}, 'right')" title="Girar Derecha" class="p-1 px-2 rounded-lg bg-slate-800 hover:bg-emerald-600 hover:text-slate-950 text-slate-200 text-xs font-bold transition active:scale-95">▶</button>
                    </div>

                    <!-- Botón de Pantalla Completa -->
                    <div class="absolute bottom-2 right-2 flex gap-1.5 z-10">
                        <button onclick="pantallaCompletaVideo(this)" title="Pantalla completa" class="p-1.5 rounded-lg bg-slate-900/80 hover:bg-slate-800 text-white border border-slate-700 transition">
                            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 8V4m0 0h4M4 4l5 5m11-1V4m0 0h-4m4 0l-5 5M4 16v4m0 0h4m-4 0l5-5m11 5l-5-5m5 5v-4m0 4h-4"></path>
                            </svg>
                        </button>
                    </div>
                </div>

                <!-- Barra de Metadatos Inferior -->
                <div class="px-4 py-2.5 bg-slate-900/60 border-t border-slate-800/80 flex items-center justify-between text-xs text-slate-400">
                    <div class="flex items-center space-x-2">
                        <span class="font-mono text-slate-300">${cam.ip_camara}:${cam.puerto}</span>
                        <span class="text-slate-600">•</span>
                        <span class="text-[11px] font-mono text-emerald-400">${cam.tipo_stream}</span>
                    </div>
                    <div class="flex items-center space-x-2">
                        <span class="text-slate-500">Estado:</span>
                        <span class="font-semibold text-slate-200">${cam.stream_status || (cam.activa ? 'En vivo' : 'Inactiva')}</span>
                        <button onclick="reconectarStream(${cam.id})" title="Forzar reconexión RTSP" class="ml-1 px-2 py-0.5 rounded bg-slate-800 hover:bg-emerald-500/20 text-slate-300 hover:text-emerald-400 border border-slate-700 hover:border-emerald-500/30 text-[10px] font-semibold transition active:scale-95 flex items-center gap-1">
                            <svg class="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"></path></svg>
                            Reconectar
                        </button>
                    </div>
                </div>
            </div>
        `;
    }).join('');
}

async function reconectarStream(camId) {
    mostrarToast("Reconectando flujo RTSP de la cámara...", "info");
    try {
        const res = await fetch(`/api/camaras/${camId}/reconnect`, { method: "POST" });
        const json = await res.json();
        if (json.success) {
            mostrarToast(json.message || "Cámara reconectada con éxito", "success");
            const img = document.querySelector(`img[src*="/api/camaras/stream/${camId}"]`);
            if (img) {
                img.src = `/api/camaras/stream/${camId}?t=${Date.now()}`;
            }
            setTimeout(() => {
                cargarGridMonitoreo();
            }, 1000);
        } else {
            mostrarToast("Error: " + (json.error || "No se pudo reconectar"), "error");
        }
    } catch (e) {
        mostrarToast("Error de red al intentar reconectar", "error");
    }
}

function cambiarModoCamara(camId, modo) {
    const img = document.getElementById(`stream-cam-${camId}`) || document.querySelector(`img[src*="/api/camaras/stream/${camId}"]`);
    if (img) {
        img.src = `/api/camaras/stream/${camId}?mode=${modo}&t=${Date.now()}`;
        const chip = document.getElementById(`chip-mode-${camId}`);
        if (chip) {
            chip.textContent = modo === 'aruco' ? 'SUPERVISIÓN ARUCO' : (modo === 'acceso' ? 'ACCESO FACIAL' : 'ARUCO + BIOMETRÍA');
            chip.className = modo === 'aruco' ? 'font-mono text-amber-400 font-semibold' : (modo === 'acceso' ? 'font-mono text-emerald-400 font-semibold' : 'font-mono text-teal-300 font-semibold');
        }

        // Resaltar botón activo
        ['dual', 'aruco', 'acceso'].forEach(m => {
            const b = document.getElementById(`btn-mode-${m}-${camId}`);
            if (b) {
                if (m === modo) {
                    b.className = "px-2 py-0.5 rounded text-[10px] font-bold bg-teal-500 text-slate-950 shadow transition";
                } else {
                    b.className = "px-2 py-0.5 rounded text-[10px] font-bold bg-slate-800 text-slate-400 border border-slate-700 hover:text-white transition";
                }
            }
        });

        mostrarToast(`Cámara #${camId}: Modo ${modo.toUpperCase()} activado`, 'info');
    }
}


function pantallaCompletaVideo(btn) {
    const container = btn.closest('.aspect-video');
    if (!container) return;
    if (!document.fullscreenElement) {
        container.requestFullscreen().catch(err => {
            mostrarToast("No se pudo entrar a pantalla completa", "error");
        });
    } else {
        document.exitFullscreen();
    }
}

// =============================================================================
// SÍNTESIS DE VOZ Y POLLING DE ACCESO EN PUERTA
// =============================================================================
async function consultarUltimoAccesoBiometrico() {
    try {
        const res = await fetch('/api/acceso/ultimo_reconocimiento');
        const json = await res.json();
        if (!json.success || !json.reconocimiento) return;

        const rec = json.reconocimiento;
        actualizarCardAcceso(rec);

        // Control de actualización visual en tarjeta de acceso
        const ahora = Date.now();
        const personaClave = `${rec.estado}_${rec.nombre}`;
        
        // Si la bocina de la estación está activa y se requiere un aviso adicional:
        if (AppState.audioDestino === 'estacion' && (ahora - AppState.ultimoTimestampHablado > 8000 || AppState.ultimoSujetoHablado !== personaClave)) {
            AppState.ultimoTimestampHablado = ahora;
            AppState.ultimoSujetoHablado = personaClave;
            // El backend ya emite por speaker_engine en el flujo MJPEG.
            // Para clientes web móviles, no reproducimos localmente para evitar que suene en el teléfono.
        }
    } catch (e) {
        // Silenciar errores menores de polling
    }
}

function escapeHtml(str) {
    return String(str ?? '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;');
}

function formatearDuracionSeg(seg) {
    const s = Math.max(0, parseInt(seg || 0, 10));
    const m = Math.floor(s / 60);
    const r = s % 60;
    return `${String(m).padStart(2, '0')}:${String(r).padStart(2, '0')}`;
}

function actualizarCardAcceso(rec) {
    const nameEl = document.getElementById('access-user-name');
    const badgeEl = document.getElementById('access-badge-status');
    const detailsEl = document.getElementById('access-user-details');
    const avatarBoxEl = document.getElementById('access-avatar-box');
    const cardEl = document.getElementById('live-access-card');

    if (!nameEl || !badgeEl || !detailsEl) return;

    const idTxt = rec.track_id != null ? `ID #${rec.track_id} • ` : '';
    const matTxt = rec.matricula ? `Mat: ${rec.matricula} • ` : '';

    if (rec.estado === 'AUTORIZADO') {
        nameEl.textContent = rec.nombre;
        nameEl.className = "text-base md:text-lg font-bold text-emerald-400 tracking-tight";
        badgeEl.textContent = `✓ ACCESO AUTORIZADO (${rec.confianza}%)`;
        badgeEl.className = "px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/40";
        detailsEl.textContent = `${idTxt}${matTxt}Rol: ${rec.rol} • Cámara: ${rec.camara_nombre} • Hora: ${rec.timestamp}`;
        if (avatarBoxEl) {
            const fotoUrl = rec.foto_referencia_url || rec.captura_url;
            avatarBoxEl.innerHTML = fotoUrl
                ? `<img src="${escapeHtml(fotoUrl)}" alt="${escapeHtml(rec.nombre)}" class="w-12 h-12 rounded-xl object-cover">`
                : `<span id="access-avatar-icon">✅</span>`;
        }
        if (cardEl) {
            cardEl.className = "glass-card rounded-2xl p-4 md:p-5 border border-emerald-500/40 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 transition-all duration-300 bg-gradient-to-r from-emerald-950/40 via-slate-900/80 to-emerald-950/40 shadow-2xl shadow-emerald-500/10";
        }
    } else {
        nameEl.textContent = "Persona No Identificada";
        nameEl.className = "text-base md:text-lg font-bold text-rose-400 tracking-tight";
        badgeEl.textContent = `⚠ ACCESO DENEGADO / INTRUSO`;
        badgeEl.className = "px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-rose-500/20 text-rose-300 border border-rose-500/40 animate-pulse";
        detailsEl.textContent = `${idTxt}Cámara: ${rec.camara_nombre} • Hora: ${rec.timestamp} • No registrado en base de datos`;
        if (avatarBoxEl) {
            avatarBoxEl.innerHTML = rec.captura_url
                ? `<img src="${escapeHtml(rec.captura_url)}" alt="Desconocido" class="w-12 h-12 rounded-xl object-cover">`
                : `<span id="access-avatar-icon">⛔</span>`;
        }
        if (cardEl) {
            cardEl.className = "glass-card rounded-2xl p-4 md:p-5 border border-rose-500/40 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 transition-all duration-300 bg-gradient-to-r from-rose-950/40 via-slate-900/80 to-rose-950/40 shadow-2xl shadow-rose-500/10";
        }
    }
}

// =============================================================================
// PANEL LATERAL VMS: IDENTIFICACIÓN POR ID (REGISTRO VS CAPTURA EN VIVO)
// =============================================================================
function cambiarModoPanelVms(modo) {
    AppState.vmsModoPanel = modo;
    const btnVivo = document.getElementById('vms-tab-vivo');
    const btnHoy = document.getElementById('vms-tab-hoy');
    if (btnVivo && btnHoy) {
        if (modo === 'vivo') {
            btnVivo.className = "py-1.5 px-2 rounded-lg font-bold bg-emerald-500 text-slate-950 transition shadow-sm";
            btnHoy.className = "py-1.5 px-2 rounded-lg font-semibold text-slate-400 hover:text-white transition";
        } else {
            btnVivo.className = "py-1.5 px-2 rounded-lg font-semibold text-slate-400 hover:text-white transition";
            btnHoy.className = "py-1.5 px-2 rounded-lg font-bold bg-cyan-500 text-slate-950 transition shadow-sm";
        }
    }
    if (modo === 'hoy') cargarPanelVmsHoy();
    else renderizarPanelVms();
}

async function cargarPanelVmsVivo() {
    try {
        const res = await fetch('/api/aforo/actual');
        const json = await res.json();
        if (!json.success || !json.data) return;

        const d = json.data;
        AppState.vmsAforoInfo = d;
        const lista = d.personas_monitoreo || d.personas_presentes || [];
        AppState.vmsPresentes = lista;

        const badgeAforo = document.getElementById('vms-badge-aforo');
        const countVivo = document.getElementById('vms-count-vivo');
        if (badgeAforo) {
            badgeAforo.textContent = `${d.aforo_actual || 0} / ${d.aforo_maximo || 25}`;
            badgeAforo.className = d.alerta_critica
                ? "px-2 py-1 rounded-lg text-[11px] font-mono font-bold bg-rose-500/20 text-rose-300 border border-rose-500/40"
                : "px-2 py-1 rounded-lg text-[11px] font-mono font-bold bg-emerald-500/15 text-emerald-300 border border-emerald-500/30";
        }
        if (countVivo) countVivo.textContent = lista.length;

        if (AppState.vmsModoPanel === 'vivo') renderizarPanelVms();
    } catch (e) {
        // Silenciar errores menores de polling
    }
}

async function cargarPanelVmsHoy() {
    try {
        const res = await fetch('/api/auditoria/identificados_hoy');
        const json = await res.json();
        if (!json.success) return;

        AppState.vmsIdentificadosHoy = json.data || [];
        const countHoy = document.getElementById('vms-count-hoy');
        if (countHoy) countHoy.textContent = AppState.vmsIdentificadosHoy.length;

        if (AppState.vmsModoPanel === 'hoy') renderizarPanelVms();
    } catch (e) {
        // Silenciar errores menores de polling
    }
}

function _crearTarjetaVmsSujeto(item, esModoVivo) {
    const conocido = esModoVivo ? !!item.es_conocido : true;
    const trackTxt = item.track_id != null ? `ID #${item.track_id}` : (item.matricula || 'REG');
    const nombre = escapeHtml(esModoVivo ? (item.nombre || 'Persona No Identificada') : (item.nombre_usuario || 'Usuario'));
    const rol = escapeHtml(esModoVivo ? (item.rol || 'Visitante') : (item.rol_usuario || 'Usuario'));
    const matricula = escapeHtml(item.matricula || '--');
    const correo = escapeHtml((esModoVivo ? item.correo : item.correo_usuario) || 'Sin correo registrado');
    const camara = escapeHtml(item.camara_nombre || `Cámara ${item.camara_id || 1}`);
    const conf = item.confianza ?? item.nivel_confianza ?? 0;

    const fotoReg = item.foto_referencia_url;
    const fotoCam = item.captura_url;

    const borderCls = conocido
        ? 'border-emerald-500/35 hover:border-emerald-400/60 bg-slate-900/80'
        : 'border-amber-500/35 hover:border-amber-400/60 bg-slate-900/75';
    const badgeIdCls = conocido
        ? 'bg-emerald-500 text-slate-950'
        : 'bg-amber-400 text-slate-950';
    const statusBadge = conocido
        ? `<span class="text-[10px] font-bold px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">Match ${conf}%</span>`
        : `<span class="text-[10px] font-bold px-2 py-0.5 rounded-full bg-amber-500/15 text-amber-300 border border-amber-500/30">No Registrado</span>`;

    const tiempoInfo = esModoVivo
        ? `⏱ ${formatearDuracionSeg(item.tiempo_segundos)} • ${escapeHtml(item.hora_deteccion || '--')}`
        : (item.en_laboratorio
            ? `🟢 En sala • Última: ${escapeHtml((item.ultima_deteccion || '').slice(11, 19) || '--')}`
            : `1.ª entrada: ${escapeHtml((item.primera_entrada || '').slice(11, 19) || '--')}`);

    const imgRegHtml = fotoReg
        ? `<img src="${escapeHtml(fotoReg)}" alt="Registro" class="w-full h-24 object-cover rounded-lg border border-slate-700 bg-slate-950">`
        : `<div class="w-full h-24 rounded-lg border border-dashed border-slate-700 bg-slate-950 flex flex-col items-center justify-center text-slate-500 text-[10px]">
                <span class="text-base mb-0.5">${conocido ? '👤' : '❓'}</span>
                <span>Sin foto BD</span>
           </div>`;

    const imgCamHtml = fotoCam
        ? `<img src="${escapeHtml(fotoCam)}" alt="En cámara" class="w-full h-24 object-cover rounded-lg border ${conocido ? 'border-emerald-500/40' : 'border-amber-500/40'} bg-slate-950">`
        : `<div class="w-full h-24 rounded-lg border border-dashed border-slate-700 bg-slate-950 flex flex-col items-center justify-center text-slate-500 text-[10px]">
                <span class="text-base mb-0.5">📷</span>
                <span>Capturando...</span>
           </div>`;

    return `
        <div class="rounded-xl border ${borderCls} p-2.5 transition shadow-lg space-y-2">
            <div class="flex items-center justify-between gap-2">
                <div class="flex items-center gap-1.5 min-w-0">
                    <span class="px-2 py-0.5 rounded-md font-mono font-extrabold text-[11px] ${badgeIdCls} shrink-0">${escapeHtml(trackTxt)}</span>
                    ${statusBadge}
                </div>
                <span class="text-[10px] font-mono text-slate-400 shrink-0">${tiempoInfo}</span>
            </div>

            <div class="grid grid-cols-2 gap-2">
                <div class="relative">
                    ${imgRegHtml}
                    <span class="absolute bottom-1 left-1 px-1.5 py-0.5 rounded bg-slate-950/85 text-[9px] font-semibold text-slate-300 border border-slate-700">Registro BD</span>
                </div>
                <div class="relative">
                    ${imgCamHtml}
                    <span class="absolute bottom-1 left-1 px-1.5 py-0.5 rounded bg-slate-950/85 text-[9px] font-semibold ${conocido ? 'text-emerald-300 border-emerald-500/40' : 'text-amber-300 border-amber-500/40'} border">En Cámara</span>
                </div>
            </div>

            <div class="pt-0.5 space-y-0.5 text-[11px]">
                <div class="font-bold text-white truncate">${nombre}</div>
                <div class="flex items-center justify-between gap-2 text-[10px]">
                    <span class="font-mono text-cyan-300">Mat: ${matricula}</span>
                    <span class="text-emerald-300 font-semibold truncate">${rol}</span>
                </div>
                <div class="flex items-center justify-between gap-2 text-[10px] text-slate-400">
                    <span class="truncate">${correo}</span>
                    <span class="shrink-0 text-slate-500">${camara}</span>
                </div>
            </div>
        </div>
    `;
}

function renderizarPanelVms() {
    const cont = document.getElementById('vms-lista-sujetos');
    if (!cont) return;

    // Evitar reemplazar si el usuario está escribiendo en búsqueda sin cambios en filtro
    const q = (document.getElementById('vms-busqueda')?.value || '').trim().toLowerCase();
    const filtroEstado = document.getElementById('vms-filtro-estado')?.value || 'todos';
    const esVivo = AppState.vmsModoPanel === 'vivo';
    const fuente = esVivo ? (AppState.vmsPresentes || []) : (AppState.vmsIdentificadosHoy || []);

    const filtrados = fuente.filter(item => {
        const conocido = esVivo ? !!item.es_conocido : true;
        if (filtroEstado === 'conocidos' && !conocido) return false;
        if (filtroEstado === 'desconocidos' && conocido) return false;

        if (!q) return true;
        const txt = [
            `id #${item.track_id ?? ''}`,
            `#${item.track_id ?? ''}`,
            item.nombre,
            item.nombre_usuario,
            item.matricula,
            item.rol,
            item.rol_usuario,
            item.correo,
            item.correo_usuario,
            item.camara_nombre,
        ].filter(Boolean).join(' ').toLowerCase();
        return txt.includes(q);
    });

    if (filtrados.length === 0) {
        cont.innerHTML = `
            <div class="py-10 text-center text-slate-500 text-xs space-y-1">
                <p class="font-semibold text-slate-400">${esVivo ? 'Sin sujetos activos en cámara' : 'Sin personas identificadas hoy'}</p>
                <p class="text-[11px]">${q ? 'Prueba limpiando la búsqueda.' : 'Cuando la cámara detecte personas aparecerán aquí con su ID y comparativa.'}</p>
            </div>
        `;
        return;
    }

    cont.innerHTML = filtrados.map(item => _crearTarjetaVmsSujeto(item, esVivo)).join('');
}

// EMISIÓN DE VOZ EN ALTAVOZ DE LA ESTACIÓN / PUERTA
async function emitirVoz(frase) {
    if (AppState.audioDestino === 'silencio') return;

    try {
        await fetch('/api/acceso/emitir_voz', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ mensaje: frase })
        });
    } catch (e) {
        console.warn("No se pudo enviar instrucción de voz al servidor:", e);
    }
}

function toggleAudioDestino() {
    const btn = document.getElementById('btn-toggle-voz');
    const icon = document.getElementById('voice-icon');
    const text = document.getElementById('voice-text');

    if (AppState.audioDestino === 'estacion') {
        AppState.audioDestino = 'silencio';
        if (icon) icon.textContent = "🔇";
        if (text) text.textContent = "Bocina Silenciada";
        if (btn) btn.className = "inline-flex items-center gap-2 px-3.5 py-2 rounded-xl text-xs font-semibold bg-slate-800 text-slate-400 border border-slate-700 transition";
        mostrarToast("Bocina de la puerta silenciada", "info");
    } else {
        AppState.audioDestino = 'estacion';
        if (icon) icon.textContent = "🔊";
        if (text) text.textContent = "Bocina en Puerta: Activa";
        if (btn) btn.className = "inline-flex items-center gap-2 px-3.5 py-2 rounded-xl text-xs font-semibold bg-emerald-500/20 text-emerald-300 border border-emerald-500/40 hover:bg-emerald-500/30 transition shadow-sm";
        mostrarToast("Bocina física de la estación activada", "info");
    }
}

async function probarBocinaEstacion() {
    mostrarToast("Enviando audio de prueba a la bocina de la puerta...", "info");
    await emitirVoz("Acceso autorizado. Altavoz de la estación en línea.");
}

async function controlarPTZ(camId, accion) {
    try {
        const res = await fetch(`/api/camaras/${camId}/control_ptz`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ action: accion })
        });
        const json = await res.json();
        if (json.success) {
            mostrarToast(`PTZ: ${json.message}`, "info");
        } else {
            mostrarToast(json.error, "error");
        }
    } catch (e) {
        mostrarToast("Error enviando comando PTZ", "error");
    }
}

async function actualizarMetricasGenerales() {
    try {
        const [resCam, resUsr] = await Promise.all([
            fetch('/api/camaras'),
            fetch('/api/usuarios')
        ]);
        const dataCam = await resCam.json();
        const dataUsr = await resUsr.json();

        if (dataCam.success) {
            const activas = dataCam.data.filter(c => c.activa).length;
            const acceso = dataCam.data.filter(c => c.funcion === 'ACCESO_PUERTA').length;
            const elCam = document.getElementById('stat-camaras-activas');
            const elAcc = document.getElementById('stat-camaras-acceso');
            if (elCam) elCam.textContent = activas;
            if (elAcc) elAcc.textContent = acceso;
        }

        if (dataUsr.success) {
            const elUsr = document.getElementById('stat-usuarios-total');
            if (elUsr) elUsr.textContent = dataUsr.data.length;
        }
    } catch (e) {
        console.warn('Error al actualizar métricas:', e);
    }
}

// =============================================================================
// 4. PESTAÑA: GESTIÓN DE CÁMARAS
// =============================================================================
async function cargarTablaCamaras() {
    const tbody = document.getElementById('tabla-camaras-body');
    if (!tbody) return;

    try {
        const res = await fetch('/api/camaras');
        const json = await res.json();
        if (!json.success) throw new Error(json.error);

        AppState.camaras = json.data;

        if (json.data.length === 0) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="7" class="px-5 py-8 text-center text-slate-500 text-xs">
                        No hay cámaras configuradas actualmente.
                    </td>
                </tr>
            `;
            return;
        }

        tbody.innerHTML = json.data.map(cam => {
            const esAcceso = (cam.funcion === "ACCESO_PUERTA");
            return `
                <tr class="hover:bg-slate-800/40 transition">
                    <td class="px-5 py-4 font-semibold text-white">
                        ${cam.nombre}
                    </td>
                    <td class="px-5 py-4">
                        <span class="text-xs px-2.5 py-1 rounded-md font-medium border ${esAcceso ? 'bg-emerald-500/20 text-emerald-300 border-emerald-500/30' : 'bg-amber-500/20 text-amber-300 border-amber-500/30'}">
                            ${esAcceso ? 'Acceso Biometría' : 'Supervisión Lab'}
                        </span>
                    </td>
                    <td class="px-5 py-4 font-mono text-xs text-slate-300">
                        ${cam.ip_camara}:${cam.puerto}
                    </td>
                    <td class="px-5 py-4">
                        <span class="text-xs px-2.5 py-1 rounded-md bg-slate-800 border border-slate-700 text-slate-200">
                            ${cam.ubicacion_zona}
                        </span>
                    </td>
                    <td class="px-5 py-4 font-mono text-xs text-emerald-400">
                        ${cam.tipo_stream}
                    </td>
                    <td class="px-5 py-4">
                        <button onclick="toggleCamara(${cam.id})" class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold transition ${cam.activa ? 'bg-emerald-500/20 text-emerald-400 hover:bg-emerald-500/30' : 'bg-slate-800 text-slate-400 hover:bg-slate-700'}">
                            <span class="w-1.5 h-1.5 rounded-full ${cam.activa ? 'bg-emerald-400' : 'bg-slate-500'}"></span>
                            ${cam.activa ? 'Activa' : 'Inactiva'}
                        </button>
                    </td>
                    <td class="px-5 py-4 text-right space-x-1.5">
                        <!-- PTZ Buttons -->
                        <button onclick="controlarPTZ(${cam.id}, 'left')" class="p-1 px-2 rounded-lg bg-slate-800 hover:bg-emerald-600 hover:text-slate-950 text-slate-200 text-xs font-bold transition" title="PTZ Izquierda">◀</button>
                        <button onclick="controlarPTZ(${cam.id}, 'reset')" class="p-1 px-2 rounded-lg bg-slate-800 hover:bg-teal-600 hover:text-slate-950 text-slate-200 text-xs font-bold transition" title="PTZ Centrar">●</button>
                        <button onclick="controlarPTZ(${cam.id}, 'right')" class="p-1 px-2 rounded-lg bg-slate-800 hover:bg-emerald-600 hover:text-slate-950 text-slate-200 text-xs font-bold transition" title="PTZ Derecha">▶</button>
                        <button onclick="abrirModalEditarCamara(${cam.id})" class="p-1.5 rounded-lg bg-cyan-500/20 hover:bg-cyan-500/30 text-cyan-300 transition" title="Editar IP, usuario y contraseña de cámara">
                            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z"></path>
                            </svg>
                        </button>
                        <button onclick="cambiarTab('monitoreo')" class="p-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 transition" title="Ver en vivo">
                            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z"></path>
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z"></path>
                            </svg>
                        </button>
                        <button onclick="eliminarCamara(${cam.id})" class="p-1.5 rounded-lg bg-rose-500/20 hover:bg-rose-500/30 text-rose-400 transition" title="Eliminar cámara">
                            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"></path>
                            </svg>
                        </button>
                    </td>
                </tr>
            `;
        }).join('');
    } catch (e) {
        console.error('Error al cargar tabla de cámaras:', e);
    }
}

function abrirModalCamara() {
    document.getElementById('form-camara')?.reset();
    const editEl = document.getElementById('cam-edit-id');
    const titleEl = document.getElementById('modal-camara-titulo');
    const passEl = document.getElementById('cam-password');
    const passReq = document.getElementById('cam-pass-req');
    const passHint = document.getElementById('cam-pass-hint');
    if (editEl) editEl.value = '';
    if (titleEl) titleEl.textContent = 'Configurar Cámara Tapo / RTSP';
    if (passEl) {
        passEl.required = true;
        passEl.value = '';
        passEl.placeholder = 'Contraseña de la cámara';
    }
    if (passReq) passReq.classList.remove('hidden');
    if (passHint) passHint.classList.add('hidden');
    const modal = document.getElementById('modal-camara');
    if (modal) modal.classList.remove('hidden');
}

function abrirModalEditarCamara(camId) {
    const cam = (AppState.camaras || []).find(c => c.id === camId);
    if (!cam) return;

    document.getElementById('cam-edit-id').value = String(cam.id);
    document.getElementById('cam-nombre').value = cam.nombre || '';
    document.getElementById('cam-funcion').value = cam.funcion || 'ACCESO_PUERTA';
    document.getElementById('cam-ip').value = cam.ip_camara || '';
    document.getElementById('cam-puerto').value = cam.puerto || 554;
    document.getElementById('cam-usuario').value = cam.usuario_rtsp || 'laboratorio';
    document.getElementById('cam-stream').value = cam.tipo_stream || 'stream2';
    document.getElementById('cam-zona').value = cam.ubicacion_zona || 'Verde_Teoria';

    const titleEl = document.getElementById('modal-camara-titulo');
    const passEl = document.getElementById('cam-password');
    const passReq = document.getElementById('cam-pass-req');
    const passHint = document.getElementById('cam-pass-hint');
    if (titleEl) titleEl.textContent = `Editar Cámara #${cam.id}`;
    if (passEl) {
        passEl.required = false;
        passEl.value = '';
        passEl.placeholder = 'Dejar vacío para mantener la actual';
    }
    if (passReq) passReq.classList.add('hidden');
    if (passHint) passHint.classList.remove('hidden');

    const modal = document.getElementById('modal-camara');
    if (modal) modal.classList.remove('hidden');
}

function cerrarModalCamara() {
    const modal = document.getElementById('modal-camara');
    if (modal) modal.classList.add('hidden');
}

async function enviarFormularioCamara(e) {
    e.preventDefault();
    const editId = document.getElementById('cam-edit-id')?.value?.trim();
    const passVal = document.getElementById('cam-password').value.trim();

    const payload = {
        nombre: document.getElementById('cam-nombre').value.trim(),
        funcion: document.getElementById('cam-funcion').value,
        ip_camara: document.getElementById('cam-ip').value.trim(),
        puerto: parseInt(document.getElementById('cam-puerto').value) || 554,
        usuario_rtsp: document.getElementById('cam-usuario').value.trim(),
        tipo_stream: document.getElementById('cam-stream').value,
        ubicacion_zona: document.getElementById('cam-zona').value,
        activa: true
    };
    if (passVal) payload.password_rtsp = passVal;

    try {
        const url = editId ? `/api/camaras/${editId}` : '/api/camaras';
        const method = editId ? 'PUT' : 'POST';
        const res = await fetch(url, {
            method,
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        const json = await res.json();
        if (!json.success) throw new Error(json.error || 'Error guardando cámara');

        mostrarToast(editId ? "Cámara actualizada y flujo reiniciado" : "Cámara registrada con éxito", "success");
        cerrarModalCamara();
        document.getElementById('form-camara').reset();

        cargarTablaCamaras();
        cargarGridMonitoreo();
    } catch (err) {
        mostrarToast(err.message, "error");
    }
}

async function toggleCamara(camId) {
    try {
        const res = await fetch(`/api/camaras/${camId}/toggle`, { method: 'PUT' });
        const json = await res.json();
        if (json.success) {
            mostrarToast(json.message, "info");
            cargarTablaCamaras();
            cargarGridMonitoreo();
        }
    } catch (e) {
        mostrarToast("Error cambiando estado de la cámara", "error");
    }
}

async function cargarInfoRedCamaras() {
    const lbl = document.getElementById('label-subred-activa');
    if (!lbl) return;
    try {
        const res = await fetch('/api/camaras/red_info');
        const json = await res.json();
        if (json.success && json.subredes && json.subredes.length > 0) {
            const sub = json.subredes.map(s => s.subnet).join(', ');
            lbl.textContent = `${sub} (Host IP: ${json.ips_locales.join(', ')})`;
        } else {
            lbl.textContent = '127.0.0.1 (Localhost)';
        }
    } catch (e) {
        lbl.textContent = 'Subred local activa';
    }
}

async function escanearYAutoSincronizarRed() {
    const spin = document.getElementById('icon-scan-spin');
    const radar = document.getElementById('icon-scan-radar');
    const statusMsg = document.getElementById('status-camaras-scan-msg');

    if (spin) spin.classList.remove('hidden');
    if (radar) radar.classList.add('hidden');
    if (statusMsg) statusMsg.innerHTML = '<span class="text-cyan-400 animate-pulse font-semibold">Escaneando red local (WS-Discovery + sweep TCP 554/2020)...</span>';

    try {
        const res = await fetch('/api/camaras/auto_sincronizar', { method: 'POST' });
        const json = await res.json();

        if (json.success) {
            if (json.actualizaciones && json.actualizaciones.length > 0) {
                const nombres = json.actualizaciones.map(a => `<strong>${a.nombre}</strong>: ${a.ip_anterior} ➔ ${a.ip_nueva}`).join('<br>');
                mostrarToast(`¡Cámaras sincronizadas a la nueva IP!<br>${nombres}`, "success");
                if (statusMsg) statusMsg.innerHTML = `<span class="text-emerald-400 font-semibold">✓ ${json.actualizaciones.length} cámara(s) re-conectadas exitosamente.</span>`;
            } else {
                mostrarToast(json.message || "Cámaras verificadas correctamente.", "info");
                if (statusMsg) statusMsg.innerHTML = `<span class="text-slate-300">✓ ${json.message}</span>`;
            }
            await cargarTablaCamaras();
            cargarGridMonitoreo();
            cargarInfoRedCamaras();
        } else {
            mostrarToast(json.message || "No se detectaron nuevas cámaras en el segmento.", "warning");
            if (statusMsg) statusMsg.innerHTML = `<span class="text-amber-400">⚠️ ${json.message}</span>`;
        }
    } catch (err) {
        mostrarToast(`Error al escanear red: ${err.message}`, "error");
        if (statusMsg) statusMsg.innerHTML = `<span class="text-rose-400">Error durante el escaneo de red.</span>`;
    } finally {
        if (spin) spin.classList.add('hidden');
        if (radar) radar.classList.remove('hidden');
    }
}

async function eliminarCamara(camId) {
    if (!confirm("¿Está seguro de eliminar esta cámara?")) return;
    try {
        const res = await fetch(`/api/camaras/${camId}`, { method: 'DELETE' });
        const json = await res.json();
        if (json.success) {
            mostrarToast("Cámara eliminada", "info");
            cargarTablaCamaras();
            cargarGridMonitoreo();
        }
    } catch (e) {
        mostrarToast("Error eliminando cámara", "error");
    }
}

// =============================================================================
// 5. PESTAÑA: REGISTRO DE USUARIOS CON BIOMETRÍA FACIAL
// =============================================================================
async function cargarRolesSelect() {
    const select = document.getElementById('usr-rol');
    if (!select) return;

    try {
        const res = await fetch('/api/roles');
        const json = await res.json();
        if (json.success) {
            AppState.roles = json.data;
            select.innerHTML = '<option value="">Selecciona Rol...</option>' + 
                json.data.map(r => `<option value="${r.id}">${r.nombre}</option>`).join('');
        }
    } catch (e) {
        console.warn('Error cargando roles para selector:', e);
    }
}

async function cargarSelectorCamarasTapo() {
    const select = document.getElementById('select-camara-tapo');
    if (!select) return;

    try {
        const res = await fetch('/api/camaras');
        const json = await res.json();
        if (json.success) {
            const activas = json.data.filter(c => c.activa);
            if (activas.length === 0) {
                select.innerHTML = '<option value="">Sin cámaras activas</option>';
            } else {
                select.innerHTML = activas.map(c => 
                    `<option value="${c.id}">${c.nombre} (${c.funcion})</option>`
                ).join('');
            }
        }
    } catch (e) {
        console.warn('Error cargando selector de cámaras Tapo:', e);
    }
}

async function cargarUsuarios() {
    const container = document.getElementById('lista-usuarios-container');
    if (!container) return;

    try {
        const res = await fetch('/api/usuarios');
        const json = await res.json();
        if (!json.success) throw new Error(json.error);

        AppState.usuarios = json.data;
        renderizarListaUsuarios(json.data);
    } catch (e) {
        console.error('Error cargando usuarios:', e);
        container.innerHTML = `<div class="p-4 text-xs text-rose-400">Error al cargar personal</div>`;
    }
}

function renderizarListaUsuarios(usuarios) {
    const container = document.getElementById('lista-usuarios-container');
    if (!container) return;

    if (usuarios.length === 0) {
        container.innerHTML = `<div class="py-12 text-center text-slate-500 text-xs">No hay usuarios registrados</div>`;
        return;
    }

    container.innerHTML = usuarios.map(u => {
        const iniciales = u.nombre_completo.split(' ').map(n => n[0]).slice(0, 2).join('').toUpperCase();
        return `
            <div class="py-3.5 flex items-center justify-between gap-3 hover:bg-slate-900/50 px-2 rounded-xl transition">
                <div class="flex items-center space-x-3 min-w-0">
                    <div class="w-11 h-11 rounded-full overflow-hidden shrink-0 bg-gradient-to-br from-slate-800 to-slate-750 border ${u.tiene_biometria ? 'border-emerald-500/60' : 'border-slate-700'} flex items-center justify-center font-bold text-sm text-emerald-400">
                        ${u.foto_referencia_url ? `
                            <img src="${u.foto_referencia_url}" alt="${u.nombre_completo}" class="w-full h-full object-cover">
                        ` : iniciales}
                    </div>
                    <div class="min-w-0">
                        <div class="flex items-center gap-1.5">
                            <p class="text-sm font-semibold text-white truncate">${u.nombre_completo}</p>
                            ${u.tiene_biometria ? `
                                <span class="text-[9px] px-1.5 py-0.2 rounded font-mono font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/40" title="Vector SFace activo">
                                    BIOMETRÍA OK
                                </span>
                            ` : ''}
                        </div>
                        <div class="flex items-center gap-2 text-xs text-slate-400 mt-0.5">
                            <span class="font-mono text-emerald-400 font-medium">${u.matricula}</span>
                            <span>•</span>
                            <span class="truncate">${u.correo}</span>
                        </div>
                    </div>
                </div>

                <div class="flex items-center space-x-1.5 shrink-0">
                    <span class="text-xs px-2.5 py-1 rounded-lg font-medium bg-slate-800 border border-slate-700 text-slate-300 hidden sm:inline-block">
                        ${u.rol_nombre || 'Sin Rol'}
                    </span>
                    <button onclick="toggleUsuario(${u.id})" class="px-2 py-1.5 rounded-lg text-xs font-semibold ${u.activo ? 'text-emerald-400 bg-emerald-500/10 hover:bg-emerald-500/20 border border-emerald-500/30' : 'text-slate-400 bg-slate-800 hover:bg-slate-750 border border-slate-700'}" title="${u.activo ? 'Suspender acceso' : 'Activar acceso'}">
                        ${u.activo ? '● Activo' : '○ Inactivo'}
                    </button>
                    <!-- Botón Editar -->
                    <button onclick="abrirModalEditarUsuario(${u.id})" class="p-1.5 rounded-lg text-slate-300 hover:text-emerald-400 bg-slate-800 hover:bg-slate-750 border border-slate-700 transition" title="Editar datos y biometría">
                        <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z"></path>
                        </svg>
                    </button>
                    <!-- Botón Eliminar Seguro -->
                    <button onclick="solicitarEliminarUsuario(${u.id}, '${u.nombre_completo.replace(/'/g, "\\'")}')" class="p-1.5 rounded-lg text-slate-400 hover:text-rose-400 bg-slate-800 hover:bg-rose-950/60 border border-slate-700 hover:border-rose-500/40 transition" title="Eliminar usuario">
                        <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"></path>
                        </svg>
                    </button>
                </div>
            </div>
        `;
    }).join('');
}

function filtrarUsuarios() {
    const query = document.getElementById('filtro-usuarios').value.toLowerCase().trim();
    if (!query) {
        renderizarListaUsuarios(AppState.usuarios);
        return;
    }
    const filtrados = AppState.usuarios.filter(u => 
        u.nombre_completo.toLowerCase().includes(query) ||
        u.matricula.toLowerCase().includes(query) ||
        u.correo.toLowerCase().includes(query)
    );
    renderizarListaUsuarios(filtrados);
}

// =============================================================================
// 5. ASISTENTE BIOMÉTRICO: RÁFAGA GUIADA DE 5 POSES Y CORROBORACIÓN
// =============================================================================

function setTipoCaptura(tipo) {
    AppState.tipoCaptura = tipo;
    const btnRafaga = document.getElementById('btn-tipo-rafaga');
    const btnUnica = document.getElementById('btn-tipo-unica');
    const hudPasos = document.getElementById('hud-pasos-rafaga');
    const tiraCorrob = document.getElementById('tira-corroboracion');
    const btnIniciar = document.getElementById('btn-iniciar-rafaga');

    const activeBtn = "px-2.5 py-1 rounded-lg text-[11px] font-semibold bg-emerald-500/20 text-emerald-300 border border-emerald-500/40 transition";
    const inactiveBtn = "px-2.5 py-1 rounded-lg text-[11px] font-medium bg-slate-800 text-slate-400 border border-slate-700 transition";

    if (btnRafaga) btnRafaga.className = (tipo === 'rafaga') ? activeBtn : inactiveBtn;
    if (btnUnica) btnUnica.className = (tipo === 'unica') ? activeBtn : inactiveBtn;

    if (hudPasos) hudPasos.classList.toggle('hidden', tipo !== 'rafaga');
    if (tiraCorrob) tiraCorrob.classList.toggle('hidden', tipo !== 'rafaga');
    if (btnIniciar) {
        btnIniciar.innerHTML = (tipo === 'rafaga') ? 
            `<svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M14.752 11.168l-3.197-2.132A1 1 0 0010 9.87v4.263a1 1 0 001.555.832l3.197-2.132a1 1 0 000-1.664z"></path><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 12a9 9 0 11-18 0 9 9 0 0118 0z"></path></svg><span>Iniciar Ráfaga Guiada (Voz)</span>` :
            `<span>Disparar Foto Única</span>`;
    }
}

function setModoFoto(modo) {
    AppState.modoFoto = modo;
    const btnArchivo = document.getElementById('btn-modo-archivo');
    const btnCamara = document.getElementById('btn-modo-camara');
    const btnTapo = document.getElementById('btn-modo-tapo');

    const panelArchivo = document.getElementById('panel-foto-archivo');
    const panelInteractiva = document.getElementById('panel-foto-interactiva');
    const boxSelectorTapo = document.getElementById('box-selector-tapo');
    const webcamVideo = document.getElementById('webcam-preview');
    const tapoImg = document.getElementById('tapo-preview-stream');
    const selectorTipo = document.getElementById('selector-tipo-captura');

    const baseBtn = "py-1.5 px-2 rounded-lg text-xs font-medium bg-slate-800 text-slate-300 border border-slate-700 transition truncate";
    const activeBtn = "py-1.5 px-2 rounded-lg text-xs font-medium bg-emerald-500/20 text-emerald-400 border border-emerald-500/40 transition truncate";

    if (btnArchivo) btnArchivo.className = (modo === 'archivo') ? activeBtn : baseBtn;
    if (btnCamara) btnCamara.className = (modo === 'camara') ? activeBtn : baseBtn;
    if (btnTapo) btnTapo.className = (modo === 'tapo') ? activeBtn : baseBtn;

    if (modo === 'archivo') {
        if (panelArchivo) panelArchivo.classList.remove('hidden');
        if (panelInteractiva) panelInteractiva.classList.add('hidden');
        if (selectorTipo) selectorTipo.classList.add('hidden');
        detenerWebcam();
        detenerMonitoreoPosicion();
    } else {
        if (panelArchivo) panelArchivo.classList.add('hidden');
        if (panelInteractiva) panelInteractiva.classList.remove('hidden');
        if (selectorTipo) selectorTipo.classList.remove('hidden');

        if (modo === 'camara') {
            if (boxSelectorTapo) boxSelectorTapo.classList.add('hidden');
            if (tapoImg) tapoImg.classList.add('hidden');
            if (webcamVideo) webcamVideo.classList.remove('hidden');
            iniciarWebcam();
            iniciarMonitoreoPosicion();
        } else if (modo === 'tapo') {
            detenerWebcam();
            if (boxSelectorTapo) boxSelectorTapo.classList.remove('hidden');
            if (webcamVideo) webcamVideo.classList.add('hidden');
            if (tapoImg) tapoImg.classList.remove('hidden');
            cargarSelectorCamarasTapo();
            setTimeout(cambiarCamaraTapoSeleccionada, 300);
            iniciarMonitoreoPosicion();
        }
    }
}

function cambiarCamaraTapoSeleccionada() {
    const select = document.getElementById('select-camara-tapo');
    const tapoImg = document.getElementById('tapo-preview-stream');
    const checkAutoEncuadre = document.getElementById('check-auto-encuadre');
    if (!select || !tapoImg) return;
    const camId = select.value;
    if (camId) {
        const modoParam = (checkAutoEncuadre && checkAutoEncuadre.checked) ? '?mode=encuadre' : '';
        tapoImg.src = `/api/camaras/stream/${camId}${modoParam}`;
    }
}

function toggleAutoEncuadre() {
    cambiarCamaraTapoSeleccionada();
    const check = document.getElementById('check-auto-encuadre');
    const ovalEl = document.getElementById('face-guide-oval');
    const isEncuadre = check && check.checked;
    if (ovalEl) {
        ovalEl.classList.toggle('opacity-30', isEncuadre);
    }
    const textoEl = document.getElementById('postura-mensaje-texto');
    if (textoEl) {
        textoEl.textContent = isEncuadre 
            ? "✓ Auto-Encuadre Activo: Enfocando y recortando rostro automáticamente" 
            : "Alinea tu rostro dentro del óvalo guía";
    }
}

let intervalTrackingPTZ = null;

async function autoCentrarPtz(silent = false) {
    const select = document.getElementById('select-camara-tapo');
    const camId = select ? select.value : null;
    if (!camId) {
        if (!silent) mostrarToast("Selecciona una cámara Tapo activa", "warning");
        return;
    }

    const btnCentrar = document.getElementById('btn-centrar-ptz');
    if (btnCentrar && !silent) {
        btnCentrar.disabled = true;
        btnCentrar.classList.add('opacity-60', 'animate-pulse');
        mostrarToast("🤖 Buscando rostro y moviendo motores de la cámara...", "info");
    }

    try {
        const res = await fetch(`/api/camaras/${camId}/auto_centrar_ptz`, { method: "POST" });
        const json = await res.json();
        if (json.success) {
            if (!silent) {
                mostrarToast(json.message || "✓ Rostro centrado con éxito mediante motores", "success");
                try {
                    await emitirVoz("Rostro encuadrado y centrado");
                } catch (_) {}
            }
            setTimeout(cambiarCamaraTapoSeleccionada, 500);
        } else {
            if (!silent) {
                mostrarToast(json.message || "No se pudo localizar el rostro para centrar", "warning");
            }
        }
    } catch (e) {
        if (!silent) mostrarToast("Error en solicitud de centrado PTZ", "error");
    } finally {
        if (btnCentrar && !silent) {
            btnCentrar.disabled = false;
            btnCentrar.classList.remove('opacity-60', 'animate-pulse');
        }
    }
}

function toggleAutoTrackingContinuo() {
    const check = document.getElementById('check-auto-tracking');
    if (check && check.checked) {
        mostrarToast("🤖 Auto-Seguimiento activado: La cámara se ajustará automáticamente si te mueves", "info");
        autoCentrarPtz(false);
        detenerAutoTrackingPTZ();
        intervalTrackingPTZ = setInterval(() => {
            if (AppState.tabActual === 'usuarios' && AppState.modoFoto === 'tapo' && !AppState.rafagaEnProgreso) {
                autoCentrarPtz(true);
            }
        }, 3200);
    } else {
        detenerAutoTrackingPTZ();
        mostrarToast("Rastreo continuo desactivado", "info");
    }
}

function detenerAutoTrackingPTZ() {
    if (intervalTrackingPTZ) {
        clearInterval(intervalTrackingPTZ);
        intervalTrackingPTZ = null;
    }
    const check = document.getElementById('check-auto-tracking');
    if (check && AppState.tabActual !== 'usuarios') check.checked = false;
}


function previsualizarArchivo(event) {
    const file = event.target.files[0];
    const previewBox = document.getElementById('preview-archivo-box');
    const imgPreview = document.getElementById('img-preview-archivo');
    if (file) {
        const reader = new FileReader();
        reader.onload = e => {
            imgPreview.src = e.target.result;
            previewBox.classList.remove('hidden');
            AppState.capturedBase64 = e.target.result;
        };
        reader.readAsDataURL(file);
    } else {
        previewBox.classList.add('hidden');
        AppState.capturedBase64 = null;
    }
}

async function iniciarWebcam() {
    const video = document.getElementById('webcam-preview');
    if (!video) return;

    try {
        if (AppState.webcamStream) detenerWebcam();
        AppState.webcamStream = await navigator.mediaDevices.getUserMedia({
            video: { facingMode: 'user', width: { ideal: 640 }, height: { ideal: 480 } }
        });
        video.srcObject = AppState.webcamStream;
    } catch (e) {
        console.warn('Error al iniciar webcam:', e);
        mostrarToast("No se pudo acceder a la cámara del dispositivo", "error");
    }
}

function detenerWebcam() {
    if (AppState.webcamStream) {
        AppState.webcamStream.getTracks().forEach(track => track.stop());
        AppState.webcamStream = null;
    }
    const video = document.getElementById('webcam-preview');
    if (video) video.srcObject = null;
}

// OBTENCIÓN DE FOTOGRAMA ACTUAL (WEBCAM O TAPO)
async function obtenerFrameActualBase64() {
    if (AppState.modoFoto === 'camara') {
        const video = document.getElementById('webcam-preview');
        const canvas = document.getElementById('snapshot-canvas');
        if (!video || !canvas) return null;
        canvas.width = video.videoWidth || 640;
        canvas.height = video.videoHeight || 480;
        const ctx = canvas.getContext('2d');
        ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
        return canvas.toDataURL('image/jpeg', 0.90);
    } else if (AppState.modoFoto === 'tapo') {
        const select = document.getElementById('select-camara-tapo');
        const checkAutoEncuadre = document.getElementById('check-auto-encuadre');
        const camId = select ? select.value : null;
        if (!camId) return null;
        const autoCrop = (checkAutoEncuadre && checkAutoEncuadre.checked);
        const url = `/api/camaras/${camId}/snapshot?format=base64${autoCrop ? '&encuadre=true' : ''}`;
        const res = await fetch(url);
        const json = await res.json();
        return (json.success && json.base64) ? json.base64 : null;
    }
    return null;
}

// MONITOR DE POSICIÓN Y DISTANCIA EN TIEMPO REAL
function iniciarMonitoreoPosicion() {
    detenerMonitoreoPosicion();
    AppState.intervalAnalisisPosicion = setInterval(analizarPosicionEnVivo, 1200);
}

function detenerMonitoreoPosicion() {
    if (AppState.intervalAnalisisPosicion) {
        clearInterval(AppState.intervalAnalisisPosicion);
        AppState.intervalAnalisisPosicion = null;
    }
}

async function analizarPosicionEnVivo() {
    // Si la ráfaga está corriendo activamente, evitamos saturar
    if (AppState.rafagaEnProgreso || AppState.tabActual !== 'usuarios' || AppState.modoFoto === 'archivo') return;

    try {
        const frameB64 = await obtenerFrameActualBase64();
        if (!frameB64) return;

        const res = await fetch('/api/biometria/analizar_posicion', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ foto_base64: frameB64 })
        });
        const json = await res.json();
        if (!json.success || !json.data) return;

        actualizarGuiaPosturaUI(json.data);
    } catch (e) {
        // Silenciar
    }
}

function actualizarGuiaPosturaUI(data) {
    const textoEl = document.getElementById('postura-mensaje-texto');
    const badgeEl = document.getElementById('hud-badge-postura');
    const ovalEl = document.getElementById('face-guide-oval')?.firstElementChild;
    if (!textoEl || !badgeEl) return;

    if (!data.detectado) {
        textoEl.textContent = "Colócate frente a la cámara dentro del óvalo";
        if (ovalEl) ovalEl.className = "w-36 h-48 sm:w-44 sm:h-56 rounded-[50%] border-2 border-dashed border-rose-500/50 flex flex-col items-center justify-between p-2 shadow-lg shadow-rose-500/10 transition-colors duration-300";
    } else if (data.calidad === 'muy_lejos') {
        textoEl.textContent = "⚠ Acércate un poco más a la cámara";
        if (ovalEl) ovalEl.className = "w-36 h-48 sm:w-44 sm:h-56 rounded-[50%] border-2 border-dashed border-amber-400 flex flex-col items-center justify-between p-2 shadow-lg shadow-amber-500/10 transition-colors duration-300";
    } else if (data.calidad === 'muy_cerca') {
        textoEl.textContent = "⚠ Aléjate un poco de la cámara";
        if (ovalEl) ovalEl.className = "w-36 h-48 sm:w-44 sm:h-56 rounded-[50%] border-2 border-dashed border-cyan-400 flex flex-col items-center justify-between p-2 shadow-lg shadow-cyan-500/10 transition-colors duration-300";
    } else {
        textoEl.textContent = "✓ Encuadre y distancia óptimos";
        if (ovalEl) ovalEl.className = "w-36 h-48 sm:w-44 sm:h-56 rounded-[50%] border-2 border-dashed border-emerald-400 flex flex-col items-center justify-between p-2 shadow-lg shadow-emerald-500/20 transition-colors duration-300";
    }
}

// SECUENCIA GUIADA DE RÁFAGA AUTOMÁTICA (5 POSES)
async function iniciarRafagaSecuencia() {
    if (AppState.rafagaEnProgreso) return;
    AppState.rafagaEnProgreso = true;
    AppState.posesCapturadas = [];
    reiniciarThumbnailsUI();

    const btnIniciar = document.getElementById('btn-iniciar-rafaga');
    if (btnIniciar) {
        btnIniciar.disabled = true;
        btnIniciar.classList.add('opacity-75');
    }

    const flash = document.getElementById('shutter-flash');
    const countdownOverlay = document.getElementById('countdown-overlay');
    const countdownNum = document.getElementById('countdown-number');
    const pasoTitulo = document.getElementById('paso-nombre-texto');
    const contadorBadge = document.getElementById('paso-contador-badge');

    // Si se usa cámara Tapo, alinear y elevar al rostro antes de iniciar las fotos
    if (AppState.modoFoto === 'tapo') {
        mostrarToast("Alineando cámara al rostro...", "info");
        await autoCentrarPtz(true);
    }

    for (let i = 0; i < AppState.posesConfig.length; i++) {
        const pose = AppState.posesConfig[i];
        AppState.poseActual = i;

        // Actualizar UI del paso actual
        if (pasoTitulo) pasoTitulo.textContent = pose.titulo;
        actualizarPillsUI(i);

        // Locución por altavoz de la estación en puerta
        await emitirVoz(pose.voz);

        // Cuenta regresiva visual (3, 2, 1)
        if (countdownOverlay && countdownNum) {
            countdownOverlay.classList.remove('hidden');
            for (let c = 3; c >= 1; c--) {
                countdownNum.textContent = c;
                await sleep(800);
            }
            countdownOverlay.classList.add('hidden');
        } else {
            await sleep(2000);
        }

        // Efecto Flash Obturación
        if (flash) {
            flash.classList.remove('hidden');
            await sleep(100);
            flash.classList.add('hidden');
        }

        // Capturar fotograma
        const fotoB64 = await obtenerFrameActualBase64();
        if (fotoB64) {
            AppState.posesCapturadas.push({
                idx: i,
                nombre: pose.nombre,
                base64: fotoB64
            });
            actualizarThumbnailCard(i, fotoB64);
        }

        if (contadorBadge) contadorBadge.textContent = `${AppState.posesCapturadas.length}/5 Listas`;
        await sleep(500);
    }

    // Finalización de ráfaga
    AppState.rafagaEnProgreso = false;
    if (btnIniciar) {
        btnIniciar.disabled = false;
        btnIniciar.classList.remove('opacity-75');
        btnIniciar.innerHTML = `<span>✓ Ráfaga Completa (${AppState.posesCapturadas.length} Poses)</span>`;
    }

    const tagStatus = document.getElementById('corroboracion-status-tag');
    if (tagStatus) {
        tagStatus.textContent = "✓ 5/5 Fotos corroboradas para biometría";
        tagStatus.className = "text-emerald-400 font-bold text-xs";
    }

    // Audio de confirmación al usuario
    await emitirVoz("Fotos corroboradas exitosamente. Puedes presionar Registrar Usuario.");
    mostrarToast("Secuencia de 5 fotos corroborada. Listo para registrar.", "success");

    // Destacar botón de registro
    const btnSubmit = document.getElementById('btn-submit-usuario');
    if (btnSubmit) {
        btnSubmit.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        btnSubmit.classList.add('ring-2', 'ring-emerald-400', 'animate-pulse');
        setTimeout(() => btnSubmit.classList.remove('animate-pulse'), 3000);
    }
}

// CAPTURA MANUAL DE LA POSE ACTUAL
async function capturarPoseManual() {
    const flash = document.getElementById('shutter-flash');
    if (flash) {
        flash.classList.remove('hidden');
        await sleep(100);
        flash.classList.add('hidden');
    }

    const fotoB64 = await obtenerFrameActualBase64();
    if (!fotoB64) {
        mostrarToast("No se pudo capturar la foto", "error");
        return;
    }

    const idx = AppState.poseActual;
    const pose = AppState.posesConfig[idx];

    // Reemplazar o añadir
    const existeIdx = AppState.posesCapturadas.findIndex(p => p.idx === idx);
    if (existeIdx >= 0) {
        AppState.posesCapturadas[existeIdx].base64 = fotoB64;
    } else {
        AppState.posesCapturadas.push({ idx: idx, nombre: pose.nombre, base64: fotoB64 });
    }

    actualizarThumbnailCard(idx, fotoB64);

    const contadorBadge = document.getElementById('paso-contador-badge');
    if (contadorBadge) contadorBadge.textContent = `${AppState.posesCapturadas.length}/5 Listas`;

    // Si aún quedan poses, avanzar a la siguiente
    if (idx < 4) {
        AppState.poseActual = idx + 1;
        const prox = AppState.posesConfig[AppState.poseActual];
        const pasoTitulo = document.getElementById('paso-nombre-texto');
        if (pasoTitulo) pasoTitulo.textContent = prox.titulo;
        actualizarPillsUI(AppState.poseActual);
        emitirVoz(prox.voz);
    } else {
        mostrarToast("Todas las poses capturadas", "success");
    }
}

function reiniciarRafaga() {
    AppState.posesCapturadas = [];
    AppState.poseActual = 0;
    AppState.rafagaEnProgreso = false;
    reiniciarThumbnailsUI();

    const pasoTitulo = document.getElementById('paso-nombre-texto');
    if (pasoTitulo) pasoTitulo.textContent = AppState.posesConfig[0].titulo;
    actualizarPillsUI(0);

    const btnIniciar = document.getElementById('btn-iniciar-rafaga');
    if (btnIniciar) {
        btnIniciar.disabled = false;
        btnIniciar.classList.remove('opacity-75');
        btnIniciar.innerHTML = `<svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M14.752 11.168l-3.197-2.132A1 1 0 0010 9.87v4.263a1 1 0 001.555.832l3.197-2.132a1 1 0 000-1.664z"></path><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 12a9 9 0 11-18 0 9 9 0 0118 0z"></path></svg><span>Iniciar Ráfaga Guiada (Voz)</span>`;
    }

    const contadorBadge = document.getElementById('paso-contador-badge');
    if (contadorBadge) contadorBadge.textContent = "0/5 Listas";

    const tagStatus = document.getElementById('corroboracion-status-tag');
    if (tagStatus) {
        tagStatus.textContent = "Esperando capturas";
        tagStatus.className = "text-slate-500 font-mono";
    }

    mostrarToast("Ráfaga reiniciada", "info");
}

function actualizarPillsUI(activoIdx) {
    for (let i = 0; i < 5; i++) {
        const pill = document.getElementById(`pill-pose-${i}`);
        if (!pill) continue;
        if (i === activoIdx) {
            pill.className = "py-1 rounded bg-emerald-500/30 text-emerald-300 border-2 border-emerald-400 font-bold shadow-sm shadow-emerald-500/20";
        } else if (AppState.posesCapturadas.some(p => p.idx === i)) {
            pill.className = "py-1 rounded bg-emerald-950/60 text-emerald-400 border border-emerald-600/50";
        } else {
            pill.className = "py-1 rounded bg-slate-800/80 text-slate-400 border border-slate-700/60";
        }
    }
}

function actualizarThumbnailCard(idx, base64) {
    const img = document.getElementById(`thumb-img-${idx}`);
    const badge = document.getElementById(`thumb-badge-${idx}`);
    const card = document.getElementById(`thumb-card-${idx}`);
    if (img) {
        img.src = base64;
        img.classList.remove('hidden');
    }
    if (badge) badge.classList.remove('hidden');
    if (card) {
        card.classList.remove('border-slate-800');
        card.classList.add('border-emerald-500/60', 'shadow-md', 'shadow-emerald-500/10');
    }
}

function reiniciarThumbnailsUI() {
    for (let i = 0; i < 5; i++) {
        const img = document.getElementById(`thumb-img-${i}`);
        const badge = document.getElementById(`thumb-badge-${i}`);
        const card = document.getElementById(`thumb-card-${i}`);
        if (img) {
            img.src = "";
            img.classList.add('hidden');
        }
        if (badge) badge.classList.add('hidden');
        if (card) {
            card.className = "aspect-square rounded-lg bg-slate-950 border border-slate-800 overflow-hidden relative flex flex-col items-center justify-center p-1 text-center";
        }
    }
}

function sleep(ms) {
    return new Promise(resolve => setTimeout(resolve, ms));
}

// SUBMIT FINAL DEL FORMULARIO CON MULTI-VECTOR BIOMÉTRICO
async function enviarFormularioUsuario(e) {
    e.preventDefault();
    const btnSubmit = document.getElementById('btn-submit-usuario');
    btnSubmit.disabled = true;
    btnSubmit.textContent = "Procesando Biometría Multicapa...";

    const nombre = document.getElementById('usr-nombre').value.trim();
    const matricula = document.getElementById('usr-matricula').value.trim().toUpperCase();
    const correo = document.getElementById('usr-correo').value.trim();
    const idRol = document.getElementById('usr-rol').value;

    try {
        let res;

        // CASO 1: Ráfaga guiada multi-vectorial completada (Recomendado)
        if (AppState.posesCapturadas && AppState.posesCapturadas.length > 0) {
            const fotosArray = AppState.posesCapturadas.map(p => p.base64);
            res = await fetch('/api/usuarios/registrar', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    nombre_completo: nombre,
                    matricula: matricula,
                    correo: correo,
                    id_rol: idRol,
                    fotos_base64: fotosArray
                })
            });
        }
        // CASO 2: Modo foto única o snapshot individual
        else if (AppState.capturedBase64) {
            res = await fetch('/api/usuarios/registrar', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    nombre_completo: nombre,
                    matricula: matricula,
                    correo: correo,
                    id_rol: idRol,
                    foto_base64: AppState.capturedBase64
                })
            });
        }
        // CASO 3: Archivo tradicional subido
        else {
            const formData = new FormData();
            formData.append('nombre_completo', nombre);
            formData.append('matricula', matricula);
            formData.append('correo', correo);
            formData.append('id_rol', idRol);

            const fileInput = document.getElementById('usr-foto-file');
            if (fileInput.files[0]) {
                formData.append('foto', fileInput.files[0]);
            }

            res = await fetch('/api/usuarios/registrar', {
                method: 'POST',
                body: formData
            });
        }

        const json = await res.json();
        if (!json.success) throw new Error(json.error || 'Error al registrar usuario');

        mostrarToast(json.message || "Usuario registrado exitosamente con biometría", "success");
        document.getElementById('form-registro-usuario').reset();
        
        // Limpiar estados y UI
        reiniciarRafaga();
        AppState.capturedBase64 = null;
        const prevArch = document.getElementById('preview-archivo-box');
        if (prevArch) prevArch.classList.add('hidden');

        cargarUsuarios();
        actualizarMetricasGenerales();
    } catch (err) {
        mostrarToast(err.message, "error");
    } finally {
        btnSubmit.disabled = false;
        btnSubmit.textContent = "Registrar Usuario y Biometría";
        btnSubmit.classList.remove('ring-2', 'ring-emerald-400');
    }
}

let editCapturedBase64 = null;
let usuarioAEliminarId = null;

async function toggleUsuario(usuarioId) {
    try {
        const res = await fetch(`/api/usuarios/${usuarioId}/toggle`, { method: 'PUT' });
        const json = await res.json();
        if (json.success) {
            mostrarToast(json.message, "info");
            cargarUsuarios();
        }
    } catch (e) {
        mostrarToast("Error modificando estado del usuario", "error");
    }
}

// =============================================================================
// GESTIÓN DE EDICIÓN DE USUARIOS
// =============================================================================
async function abrirModalEditarUsuario(usuarioId) {
    try {
        const res = await fetch(`/api/usuarios/${usuarioId}`);
        const json = await res.json();
        if (!json.success || !json.data) throw new Error(json.error || "No se pudo cargar usuario");

        const u = json.data;
        document.getElementById('edit-usr-id').value = u.id;
        document.getElementById('edit-usr-nombre').value = u.nombre_completo || '';
        document.getElementById('edit-usr-matricula').value = u.matricula || '';
        document.getElementById('edit-usr-correo').value = u.correo || '';
        document.getElementById('edit-usr-activo').value = u.activo ? "true" : "false";

        // Llenar selector de roles
        const selectRol = document.getElementById('edit-usr-rol');
        if (selectRol && AppState.roles) {
            selectRol.innerHTML = AppState.roles.map(r => 
                `<option value="${r.id}" ${r.id === u.id_rol ? 'selected' : ''}>${r.nombre}</option>`
            ).join('');
        }

        // Resetear fotos opcionales
        editCapturedBase64 = null;
        const checkFoto = document.getElementById('edit-usr-check-foto');
        if (checkFoto) checkFoto.checked = false;
        const fotoBox = document.getElementById('edit-foto-container');
        if (fotoBox) fotoBox.classList.add('hidden');
        const prevBox = document.getElementById('edit-preview-box');
        if (prevBox) prevBox.classList.add('hidden');
        const fileInput = document.getElementById('edit-usr-foto-file');
        if (fileInput) fileInput.value = '';

        // Mostrar modal
        const modal = document.getElementById('modal-editar-usuario');
        if (modal) modal.classList.remove('hidden');
    } catch (e) {
        mostrarToast(e.message, "error");
    }
}

function cerrarModalEditarUsuario() {
    const modal = document.getElementById('modal-editar-usuario');
    if (modal) modal.classList.add('hidden');
}

function toggleEditFotoBox() {
    const check = document.getElementById('edit-usr-check-foto');
    const container = document.getElementById('edit-foto-container');
    if (container && check) {
        container.classList.toggle('hidden', !check.checked);
    }
}

function previsualizarFotoEdicion(event) {
    const file = event.target.files[0];
    const previewBox = document.getElementById('edit-preview-box');
    const imgPreview = document.getElementById('edit-img-preview');
    if (file) {
        const reader = new FileReader();
        reader.onload = e => {
            if (imgPreview) imgPreview.src = e.target.result;
            if (previewBox) previewBox.classList.remove('hidden');
            editCapturedBase64 = e.target.result;
        };
        reader.readAsDataURL(file);
    } else {
        if (previewBox) previewBox.classList.add('hidden');
        editCapturedBase64 = null;
    }
}

async function enviarEdicionUsuario(e) {
    e.preventDefault();
    const btnSave = document.getElementById('btn-save-edit-usr');
    if (btnSave) {
        btnSave.disabled = true;
        btnSave.textContent = "Guardando...";
    }

    const id = document.getElementById('edit-usr-id').value;
    const nombre = document.getElementById('edit-usr-nombre').value.trim();
    const matricula = document.getElementById('edit-usr-matricula').value.trim().toUpperCase();
    const correo = document.getElementById('edit-usr-correo').value.trim();
    const idRol = document.getElementById('edit-usr-rol').value;
    const activo = document.getElementById('edit-usr-activo').value === "true";

    const payload = {
        nombre_completo: nombre,
        matricula: matricula,
        correo: correo,
        id_rol: idRol,
        activo: activo
    };

    const checkFoto = document.getElementById('edit-usr-check-foto');
    if (checkFoto && checkFoto.checked && editCapturedBase64) {
        payload.foto_base64 = editCapturedBase64;
    }

    try {
        const res = await fetch(`/api/usuarios/${id}`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        const json = await res.json();
        if (!json.success) throw new Error(json.error || "No se pudo actualizar usuario");

        mostrarToast(json.message || "Usuario actualizado correctamente", "success");
        cerrarModalEditarUsuario();
        cargarUsuarios();
        actualizarMetricasGenerales();
    } catch (err) {
        mostrarToast(err.message, "error");
    } finally {
        if (btnSave) {
            btnSave.disabled = false;
            btnSave.textContent = "Guardar Cambios";
        }
    }
}

// =============================================================================
// GESTIÓN DE ELIMINACIÓN SEGURA CON MODAL
// =============================================================================
function solicitarEliminarUsuario(id, nombre) {
    usuarioAEliminarId = id;
    const nombreEl = document.getElementById('confirm-eliminar-nombre');
    if (nombreEl) nombreEl.textContent = nombre;

    const modal = document.getElementById('modal-confirmar-eliminar');
    if (modal) modal.classList.remove('hidden');
}

function cerrarModalConfirmarEliminar() {
    usuarioAEliminarId = null;
    const modal = document.getElementById('modal-confirmar-eliminar');
    if (modal) modal.classList.add('hidden');
}

async function confirmarEliminarUsuarioDefinitivo() {
    if (!usuarioAEliminarId) return;

    try {
        const res = await fetch(`/api/usuarios/${usuarioAEliminarId}`, { method: 'DELETE' });
        const json = await res.json();
        if (!json.success) throw new Error(json.error || "Error al eliminar usuario");

        mostrarToast(json.message || "Usuario eliminado exitosamente", "success");
        cerrarModalConfirmarEliminar();
        cargarUsuarios();
        actualizarMetricasGenerales();
    } catch (e) {
        mostrarToast(e.message, "error");
    }
}

// =============================================================================
// 6. PESTAÑA: ROLES Y PERMISOS POR ZONA
// =============================================================================
async function cargarRolesCards() {
    const container = document.getElementById('roles-cards-container');
    if (!container) return;

    try {
        const res = await fetch('/api/roles');
        const json = await res.json();
        if (!json.success) throw new Error(json.error);

        AppState.roles = json.data;

        container.innerHTML = json.data.map(rol => `
            <div class="glass-card rounded-2xl p-5 border border-slate-800 space-y-4 flex flex-col justify-between">
                <div>
                    <div class="flex items-center justify-between pb-3 border-b border-slate-800">
                        <div>
                            <h4 class="text-base font-bold text-white">${rol.nombre}</h4>
                            <p class="text-xs text-slate-400 mt-0.5">${rol.total_usuarios} usuarios asignados</p>
                        </div>
                        <span class="text-xs font-mono px-2 py-0.5 rounded bg-slate-800 text-emerald-400">ID #${rol.id}</span>
                    </div>

                    <!-- Toggles de Permisos por Zona -->
                    <div class="space-y-3 pt-4">
                        <label class="flex items-center justify-between p-2.5 rounded-xl bg-slate-900/60 border border-slate-800 cursor-pointer hover:border-slate-700 transition">
                            <div class="flex items-center space-x-2.5">
                                <span class="w-3 h-3 rounded-full bg-emerald-500"></span>
                                <span class="text-xs font-semibold text-slate-200">Zona Verde (Teoría/Acceso)</span>
                            </div>
                            <input type="checkbox" id="perm-v-${rol.id}" ${rol.permiso_zona_verde ? 'checked' : ''} class="w-4 h-4 rounded text-emerald-500 focus:ring-emerald-500 bg-slate-950 border-slate-700">
                        </label>

                        <label class="flex items-center justify-between p-2.5 rounded-xl bg-slate-900/60 border border-slate-800 cursor-pointer hover:border-slate-700 transition">
                            <div class="flex items-center space-x-2.5">
                                <span class="w-3 h-3 rounded-full bg-amber-500"></span>
                                <span class="text-xs font-semibold text-slate-200">Zona Amarilla (Suelos/pH)</span>
                            </div>
                            <input type="checkbox" id="perm-a-${rol.id}" ${rol.permiso_zona_amarilla ? 'checked' : ''} class="w-4 h-4 rounded text-amber-500 focus:ring-amber-500 bg-slate-950 border-slate-700">
                        </label>

                        <label class="flex items-center justify-between p-2.5 rounded-xl bg-slate-900/60 border border-slate-800 cursor-pointer hover:border-slate-700 transition">
                            <div class="flex items-center space-x-2.5">
                                <span class="w-3 h-3 rounded-full bg-rose-500"></span>
                                <span class="text-xs font-semibold text-slate-200">Zona Roja (Microbiología)</span>
                            </div>
                            <input type="checkbox" id="perm-r-${rol.id}" ${rol.permiso_zona_roja ? 'checked' : ''} class="w-4 h-4 rounded text-rose-500 focus:ring-rose-500 bg-slate-950 border-slate-700">
                        </label>
                    </div>
                </div>

                <button onclick="guardarPermisosRol(${rol.id})" class="w-full py-2.5 rounded-xl bg-slate-800 hover:bg-emerald-600 hover:text-slate-950 text-slate-200 font-bold text-xs transition border border-slate-700 hover:border-emerald-500">
                    Guardar Permisos
                </button>
            </div>
        `).join('');

    } catch (e) {
        console.error('Error al cargar roles:', e);
    }
}

async function guardarPermisosRol(rolId) {
    const pv = document.getElementById(`perm-v-${rolId}`).checked;
    const pa = document.getElementById(`perm-a-${rolId}`).checked;
    const pr = document.getElementById(`perm-r-${rolId}`).checked;

    try {
        const res = await fetch(`/api/roles/${rolId}`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                permiso_zona_verde: pv,
                permiso_zona_amarilla: pa,
                permiso_zona_roja: pr
            })
        });
        const json = await res.json();
        if (json.success) {
            mostrarToast("Permisos de rol actualizados", "success");
        } else {
            throw new Error(json.error || "No se pudo actualizar");
        }
    } catch (e) {
        mostrarToast(e.message, "error");
    }
}

// =============================================================================
// 7. NOTIFICACIONES TOAST FLOTANTES
// =============================================================================
function mostrarToast(mensaje, tipo = 'info') {
    const container = document.getElementById('toast-container');
    if (!container) return;

    const toast = document.createElement('div');
    const colores = {
        success: 'bg-emerald-500/90 text-slate-950 border-emerald-400 font-bold',
        error: 'bg-rose-500/90 text-white border-rose-400 font-medium',
        info: 'bg-slate-900/95 text-slate-200 border-slate-700 font-medium'
    };

    toast.className = `px-4 py-2.5 rounded-xl border shadow-xl text-xs backdrop-blur-md transition-all duration-300 transform translate-y-2 opacity-0 pointer-events-auto ${colores[tipo] || colores.info}`;
    toast.textContent = mensaje;

    container.appendChild(toast);

    requestAnimationFrame(() => {
        toast.classList.remove('translate-y-2', 'opacity-0');
    });

    setTimeout(() => {
        toast.classList.add('opacity-0', 'translate-y-2');
        setTimeout(() => toast.remove(), 300);
    }, 3500);
}

// =============================================================================
// 8. GESTIÓN Y VISUALIZACIÓN DE ALERTAS CRÍTICAS (COLORIMETRÍA ARUCO)
// =============================================================================

async function cargarAlertasRecientes() {
    const contenedor = document.getElementById('contenedor-alertas-criticas');
    const badgeContador = document.getElementById('contador-alertas-texto');
    const badgeContainer = document.getElementById('badge-alertas-criticas');
    if (!contenedor) return;

    try {
        const res = await fetch('/api/alertas/recientes?limite=15');
        const json = await res.json();
        if (!json.success) throw new Error(json.error);

        const alertas = json.data || [];

        // Actualizar Badge Rojo
        if (badgeContador) {
            badgeContador.textContent = `${alertas.length} Alerta(s)`;
        }

        if (badgeContainer) {
            if (alertas.length > 0) {
                badgeContainer.className = "px-2.5 py-0.5 rounded-full text-xs font-bold bg-rose-500/25 text-rose-300 border border-rose-500/50 inline-flex items-center gap-1.5 shadow-lg shadow-rose-950/40";
            } else {
                badgeContainer.className = "px-2.5 py-0.5 rounded-full text-xs font-medium bg-slate-800 text-slate-400 border border-slate-700 inline-flex items-center gap-1.5";
            }
        }

        if (alertas.length === 0) {
            contenedor.innerHTML = `
                <div class="py-8 text-center text-slate-400 glass-card rounded-xl border border-dashed border-slate-800/80">
                    <div class="inline-flex p-2.5 rounded-full bg-slate-900 mb-2 text-emerald-400">
                        <svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z"></path>
                        </svg>
                    </div>
                    <p class="text-xs font-semibold text-slate-300">Perímetro Seguro — Sin Intrusiones Críticas</p>
                    <p class="text-[11px] text-slate-500 mt-0.5">La Zona Roja (Microbiología) y las áreas de mesas ArUco se encuentran despejadas.</p>
                </div>
            `;
            return;
        }

        // Renderizar tarjetas de alerta con evidencia forense
        contenedor.innerHTML = alertas.map(a => {
            const fechaStr = a.timestamp || "Reciente";
            const usuarioStr = a.nombre_usuario || a.id_usuario || "Desconocido";
            const zonaStr = a.nombre_zona || "Zona Roja (Microbiología)";
            const tipoIncidente = a.tipo_incidente || a.tipo_alerta || "INTRUSION_ZONA_ROJA";
            const severidad = a.nivel_severidad || "ALTA";
            const evidenciaUrl = a.evidencia_foto_path || "";
            const esResuelta = Boolean(a.resuelta);

            return `
                <div class="glass-card rounded-xl p-3.5 sm:p-4 border ${esResuelta ? 'border-slate-800/60 opacity-60' : 'border-rose-500/40 bg-gradient-to-r from-rose-950/20 via-slate-900/60 to-slate-900/60'} transition flex flex-col md:flex-row items-start md:items-center justify-between gap-4 shadow-lg hover:border-rose-500/70">
                    
                    <!-- Información y Badge de Severidad -->
                    <div class="flex items-start gap-3.5 flex-1 min-w-0">
                        <!-- Miniatura de la Evidencia con Zoom al Clic -->
                        <div class="relative w-20 h-16 sm:w-24 sm:h-18 rounded-lg bg-black border border-slate-700/80 overflow-hidden shrink-0 cursor-pointer group" onclick="abrirModalEvidencia('${evidenciaUrl}', '${tipoIncidente}', '${severidad}', '${zonaStr}', '${fechaStr}', '${usuarioStr}')" title="Clic para ampliar captura forense">
                            ${evidenciaUrl ? `
                                <img src="${evidenciaUrl}" alt="Evidencia" class="w-full h-full object-cover transition-transform duration-300 group-hover:scale-110" onerror="this.onerror=null; this.src='/static/aruco/aruco_id_21_rojo.png';">
                                <div class="absolute inset-0 bg-slate-950/40 opacity-0 group-hover:opacity-100 transition flex items-center justify-center text-white text-[10px] font-bold">
                                    🔍 Zoom
                                </div>
                            ` : `
                                <div class="w-full h-full flex items-center justify-center text-[10px] text-slate-500">Sin foto</div>
                            `}
                        </div>

                        <div class="space-y-1 min-w-0">
                            <div class="flex flex-wrap items-center gap-2">
                                <span class="px-2 py-0.5 rounded-full text-[10px] font-bold font-mono bg-rose-500/30 text-rose-300 border border-rose-500/50">
                                    🚨 ${tipoIncidente}
                                </span>
                                <span class="px-2 py-0.5 rounded-full text-[10px] font-bold bg-rose-900/60 text-white border border-rose-700/60">
                                    SEVERIDAD ${severidad}
                                </span>
                                ${esResuelta ? `
                                    <span class="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-500/20 text-emerald-400">
                                        ✓ Atendida
                                    </span>
                                ` : `
                                    <span class="px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-500/20 text-amber-300 animate-pulse">
                                        ● Activa
                                    </span>
                                `}
                            </div>

                            <h4 class="text-sm font-bold text-white tracking-tight flex items-center gap-1.5 truncate">
                                <span>${zonaStr}</span>
                            </h4>

                            <p class="text-xs text-slate-300 flex flex-wrap items-center gap-x-3 gap-y-1">
                                <span>Sujeto: <strong class="text-rose-300">${usuarioStr}</strong></span>
                                <span class="text-slate-500">•</span>
                                <span class="font-mono text-slate-400">${fechaStr}</span>
                                <span class="text-slate-500">•</span>
                                <span class="text-slate-400">${a.id_camara || 'CAM_02_AREAS'}</span>
                            </p>
                        </div>
                    </div>

                    <!-- Botones de Acción -->
                    <div class="flex items-center gap-2 shrink-0 self-end md:self-center">
                        <button onclick="abrirModalEvidencia('${evidenciaUrl}', '${tipoIncidente}', '${severidad}', '${zonaStr}', '${fechaStr}', '${usuarioStr}')" class="px-3 py-1.5 rounded-xl text-xs font-semibold bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 transition">
                            Ver Evidencia
                        </button>
                        ${!esResuelta ? `
                            <button onclick="resolverAlerta(${a.id || a.id_alerta})" class="px-3 py-1.5 rounded-xl text-xs font-semibold bg-emerald-500/20 hover:bg-emerald-500/30 text-emerald-300 border border-emerald-500/40 transition">
                                Atender
                            </button>
                        ` : ''}
                    </div>

                </div>
            `;
        }).join('');

    } catch (e) {
        console.warn('Error al cargar alertas recientes:', e);
    }
}

async function simularIntrusionDemo() {
    try {
        mostrarToast("Generando simulación forense de intrusión en Zona Roja...", "info");
        const res = await fetch('/api/alertas/simular', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ nombre_usuario: "Desconocido", cam_id: "CAM_02_AREAS" })
        });
        const json = await res.json();
        if (json.success) {
            mostrarToast("¡Intrusión en Zona Roja registrada con éxito!", "error");
            await cargarAlertasRecientes();
        } else {
            throw new Error(json.error || "No se pudo simular la intrusión");
        }
    } catch (e) {
        mostrarToast(e.message, "error");
    }
}

async function resolverAlerta(alertaId) {
    if (!alertaId) return;
    try {
        const res = await fetch(`/api/alertas/${alertaId}/resolver`, { method: 'POST' });
        const json = await res.json();
        if (json.success) {
            mostrarToast(`Alerta #${alertaId} marcada como atendida`, "success");
            cargarAlertasRecientes();
        } else {
            throw new Error(json.error);
        }
    } catch (e) {
        mostrarToast(e.message, "error");
    }
}

function abrirModalEvidencia(fotoUrl, tipo, severidad, zona, fecha, usuario) {
    const modal = document.getElementById('modal-evidencia');
    const img = document.getElementById('modal-evidencia-img');
    const elTipo = document.getElementById('modal-evidencia-tipo');
    const elSev = document.getElementById('modal-evidencia-severidad');
    const elZona = document.getElementById('modal-evidencia-zona');
    const elFecha = document.getElementById('modal-evidencia-fecha');
    const elUsr = document.getElementById('modal-evidencia-usuario');
    const dl = document.getElementById('modal-evidencia-download');

    if (!modal) return;

    if (img) img.src = fotoUrl || '/static/aruco/aruco_id_21_rojo.png';
    if (elTipo) elTipo.textContent = tipo || 'INTRUSION_ZONA_ROJA';
    if (elSev) elSev.textContent = severidad || 'ALTA';
    if (elZona) elZona.textContent = zona || 'Zona Roja';
    if (elFecha) elFecha.textContent = fecha || '--';
    if (elUsr) elUsr.innerHTML = `Usuario detectado: <strong class="text-white">${usuario || 'Desconocido'}</strong>`;
    if (dl && fotoUrl) {
        dl.href = fotoUrl;
        dl.download = `evidencia_${Date.now()}.jpg`;
    }

    modal.classList.remove('hidden');
}

function cerrarModalEvidencia() {
    const modal = document.getElementById('modal-evidencia');
    if (modal) modal.classList.add('hidden');
}

function abrirModalMarcadoresAruco() {
    const modal = document.getElementById('modal-marcadores-aruco');
    if (modal) modal.classList.remove('hidden');
    cargarConfigsArucoWeb();
    const colorInput = document.getElementById('aruco-cfg-color');
    if (colorInput && !colorInput.dataset.bound) {
        colorInput.dataset.bound = '1';
        colorInput.addEventListener('input', () => {
            const hexEl = document.getElementById('aruco-cfg-color-hex');
            if (hexEl) hexEl.value = colorInput.value;
        });
    }
}

function cerrarModalMarcadoresAruco() {
    const modal = document.getElementById('modal-marcadores-aruco');
    if (modal) modal.classList.add('hidden');
}

function actualizarPreviewArucoId() {
    const raw = parseInt(document.getElementById('aruco-cfg-id')?.value || '1', 10);
    const id = Math.max(0, Math.min(49, isNaN(raw) ? 1 : raw));
    const url = `/api/aruco/marker/${id}.png`;
    const img = document.getElementById('aruco-cfg-preview-img');
    const link = document.getElementById('aruco-cfg-preview-link');
    if (img) img.src = url;
    if (link) link.href = url;
}

function onCambioZonaPresetAruco() {
    const zona = document.getElementById('aruco-cfg-zona')?.value;
    const presets = {
        Verde_Teoria: { color: '#10b981', critica: false },
        Amarilla_Suelos: { color: '#f59e0b', critica: false },
        Roja_Microbiologia: { color: '#ef4444', critica: true },
        Instrumental_Sensible: { color: '#06b6d4', critica: false },
        Personalizada: { color: '#8b5cf6', critica: false }
    };
    const p = presets[zona];
    if (!p) return;
    const colEl = document.getElementById('aruco-cfg-color');
    const hexEl = document.getElementById('aruco-cfg-color-hex');
    const critEl = document.getElementById('aruco-cfg-critica');
    if (colEl) colEl.value = p.color;
    if (hexEl) hexEl.value = p.color;
    if (critEl) critEl.checked = p.critica;
}

function resetFormularioArucoConfig() {
    document.getElementById('aruco-cfg-form-titulo').textContent = 'Personalizar Marcador ArUco';
    document.getElementById('aruco-cfg-id').value = 1;
    document.getElementById('aruco-cfg-etiqueta').value = '';
    document.getElementById('aruco-cfg-zona').value = 'Verde_Teoria';
    document.getElementById('aruco-cfg-medida').value = '10.0';
    document.getElementById('aruco-cfg-escala').value = '4.8';
    document.getElementById('aruco-cfg-ancho').value = '1.15';
    document.getElementById('aruco-cfg-alto').value = '1.10';
    document.getElementById('aruco-lbl-escala').textContent = '4.8x';
    document.getElementById('aruco-lbl-ancho').textContent = '1.15';
    document.getElementById('aruco-lbl-alto').textContent = '1.10';
    onCambioZonaPresetAruco();
    actualizarPreviewArucoId();
}

function editarConfigArucoWeb(markerId) {
    const cfg = (AppState.arucoConfigs || []).find(c => c.marker_id === markerId);
    if (!cfg) return;
    document.getElementById('aruco-cfg-form-titulo').textContent = `Editando ArUco ID #${markerId}`;
    document.getElementById('aruco-cfg-id').value = cfg.marker_id;
    document.getElementById('aruco-cfg-etiqueta').value = cfg.etiqueta || '';
    document.getElementById('aruco-cfg-zona').value = cfg.zona_codigo || 'Verde_Teoria';
    document.getElementById('aruco-cfg-color').value = cfg.color_hex || '#10b981';
    document.getElementById('aruco-cfg-color-hex').value = cfg.color_hex || '#10b981';
    document.getElementById('aruco-cfg-medida').value = cfg.medida_cm ?? 10.0;
    document.getElementById('aruco-cfg-escala').value = cfg.escala_zona ?? 4.8;
    document.getElementById('aruco-cfg-ancho').value = cfg.factor_ancho ?? 1.15;
    document.getElementById('aruco-cfg-alto').value = cfg.factor_alto ?? 1.10;
    document.getElementById('aruco-lbl-escala').textContent = `${cfg.escala_zona ?? 4.8}x`;
    document.getElementById('aruco-lbl-ancho').textContent = `${cfg.factor_ancho ?? 1.15}`;
    document.getElementById('aruco-lbl-alto').textContent = `${cfg.factor_alto ?? 1.10}`;
    document.getElementById('aruco-cfg-critica').checked = !!cfg.es_critica;
    actualizarPreviewArucoId();
}

async function cargarConfigsArucoWeb() {
    const cont = document.getElementById('aruco-config-lista');
    if (!cont) return;
    try {
        const res = await fetch('/api/aruco/config');
        const json = await res.json();
        if (!json.success) return;
        AppState.arucoConfigs = json.data || [];
        if (AppState.arucoConfigs.length === 0) {
            cont.innerHTML = `<div class="col-span-full py-4 text-center text-xs text-slate-500">Sin marcadores configurados aún. Usa el formulario de abajo para crear uno.</div>`;
            return;
        }
        cont.innerHTML = AppState.arucoConfigs.map(c => `
            <div class="p-3 rounded-xl bg-slate-900/90 border text-center space-y-2" style="border-color: ${escapeHtml(c.color_hex)}66;">
                <div class="flex items-center justify-between text-xs font-bold">
                    <span class="inline-flex items-center gap-1.5" style="color: ${escapeHtml(c.color_hex)};">
                        <span class="w-2.5 h-2.5 rounded-full" style="background-color: ${escapeHtml(c.color_hex)};"></span>
                        ID #${c.marker_id}
                    </span>
                    <span class="text-[10px] font-mono text-slate-400">${c.medida_cm} cm</span>
                </div>
                <div class="bg-white p-1.5 rounded-lg mx-auto w-20 h-20 flex items-center justify-center">
                    <img src="/api/aruco/marker/${c.marker_id}.png" alt="ArUco ${c.marker_id}" class="w-full h-full object-contain">
                </div>
                <div class="text-[11px] font-bold text-white truncate" title="${escapeHtml(c.etiqueta)}">${escapeHtml(c.etiqueta)}</div>
                <div class="text-[10px] text-slate-400 truncate">${escapeHtml(c.zona_codigo)} • ${c.escala_zona}x</div>
                <div class="flex items-center justify-center gap-2 pt-1">
                    <button type="button" onclick="editarConfigArucoWeb(${c.marker_id})" class="px-2.5 py-1 rounded-lg bg-cyan-500/20 hover:bg-cyan-500/30 text-cyan-300 text-[10px] font-bold transition">Editar</button>
                    <button type="button" onclick="eliminarConfigArucoWeb(${c.marker_id})" class="px-2 py-1 rounded-lg bg-rose-500/20 hover:bg-rose-500/30 text-rose-300 text-[10px] font-bold transition">Borrar</button>
                </div>
            </div>
        `).join('');
    } catch (e) {
        cont.innerHTML = `<div class="col-span-full py-4 text-center text-xs text-rose-400">Error cargando configuraciones ArUco.</div>`;
    }
}

async function guardarConfigArucoWeb(e) {
    e.preventDefault();
    const payload = {
        marker_id: parseInt(document.getElementById('aruco-cfg-id').value, 10),
        etiqueta: document.getElementById('aruco-cfg-etiqueta').value.trim(),
        zona_codigo: document.getElementById('aruco-cfg-zona').value,
        color_hex: document.getElementById('aruco-cfg-color-hex').value.trim() || document.getElementById('aruco-cfg-color').value,
        medida_cm: parseFloat(document.getElementById('aruco-cfg-medida').value) || 10.0,
        escala_zona: parseFloat(document.getElementById('aruco-cfg-escala').value) || 4.8,
        factor_ancho: parseFloat(document.getElementById('aruco-cfg-ancho').value) || 1.15,
        factor_alto: parseFloat(document.getElementById('aruco-cfg-alto').value) || 1.10,
        es_critica: document.getElementById('aruco-cfg-critica').checked,
        activo: true
    };
    try {
        const res = await fetch('/api/aruco/config', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        const json = await res.json();
        if (!json.success) throw new Error(json.error || 'Error guardando configuración ArUco');
        mostrarToast(json.message || 'Marcador ArUco guardado', 'success');
        await cargarConfigsArucoWeb();
    } catch (err) {
        mostrarToast(err.message, 'error');
    }
}

async function eliminarConfigArucoWeb(markerId) {
    if (!confirm(`¿Eliminar configuración personalizada de ArUco #${markerId}?`)) return;
    try {
        const res = await fetch(`/api/aruco/config/${markerId}`, { method: 'DELETE' });
        const json = await res.json();
        if (!json.success) throw new Error(json.error || 'No se pudo eliminar');
        mostrarToast(json.message, 'info');
        await cargarConfigsArucoWeb();
    } catch (err) {
        mostrarToast(err.message, 'error');
    }
}


// =============================================================================
// 9. PESTAÑA: INVENTARIO DEL LABORATORIO Y SUPERVISIÓN INSTRUMENTAL
// =============================================================================

async function cargarInsumos() {
    try {
        const res = await fetch('/api/insumos?activos=true');
        const json = await res.json();
        if (json.success) {
            AppState.insumos = json.data || [];
            actualizarMetricasInsumos(AppState.insumos, json.resumen_caducidad);
            renderizarTablaInsumos(AppState.insumos);
            actualizarSelectInsumosMovimiento(AppState.insumos);
        }
    } catch (e) {
        console.error("Error cargando insumos:", e);
        mostrarToast("No se pudo cargar el inventario", "error");
    }

    // Actualizar alertas globales de caducidad
    cargarAlertasCaducidad();
}

async function cargarAlertasCaducidad() {
    try {
        const res = await fetch('/api/insumos/alertas_caducidad');
        const json = await res.json();
        if (json.success) {
            actualizarAlertasCaducidadUI(json);
        }
    } catch (e) {
        console.warn("No se pudieron cargar alertas de caducidad:", e);
    }
}

function actualizarAlertasCaducidadUI(data) {
    const btnAlerta = document.getElementById('btn-alerta-caducados');
    const txtAlerta = document.getElementById('texto-alerta-caducados');
    const banner = document.getElementById('banner-alerta-caducidad-global');
    const bannerTitulo = document.getElementById('banner-caducidad-titulo');
    const bannerDesc = document.getElementById('banner-caducidad-desc');

    const caducados = data.caducados_criticos || 0;
    const porVencer = data.proximos_a_vencer_30d || 0;

    // Actualizar botón de cabecera
    if (btnAlerta && txtAlerta) {
        if (caducados > 0) {
            txtAlerta.textContent = `${caducados} reactivo${caducados > 1 ? 's' : ''} caducado${caducados > 1 ? 's' : ''}`;
            btnAlerta.className = "inline-flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-bold bg-rose-500/20 text-rose-300 border border-rose-500/50 hover:bg-rose-500/30 transition shadow-sm animate-pulse cursor-pointer";
            btnAlerta.classList.remove('hidden');
        } else if (porVencer > 0) {
            txtAlerta.textContent = `${porVencer} reactivo${porVencer > 1 ? 's' : ''} por vencer`;
            btnAlerta.className = "inline-flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-bold bg-amber-500/20 text-amber-300 border border-amber-500/50 hover:bg-amber-500/30 transition shadow-sm cursor-pointer";
            btnAlerta.classList.remove('hidden');
        } else {
            btnAlerta.classList.add('hidden');
        }
    }

    // Actualizar banner global
    if (banner && bannerTitulo && bannerDesc) {
        if (caducados > 0) {
            bannerTitulo.textContent = `¡Alerta de Bioseguridad: ${caducados} Reactivo${caducados > 1 ? 's' : ''} Caducado${caducados > 1 ? 's' : ''}!`;
            bannerDesc.textContent = `Hay ${caducados} producto(s) químico(s) vencido(s) en inventario. Por normativa de bioseguridad, su despacho está bloqueado y deben retirarse a merma.`;
            banner.className = "p-4 rounded-2xl bg-gradient-to-r from-rose-950/70 via-rose-900/40 to-slate-900/80 border border-rose-500/60 text-rose-200 text-xs flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 shadow-2xl backdrop-blur-md mb-4";
            banner.classList.remove('hidden');
        } else if (porVencer > 0) {
            bannerTitulo.textContent = `Atención Preventiva: ${porVencer} Reactivo${porVencer > 1 ? 's' : ''} Próximo${porVencer > 1 ? 's' : ''} a Vencer`;
            bannerDesc.textContent = `Existen reactivos con vencimiento dentro de los próximos 30 días. Se recomienda priorizar su uso en prácticas inmediatas.`;
            banner.className = "p-4 rounded-2xl bg-gradient-to-r from-amber-950/70 via-amber-900/40 to-slate-900/80 border border-amber-500/60 text-amber-200 text-xs flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 shadow-2xl backdrop-blur-md mb-4";
            banner.classList.remove('hidden');
        } else {
            banner.classList.add('hidden');
        }
    }
}

function irAInventarioCaducados() {
    cambiarTab('inventario');
    const filtroCad = document.getElementById('filtro-insumos-caducidad');
    if (filtroCad) {
        filtroCad.value = 'caducados';
        filtrarInsumos();
    }
}

function actualizarMetricasInsumos(lista, resumenCaducidad = null) {
    const totalEl = document.getElementById('stat-total-insumos');
    const arucoEl = document.getElementById('stat-equipos-aruco');
    const reactivosEl = document.getElementById('stat-reactivos-total');
    const cadCountEl = document.getElementById('stat-caducados-count');
    const porVencerCountEl = document.getElementById('stat-porvencer-count');

    if (totalEl) totalEl.textContent = lista.length;
    if (arucoEl) {
        const conAruco = lista.filter(i => i.id_aruco_asociado !== null && i.id_aruco_asociado !== undefined).length;
        arucoEl.textContent = conAruco;
    }
    if (reactivosEl) {
        const reactivosCount = lista.filter(i => i.tipo === 'REACTIVO').length;
        reactivosEl.textContent = reactivosCount;
    }

    if (cadCountEl && porVencerCountEl) {
        if (resumenCaducidad) {
            cadCountEl.textContent = resumenCaducidad.total_caducados || 0;
            porVencerCountEl.textContent = resumenCaducidad.total_por_vencer_60d || 0;
        } else {
            cadCountEl.textContent = lista.filter(i => i.estado_caducidad === 'CADUCADO').length;
            porVencerCountEl.textContent = lista.filter(i => i.estado_caducidad === 'POR_VENCER').length;
        }
    }
}

function renderizarTablaInsumos(lista) {
    const tbody = document.getElementById('tabla-insumos-body');
    if (!tbody) return;

    if (!lista || lista.length === 0) {
        tbody.innerHTML = `
            <tr>
                <td colspan="9" class="py-8 text-center text-slate-500">
                    No se encontraron insumos registrados o que coincidan con el filtro seleccionado.
                </td>
            </tr>
        `;
        return;
    }

    const tipoBadge = {
        'INSTRUMENTO_DIGITAL': '<span class="px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-500/15 text-amber-300 border border-amber-500/30">Instrumento</span>',
        'REACTIVO': '<span class="px-2 py-0.5 rounded-full text-[10px] font-bold bg-indigo-500/15 text-indigo-300 border border-indigo-500/30">Reactivo</span>',
        'VIDRIERIA': '<span class="px-2 py-0.5 rounded-full text-[10px] font-bold bg-cyan-500/15 text-cyan-300 border border-cyan-500/30">Vidriería</span>'
    };

    const zonaColorDot = {
        'Verde_Teoria': '<span class="w-2 h-2 rounded-full bg-emerald-400 shrink-0"></span>',
        'Amarilla_Suelos': '<span class="w-2 h-2 rounded-full bg-amber-400 shrink-0"></span>',
        'Roja_Microbiologia': '<span class="w-2 h-2 rounded-full bg-rose-500 shrink-0"></span>'
    };

    let html = '';
    lista.forEach(ins => {
        const badge = tipoBadge[ins.tipo] || `<span class="px-2 py-0.5 rounded-full text-[10px] bg-slate-800 text-slate-400">${ins.tipo}</span>`;
        const dot = zonaColorDot[ins.codigo_color_zona] || '<span class="w-2 h-2 rounded-full bg-slate-500 shrink-0"></span>';

        const arucoTag = (ins.id_aruco_asociado !== null && ins.id_aruco_asociado !== undefined)
            ? `<div class="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-lg bg-amber-950/40 border border-amber-500/40 text-amber-300 font-mono font-bold text-[11px]">
                 <span>🏷️ #${ins.id_aruco_asociado}</span>
                 <a href="/api/aruco/marker/${ins.id_aruco_asociado}.png" target="_blank" title="Ver marcador PNG" class="text-amber-400 hover:text-white">↗</a>
               </div>`
            : `<span class="text-slate-500 font-mono">--</span>`;

        // Semáforo de Caducidad (Regla 4.2 PROJECT_CONTEXT.md)
        let semaforoBadge = '';
        let caducidadHtml = '';

        if (ins.fecha_caducidad) {
            const dias = ins.dias_restantes;
            if (ins.estado_caducidad === 'CADUCADO') {
                semaforoBadge = `
                    <span class="px-2.5 py-1 rounded-full text-[10px] font-bold bg-rose-500/20 text-rose-300 border border-rose-500/40 inline-flex items-center gap-1.5 shadow-sm">
                        <span class="w-1.5 h-1.5 rounded-full bg-rose-500 animate-ping"></span>
                        CADUCADO
                    </span>
                `;
                caducidadHtml = `
                    <div class="font-mono text-rose-300 text-xs font-bold">${ins.fecha_caducidad}</div>
                    <div class="text-[10px] text-rose-400 font-semibold">Venció hace ${Math.abs(dias)}d</div>
                `;
            } else if (ins.estado_caducidad === 'POR_VENCER') {
                semaforoBadge = `
                    <span class="px-2.5 py-1 rounded-full text-[10px] font-bold bg-amber-500/20 text-amber-300 border border-amber-500/40 inline-flex items-center gap-1.5 shadow-sm">
                        <span class="w-1.5 h-1.5 rounded-full bg-amber-400"></span>
                        POR VENCER
                    </span>
                `;
                caducidadHtml = `
                    <div class="font-mono text-amber-200 text-xs font-bold">${ins.fecha_caducidad}</div>
                    <div class="text-[10px] text-amber-400 font-semibold">${dias} días restantes</div>
                `;
            } else {
                semaforoBadge = `
                    <span class="px-2.5 py-1 rounded-full text-[10px] font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/40 inline-flex items-center gap-1.5 shadow-sm">
                        <span class="w-1.5 h-1.5 rounded-full bg-emerald-400"></span>
                        VIGENTE
                    </span>
                `;
                caducidadHtml = `
                    <div class="font-mono text-slate-300 text-xs">${ins.fecha_caducidad}</div>
                    <div class="text-[10px] text-slate-400">${dias} días restantes</div>
                `;
            }
        } else {
            semaforoBadge = `
                <span class="px-2.5 py-1 rounded-full text-[10px] font-semibold bg-slate-800 text-slate-400 border border-slate-700 inline-flex items-center gap-1">
                    <span class="w-1.5 h-1.5 rounded-full bg-slate-500"></span>
                    N/A
                </span>
            `;
            caducidadHtml = `<span class="text-slate-500 font-mono text-[11px]">No aplica</span>`;
        }

        const msdsBtn = ins.hoja_seguridad_url ? `
            <a href="${ins.hoja_seguridad_url}" target="_blank" title="Ver Hoja de Seguridad (FDS/MSDS)" class="p-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-cyan-400 border border-slate-700 transition">
                📄
            </a>
        ` : '';

        html += `
            <tr class="hover:bg-slate-900/50 transition">
                <td class="py-3 px-4">
                    <div class="font-bold text-white text-xs">${ins.nombre}</div>
                    <div class="font-mono text-[11px] text-emerald-400/90 font-semibold">${ins.codigo_sku}</div>
                </td>
                <td class="py-3 px-4">
                    <div class="font-mono text-xs text-white font-medium">${ins.numero_lote || 'S/L'}</div>
                    <div class="text-[10px] text-slate-400">${ins.temperatura_almacen || 'Ambiente'}</div>
                </td>
                <td class="py-3 px-4">
                    ${badge}
                </td>
                <td class="py-3 px-4">
                    <span class="font-mono font-bold text-white text-sm">${ins.stock_actual}</span>
                    <span class="text-slate-400 text-xs ml-0.5">${ins.unidad_medida}</span>
                </td>
                <td class="py-3 px-4">
                    ${caducidadHtml}
                </td>
                <td class="py-3 px-4">
                    ${semaforoBadge}
                </td>
                <td class="py-3 px-4">
                    <div class="flex items-center gap-1.5">
                        ${dot}
                        <span class="text-xs text-slate-200">${ins.nombre_zona || 'Sin asignar'}</span>
                    </div>
                </td>
                <td class="py-3 px-4">
                    ${arucoTag}
                </td>
                <td class="py-3 px-4 text-right">
                    <div class="inline-flex items-center gap-1.5">
                        ${msdsBtn}
                        <button onclick="abrirModalMovimientoInsumo(${ins.id})" title="Registrar Entrada/Salida/Uso" class="p-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-amber-400 border border-slate-700 transition">
                            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 7h12m0 0l-4-4m4 4l-4 4m0 6H4m0 0l4 4m-4-4l4-4"></path>
                            </svg>
                        </button>
                        <button onclick="eliminarInsumo(${ins.id}, '${ins.nombre.replace(/'/g, "\\'")}')" title="Dar de baja insumo" class="p-1.5 rounded-lg bg-slate-800 hover:bg-rose-950 text-slate-400 hover:text-rose-400 border border-slate-700 hover:border-rose-800 transition">
                            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"></path>
                            </svg>
                        </button>
                    </div>
                </td>
            </tr>
        `;
    });

    tbody.innerHTML = html;
}

function filtrarInsumos() {
    const q = (document.getElementById('filtro-insumos-busqueda')?.value || '').toLowerCase().trim();
    const caducidadFiltro = (document.getElementById('filtro-insumos-caducidad')?.value || 'todos').toLowerCase();
    const tipo = (document.getElementById('filtro-insumos-tipo')?.value || '').toUpperCase();
    const zonaId = document.getElementById('filtro-insumos-zona')?.value;

    const filtrados = AppState.insumos.filter(ins => {
        const matchQ = !q || ins.nombre.toLowerCase().includes(q) ||
            ins.codigo_sku.toLowerCase().includes(q) ||
            (ins.numero_lote && ins.numero_lote.toLowerCase().includes(q)) ||
            (ins.id_aruco_asociado && String(ins.id_aruco_asociado).includes(q));

        let matchCad = true;
        if (caducidadFiltro === 'caducados') {
            matchCad = ins.estado_caducidad === 'CADUCADO';
        } else if (caducidadFiltro === 'por_vencer') {
            matchCad = ins.estado_caducidad === 'POR_VENCER';
        } else if (caducidadFiltro === 'vigentes') {
            matchCad = ins.estado_caducidad === 'VIGENTE';
        }

        const matchTipo = !tipo || ins.tipo === tipo;
        const matchZona = !zonaId || String(ins.id_zona_origen) === String(zonaId);

        return matchQ && matchCad && matchTipo && matchZona;
    });

    renderizarTablaInsumos(filtrados);
}

function abrirModalNuevoInsumo() {
    const modal = document.getElementById('modal-nuevo-insumo');
    if (modal) modal.classList.remove('hidden');
    toggleArUcoFieldNuevoInsumo();
}

function cerrarModalNuevoInsumo() {
    const modal = document.getElementById('modal-nuevo-insumo');
    if (modal) modal.classList.add('hidden');
}

function toggleArUcoFieldNuevoInsumo() {
    const tipo = document.getElementById('insumo-form-tipo')?.value;
    const box = document.getElementById('contenedor-campo-aruco');
    if (box) {
        if (tipo === 'INSTRUMENTO_DIGITAL') {
            box.style.display = 'block';
        } else {
            box.style.display = 'block';
        }
    }
}

async function guardarNuevoInsumo(e) {
    e.preventDefault();
    const sku = document.getElementById('insumo-form-sku')?.value.trim();
    const nombre = document.getElementById('insumo-form-nombre')?.value.trim();
    const tipo = document.getElementById('insumo-form-tipo')?.value;
    const stock = parseFloat(document.getElementById('insumo-form-stock')?.value || 0);
    const unidad = document.getElementById('insumo-form-unidad')?.value;
    const zona = document.getElementById('insumo-form-zona')?.value;
    const aruco = document.getElementById('insumo-form-aruco')?.value.trim();
    const lote = document.getElementById('insumo-form-lote')?.value.trim();
    const caducidad = document.getElementById('insumo-form-caducidad')?.value;
    const temperatura = document.getElementById('insumo-form-temperatura')?.value;
    const msds = document.getElementById('insumo-form-msds')?.value.trim();

    const payload = {
        codigo_sku: sku,
        nombre: nombre,
        tipo: tipo,
        stock_actual: stock,
        unidad_medida: unidad,
        id_zona_origen: zona ? parseInt(zona) : null,
        id_aruco_asociado: aruco ? parseInt(aruco) : null,
        numero_lote: lote || null,
        fecha_caducidad: caducidad || null,
        temperatura_almacen: temperatura || 'Ambiente',
        hoja_seguridad_url: msds || null
    };

    try {
        const res = await fetch('/api/insumos', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        const json = await res.json();
        if (json.success) {
            mostrarToast(`Insumo '${nombre}' registrado con éxito`, "success");
            cerrarModalNuevoInsumo();
            e.target.reset();
            cargarInsumos();
            cargarAuditoriaResumen();
        } else {
            throw new Error(json.error || "No se pudo registrar el insumo");
        }
    } catch (err) {
        mostrarToast(err.message, "error");
    }
}

async function eliminarInsumo(insumoId, nombre) {
    if (!confirm(`¿Dar de baja el insumo "${nombre}" del catálogo? Se conservarán los movimientos históricos.`)) {
        return;
    }

    try {
        const res = await fetch(`/api/insumos/${insumoId}`, { method: 'DELETE' });
        const json = await res.json();
        if (json.success) {
            mostrarToast(json.message, "info");
            cargarInsumos();
            cargarAuditoriaResumen();
        } else {
            throw new Error(json.error || "Error al eliminar");
        }
    } catch (err) {
        mostrarToast(err.message, "error");
    }
}

function abrirModalMovimientoInsumo(idInsumo = null) {
    const modal = document.getElementById('modal-movimiento-insumo');
    if (!modal) return;

    actualizarSelectInsumosMovimiento(AppState.insumos);
    actualizarSelectUsuariosMovimiento(AppState.usuarios);

    if (idInsumo) {
        const sel = document.getElementById('mov-form-insumo');
        if (sel) sel.value = String(idInsumo);
    }

    actualizarInfoStockMovimiento();
    consultarDocenteDetectadoParaMovimiento();

    modal.classList.remove('hidden');
}

async function consultarDocenteDetectadoParaMovimiento() {
    const badge = document.getElementById('badge-docente-detectado');
    const box = document.getElementById('box-sugerencia-docente');
    const nameLabel = document.getElementById('label-docente-detectado-nombre');
    const sugLabel = document.getElementById('docente-sugerido-nombre');
    
    if (badge) badge.classList.add('hidden');
    if (box) box.classList.add('hidden');

    try {
        const res = await fetch('/api/acceso/docente_activo');
        const json = await res.json();
        if (json.success && json.docente) {
            AppState.docenteActivo = json.docente;
            if (nameLabel) nameLabel.textContent = `${json.docente.nombre_completo} (${json.docente.rol || 'Docente'})`;
            if (sugLabel) sugLabel.textContent = `${json.docente.nombre_completo} [${json.docente.rol || 'Docente'}]`;
            if (badge) badge.classList.remove('hidden');
            if (box) box.classList.remove('hidden');

            // Si el tipo de movimiento es USO_PRACTICA y no hay usuario seleccionado, auto-asignar
            const tipoSel = document.getElementById('mov-form-tipo')?.value;
            if (tipoSel === 'USO_PRACTICA') {
                const userSel = document.getElementById('mov-form-usuario');
                if (userSel && !userSel.value) {
                    userSel.value = String(json.docente.id);
                }
            }
        }
    } catch (e) {
        console.warn('No se pudo consultar docente activo:', e);
    }
}

function autoAsignarDocenteDetectado() {
    if (!AppState.docenteActivo) return;
    const userSel = document.getElementById('mov-form-usuario');
    if (userSel) {
        userSel.value = String(AppState.docenteActivo.id);
    }
    const motivoInput = document.getElementById('mov-form-motivo');
    if (motivoInput && !motivoInput.value) {
        motivoInput.value = `Práctica supervisada por ${AppState.docenteActivo.nombre_completo}`;
    }
    mostrarToast(`Docente asignado: ${AppState.docenteActivo.nombre_completo}`, "success");
}

function cerrarModalMovimientoInsumo() {
    const modal = document.getElementById('modal-movimiento-insumo');
    if (modal) modal.classList.add('hidden');
}

function actualizarSelectInsumosMovimiento(lista) {
    const sel = document.getElementById('mov-form-insumo');
    if (!sel) return;

    sel.innerHTML = lista.map(i => {
        let badgeCad = '';
        if (i.estado_caducidad === 'CADUCADO') badgeCad = ' [🔴 CADUCADO]';
        else if (i.estado_caducidad === 'POR_VENCER') badgeCad = ' [🟡 POR VENCER]';
        return `<option value="${i.id}">${i.nombre} (${i.codigo_sku})${badgeCad} — Stock: ${i.stock_actual} ${i.unidad_medida}</option>`;
    }).join('');
}

function actualizarSelectUsuariosMovimiento(usuarios) {
    const sel = document.getElementById('mov-form-usuario');
    if (!sel) return;

    let opts = '<option value="">Laboratorista / Sistema General</option>';
    usuarios.forEach(u => {
        opts += `<option value="${u.id}">${u.nombre_completo} (${u.matricula} - ${u.rol_nombre || 'Usuario'})</option>`;
    });
    sel.innerHTML = opts;
}

function actualizarInfoStockMovimiento() {
    const sel = document.getElementById('mov-form-insumo');
    const hint = document.getElementById('mov-stock-disponible-hint');
    if (!sel || !hint) return;

    const insId = parseInt(sel.value);
    const ins = AppState.insumos.find(i => i.id === insId);
    if (ins) {
        let msg = `Stock disponible actual: <strong class="text-emerald-400 font-mono">${ins.stock_actual} ${ins.unidad_medida}</strong>`;
        if (ins.numero_lote) {
            msg += ` | Lote: <span class="font-mono text-slate-300 font-semibold">${ins.numero_lote}</span>`;
        }
        if (ins.estado_caducidad === 'CADUCADO') {
            msg += `<div class="mt-1.5 p-2 rounded-lg bg-rose-500/20 border border-rose-500/40 text-rose-300 font-bold text-[11px] flex items-center gap-1.5">
                <span>🚫</span>
                <span>¡REACTIVO CADUCADO (${ins.fecha_caducidad})! Despacho bloqueado para Prácticas/Salida. Solo se permite MERMA.</span>
            </div>`;
        } else if (ins.estado_caducidad === 'POR_VENCER') {
            msg += `<div class="mt-1.5 p-1.5 rounded-lg bg-amber-500/20 border border-amber-500/40 text-amber-300 font-medium text-[11px] flex items-center gap-1.5">
                <span>⏱️</span>
                <span>Atención: Vence en ${ins.dias_restantes} días (${ins.fecha_caducidad}). Priorizar consumo.</span>
            </div>`;
        }
        hint.innerHTML = msg;
    } else {
        hint.textContent = 'Stock disponible: --';
    }
}

async function guardarMovimientoInventario(e) {
    e.preventDefault();
    const idInsumo = document.getElementById('mov-form-insumo')?.value;
    const tipo = document.getElementById('mov-form-tipo')?.value;
    const cantidad = parseFloat(document.getElementById('mov-form-cantidad')?.value || 0);
    const idUsuario = document.getElementById('mov-form-usuario')?.value;
    const motivo = document.getElementById('mov-form-motivo')?.value.trim();

    if (!idInsumo || cantidad <= 0) {
        mostrarToast("Especifique un insumo y una cantidad válida mayor a 0", "warning");
        return;
    }

    const payload = {
        id_insumo: parseInt(idInsumo),
        tipo_movimiento: tipo,
        cantidad: cantidad,
        id_usuario: idUsuario ? parseInt(idUsuario) : null,
        motivo: motivo
    };

    try {
        const res = await fetch('/api/insumos/movimiento', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        const json = await res.json();
        if (json.success) {
            mostrarToast(json.message, "success");
            if (json.advertencia_caducidad) {
                setTimeout(() => mostrarToast(json.advertencia_caducidad, "warning"), 1500);
            }
            cerrarModalMovimientoInsumo();
            e.target.reset();
            cargarInsumos();
            cargarAuditoriaResumen();
            if (AppState.tabActual === 'auditoria') {
                cargarAuditoriaMovimientos();
            }
        } else {
            if (json.bloqueado_por_caducidad) {
                mostrarToast(json.error, "error");
                alert(json.error);
            } else {
                throw new Error(json.error || "Error al registrar movimiento");
            }
        }
    } catch (err) {
        mostrarToast(err.message, "error");
    }
}

async function actualizarVisionInsumosStatus() {
    try {
        const res = await fetch('/api/insumos/vision_status');
        const json = await res.json();
        if (json.success) {
            const badgeInst = document.getElementById('badge-instrumentos-visibles');
            const badgeFrascos = document.getElementById('badge-frascos-visibles');
            if (badgeInst) badgeInst.textContent = `${json.total_instrumentos} instrumentos en línea`;
            if (badgeFrascos) badgeFrascos.textContent = `${json.total_reactivos} frascos detectados`;
        }
    } catch (e) {
        console.debug("Vision status polling:", e);
    }
}


// =============================================================================
// 10. PESTAÑA: REGISTROS PASADOS Y AUDITORÍA FORENSE
// =============================================================================

function cambiarSubTabAuditoria(subTab) {
    AppState.auditoriaSubTab = subTab;

    const subTabs = ['accesos', 'alertas', 'movimientos'];
    subTabs.forEach(s => {
        const btn = document.getElementById(`aud-subtab-${s}`);
        const view = document.getElementById(`aud-vista-${s}`);
        if (btn) {
            if (s === subTab) {
                btn.className = "px-3.5 py-1.5 rounded-lg text-xs font-bold transition bg-emerald-500 text-slate-950 shadow-sm";
            } else {
                btn.className = "px-3.5 py-1.5 rounded-lg text-xs font-medium text-slate-400 hover:text-white transition";
            }
        }
        if (view) {
            if (s === subTab) view.classList.remove('hidden');
            else view.classList.add('hidden');
        }
    });

    actualizarOpcionesFiltroAuditoria(subTab);
    cargarAuditoriaActual();
}

function actualizarOpcionesFiltroAuditoria(subTab) {
    const sel = document.getElementById('aud-filtro-tipo');
    if (!sel) return;

    if (subTab === 'accesos') {
        sel.innerHTML = `
            <option value="">Todos los eventos</option>
            <option value="ENTRADA">Entrada Autorizada</option>
            <option value="ACCESO_DENEGADO">Acceso Denegado / Intruso</option>
        `;
    } else if (subTab === 'alertas') {
        sel.innerHTML = `
            <option value="">Todas las severidades</option>
            <option value="CRITICA">Crítica (Zona Roja)</option>
            <option value="ALTA">Alta (Zona Amarilla / Oclusión)</option>
            <option value="MEDIA">Media</option>
        `;
    } else if (subTab === 'movimientos') {
        sel.innerHTML = `
            <option value="">Todos los movimientos</option>
            <option value="ENTRADA">Entrada (Alta)</option>
            <option value="SALIDA">Salida (Egreso)</option>
            <option value="USO_PRACTICA">Uso en Práctica</option>
            <option value="MERMA">Merma / Pérdida</option>
        `;
    }
}

function cargarAuditoriaActual() {
    if (AppState.auditoriaSubTab === 'accesos') cargarAuditoriaAccesos();
    else if (AppState.auditoriaSubTab === 'alertas') cargarAuditoriaAlertas();
    else if (AppState.auditoriaSubTab === 'movimientos') cargarAuditoriaMovimientos();
}

async function cargarAuditoriaResumen() {
    try {
        const res = await fetch('/api/auditoria/resumen');
        const json = await res.json();
        if (json.success && json.data) {
            const d = json.data;
            const elAcc = document.getElementById('aud-kpi-accesos');
            const elDen = document.getElementById('aud-kpi-denegados');
            const elAlt = document.getElementById('aud-kpi-alertas');
            const elAltP = document.getElementById('aud-kpi-alertas-pendientes');
            const elMov = document.getElementById('aud-kpi-movimientos');
            const elMovTot = document.getElementById('stat-movimientos-total');

            if (elAcc) elAcc.textContent = d.total_accesos;
            if (elDen) elDen.textContent = d.accesos_denegados;
            if (elAlt) elAlt.textContent = d.total_alertas;
            if (elAltP) elAltP.textContent = `${d.alertas_pendientes} pend.`;
            if (elMov) elMov.textContent = d.total_movimientos_inventario;
            if (elMovTot) elMovTot.textContent = d.total_movimientos_inventario;
        }
    } catch (e) {
        console.error("Error al cargar resumen de auditoría:", e);
    }
}

function construirQueryParamsAuditoria() {
    const desde = document.getElementById('aud-filtro-desde')?.value;
    const hasta = document.getElementById('aud-filtro-hasta')?.value;
    const tipo = document.getElementById('aud-filtro-tipo')?.value;
    const q = document.getElementById('aud-filtro-q')?.value?.trim();

    const params = new URLSearchParams();
    if (desde) params.append("fecha_inicio", desde);
    if (hasta) params.append("fecha_fin", hasta);
    if (q) params.append("q", q);

    if (AppState.auditoriaSubTab === 'accesos') {
        if (tipo) params.append("tipo_evento", tipo);
    } else if (AppState.auditoriaSubTab === 'alertas') {
        if (tipo) params.append("severidad", tipo);
    } else if (AppState.auditoriaSubTab === 'movimientos') {
        if (tipo) params.append("tipo", tipo);
    }

    return params.toString();
}

async function cargarAuditoriaAccesos() {
    const tbody = document.getElementById('tabla-auditoria-accesos-body');
    if (!tbody) return;

    try {
        const qs = construirQueryParamsAuditoria();
        const res = await fetch(`/api/auditoria/accesos?${qs}`);
        const json = await res.json();
        if (json.success) {
            const data = json.data || [];
            if (data.length === 0) {
                tbody.innerHTML = `<tr><td colspan="7" class="py-8 text-center text-slate-500">No hay registros de acceso en el período seleccionado.</td></tr>`;
                return;
            }

            let html = '';
            data.forEach(r => {
                const esEntrada = r.tipo_evento === 'ENTRADA';
                const badge = esEntrada
                    ? `<span class="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-emerald-500/15 text-emerald-400 border border-emerald-500/30">ENTRADA</span>`
                    : `<span class="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-rose-500/20 text-rose-400 border border-rose-500/40">DENEGADO / INTRUSO</span>`;

                const fechaFormateada = r.fecha_hora ? r.fecha_hora.replace('T', ' ').substring(0, 19) : '--';
                const trackTag = r.track_id != null
                    ? `<span class="px-1.5 py-0.5 rounded bg-slate-800 text-cyan-300 font-mono text-[10px] border border-slate-700">#${r.track_id}</span>`
                    : `<span class="text-slate-600 text-[10px]">--</span>`;
                const imgReg = r.foto_referencia_url
                    ? `<img src="${escapeHtml(r.foto_referencia_url)}" class="w-8 h-8 rounded object-cover border border-slate-700" title="Registro">`
                    : `<span class="w-8 h-8 rounded bg-slate-800/80 border border-slate-700 inline-flex items-center justify-center text-[10px] text-slate-500">Reg</span>`;
                const imgCap = r.captura_url
                    ? `<img src="${escapeHtml(r.captura_url)}" class="w-8 h-8 rounded object-cover border border-emerald-500/40" title="Captura cámara">`
                    : `<span class="w-8 h-8 rounded bg-slate-800/80 border border-slate-700 inline-flex items-center justify-center text-[10px] text-slate-500">Cam</span>`;

                html += `
                    <tr class="hover:bg-slate-900/50 transition font-mono-numbers">
                        <td class="py-3 px-4 font-mono text-slate-300 text-xs whitespace-nowrap">${fechaFormateada}</td>
                        <td class="py-3 px-4">
                            <div class="flex items-center gap-1.5">
                                ${trackTag}
                                ${imgReg}
                                ${imgCap}
                            </div>
                        </td>
                        <td class="py-3 px-4 font-sans text-xs">
                            <div class="font-bold text-white">${escapeHtml(r.nombre_usuario)}</div>
                            <div class="font-mono text-[10px] text-cyan-400">${escapeHtml(r.matricula || '--')}</div>
                        </td>
                        <td class="py-3 px-4 font-sans text-slate-400 text-xs">${escapeHtml(r.rol_usuario)}</td>
                        <td class="py-3 px-4 font-sans text-slate-300 text-xs">${escapeHtml(r.nombre_camara || 'Cámara Puerta')}</td>
                        <td class="py-3 px-4">${badge}</td>
                        <td class="py-3 px-4 font-mono font-bold ${r.nivel_confianza >= 70 ? 'text-emerald-400' : 'text-slate-400'} text-xs">
                            ${r.nivel_confianza > 0 ? `${r.nivel_confianza}%` : '--'}
                        </td>
                    </tr>
                `;
            });
            tbody.innerHTML = html;
        }
    } catch (e) {
        tbody.innerHTML = `<tr><td colspan="7" class="py-8 text-center text-rose-400">Error cargando bitácora de accesos.</td></tr>`;
    }
}

async function cargarAuditoriaAlertas() {
    const tbody = document.getElementById('tabla-auditoria-alertas-body');
    if (!tbody) return;

    try {
        const qs = construirQueryParamsAuditoria();
        const res = await fetch(`/api/auditoria/alertas?${qs}`);
        const json = await res.json();
        if (json.success) {
            const data = json.data || [];
            if (data.length === 0) {
                tbody.innerHTML = `<tr><td colspan="7" class="py-8 text-center text-slate-500">No hay alertas de seguridad en el período seleccionado.</td></tr>`;
                return;
            }

            let html = '';
            data.forEach(a => {
                const esCritica = a.nivel_severidad === 'CRITICA';
                const badgeSev = esCritica
                    ? `<span class="px-2 py-0.5 rounded-full text-[10px] font-bold bg-rose-500/25 text-rose-400 border border-rose-500/50 animate-pulse">CRÍTICA</span>`
                    : `<span class="px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-500/20 text-amber-400 border border-amber-500/40">${a.nivel_severidad}</span>`;

                const fotoThumb = a.evidencia_foto_path
                    ? `<button onclick="abrirModalEvidencia('${a.evidencia_foto_path}', '${a.tipo_alerta}', '${a.nivel_severidad}', '${a.nombre_zona}', '${a.timestamp}', '${a.nombre_usuario}')" class="relative group w-11 h-11 rounded-lg overflow-hidden border border-slate-700 hover:border-cyan-400 transition shrink-0 block">
                         <img src="${a.evidencia_foto_path}" alt="Evidencia" class="w-full h-full object-cover">
                         <span class="absolute inset-0 bg-black/40 group-hover:bg-transparent flex items-center justify-center text-[10px] text-white">🔍</span>
                       </button>`
                    : `<span class="text-slate-600 text-[10px]">Sin foto</span>`;

                const estadoBtn = a.resuelta
                    ? `<span class="px-2.5 py-1 rounded-full text-[10px] bg-slate-800 text-slate-400 font-semibold">Resuelta</span>`
                    : `<button onclick="resolverAlertaDesdeAuditoria(${a.id_alerta})" class="px-3 py-1 rounded-lg bg-emerald-500/20 hover:bg-emerald-500 text-emerald-300 hover:text-slate-950 font-bold text-[10px] border border-emerald-500/40 transition">Atender</button>`;

                html += `
                    <tr class="hover:bg-slate-900/50 transition">
                        <td class="py-3 px-4 font-mono text-slate-300 text-xs">${a.timestamp || '--'}</td>
                        <td class="py-3 px-4">${fotoThumb}</td>
                        <td class="py-3 px-4 font-bold text-white text-xs">${a.tipo_alerta}</td>
                        <td class="py-3 px-4">${badgeSev}</td>
                        <td class="py-3 px-4 text-slate-200 text-xs">${a.nombre_zona || 'Laboratorio'}</td>
                        <td class="py-3 px-4 text-slate-400 text-xs max-w-xs truncate" title="${a.descripcion}">${a.descripcion}</td>
                        <td class="py-3 px-4 text-right">${estadoBtn}</td>
                    </tr>
                `;
            });
            tbody.innerHTML = html;
        }
    } catch (e) {
        tbody.innerHTML = `<tr><td colspan="7" class="py-8 text-center text-rose-400">Error cargando alertas de seguridad.</td></tr>`;
    }
}

async function cargarAuditoriaMovimientos() {
    const tbody = document.getElementById('tabla-auditoria-movimientos-body');
    if (!tbody) return;

    try {
        const qs = construirQueryParamsAuditoria();
        const res = await fetch(`/api/auditoria/movimientos?${qs}`);
        const json = await res.json();
        if (json.success) {
            const data = json.data || [];
            if (data.length === 0) {
                tbody.innerHTML = `<tr><td colspan="6" class="py-8 text-center text-slate-500">No hay movimientos de inventario registrados en el período.</td></tr>`;
                return;
            }

            const tipoBadgeMov = {
                'ENTRADA': '<span class="px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">🟢 ENTRADA</span>',
                'SALIDA': '<span class="px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-500/20 text-amber-400 border border-amber-500/30">🟠 SALIDA</span>',
                'USO_PRACTICA': '<span class="px-2 py-0.5 rounded-full text-[10px] font-bold bg-indigo-500/20 text-indigo-400 border border-indigo-500/30">🔵 USO PRÁCTICA</span>',
                'MERMA': '<span class="px-2 py-0.5 rounded-full text-[10px] font-bold bg-rose-500/20 text-rose-400 border border-rose-500/30">🔴 MERMA</span>'
            };

            let html = '';
            data.forEach(m => {
                const badge = tipoBadgeMov[m.tipo_movimiento] || `<span class="px-2 py-0.5 rounded-full text-[10px] bg-slate-800">${m.tipo_movimiento}</span>`;
                html += `
                    <tr class="hover:bg-slate-900/50 transition">
                        <td class="py-3 px-4 font-mono text-slate-300 text-xs">${m.fecha_formateada || m.fecha_hora || '--'}</td>
                        <td class="py-3 px-4">
                            <div class="font-bold text-white text-xs">${m.nombre_insumo}</div>
                            <div class="font-mono text-[11px] text-slate-500">${m.codigo_sku || ''}</div>
                        </td>
                        <td class="py-3 px-4">${badge}</td>
                        <td class="py-3 px-4 font-mono font-bold text-white text-xs">${m.cantidad} ${m.unidad_medida}</td>
                        <td class="py-3 px-4 text-slate-300 text-xs">${m.nombre_usuario || 'Sistema'}</td>
                        <td class="py-3 px-4 text-slate-400 text-xs max-w-sm truncate" title="${m.motivo}">${m.motivo || '--'}</td>
                    </tr>
                `;
            });
            tbody.innerHTML = html;
        }
    } catch (e) {
        tbody.innerHTML = `<tr><td colspan="6" class="py-8 text-center text-rose-400">Error cargando movimientos de inventario.</td></tr>`;
    }
}

async function resolverAlertaDesdeAuditoria(id) {
    await resolverAlerta(id);
    cargarAuditoriaResumen();
    cargarAuditoriaAlertas();
}

function aplicarFiltrosAuditoria() {
    cargarAuditoriaActual();
}

function limpiarFiltrosAuditoria() {
    const fDesde = document.getElementById('aud-filtro-desde');
    const fHasta = document.getElementById('aud-filtro-hasta');
    const fTipo = document.getElementById('aud-filtro-tipo');
    const fQ = document.getElementById('aud-filtro-q');
    if (fDesde) fDesde.value = '';
    if (fHasta) fHasta.value = '';
    if (fTipo) fTipo.value = '';
    if (fQ) fQ.value = '';
    cargarAuditoriaActual();
}

function _construirParamsReporte(soloHoy) {
    const params = new URLSearchParams();
    if (!soloHoy) {
        const desde = document.getElementById('aud-filtro-desde')?.value;
        const hasta = document.getElementById('aud-filtro-hasta')?.value;
        const tipo = document.getElementById('aud-filtro-tipo')?.value;
        const q = document.getElementById('aud-filtro-q')?.value?.trim();
        if (desde) params.append("fecha_inicio", desde);
        if (hasta) params.append("fecha_fin", hasta);
        if (tipo && AppState.auditoriaSubTab === 'accesos') params.append("tipo_evento", tipo);
        if (q) params.append("q", q);
    }
    return params.toString();
}

function abrirReporteAccesosImpresion(soloHoy = false) {
    const qs = _construirParamsReporte(soloHoy);
    const url = qs ? `/api/auditoria/reporte_accesos_impresion?${qs}` : `/api/auditoria/reporte_accesos_impresion`;
    window.open(url, '_blank');
}

function descargarReporteAccesosCsv() {
    const qs = _construirParamsReporte(false);
    const url = qs ? `/api/auditoria/reporte_accesos_csv?${qs}` : `/api/auditoria/reporte_accesos_csv`;
    window.open(url, '_blank');
}


