import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import '../models/alerta.dart';
import '../models/resumen_sistema.dart';
import '../services/api_service.dart';
import '../theme/app_theme.dart';
import '../widgets/glass_card.dart';
import '../widgets/status_badge.dart';

/// Pantalla Principal / Dashboard Ejecutivo de AgroVision E9
class DashboardScreen extends StatefulWidget {
  final Function(int tabIndex) onNavigate;

  const DashboardScreen({super.key, required this.onNavigate});

  @override
  State<DashboardScreen> createState() => _DashboardScreenState();
}

class _DashboardScreenState extends State<DashboardScreen> {
  final ApiService _api = ApiService();
  bool _isLoading = true;
  ResumenSistema _resumen = ResumenSistema();
  List<Alerta> _alertas = [];

  @override
  void initState() {
    super.initState();
    _cargarDatos();
  }

  Future<void> _cargarDatos() async {
    setState(() => _isLoading = true);
    final resumen = await _api.fetchResumen();
    final alertas = await _api.fetchAlertasRecientes(limite: 3);
    if (mounted) {
      setState(() {
        _resumen = resumen;
        _alertas = alertas;
        _isLoading = false;
      });
    }
  }

  Widget _buildKpiCard({
    required String title,
    required String value,
    required IconData icon,
    required Color color,
    String? subtitle,
    VoidCallback? onTap,
  }) {
    return Expanded(
      child: GlassCard(
        onTap: onTap,
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Container(
                  padding: const EdgeInsets.all(8),
                  decoration: BoxDecoration(
                    color: color.withOpacity(0.15),
                    borderRadius: BorderRadius.circular(10),
                  ),
                  child: Icon(icon, color: color, size: 20),
                ),
                Text(
                  value,
                  style: AppTheme.monoStyle(
                    fontSize: 22,
                    fontWeight: FontWeight.w700,
                    color: Colors.white,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 10),
            Text(
              title,
              style: const TextStyle(
                fontSize: 12,
                fontWeight: FontWeight.w600,
                color: Color(0xFF94A3B8),
              ),
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
            ),
            if (subtitle != null) ...[
              const SizedBox(height: 2),
              Text(
                subtitle,
                style: TextStyle(fontSize: 10, color: color),
              ),
            ],
          ],
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final horaActual = DateFormat('HH:mm').format(DateTime.now());

    return RefreshIndicator(
      onRefresh: _cargarDatos,
      color: AppTheme.agroPrimary,
      backgroundColor: AppTheme.surfaceDark,
      child: SingleChildScrollView(
        physics: const AlwaysScrollableScrollPhysics(),
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            // =================================================================
            // 1. Encabezado con estado en vivo y conexión LAN
            // =================================================================
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Container(
                          width: 8,
                          height: 8,
                          decoration: const BoxDecoration(
                            color: AppTheme.agroPrimary,
                            shape: BoxShape.circle,
                          ),
                        ),
                        const SizedBox(width: 8),
                        Text(
                          'SISTEMA ACTIVO • $horaActual',
                          style: AppTheme.monoStyle(
                            fontSize: 11,
                            color: AppTheme.agroPrimaryLight,
                            fontWeight: FontWeight.w700,
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 4),
                    const Text(
                      'Laboratorio de Agronomía',
                      style: TextStyle(
                        fontSize: 20,
                        fontWeight: FontWeight.w800,
                        color: Colors.white,
                        letterSpacing: -0.5,
                      ),
                    ),
                  ],
                ),
                IconButton(
                  onPressed: _cargarDatos,
                  icon: const Icon(Icons.refresh_rounded, color: Colors.white70),
                  tooltip: 'Actualizar',
                ),
              ],
            ),
            const SizedBox(height: 16),

            // =================================================================
            // 2. Banner de Estado Crítico / Semaforización
            // =================================================================
            if (_resumen.totalCaducados > 0)
              GlassCard(
                margin: const EdgeInsets.only(bottom: 16),
                backgroundColor: AppTheme.dangerRedBg,
                borderColor: AppTheme.dangerRed.withOpacity(0.4),
                glowing: true,
                glowColor: AppTheme.dangerRed,
                onTap: () => widget.onNavigate(2), // Ir a Insumos
                child: Row(
                  children: [
                    Container(
                      padding: const EdgeInsets.all(10),
                      decoration: const BoxDecoration(
                        color: AppTheme.dangerRed,
                        shape: BoxShape.circle,
                      ),
                      child: const Icon(Icons.warning_rounded, color: Colors.white, size: 22),
                    ),
                    const SizedBox(width: 14),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Text(
                            'Alerta de Bioseguridad en Catálogo',
                            style: TextStyle(
                              fontSize: 14,
                              fontWeight: FontWeight.w700,
                              color: Colors.white,
                            ),
                          ),
                          const SizedBox(height: 2),
                          Text(
                            '${_resumen.totalCaducados} reactivos vencidos y ${_resumen.totalPorVencer} por vencer.',
                            style: const TextStyle(
                              fontSize: 12,
                              color: Color(0xFFFCA5A5),
                            ),
                          ),
                        ],
                      ),
                    ),
                    const Icon(Icons.chevron_right_rounded, color: Colors.white70),
                  ],
                ),
              ),

            // =================================================================
            // 3. Grid de Métricas Principales (KPIs)
            // =================================================================
            Row(
              children: [
                _buildKpiCard(
                  title: 'Aforo / Accesos',
                  value: '${_resumen.totalAccesos}',
                  icon: Icons.badge_outlined,
                  color: AppTheme.agroPrimary,
                  subtitle: '${_resumen.accesosDenegados} denegados',
                  onTap: () => widget.onNavigate(4), // Credencial
                ),
                const SizedBox(width: 12),
                _buildKpiCard(
                  title: 'Alertas Totales',
                  value: '${_resumen.totalAlertas}',
                  icon: Icons.shield_outlined,
                  color: AppTheme.dangerRed,
                  subtitle: '${_resumen.alertasPendientes} activas',
                  onTap: () => widget.onNavigate(3), // Alertas
                ),
              ],
            ),
            const SizedBox(height: 12),
            Row(
              children: [
                _buildKpiCard(
                  title: 'Reactivos Críticos',
                  value: '${_resumen.totalCaducados}',
                  icon: Icons.science_outlined,
                  color: AppTheme.warningAmber,
                  subtitle: 'Bloqueados para uso',
                  onTap: () => widget.onNavigate(2), // Insumos
                ),
                const SizedBox(width: 12),
                _buildKpiCard(
                  title: 'Instrumental ArUco',
                  value: '${_resumen.instrumentosAruco}',
                  icon: Icons.qr_code_scanner_rounded,
                  color: AppTheme.agroCyan,
                  subtitle: 'Supervisión en vivo',
                  onTap: () => widget.onNavigate(1), // Cámaras
                ),
              ],
            ),
            const SizedBox(height: 22),

            // =================================================================
            // 4. Accesos Rápidos Operativos
            // =================================================================
            const Text(
              'ACCESO RÁPIDO OPERATIVO',
              style: TextStyle(
                fontSize: 11,
                fontWeight: FontWeight.w700,
                color: Color(0xFF64748B),
                letterSpacing: 1.1,
              ),
            ),
            const SizedBox(height: 10),
            Row(
              children: [
                Expanded(
                  child: GlassCard(
                    padding: const EdgeInsets.symmetric(vertical: 14, horizontal: 10),
                    onTap: () => widget.onNavigate(1),
                    child: const Column(
                      children: [
                        Icon(Icons.videocam_rounded, color: AppTheme.agroPrimary, size: 26),
                        SizedBox(height: 6),
                        Text('Cámaras PTZ', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600)),
                      ],
                    ),
                  ),
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: GlassCard(
                    padding: const EdgeInsets.symmetric(vertical: 14, horizontal: 10),
                    onTap: () => widget.onNavigate(2),
                    child: const Column(
                      children: [
                        Icon(Icons.inventory_2_rounded, color: AppTheme.warningAmber, size: 26),
                        SizedBox(height: 6),
                        Text('Inventario', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600)),
                      ],
                    ),
                  ),
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: GlassCard(
                    padding: const EdgeInsets.symmetric(vertical: 14, horizontal: 10),
                    onTap: () => widget.onNavigate(4),
                    child: const Column(
                      children: [
                        Icon(Icons.qr_code_rounded, color: AppTheme.agroCyan, size: 26),
                        SizedBox(height: 6),
                        Text('Credencial', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600)),
                      ],
                    ),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 22),

            // =================================================================
            // 5. Últimas Alertas e Incidentes
            // =================================================================
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                const Text(
                  'ÚLTIMAS ALERTAS DE SEGURIDAD',
                  style: TextStyle(
                    fontSize: 11,
                    fontWeight: FontWeight.w700,
                    color: Color(0xFF64748B),
                    letterSpacing: 1.1,
                  ),
                ),
                TextButton(
                  onPressed: () => widget.onNavigate(3),
                  child: const Text('Ver todas', style: TextStyle(fontSize: 12, color: AppTheme.agroPrimary)),
                ),
              ],
            ),
            const SizedBox(height: 6),

            if (_alertas.isEmpty && !_isLoading)
              const GlassCard(
                padding: EdgeInsets.all(20),
                child: Center(
                  child: Text(
                    'No hay incidentes activos en el perímetro.',
                    style: TextStyle(color: Color(0xFF94A3B8), fontSize: 13),
                  ),
                ),
              )
            else
              ..._alertas.map(
                (alerta) => GlassCard(
                  margin: const EdgeInsets.only(bottom: 10),
                  onTap: () => widget.onNavigate(3),
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      StatusBadge.severidad(alerta.severidad),
                      const SizedBox(width: 12),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              alerta.descripcion,
                              style: const TextStyle(
                                fontSize: 13,
                                fontWeight: FontWeight.w600,
                                color: Colors.white,
                              ),
                              maxLines: 2,
                              overflow: TextOverflow.ellipsis,
                            ),
                            const SizedBox(height: 4),
                            Text(
                              '${alerta.zonaNombre ?? "Laboratorio"} • ${DateFormat("HH:mm:ss").format(alerta.timestamp)}',
                              style: const TextStyle(
                                fontSize: 11,
                                color: Color(0xFF94A3B8),
                              ),
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(width: 6),
                      Icon(
                        alerta.resuelta ? Icons.check_circle_outline : Icons.error_outline,
                        color: alerta.resuelta ? AppTheme.successGreen : AppTheme.dangerRed,
                        size: 18,
                      ),
                    ],
                  ),
                ),
              ),
          ],
        ),
      ),
    );
  }
}
