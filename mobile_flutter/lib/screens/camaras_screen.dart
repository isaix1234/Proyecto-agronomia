import 'dart:async';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;
import '../models/camara.dart';
import '../services/api_service.dart';
import '../theme/app_theme.dart';
import '../widgets/glass_card.dart';
import '../widgets/ptz_controller.dart';
import 'aruco_config_screen.dart';

/// Pantalla de Visualización de Cámaras IP Tapo C200 y Control PTZ en Tiempo Real
/// Totalmente responsive: En tablet/pantallas anchas usa diseño Split-View (video dominante 70% + panel 30%),
/// y en móviles el video es el protagonista en 16:9 con controles PTZ compactos, horizontales y colapsables.
class CamarasScreen extends StatefulWidget {
  const CamarasScreen({super.key});

  @override
  State<CamarasScreen> createState() => _CamarasScreenState();
}

class _CamarasScreenState extends State<CamarasScreen> {
  final ApiService _api = ApiService();
  List<Camara> _camaras = [];
  Camara? _camaraSeleccionada;
  bool _isLoading = true;
  bool _isPtzBusy = false;
  bool _isScanningNet = false;
  bool _mostrarControlesPtz = true;
  bool _mostrarOverlayHud = true;

  // Motor de Streaming de Alta Frecuencia (0.1s)
  bool _isStreaming = true;
  bool _streamLoopActive = false;
  int _streamEpoch = 0;
  int _intervaloMs = 100; // 0.1s por defecto (10 FPS)
  Uint8List? _currentFrameBytes;
  double _fpsMedido = 10.0;
  int _framesContados = 0;
  DateTime _ultimoCalculoFps = DateTime.now();
  bool _errorConexion = false;

  @override
  void initState() {
    super.initState();
    _cargarCamaras();
  }

  @override
  void dispose() {
    _isStreaming = false;
    super.dispose();
  }

  Future<void> _cargarCamaras({int? preservarId}) async {
    setState(() => _isLoading = true);
    final int? targetId = preservarId ?? _camaraSeleccionada?.id;
    final lista = await _api.fetchCamaras();
    if (mounted) {
      setState(() {
        _camaras = lista;
        if (_camaras.isNotEmpty) {
          if (targetId != null) {
            _camaraSeleccionada = _camaras.firstWhere(
              (c) => c.id == targetId,
              orElse: () => _camaras.first,
            );
          } else {
            _camaraSeleccionada = _camaras.firstWhere(
              (c) => c.activa && c.isConnected,
              orElse: () => _camaras.firstWhere(
                (c) => c.activa,
                orElse: () => _camaras.first,
              ),
            );
          }
        }
        _isLoading = false;
      });
      if (_isStreaming && !_streamLoopActive) {
        _iniciarBucleStreaming();
      }
    }
  }

  /// Bucle continuo de adquisición de fotogramas a alta frecuencia (0.1s)
  void _iniciarBucleStreaming() async {
    if (_streamLoopActive) return;
    _streamLoopActive = true;
    _isStreaming = true;

    try {
      while (_isStreaming && mounted) {
        final cam = _camaraSeleccionada;
        if (cam == null) {
          await Future.delayed(const Duration(milliseconds: 200));
          continue;
        }

        final camId = cam.id;
        final epochAtStart = _streamEpoch;
        final stopwatch = Stopwatch()..start();
        try {
          final url = Uri.parse('${_api.baseUrl}/api/camaras/$camId/snapshot?t=${DateTime.now().millisecondsSinceEpoch}');

          final response = await http.get(url).timeout(const Duration(milliseconds: 3500));

          if (!mounted || !_isStreaming || _camaraSeleccionada?.id != camId || _streamEpoch != epochAtStart) {
            continue;
          }

          if (response.statusCode == 200) {
            setState(() {
              _currentFrameBytes = response.bodyBytes;
              _errorConexion = false;
              _framesContados++;
            });

            final ahora = DateTime.now();
            final diffSec = ahora.difference(_ultimoCalculoFps).inMilliseconds / 1000.0;
            if (diffSec >= 1.0) {
              setState(() {
                _fpsMedido = _framesContados / diffSec;
                _framesContados = 0;
                _ultimoCalculoFps = ahora;
              });
            }
          } else {
            setState(() => _errorConexion = true);
          }
        } catch (e) {
          if (mounted && _isStreaming && _camaraSeleccionada?.id == camId && _streamEpoch == epochAtStart) {
            setState(() => _errorConexion = true);
          }
        }

        stopwatch.stop();
        final elapsed = stopwatch.elapsedMilliseconds;
        final sleepTime = (_intervaloMs - elapsed).clamp(10, _intervaloMs);
        await Future.delayed(Duration(milliseconds: sleepTime));
      }
    } finally {
      _streamLoopActive = false;
    }
  }

  void _cambiarIntervalo(int nuevoIntervaloMs) {
    setState(() {
      _intervaloMs = nuevoIntervaloMs;
    });
  }

  void _toggleStreaming() {
    setState(() {
      _isStreaming = !_isStreaming;
      if (!_isStreaming) {
        _streamEpoch++;
      } else {
        _errorConexion = false;
      }
    });
    if (_isStreaming && !_streamLoopActive) {
      _iniciarBucleStreaming();
    }
  }

