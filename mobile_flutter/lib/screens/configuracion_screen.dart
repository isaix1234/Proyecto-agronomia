import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import '../services/api_service.dart';
import '../theme/app_theme.dart';
import '../widgets/glass_card.dart';
import 'aruco_config_screen.dart';

/// Pantalla de Diagnóstico de Red, Configuración de Cámaras y Parámetros del Laboratorio
class ConfiguracionScreen extends StatefulWidget {
  const ConfiguracionScreen({super.key});

  @override
  State<ConfiguracionScreen> createState() => _ConfiguracionScreenState();
}

class _ConfiguracionScreenState extends State<ConfiguracionScreen> {
  final ApiService _api = ApiService();
  bool _isLoading = true;
  bool _escaneandoCamaras = false;
  Map<String, dynamic> _hibrido = {};
  Map<String, dynamic> _aforoData = {};

  @override
  void initState() {
    super.initState();
    _cargarDiagnostico();
  }

  Future<void> _cargarDiagnostico() async {
    setState(() => _isLoading = true);
    final h = await _api.fetchEstadoHibrido();
    final a = await _api.fetchResumen();
    if (mounted) {
      setState(() {
        _hibrido = h;
        _aforoData = {
          'aforo_actual': a.aforoActual,
          'aforo_maximo': a.aforoMaximo,
        };
        _isLoading = false;
      });
    }
  }

