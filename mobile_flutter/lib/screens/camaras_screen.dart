import 'dart:async';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;
import '../models/camara.dart';
import '../services/api_service.dart';
import '../theme/app_theme.dart';
import '../widgets/glass_card.dart';
import '../widgets/ptz_controller.dart';

/// Pantalla de Visualización de Cámaras IP Tapo C200 y Control PTZ en Tiempo Real
/// Equipada con motor de alta frecuencia (0.1s / 10 FPS) sin parpadeo (gapless playback).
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

  // Motor de Streaming de Alta Frecuencia (0.1s)
  bool _isStreaming = true;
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

  Future<void> _cargarCamaras() async {
    setState(() => _isLoading = true);
    final lista = await _api.fetchCamaras();
    if (mounted) {
      setState(() {
        _camaras = lista;
        if (_camaras.isNotEmpty) {
          _camaraSeleccionada = _camaras.first;
        }
        _isLoading = false;
      });
      // Iniciar automáticamente el flujo en vivo a 0.1s
      _iniciarBucleStreaming();
    }
  }

  /// Bucle continuo de adquisición de fotogramas a alta frecuencia (0.1s)
  void _iniciarBucleStreaming() async {
    _isStreaming = true;
    while (_isStreaming && mounted) {
      if (_camaraSeleccionada == null) {
        await Future.delayed(const Duration(milliseconds: 200));
        continue;
      }

      final stopwatch = Stopwatch()..start();
      try {
        final camId = _camaraSeleccionada!.id;
        final url = Uri.parse('${_api.baseUrl}/api/camaras/$camId/snapshot?t=${DateTime.now().millisecondsSinceEpoch}');

        final response = await http.get(url).timeout(const Duration(milliseconds: 1800));

        if (response.statusCode == 200 && mounted && _isStreaming) {
          setState(() {
            _currentFrameBytes = response.bodyBytes;
            _errorConexion = false;
            _framesContados++;
          });

          // Calcular FPS real cada segundo
          final ahora = DateTime.now();
          final diffSec = ahora.difference(_ultimoCalculoFps).inMilliseconds / 1000.0;
          if (diffSec >= 1.0) {
            setState(() {
              _fpsMedido = _framesContados / diffSec;
              _framesContados = 0;
              _ultimoCalculoFps = ahora;
            });
          }
        } else if (mounted) {
          setState(() => _errorConexion = true);
        }
      } catch (e) {
        if (mounted && _isStreaming) {
          setState(() => _errorConexion = true);
        }
      }

      stopwatch.stop();
      final elapsed = stopwatch.elapsedMilliseconds;
      // Calcular espera restante para mantener la tasa objetivo (ej. 100ms = 0.1s)
      final sleepTime = (_intervaloMs - elapsed).clamp(10, _intervaloMs);
      await Future.delayed(Duration(milliseconds: sleepTime));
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
      if (_isStreaming) {
        _iniciarBucleStreaming();
      }
    });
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
          duration: const Duration(seconds: 1),
        ),
      );
    }
  }

  Future<void> _ejecutarAutoCentrado() async {
    if (_camaraSeleccionada == null) return;
    setState(() => _isPtzBusy = true);

    ScaffoldMessenger.of(context).showSnackBar(
      const SnackBar(
        content: Text('Iniciando búsqueda y auto-centrado facial activo...'),
        backgroundColor: AppTheme.agroPrimaryDark,
        duration: Duration(seconds: 2),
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

  @override
  Widget build(BuildContext context) {
    if (_isLoading) {
      return const Center(child: CircularProgressIndicator(color: AppTheme.agroPrimary));
    }

    return SingleChildScrollView(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Selector de Cámaras disponibles
          SingleChildScrollView(
            scrollDirection: Axis.horizontal,
            child: Row(
              children: _camaras.map((cam) {
                final isSelected = cam.id == _camaraSeleccionada?.id;
                return Padding(
                  padding: const EdgeInsets.only(right: 8),
                  child: ChoiceChip(
                    label: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Icon(
                          cam.esAcceso ? Icons.face_rounded : Icons.crop_free_rounded,
                          size: 16,
                          color: isSelected ? Colors.white : AppTheme.agroPrimary,
                        ),
                        const SizedBox(width: 6),
                        Text(
                          cam.nombre,
                          style: TextStyle(
                            fontSize: 12,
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
                        });
                      }
                    },
                  ),
                );
              }).toList(),
            ),
          ),
          const SizedBox(height: 12),

          // Selector de Tasa de Refresco Rápida
          SingleChildScrollView(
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
                _buildSpeedChip(label: '🚀 0.033s (30 FPS Max)', ms: 33),
                const SizedBox(width: 6),
                _buildSpeedChip(label: '⚡⚡ 0.01s (Ultra)', ms: 10),
                const SizedBox(width: 6),
                _buildSpeedChip(label: '🔋 0.5s', ms: 500),
              ],
            ),
          ),
          const SizedBox(height: 12),

          // =================================================================
          // Visor de Video de Alta Frecuencia (gaplessPlayback)
          // =================================================================
          GlassCard(
            padding: EdgeInsets.zero,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Stack(
                  children: [
                    Container(
                      height: 235,
                      width: double.infinity,
                      decoration: const BoxDecoration(
                        color: Color(0xFF030712),
                        borderRadius: BorderRadius.vertical(top: Radius.circular(16)),
                      ),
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
                                      const Icon(Icons.videocam_off_outlined, color: Colors.white38, size: 40),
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

                    // Badges superiores sobre el video
                    Positioned(
                      top: 10,
                      left: 10,
                      child: Container(
                        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                        decoration: BoxDecoration(
                          color: Colors.black.withValues(alpha: 0.70),
                          borderRadius: BorderRadius.circular(8),
                          border: Border.all(
                            color: _isStreaming ? AppTheme.agroPrimary : Colors.white38,
                          ),
                        ),
                        child: Row(
                          children: [
                            Container(
                              width: 6,
                              height: 6,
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
                              style: AppTheme.monoStyle(fontSize: 10, color: Colors.white),
                            ),
                          ],
                        ),
                      ),
                    ),

                    // Botón play/pause del flujo
                    Positioned(
                      top: 6,
                      right: 6,
                      child: IconButton(
                        onPressed: _toggleStreaming,
                        icon: Icon(
                          _isStreaming ? Icons.pause_circle_filled_rounded : Icons.play_circle_fill_rounded,
                          color: _isStreaming ? AppTheme.agroPrimary : Colors.white70,
                          size: 32,
                        ),
                        tooltip: _isStreaming ? 'Pausar transmisión' : 'Reanudar transmisión',
                      ),
                    ),
                  ],
                ),

                // Barra de metadatos de la cámara
                Padding(
                  padding: const EdgeInsets.all(12),
                  child: Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              _camaraSeleccionada?.nombre ?? 'Cámara',
                              style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13),
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                            ),
                            const SizedBox(height: 2),
                            Text(
                              'Zona: ${_camaraSeleccionada?.ubicacionZona ?? "Verde"} • RTSP Tapo C200',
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
                          style: AppTheme.monoStyle(fontSize: 10, color: AppTheme.agroPrimaryLight),
                        ),
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 18),

          // =================================================================
          // Panel de Control PTZ (Servomotores Tapo C200)
          // =================================================================
          GlassCard(
            padding: const EdgeInsets.all(16),
            child: Column(
              children: [
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    const Row(
                      children: [
                        Icon(Icons.gamepad_rounded, color: AppTheme.agroPrimary, size: 20),
                        SizedBox(width: 8),
                        Text(
                          'CONTROL PTZ ONVIF',
                          style: TextStyle(
                            fontSize: 12,
                            fontWeight: FontWeight.w700,
                            letterSpacing: 0.8,
                          ),
                        ),
                      ],
                    ),
                    if (_isPtzBusy)
                      const SizedBox(
                        width: 16,
                        height: 16,
                        child: CircularProgressIndicator(strokeWidth: 2, color: AppTheme.agroPrimary),
                      ),
                  ],
                ),
                const SizedBox(height: 16),

                // D-Pad interactivo
                Center(
                  child: PtzControllerPad(
                    isBusy: _isPtzBusy,
                    onAction: _ejecutarAccionPTZ,
                    onAutoCentrar: _ejecutarAutoCentrado,
                  ),
                ),
                const SizedBox(height: 14),

                // Botón de Auto-Centrado Facial Inteligente
                SizedBox(
                  width: double.infinity,
                  child: ElevatedButton.icon(
                    onPressed: _isPtzBusy ? null : _ejecutarAutoCentrado,
                    icon: const Icon(Icons.center_focus_strong_rounded, size: 18),
                    label: const Text('Auto-Centrar Rostro en Encuadre'),
                    style: ElevatedButton.styleFrom(
                      backgroundColor: AppTheme.agroPrimary,
                      foregroundColor: Colors.white,
                      padding: const EdgeInsets.symmetric(vertical: 12),
                      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                    ),
                  ),
                ),
              ],
            ),
          ),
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
}
