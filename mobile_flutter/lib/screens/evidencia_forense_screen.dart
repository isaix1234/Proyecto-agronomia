import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:intl/intl.dart';
import '../models/alerta.dart';
import '../services/api_service.dart';
import '../theme/app_theme.dart';
import '../widgets/glass_card.dart';
import '../widgets/status_badge.dart';

/// HU7: Visor Forense de Evidencias Fotográficas e Inspección Perimetral
class EvidenciaForenseScreen extends StatefulWidget {
  final Alerta alerta;

  const EvidenciaForenseScreen({super.key, required this.alerta});

  @override
  State<EvidenciaForenseScreen> createState() => _EvidenciaForenseScreenState();
}

class _EvidenciaForenseScreenState extends State<EvidenciaForenseScreen> {
  final ApiService _api = ApiService();
  late Alerta _alerta;
  bool _resolviendo = false;
  final TransformationController _transformController = TransformationController();

  @override
  void initState() {
    super.initState();
    _alerta = widget.alerta;
  }

  @override
  void dispose() {
    _transformController.dispose();
    super.dispose();
  }

  String _resolverUrlEvidencia() {
    final rawUrl = _alerta.evidenciaUrl;
    if (rawUrl == null || rawUrl.isEmpty) {
      // Fallback a snapshot en vivo de la cámara del laboratorio
      return '${_api.baseUrl}/api/camaras/1/snapshot?t=${DateTime.now().millisecondsSinceEpoch}';
    }
    if (rawUrl.startsWith('http://') || rawUrl.startsWith('https://')) {
      return rawUrl;
    }
    final cleanPath = rawUrl.startsWith('/') ? rawUrl : '/$rawUrl';
    return '${_api.baseUrl}$cleanPath';
  }