  Future<void> _escanearRedCamaras() async {
    setState(() => _escaneandoCamaras = true);
    HapticFeedback.lightImpact();
    final res = await _api.autoSincronizarCamaras();
    if (mounted) {
      setState(() => _escaneandoCamaras = false);
      HapticFeedback.mediumImpact();
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(res['message'] ?? 'Escaneo de cámaras finalizado.'),
          backgroundColor: res['success'] ? AppTheme.agroPrimary : AppTheme.warningAmber,
        ),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final bool esNube = _hibrido['nube_disponible'] == true;

    return Scaffold(
      backgroundColor: const Color(0xFF030712),
      appBar: AppBar(
        backgroundColor: const Color(0xEE0B0F19),
        title: const Text('Diagnóstico y Configuración', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 16)),
      ),
      body: _isLoading
          ? const Center(child: CircularProgressIndicator(color: AppTheme.agroPrimary))
          : RefreshIndicator(
              onRefresh: _cargarDiagnostico,
              color: AppTheme.agroPrimary,
              child: ListView(
                padding: const EdgeInsets.all(16),
                children: [
                  // 1. Estado de Arquitectura Híbrida
                  GlassCard(
                    margin: const EdgeInsets.only(bottom: 14),
                    padding: const EdgeInsets.all(16),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          children: [
                            Container(
                              padding: const EdgeInsets.all(8),
                              decoration: BoxDecoration(
                                color: (esNube ? AppTheme.agroPrimary : AppTheme.warningAmber).withOpacity(0.15),
                                borderRadius: BorderRadius.circular(8),
                              ),
                              child: Icon(
                                esNube ? Icons.cloud_done_rounded : Icons.storage_rounded,
                                color: esNube ? AppTheme.agroPrimary : AppTheme.warningAmber,
                                size: 20,
                              ),
                            ),
                            const SizedBox(width: 12),
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  const Text('ESTADO DE LA BASE DE DATOS', style: TextStyle(fontSize: 10, color: Color(0xFF94A3B8), fontWeight: FontWeight.bold)),
                                  Text(
                                    esNube ? 'Nube Supabase (PostgreSQL)' : 'Edge Local (SQLite)',
                                    style: TextStyle(fontSize: 14, fontWeight: FontWeight.bold, color: esNube ? AppTheme.agroPrimary : AppTheme.warningAmber),
                                  ),
                                ],
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 10),
                        Text(
                          _hibrido['detalle'] ?? 'Operando con resiliencia de datos',
                          style: const TextStyle(fontSize: 11, color: Color(0xFFCBD5E1)),
                        ),
                        const SizedBox(height: 6),
                        Text(
                          'Servidor: ${_api.baseUrl}',
                          style: AppTheme.monoStyle(fontSize: 10, color: const Color(0xFF64748B)),
                        ),
                      ],
                    ),
                  ),

                  // 2. Monitoreo de Hardware y Cámaras Tapo C200
                  GlassCard(
                    margin: const EdgeInsets.only(bottom: 14),
                    padding: const EdgeInsets.all(16),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Row(
                          children: [
                            Icon(Icons.videocam_rounded, color: AppTheme.agroCyan, size: 20),
                            SizedBox(width: 10),
                            Text('Cámaras IP Tapo C200', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 14, color: Colors.white)),
                          ],
                        ),
                        const SizedBox(height: 12),
                        const Row(
                          children: [
                            Icon(Icons.check_circle_rounded, color: AppTheme.successGreen, size: 16),
                            SizedBox(width: 8),
                            Expanded(child: Text('Cámara 1 (Puerta / Biometría): 192.168.43.233:554', style: TextStyle(fontSize: 12, color: Colors.white70))),
                          ],
                        ),
                        const SizedBox(height: 8),
                        const Row(
                          children: [
                            Icon(Icons.wifi_tethering_rounded, color: AppTheme.agroCyan, size: 16),
                            SizedBox(width: 8),
                            Expanded(child: Text('Cámara 2 (Mesa / ArUco): 192.168.43.223:554', style: TextStyle(fontSize: 12, color: Colors.white70))),
                          ],
                        ),
                        const SizedBox(height: 14),
                        SizedBox(
                          width: double.infinity,
                          child: OutlinedButton.icon(
                            onPressed: _escaneandoCamaras ? null : _escanearRedCamaras,
                            icon: _escaneandoCamaras
                                ? const SizedBox(width: 14, height: 14, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white70))
                                : const Icon(Icons.radar_rounded, size: 16),
                            label: const Text('Re-escanear Red Local (Puertos 554/2020)'),
                          ),
                        ),
                      ],
                    ),
                  ),

                  // 3. Marcadores y Zonas ArUco Configurables
                  GlassCard(
                    margin: const EdgeInsets.only(bottom: 14),
                    padding: const EdgeInsets.all(16),
                    onTap: () {
                      Navigator.push(
                        context,
                        MaterialPageRoute(builder: (_) => const ArucoConfigScreen()),
                      );
                    },
                    child: Row(
                      children: [
                        Container(
                          padding: const EdgeInsets.all(10),
                          decoration: BoxDecoration(
                            color: AppTheme.agroPrimary.withValues(alpha: 0.16),
                            borderRadius: BorderRadius.circular(12),
                          ),
                          child: const Icon(Icons.qr_code_2_rounded,
                              color: AppTheme.agroPrimary, size: 22),
                        ),
                        const SizedBox(width: 12),
                        const Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                'Códigos y Zonas ArUco',
                                style: TextStyle(
                                    fontWeight: FontWeight.bold,
                                    fontSize: 14,
                                    color: Colors.white),
                              ),
                              SizedBox(height: 2),
                              Text(
                                'Asignar zona, color, medida (cm) y tamaño de polígono por ID',
                                style: TextStyle(
                                    fontSize: 11, color: Color(0xFF94A3B8)),
                              ),
                            ],
                          ),
                        ),
                        const Icon(Icons.chevron_right_rounded,
                            color: Colors.white70),
                      ],
                    ),
                  ),

                  // 4. Parámetros de Bioseguridad y Aforo
                  GlassCard(
                    margin: const EdgeInsets.only(bottom: 14),
                    padding: const EdgeInsets.all(16),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Row(
                          children: [
                            Icon(Icons.health_and_safety_rounded, color: AppTheme.agroPrimary, size: 20),
                            SizedBox(width: 10),
                            Text('Parámetros de Bioseguridad', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 14, color: Colors.white)),
                          ],
                        ),
                        const SizedBox(height: 12),
                        Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            const Text('Capacidad Nominal de Aforo:', style: TextStyle(fontSize: 12, color: Color(0xFFCBD5E1))),
                            Text('${_aforoData["aforo_maximo"] ?? 25} personas', style: AppTheme.monoStyle(fontSize: 12, color: AppTheme.agroPrimary, fontWeight: FontWeight.bold)),
                          ],
                        ),
                        const SizedBox(height: 6),
                        Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            const Text('Umbral de Alerta Crítica (80%):', style: TextStyle(fontSize: 12, color: Color(0xFFCBD5E1))),
                            Text('20 personas', style: AppTheme.monoStyle(fontSize: 12, color: AppTheme.warningAmber, fontWeight: FontWeight.bold)),
                          ],
                        ),
                        const SizedBox(height: 6),
                        const Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            Text('Normativa de Acreditación:', style: TextStyle(fontSize: 12, color: Color(0xFFCBD5E1))),
                            Text('ISO/IEC 17025:2017', style: TextStyle(fontSize: 11, color: Colors.white70)),
                          ],
                        ),
                      ],
                    ),
                  ),

                  // 4. Créditos Institucionales
                  Padding(
                    padding: const EdgeInsets.symmetric(vertical: 16),
                    child: Column(
                      children: [
                        Container(
                          width: 56,
                          height: 56,
                          decoration: BoxDecoration(
                            color: Colors.white,
                            borderRadius: BorderRadius.circular(15),
                            border: Border.all(color: AppTheme.agroPrimary.withOpacity(0.3)),
                          ),
                          child: ClipRRect(
                            borderRadius: BorderRadius.circular(14),
                            child: Padding(
                              padding: const EdgeInsets.all(3),
                              child: Image.asset(
                                'assets/images/logo_agrovision.png',
                                fit: BoxFit.contain,
                              ),
                            ),
                          ),
                        ),
                        const SizedBox(height: 10),
                        const Text('AgroVision • Plataforma Integral de Bioseguridad', style: TextStyle(fontSize: 11, color: Color(0xFF64748B), fontWeight: FontWeight.bold)),
                        const SizedBox(height: 4),
                        const Text('Laboratorio de Agronomía • Versión 1.0.0', style: TextStyle(fontSize: 10, color: Color(0xFF475569))),
                      ],
                    ),
                  ),
                ],
              ),
            ),
    );
  }
}