  Future<void> _ejecutarAccionPTZ(String accion) async {
    if (_camaraSeleccionada == null) return;
    setState(() => _isPtzBusy = true);

    final ok = await _api.controlPTZ(_camaraSeleccionada!.id, accion);
    if (mounted) {
      setState(() => _isPtzBusy = false);
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            ok ? 'Comando PTZ "$accion" ejecutado' : 'No se pudo conectar con el motor PTZ',
            style: const TextStyle(fontSize: 12),
          ),
          backgroundColor: ok ? AppTheme.surfaceElevated : AppTheme.dangerRed,
          duration: const Duration(milliseconds: 800),
        ),
      );
    }
  }

  Future<void> _ejecutarAutoCentrado() async {
    if (_camaraSeleccionada == null) return;
    setState(() => _isPtzBusy = true);

    ScaffoldMessenger.of(context).showSnackBar(
      const SnackBar(
        content: Text('Iniciando auto-centrado facial activo...'),
        backgroundColor: AppTheme.agroPrimaryDark,
        duration: Duration(seconds: 1),
      ),
    );

    final ok = await _api.autoCentrarPTZ(_camaraSeleccionada!.id);
    if (mounted) {
      setState(() => _isPtzBusy = false);
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            ok ? 'Rostro encuadrado y centrado correctamente' : 'No se detectó rostro en el campo de visión',
            style: const TextStyle(fontSize: 12),
          ),
          backgroundColor: ok ? AppTheme.successGreen : AppTheme.warningAmber,
          duration: const Duration(seconds: 2),
        ),
      );
    }
  }

  Future<void> _ejecutarAutoEscaneoRed() async {
    setState(() => _isScanningNet = true);
    final scaffold = ScaffoldMessenger.of(context);
    scaffold.showSnackBar(
      const SnackBar(
        content: Text('Escaneando subred local (WS-Discovery + TCP 554/2020)...'),
        duration: Duration(seconds: 2),
      ),
    );
    final res = await _api.autoSincronizarCamaras();
    if (mounted) {
      setState(() => _isScanningNet = false);
      scaffold.showSnackBar(
        SnackBar(
          content: Text(res['message'] ?? 'Escaneo completado'),
          backgroundColor: res['success'] ? AppTheme.agroPrimaryDark : AppTheme.warningAmber,
        ),
      );
      _cargarCamaras();
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_isLoading) {
      return const Center(child: CircularProgressIndicator(color: AppTheme.agroPrimary));
    }

    return LayoutBuilder(
      builder: (context, constraints) {
        final bool isTablet = constraints.maxWidth >= 768;

        if (isTablet) {
          return _buildTabletSplitLayout(constraints);
        } else {
          return _buildMobileLayout(constraints);
        }
      },
    );
  }

  // =========================================================================
  // 1. LAYOUT RESPONSIVE PARA TABLETS / PANTALLAS ANCHAS (Split View)
  // =========================================================================
  Widget _buildTabletSplitLayout(BoxConstraints constraints) {
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // COLUMNA IZQUIERDA: Visor de Video Principal (Dominante ~68% ancho)
          Expanded(
            flex: 7,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                _buildVideoHeroCard(isWide: true),
                const SizedBox(height: 10),
                _buildBarraControlesRapidos(),
              ],
            ),
          ),
          const SizedBox(width: 16),

          // COLUMNA DERECHA: Selector, Velocidad y Controles PTZ Compactos (~32% ancho)
          Expanded(
            flex: 3,
            child: SingleChildScrollView(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  _buildSelectorCamarasCard(),
                  const SizedBox(height: 12),
                  _buildSelectorTasaRefrescoCard(),
                  const SizedBox(height: 12),
                  _buildPanelPtzCompacto(isWide: true),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }

  // =========================================================================
  // 2. LAYOUT RESPONSIVE PARA TELÉFONOS MÓVILES (Vertical con Video Hero)
  // =========================================================================
  Widget _buildMobileLayout(BoxConstraints constraints) {
    return SingleChildScrollView(
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Selector horizontal de cámaras
          _buildSelectorCamarasChipsHorizontal(),
          const SizedBox(height: 8),

          // Tasa de refresco horizontal
          _buildSelectorTasaRefrescoHorizontal(),
          const SizedBox(height: 10),

          // Visor de Video Principal en 16:9
          _buildVideoHeroCard(isWide: false),
          const SizedBox(height: 10),

          // Barra de controles rápidos bajo el video
          _buildBarraControlesRapidos(),
          const SizedBox(height: 12),

          // Panel PTZ Colapsable y Compacto
          _buildPanelPtzCompacto(isWide: false),
        ],
      ),
    );
  }

  // =========================================================================
  // VISOR DE VIDEO HERO (Protagonista de la pantalla)
  // =========================================================================
  Widget _buildVideoHeroCard({required bool isWide}) {
    return GlassCard(
      padding: EdgeInsets.zero,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          AspectRatio(
            aspectRatio: 16 / 9,
            child: Stack(
              fit: StackFit.expand,
              children: [
                // 1. Imagen / Fotograma continuo
                Container(
                  color: const Color(0xFF030712),
                  child: ClipRRect(
                    borderRadius: const BorderRadius.vertical(top: Radius.circular(16)),
                    child: _currentFrameBytes != null
                        ? Image.memory(
                            _currentFrameBytes!,
                            gaplessPlayback: true,
                            fit: BoxFit.cover,
                          )
                        : Center(
                            child: Column(
                              mainAxisAlignment: MainAxisAlignment.center,
                              children: [
                                if (_errorConexion) ...[
                                  const Icon(Icons.videocam_off_outlined, color: Colors.white38, size: 44),
                                  const SizedBox(height: 8),
                                  Text(
                                    'Conectando al flujo...\n(${_camaraSeleccionada?.ipCamara ?? "192.168.1.101"})',
                                    textAlign: TextAlign.center,
                                    style: const TextStyle(fontSize: 12, color: Colors.white54),
                                  ),
                                ] else ...[
                                  const CircularProgressIndicator(color: AppTheme.agroPrimary),
                                  const SizedBox(height: 10),
                                  const Text(
                                    'Sincronizando flujo en vivo (0.1s)...',
                                    style: TextStyle(fontSize: 12, color: Colors.white70),
                                  ),
                                ],
                              ],
                            ),
                          ),
                  ),
                ),

                // 2. Overlay Táctil de Navegación Rápida HUD (Mini flechas transparentes en bordes)
                if (_mostrarOverlayHud && _isStreaming && !_isPtzBusy) ...[
                  // Flecha Arriba
                  Positioned(
                    top: 8,
                    left: 0,
                    right: 0,
                    child: Center(
                      child: _buildMiniHudArrow(
                        icon: Icons.keyboard_arrow_up_rounded,
                        action: 'up',
                        tooltip: 'Mover Arriba',
                      ),
                    ),
                  ),
                  // Flecha Abajo
                  Positioned(
                    bottom: 8,
                    left: 0,
                    right: 0,
                    child: Center(
                      child: _buildMiniHudArrow(
                        icon: Icons.keyboard_arrow_down_rounded,
                        action: 'down',
                        tooltip: 'Mover Abajo',
                      ),
                    ),
                  ),
                  // Flecha Izquierda
                  Positioned(
                    left: 8,
                    top: 0,
                    bottom: 0,
                    child: Center(
                      child: _buildMiniHudArrow(
                        icon: Icons.keyboard_arrow_left_rounded,
                        action: 'left',
                        tooltip: 'Girar Izquierda',
                      ),
                    ),
                  ),
                  // Flecha Derecha
                  Positioned(
                    right: 8,
                    top: 0,
                    bottom: 0,
                    child: Center(
                      child: _buildMiniHudArrow(
                        icon: Icons.keyboard_arrow_right_rounded,
                        action: 'right',
                        tooltip: 'Girar Derecha',
                      ),
                    ),
                  ),
                ],

                // 3. Badges superiores sobre el video
                Positioned(
                  top: 10,
                  left: 10,
                  child: Container(
                    padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                    decoration: BoxDecoration(
                      color: Colors.black.withValues(alpha: 0.75),
                      borderRadius: BorderRadius.circular(8),
                      border: Border.all(
                        color: _isStreaming ? AppTheme.agroPrimary : Colors.white38,
                      ),
                    ),
                    child: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Container(
                          width: 7,
                          height: 7,
                          decoration: BoxDecoration(
                            color: _isStreaming ? AppTheme.dangerRed : Colors.grey,
                            shape: BoxShape.circle,
                          ),
                        ),
                        const SizedBox(width: 6),
                        Text(
                          _isStreaming
                              ? 'EN VIVO • ${_fpsMedido.toStringAsFixed(1)} FPS (${_intervaloMs / 1000}s)'
                              : 'PAUSADO',
                          style: AppTheme.monoStyle(fontSize: 10, color: Colors.white, fontWeight: FontWeight.bold),
                        ),
                      ],
                    ),
                  ),
                ),

                // 4. Botones superiores derechos (HUD toggle, Pausa/Play)
                Positioned(
                  top: 6,
                  right: 6,
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      // Toggle de flechas HUD superpuestas
                      IconButton(
                        onPressed: () => setState(() => _mostrarOverlayHud = !_mostrarOverlayHud),
                        icon: Icon(
                          _mostrarOverlayHud ? Icons.touch_app_rounded : Icons.do_not_touch_rounded,
                          color: _mostrarOverlayHud ? AppTheme.agroPrimary : Colors.white38,
                          size: 20,
                        ),
                        tooltip: _mostrarOverlayHud ? 'Ocultar flechas táctiles HUD' : 'Mostrar flechas táctiles HUD',
                      ),
                      IconButton(
                        onPressed: _toggleStreaming,
                        icon: Icon(
                          _isStreaming ? Icons.pause_circle_filled_rounded : Icons.play_circle_fill_rounded,
                          color: _isStreaming ? AppTheme.agroPrimary : Colors.white70,
                          size: 28,
                        ),
                        tooltip: _isStreaming ? 'Pausar transmisión' : 'Reanudar transmisión',
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),

          // Metadatos y Zona de la cámara
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
            child: Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        _camaraSeleccionada?.nombre ?? 'Cámara IP',
                        style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14),
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                      ),
                      const SizedBox(height: 2),
                      Text(
                        'Zona: ${_camaraSeleccionada?.ubicacionZona ?? "Verde"} • RTSP Tapo C200 (${_camaraSeleccionada?.ipCamara ?? "192.168.1.101"})',
                        style: const TextStyle(fontSize: 11, color: Color(0xFF94A3B8)),
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                      ),
                    ],
                  ),
                ),
                const SizedBox(width: 8),
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                  decoration: BoxDecoration(
                    color: AppTheme.agroPrimaryDark.withValues(alpha: 0.4),
                    borderRadius: BorderRadius.circular(6),
                    border: Border.all(color: AppTheme.agroPrimary.withValues(alpha: 0.5)),
                  ),
                  child: Text(
                    _camaraSeleccionada?.funcion ?? 'ACTIVA',
                    style: AppTheme.monoStyle(fontSize: 10, color: AppTheme.agroPrimaryLight, fontWeight: FontWeight.w700),
                  ),
                ),
                if (_camaraSeleccionada != null) ...[
                  const SizedBox(width: 6),
                  IconButton(
                    onPressed: () => _mostrarModalEditarCamara(_camaraSeleccionada!),
                    icon: const Icon(Icons.edit_rounded, size: 18, color: AppTheme.agroCyan),
                    tooltip: 'Editar datos y credenciales de la cámara',
                    constraints: const BoxConstraints(),
                    padding: const EdgeInsets.all(6),
                  ),
                ],
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildMiniHudArrow({required IconData icon, required String action, required String tooltip}) {
    return Material(
      color: Colors.transparent,
      child: InkWell(
        onTap: () => _ejecutarAccionPTZ(action),
        borderRadius: BorderRadius.circular(20),
        child: Container(
          width: 38,
          height: 38,
          decoration: BoxDecoration(
            color: Colors.black.withValues(alpha: 0.45),
            shape: BoxShape.circle,
            border: Border.all(color: Colors.white.withValues(alpha: 0.25)),
          ),
          child: Icon(icon, color: Colors.white.withValues(alpha: 0.85), size: 24),
        ),
      ),
    );
  }

  // =========================================================================
  // BARRA DE ACCIONES RÁPIDAS
  // =========================================================================
  Widget _buildBarraControlesRapidos() {
    return Row(
      children: [
        Expanded(
          child: OutlinedButton.icon(
            onPressed: _isPtzBusy ? null : _ejecutarAutoCentrado,
            icon: const Icon(Icons.center_focus_strong_rounded, size: 16),
            label: const Text('Auto-Centrar Rostro', style: TextStyle(fontSize: 11, fontWeight: FontWeight.w600)),
            style: OutlinedButton.styleFrom(
              foregroundColor: AppTheme.agroPrimary,
              side: const BorderSide(color: AppTheme.agroPrimary),
              padding: const EdgeInsets.symmetric(vertical: 10),
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
            ),
          ),
        ),
        const SizedBox(width: 8),
        IconButton.filledTonal(
          onPressed: _isPtzBusy ? null : () => _ejecutarAccionPTZ('reset'),
          icon: const Icon(Icons.home_rounded, size: 18),
          tooltip: 'Posición Inicial (Reset)',
          style: IconButton.styleFrom(
            backgroundColor: AppTheme.surfaceElevated,
            foregroundColor: Colors.white,
          ),
        ),
        const SizedBox(width: 8),
        IconButton.filledTonal(
          onPressed: _camaraSeleccionada == null
              ? null
              : () => _mostrarModalEditarCamara(_camaraSeleccionada!),
          icon: const Icon(Icons.settings_ethernet_rounded, size: 18, color: AppTheme.agroCyan),
          tooltip: 'Editar cámara (IP, usuario, contraseña)',
          style: IconButton.styleFrom(
            backgroundColor: AppTheme.surfaceElevated,
          ),
        ),
        const SizedBox(width: 8),
        IconButton.filledTonal(
          onPressed: () {
            Navigator.push(
              context,
              MaterialPageRoute(builder: (_) => const ArucoConfigScreen()),
            );
          },
          icon: const Icon(Icons.qr_code_2_rounded, size: 18, color: AppTheme.agroPrimary),
          tooltip: 'Configurar códigos, color y tamaño de zonas ArUco',
          style: IconButton.styleFrom(
            backgroundColor: AppTheme.surfaceElevated,
          ),
        ),
        const SizedBox(width: 8),
        IconButton.filledTonal(
          onPressed: () => setState(() => _mostrarControlesPtz = !_mostrarControlesPtz),
          icon: Icon(
            _mostrarControlesPtz ? Icons.gamepad_rounded : Icons.gamepad_outlined,
            size: 18,
            color: _mostrarControlesPtz ? AppTheme.agroPrimary : Colors.white70,
          ),
          tooltip: _mostrarControlesPtz ? 'Ocultar panel PTZ' : 'Mostrar panel PTZ',
          style: IconButton.styleFrom(
            backgroundColor: AppTheme.surfaceElevated,
          ),
        ),
      ],
    );
  }

  // =========================================================================
  // PANEL PTZ COMPACTO Y ERGONÓMICO (No invade la pantalla)
  // =========================================================================
  Widget _buildPanelPtzCompacto({required bool isWide}) {
    if (!_mostrarControlesPtz) {
      return const SizedBox.shrink();
    }

    return GlassCard(
      padding: const EdgeInsets.all(12),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              const Row(
                children: [
                  Icon(Icons.gamepad_rounded, color: AppTheme.agroPrimary, size: 18),
                  SizedBox(width: 8),
                  Text(
                    'CONTROL PTZ ONVIF',
                    style: TextStyle(
                      fontSize: 11,
                      fontWeight: FontWeight.w700,
                      letterSpacing: 0.8,
                    ),
                  ),
                ],
              ),
              if (_isPtzBusy)
                const SizedBox(
                  width: 14,
                  height: 14,
                  child: CircularProgressIndicator(strokeWidth: 2, color: AppTheme.agroPrimary),
                ),
            ],
          ),
          const SizedBox(height: 10),

          // En móviles organizamos el D-Pad al lado de los botones de acción para ahorrar 50% de altura
          if (!isWide)
            Row(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                // D-Pad compacto
                PtzControllerPad(
                  isBusy: _isPtzBusy,
                  buttonSize: 36,
                  spacing: 4,
                  onAction: _ejecutarAccionPTZ,
                  onAutoCentrar: _ejecutarAutoCentrado,
                ),
                const SizedBox(width: 20),

                // Columna de acciones y presets rápidos
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      ElevatedButton.icon(
                        onPressed: _isPtzBusy ? null : _ejecutarAutoCentrado,
                        icon: const Icon(Icons.filter_center_focus_rounded, size: 16),
                        label: const Text('Centrado Facial', style: TextStyle(fontSize: 11)),
                        style: ElevatedButton.styleFrom(
                          backgroundColor: AppTheme.agroPrimary,
                          foregroundColor: Colors.white,
                          padding: const EdgeInsets.symmetric(vertical: 10),
                          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                        ),
                      ),
                      const SizedBox(height: 8),
                      OutlinedButton.icon(
                        onPressed: _isPtzBusy ? null : () => _ejecutarAccionPTZ('reset'),
                        icon: const Icon(Icons.restart_alt_rounded, size: 16),
                        label: const Text('Reset Inicial', style: TextStyle(fontSize: 11)),
                        style: OutlinedButton.styleFrom(
                          foregroundColor: Colors.white70,
                          side: const BorderSide(color: AppTheme.borderSubtle),
                          padding: const EdgeInsets.symmetric(vertical: 8),
                          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                        ),
                      ),
                    ],
                  ),
                ),
              ],
            )
          else
            // En tablets/desktop el panel lateral tiene espacio vertical
            Column(
              children: [
                Center(
                  child: PtzControllerPad(
                    isBusy: _isPtzBusy,
                    buttonSize: 38,
                    spacing: 5,
                    onAction: _ejecutarAccionPTZ,
                    onAutoCentrar: _ejecutarAutoCentrado,
                  ),
                ),
                const SizedBox(height: 12),
                SizedBox(
                  width: double.infinity,
                  child: ElevatedButton.icon(
                    onPressed: _isPtzBusy ? null : _ejecutarAutoCentrado,
                    icon: const Icon(Icons.center_focus_strong_rounded, size: 16),
                    label: const Text('Auto-Centrar Rostro', style: TextStyle(fontSize: 12)),
                    style: ElevatedButton.styleFrom(
                      backgroundColor: AppTheme.agroPrimary,
                      foregroundColor: Colors.white,
                      padding: const EdgeInsets.symmetric(vertical: 10),
                      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                    ),
                  ),
                ),
              ],
            ),
        ],
      ),
    );
  }

  // =========================================================================
  // SELECTORES DE CÁMARAS Y TASAS (Para versión Tablet Split-View)
  // =========================================================================
  Widget _buildSelectorCamarasCard() {
    return GlassCard(
      padding: const EdgeInsets.all(12),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              const Text(
                'CÁMARAS DEL LABORATORIO',
                style: TextStyle(fontSize: 11, fontWeight: FontWeight.w700, color: Color(0xFF94A3B8), letterSpacing: 0.8),
              ),
              IconButton(
                icon: _isScanningNet
                    ? const SizedBox(width: 14, height: 14, child: CircularProgressIndicator(strokeWidth: 2, color: AppTheme.agroPrimary))
                    : const Icon(Icons.wifi_find_rounded, size: 18, color: AppTheme.agroPrimary),
                tooltip: 'Auto-Escanear Red',
                onPressed: _isScanningNet ? null : _ejecutarAutoEscaneoRed,
                constraints: const BoxConstraints(),
                padding: EdgeInsets.zero,
              ),
            ],
          ),
          const SizedBox(height: 8),
          ..._camaras.map((cam) {
            final isSelected = cam.id == _camaraSeleccionada?.id;
            return Container(
              margin: const EdgeInsets.only(bottom: 6),
              decoration: BoxDecoration(
                color: isSelected ? AppTheme.agroPrimary.withValues(alpha: 0.2) : AppTheme.surfaceElevated,
                borderRadius: BorderRadius.circular(8),
                border: Border.all(
                  color: isSelected ? AppTheme.agroPrimary : AppTheme.borderSubtle,
                ),
              ),
              child: ListTile(
                dense: true,
                contentPadding: const EdgeInsets.symmetric(horizontal: 10, vertical: 0),
                leading: Icon(
                  cam.esAcceso ? Icons.face_rounded : Icons.crop_free_rounded,
                  color: isSelected ? AppTheme.agroPrimary : Colors.white60,
                  size: 20,
                ),
                title: Text(
                  cam.nombre,
                  style: TextStyle(
                    fontSize: 12,
                    fontWeight: isSelected ? FontWeight.w700 : FontWeight.w500,
                    color: isSelected ? Colors.white : const Color(0xFFCBD5E1),
                  ),
                ),
                subtitle: Text(
                  '${cam.ipCamara} • ${cam.ubicacionZona}',
                  style: const TextStyle(fontSize: 10, color: Color(0xFF64748B)),
                ),
                trailing: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    IconButton(
                      icon: const Icon(Icons.edit_rounded, size: 16, color: AppTheme.agroCyan),
                      tooltip: 'Editar cámara',
                      constraints: const BoxConstraints(),
                      padding: const EdgeInsets.all(4),
                      onPressed: () => _mostrarModalEditarCamara(cam),
                    ),
                    if (isSelected)
                      const Icon(Icons.check_circle_rounded, color: AppTheme.agroPrimary, size: 16),
                  ],
                ),
                onTap: () {
                  setState(() {
                    _camaraSeleccionada = cam;
                    _currentFrameBytes = null;
                    _errorConexion = false;
                    _streamEpoch++;
                  });
                  if (_isStreaming && !_streamLoopActive) {
                    _iniciarBucleStreaming();
                  }
                },
              ),
            );
          }),
        ],
      ),
    );
  }

  Widget _buildSelectorTasaRefrescoCard() {
    return GlassCard(
      padding: const EdgeInsets.all(12),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text(
            'TASA DE TRANSMISIÓN',
            style: TextStyle(fontSize: 11, fontWeight: FontWeight.w700, color: Color(0xFF94A3B8), letterSpacing: 0.8),
          ),
          const SizedBox(height: 8),
          Wrap(
            spacing: 6,
            runSpacing: 6,
            children: [
              _buildSpeedChip(label: '⚡ 0.1s (10 FPS)', ms: 100),
              _buildSpeedChip(label: '🚀 0.033s (30 FPS)', ms: 33),
              _buildSpeedChip(label: '⚡⚡ 0.01s (Ultra)', ms: 10),
              _buildSpeedChip(label: '🔋 0.5s', ms: 500),
            ],
          ),
        ],
      ),
    );
  }

  // =========================================================================
  // SELECTORES DE CÁMARAS Y TASAS (Para versión Mobile)
  // =========================================================================
  Widget _buildSelectorCamarasChipsHorizontal() {
    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      child: Row(
        children: [
          Padding(
            padding: const EdgeInsets.only(right: 8),
            child: ActionChip(
              avatar: _isScanningNet
                  ? const SizedBox(
                      width: 14,
                      height: 14,
                      child: CircularProgressIndicator(strokeWidth: 2, color: AppTheme.agroPrimary),
                    )
                  : const Icon(Icons.wifi_find_rounded, size: 16, color: AppTheme.agroPrimary),
              label: const Text('Auto-Escanear Red', style: TextStyle(fontSize: 11, fontWeight: FontWeight.w600)),
              backgroundColor: AppTheme.surfaceElevated,
              side: const BorderSide(color: AppTheme.agroPrimary),
              onPressed: _isScanningNet ? null : _ejecutarAutoEscaneoRed,
            ),
          ),
          ..._camaras.map((cam) {
            final isSelected = cam.id == _camaraSeleccionada?.id;
            return Padding(
              padding: const EdgeInsets.only(right: 8),
              child: ChoiceChip(
                label: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Icon(
                      cam.esAcceso ? Icons.face_rounded : Icons.crop_free_rounded,
                      size: 15,
                      color: isSelected ? Colors.white : AppTheme.agroPrimary,
                    ),
                    const SizedBox(width: 6),
                    Text(
                      cam.nombre,
                      style: TextStyle(
                        fontSize: 11,
                        fontWeight: isSelected ? FontWeight.w700 : FontWeight.w500,
                        color: isSelected ? Colors.white : const Color(0xFFCBD5E1),
                      ),
                    ),
                  ],
                ),
                selected: isSelected,
                selectedColor: AppTheme.agroPrimary,
                backgroundColor: AppTheme.surfaceElevated,
                onSelected: (val) {
                  if (val) {
                    setState(() {
                      _camaraSeleccionada = cam;
                      _currentFrameBytes = null;
                      _errorConexion = false;
                      _streamEpoch++;
                    });
                    if (_isStreaming && !_streamLoopActive) {
                      _iniciarBucleStreaming();
                    }
                  }
                },
              ),
            );
          }),
        ],
      ),
    );
  }

  Widget _buildSelectorTasaRefrescoHorizontal() {
    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      child: Row(
        children: [
          const Text(
            'TASA:',
            style: TextStyle(fontSize: 10, fontWeight: FontWeight.w700, color: Color(0xFF64748B)),
          ),
          const SizedBox(width: 8),
          _buildSpeedChip(label: '⚡ 0.1s (10 FPS)', ms: 100),
          const SizedBox(width: 6),
          _buildSpeedChip(label: '🚀 0.033s (30 FPS)', ms: 33),
          const SizedBox(width: 6),
          _buildSpeedChip(label: '⚡⚡ 0.01s (Ultra)', ms: 10),
          const SizedBox(width: 6),
          _buildSpeedChip(label: '🔋 0.5s', ms: 500),
        ],
      ),
    );
  }

  Widget _buildSpeedChip({required String label, required int ms}) {
    final isSelected = _intervaloMs == ms;
    return GestureDetector(
      onTap: () => _cambiarIntervalo(ms),
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
        decoration: BoxDecoration(
          color: isSelected ? AppTheme.agroPrimary : AppTheme.surfaceElevated,
          borderRadius: BorderRadius.circular(6),
          border: Border.all(
            color: isSelected ? AppTheme.agroPrimaryLight : AppTheme.borderSubtle,
          ),
        ),
        child: Text(
          label,
          style: TextStyle(
            fontSize: 10,
            fontWeight: isSelected ? FontWeight.w700 : FontWeight.w500,
            color: isSelected ? Colors.white : const Color(0xFF94A3B8),
          ),
        ),
      ),
    );
  }

  Future<void> _mostrarModalEditarCamara(Camara cam) async {
    final nombreCtrl = TextEditingController(text: cam.nombre);
    final ipCtrl = TextEditingController(text: cam.ipCamara);
    final puertoCtrl = TextEditingController(text: '${cam.puerto}');
    final usuarioCtrl = TextEditingController(text: cam.usuarioRtsp);
    final passCtrl = TextEditingController();
    String streamSel = cam.tipoStream;
    String funcionSel = cam.funcion;
    String zonaSel = cam.ubicacionZona;
    bool verPass = false;
    bool guardando = false;

    await showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: const Color(0xFF0F172A),
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
      ),
      builder: (ctx) => StatefulBuilder(
        builder: (context, setModalState) => Padding(
          padding: EdgeInsets.only(
            left: 20,
            right: 20,
            top: 16,
            bottom: MediaQuery.of(context).viewInsets.bottom + 24,
          ),
          child: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Center(
                  child: Container(
                    width: 40,
                    height: 4,
                    decoration: BoxDecoration(
                      color: const Color(0xFF334155),
                      borderRadius: BorderRadius.circular(2),
                    ),
                  ),
                ),
                const SizedBox(height: 14),
                Row(
                  children: [
                    const Icon(Icons.videocam_rounded, color: AppTheme.agroCyan),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        'Editar Cámara #${cam.id}',
                        style: const TextStyle(
                          fontSize: 17,
                          fontWeight: FontWeight.bold,
                          color: Colors.white,
                        ),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 14),
                _campoCamara(nombreCtrl, 'Nombre del dispositivo', Icons.label_outline),
                const SizedBox(height: 10),
                Row(
                  children: [
                    Expanded(
                      flex: 3,
                      child: _campoCamara(ipCtrl, 'Dirección IP', Icons.lan_outlined,
                          keyboardType: TextInputType.text),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      flex: 1,
                      child: _campoCamara(puertoCtrl, 'Puerto', Icons.numbers,
                          keyboardType: TextInputType.number),
                    ),
                  ],
                ),
                const SizedBox(height: 10),
                _campoCamara(usuarioCtrl, 'Usuario RTSP (ej. laboratorio)', Icons.person_outline),
                const SizedBox(height: 10),
                TextField(
                  controller: passCtrl,
                  obscureText: !verPass,
                  style: const TextStyle(color: Colors.white, fontSize: 13),
                  decoration: InputDecoration(
                    labelText: 'Contraseña RTSP (opcional si no cambia)',
                    labelStyle: const TextStyle(color: Color(0xFF94A3B8), fontSize: 12),
                    hintText: 'Dejar vacío para conservar actual',
                    hintStyle: const TextStyle(color: Color(0xFF475569), fontSize: 12),
                    prefixIcon: const Icon(Icons.lock_outline, size: 18, color: Color(0xFF94A3B8)),
                    suffixIcon: IconButton(
                      icon: Icon(
                        verPass ? Icons.visibility_off : Icons.visibility,
                        size: 18,
                        color: const Color(0xFF94A3B8),
                      ),
                      onPressed: () => setModalState(() => verPass = !verPass),
                    ),
                    filled: true,
                    fillColor: const Color(0xFF020617),
                    border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
                  ),
                ),
                const SizedBox(height: 10),
                DropdownButtonFormField<String>(
                  value: ['ACCESO_PUERTA', 'SUPERVISION_LABORATORIO'].contains(funcionSel)
                      ? funcionSel
                      : 'ACCESO_PUERTA',
                  dropdownColor: const Color(0xFF0F172A),
                  style: const TextStyle(color: Colors.white, fontSize: 13),
                  decoration: InputDecoration(
                    labelText: 'Clasificación',
                    labelStyle: const TextStyle(color: Color(0xFF94A3B8), fontSize: 12),
                    filled: true,
                    fillColor: const Color(0xFF020617),
                    border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
                  ),
                  items: const [
                    DropdownMenuItem(value: 'ACCESO_PUERTA', child: Text('Acceso (Biometría Facial)')),
                    DropdownMenuItem(value: 'SUPERVISION_LABORATORIO', child: Text('Supervisión (Mesas / ArUco)')),
                  ],
                  onChanged: (v) => setModalState(() => funcionSel = v ?? funcionSel),
                ),
                const SizedBox(height: 10),
                Row(
                  children: [
                    Expanded(
                      child: DropdownButtonFormField<String>(
                        value: ['stream1', 'stream2'].contains(streamSel) ? streamSel : 'stream2',
                        dropdownColor: const Color(0xFF0F172A),
                        style: const TextStyle(color: Colors.white, fontSize: 12),
                        decoration: InputDecoration(
                          labelText: 'Stream',
                          labelStyle: const TextStyle(color: Color(0xFF94A3B8), fontSize: 11),
                          filled: true,
                          fillColor: const Color(0xFF020617),
                          border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
                        ),
                        items: const [
                          DropdownMenuItem(value: 'stream2', child: Text('stream2 (Rápido)')),
                          DropdownMenuItem(value: 'stream1', child: Text('stream1 (HD)')),
                        ],
                        onChanged: (v) => setModalState(() => streamSel = v ?? streamSel),
                      ),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: DropdownButtonFormField<String>(
                        value: ['Verde_Teoria', 'Amarilla_Suelos', 'Roja_Microbiologia'].contains(zonaSel)
                            ? zonaSel
                            : 'Verde_Teoria',
                        dropdownColor: const Color(0xFF0F172A),
                        style: const TextStyle(color: Colors.white, fontSize: 12),
                        decoration: InputDecoration(
                          labelText: 'Zona',
                          labelStyle: const TextStyle(color: Color(0xFF94A3B8), fontSize: 11),
                          filled: true,
                          fillColor: const Color(0xFF020617),
                          border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
                        ),
                        items: const [
                          DropdownMenuItem(value: 'Verde_Teoria', child: Text('Verde (Teoría)')),
                          DropdownMenuItem(value: 'Amarilla_Suelos', child: Text('Amarilla (Suelos)')),
                          DropdownMenuItem(value: 'Roja_Microbiologia', child: Text('Roja (Micro)')),
                        ],
                        onChanged: (v) => setModalState(() => zonaSel = v ?? zonaSel),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 16),
                Row(
                  children: [
                    Expanded(
                      child: OutlinedButton(
                        onPressed: guardando ? null : () => Navigator.pop(context),
                        child: const Text('Cancelar'),
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: ElevatedButton.icon(
                        style: ElevatedButton.styleFrom(
                          backgroundColor: AppTheme.agroPrimary,
                          foregroundColor: const Color(0xFF020617),
                          padding: const EdgeInsets.symmetric(vertical: 12),
                        ),
                        onPressed: guardando
                            ? null
                            : () async {
                                final messenger = ScaffoldMessenger.of(this.context);
                                setModalState(() => guardando = true);
                                final res = await _api.actualizarCamara(
                                  cam.id,
                                  nombre: nombreCtrl.text,
                                  ipCamara: ipCtrl.text,
                                  puerto: int.tryParse(puertoCtrl.text) ?? 554,
                                  usuarioRtsp: usuarioCtrl.text,
                                  passwordRtsp: passCtrl.text,
                                  tipoStream: streamSel,
                                  funcion: funcionSel,
                                  ubicacionZona: zonaSel,
                                );
                                if (!context.mounted) return;
                                setModalState(() => guardando = false);
                                Navigator.pop(context);
                                messenger.showSnackBar(
                                  SnackBar(
                                    content: Text(res['message']?.toString() ?? 'Actualizado'),
                                    backgroundColor: res['success'] == true
                                        ? AppTheme.agroPrimaryDark
                                        : AppTheme.dangerRed,
                                  ),
                                );
                                if (res['success'] == true && mounted) {
                                  setState(() => _currentFrameBytes = null);
                                  await _cargarCamaras(preservarId: cam.id);
                                }
                              },
                        icon: guardando
                            ? const SizedBox(
                                width: 14,
                                height: 14,
                                child: CircularProgressIndicator(strokeWidth: 2),
                              )
                            : const Icon(Icons.save_rounded, size: 18),
                        label: const Text('Guardar', style: TextStyle(fontWeight: FontWeight.bold)),
                      ),
                    ),
                  ],
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  Widget _campoCamara(
    TextEditingController ctrl,
    String label,
    IconData icon, {
    TextInputType keyboardType = TextInputType.text,
  }) {
    return TextField(
      controller: ctrl,
      keyboardType: keyboardType,
      style: const TextStyle(color: Colors.white, fontSize: 13),
      decoration: InputDecoration(
        labelText: label,
        labelStyle: const TextStyle(color: Color(0xFF94A3B8), fontSize: 12),
        prefixIcon: Icon(icon, size: 18, color: const Color(0xFF94A3B8)),
        filled: true,
        fillColor: const Color(0xFF020617),
        border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
      ),
    );
  }
}