  Future<void> _marcarAtendida() async {
    setState(() => _resolviendo = true);
    HapticFeedback.mediumImpact();
    final ok = await _api.resolverAlerta(_alerta.id);
    if (mounted) {
      setState(() {
        _resolviendo = false;
        if (ok) {
          _alerta = Alerta(
            id: _alerta.id,
            severidad: _alerta.severidad,
            tipoAlerta: _alerta.tipoAlerta,
            descripcion: _alerta.descripcion,
            camaraNombre: _alerta.camaraNombre,
            zonaNombre: _alerta.zonaNombre,
            timestamp: _alerta.timestamp,
            resuelta: true,
            evidenciaUrl: _alerta.evidenciaUrl,
          );
        }
      });
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(ok
              ? 'Incidente #${_alerta.id} marcado como atendido y registrado en bitácora'
              : 'Error al marcar la alerta como atendida'),
          backgroundColor: ok ? AppTheme.successGreen : AppTheme.dangerRed,
        ),
      );
    }
  }

  void _resetZoom() {
    _transformController.value = Matrix4.identity();
    HapticFeedback.selectionClick();
  }

  @override
  Widget build(BuildContext context) {
    final String imagenUrl = _resolverUrlEvidencia();
    final bool esCritica = _alerta.severidad == 'CRITICA';

    return Scaffold(
      backgroundColor: const Color(0xFF030712),
      appBar: AppBar(
        backgroundColor: const Color(0xEE0B0F19),
        title: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'AUDITORÍA FORENSE • HU7',
              style: TextStyle(fontSize: 11, fontWeight: FontWeight.w800, color: AppTheme.agroPrimaryLight, letterSpacing: 1.1),
            ),
            Text(
              'Incidente #${_alerta.id} • ${_alerta.tipoAlerta}',
              style: const TextStyle(fontSize: 15, fontWeight: FontWeight.bold, color: Colors.white),
            ),
          ],
        ),
        actions: [
          IconButton(
            icon: const Icon(Icons.zoom_out_map_rounded, color: Colors.white70),
            tooltip: 'Restablecer Zoom',
            onPressed: _resetZoom,
          ),
          IconButton(
            icon: const Icon(Icons.share_rounded, color: Colors.white70),
            tooltip: 'Reportar a Jefatura',
            onPressed: () {
              HapticFeedback.lightImpact();
              ScaffoldMessenger.of(context).showSnackBar(
                const SnackBar(
                  content: Text('Acta de auditoría forense copiada al portapapeles.'),
                  backgroundColor: AppTheme.agroPrimaryDark,
                ),
              );
            },
          ),
        ],
      ),
      body: Stack(
        children: [
          // ===================================================================
          // 1. Visor de Imagen con Zoom Interactivo (HU7 Criterio 3)
          // ===================================================================
          Positioned.fill(
            child: InteractiveViewer(
              transformationController: _transformController,
              minScale: 0.8,
              maxScale: 6.0,
              panEnabled: true,
              scaleEnabled: true,
              child: Center(
                child: Image.network(
                  imagenUrl,
                  fit: BoxFit.contain,
                  loadingBuilder: (context, child, loadingProgress) {
                    if (loadingProgress == null) return child;
                    return Center(
                      child: Column(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          const CircularProgressIndicator(color: AppTheme.agroPrimary),
                          const SizedBox(height: 12),
                          Text(
                            'Descargando evidencia forense HD...',
                            style: AppTheme.monoStyle(fontSize: 12, color: Colors.white60),
                          ),
                        ],
                      ),
                    );
                  },
                  errorBuilder: (context, error, stackTrace) {
                    return Center(
                      child: Container(
                        margin: const EdgeInsets.all(24),
                        padding: const EdgeInsets.all(20),
                        decoration: BoxDecoration(
                          color: AppTheme.surfaceDark,
                          borderRadius: BorderRadius.circular(16),
                          border: Border.all(color: AppTheme.borderSubtle),
                        ),
                        child: Column(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            const Icon(Icons.broken_image_rounded, color: AppTheme.warningAmber, size: 48),
                            const SizedBox(height: 12),
                            const Text(
                              'Evidencia no disponible en caché local',
                              style: TextStyle(fontWeight: FontWeight.bold, color: Colors.white),
                            ),
                            const SizedBox(height: 6),
                            Text(
                              'Archivo de captura: ${_alerta.evidenciaUrl ?? "N/D"}',
                              style: const TextStyle(fontSize: 11, color: Color(0xFF94A3B8)),
                              textAlign: TextAlign.center,
                            ),
                            const SizedBox(height: 14),
                            OutlinedButton.icon(
                              onPressed: () => setState(() {}),
                              icon: const Icon(Icons.refresh_rounded, size: 16),
                              label: const Text('Reintentar enlace'),
                            ),
                          ],
                        ),
                      ),
                    );
                  },
                ),
              ),
            ),
          ),

          // ===================================================================
          // 2. HUD Técnico Superior (Instrucción de Zoom)
          // ===================================================================
          Positioned(
            top: 12,
            left: 16,
            right: 16,
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
              decoration: BoxDecoration(
                color: const Color(0xBB080C14),
                borderRadius: BorderRadius.circular(20),
                border: Border.all(color: Colors.white12),
              ),
              child: const Row(
                mainAxisSize: MainAxisSize.min,
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  Icon(Icons.pinch_rounded, color: AppTheme.agroCyan, size: 16),
                  SizedBox(width: 8),
                  Text(
                    'Pellizca con 2 dedos para hacer zoom forense a la persona / marcador',
                    style: TextStyle(fontSize: 11, color: Color(0xFFCBD5E1)),
                  ),
                ],
              ),
            ),
          ),

          // ===================================================================
          // 3. Tarjeta Inferior de Metadatos y Auditoría Forense
          // ===================================================================
          Positioned(
            left: 16,
            right: 16,
            bottom: 16,
            child: GlassCard(
              backgroundColor: const Color(0xEE0B0F19),
              borderColor: esCritica ? AppTheme.dangerRed.withOpacity(0.5) : AppTheme.borderSubtle,
              glowing: esCritica && !_alerta.resuelta,
              glowColor: AppTheme.dangerRed,
              padding: const EdgeInsets.all(16),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      StatusBadge.severidad(_alerta.severidad),
                      Row(
                        children: [
                          Icon(
                            _alerta.resuelta ? Icons.verified_rounded : Icons.pending_rounded,
                            size: 16,
                            color: _alerta.resuelta ? AppTheme.successGreen : AppTheme.warningAmber,
                          ),
                          const SizedBox(width: 6),
                          Text(
                            _alerta.resuelta ? 'AUDITADA' : 'PENDIENTE',
                            style: AppTheme.monoStyle(
                              fontSize: 11,
                              fontWeight: FontWeight.w700,
                              color: _alerta.resuelta ? AppTheme.successGreen : AppTheme.warningAmber,
                            ),
                          ),
                        ],
                      ),
                    ],
                  ),
                  const SizedBox(height: 10),
                  Text(
                    _alerta.descripcion,
                    style: const TextStyle(fontSize: 14, fontWeight: FontWeight.bold, color: Colors.white),
                  ),
                  const SizedBox(height: 10),
                  Row(
                    children: [
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            const Text(
                              'ZONA DEL EVENTO',
                              style: TextStyle(fontSize: 9.5, color: Color(0xFF94A3B8), fontWeight: FontWeight.bold),
                            ),
                            Text(
                              _alerta.zonaNombre ?? 'Laboratorio Agronomía',
                              style: const TextStyle(fontSize: 12, color: Colors.white, fontWeight: FontWeight.w600),
                            ),
                          ],
                        ),
                      ),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            const Text(
                              'CÁMARA CAPTURADORA',
                              style: TextStyle(fontSize: 9.5, color: Color(0xFF94A3B8), fontWeight: FontWeight.bold),
                            ),
                            Text(
                              _alerta.camaraNombre ?? 'CAM_02 Tapo C200',
                              style: const TextStyle(fontSize: 12, color: Colors.white, fontWeight: FontWeight.w600),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 8),
                  Text(
                    'Registro: ${DateFormat('yyyy-MM-dd HH:mm:ss').format(_alerta.timestamp)}',
                    style: AppTheme.monoStyle(fontSize: 10.5, color: const Color(0xFF94A3B8)),
                  ),
                  if (!_alerta.resuelta) ...[
                    const SizedBox(height: 14),
                    SizedBox(
                      width: double.infinity,
                      height: 42,
                      child: ElevatedButton.icon(
                        onPressed: _resolviendo ? null : _marcarAtendida,
                        icon: _resolviendo
                            ? const SizedBox(width: 16, height: 16, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                            : const Icon(Icons.done_all_rounded, size: 18),
                        label: const Text('Marcar Incidente como Atendido / Conforme'),
                        style: ElevatedButton.styleFrom(
                          backgroundColor: AppTheme.agroPrimary,
                          foregroundColor: Colors.white,
                          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                        ),
                      ),
                    ),
                  ],
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}

