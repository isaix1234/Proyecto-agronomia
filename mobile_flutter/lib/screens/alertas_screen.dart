import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import '../models/alerta.dart';
import '../services/api_service.dart';
import '../theme/app_theme.dart';
import '../widgets/glass_card.dart';
import '../widgets/status_badge.dart';
import 'evidencia_forense_screen.dart';

/// Pantalla de Gestión y Monitoreo de Alertas de Bioseguridad e Intrusiones
class AlertasScreen extends StatefulWidget {
  const AlertasScreen({super.key});

  @override
  State<AlertasScreen> createState() => _AlertasScreenState();
}

class _AlertasScreenState extends State<AlertasScreen> {
  final ApiService _api = ApiService();
  List<Alerta> _alertas = [];
  bool _isLoading = true;
  String _filtroEstado = 'todas'; // todas, pendientes, resueltas

  @override
  void initState() {
    super.initState();
    _cargarAlertas();
  }

  Future<void> _cargarAlertas() async {
    setState(() => _isLoading = true);
    final lista = await _api.fetchAlertasRecientes(limite: 50);
    if (mounted) {
      setState(() {
        _alertas = lista;
        _isLoading = false;
      });
    }
  }

  List<Alerta> get _alertasFiltradas {
    if (_filtroEstado == 'pendientes') {
      return _alertas.where((a) => !a.resuelta).toList();
    } else if (_filtroEstado == 'resueltas') {
      return _alertas.where((a) => a.resuelta).toList();
    }
    return _alertas;
  }

  Future<void> _resolverAlerta(Alerta alerta) async {
    final ok = await _api.resolverAlerta(alerta.id);
    if (mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(ok ? 'Alerta #${alerta.id} marcada como resuelta' : 'No se pudo resolver la alerta'),
          backgroundColor: ok ? AppTheme.successGreen : AppTheme.dangerRed,
        ),
      );
      _cargarAlertas();
    }
  }

  Future<void> _simularIntrusion() async {
    ScaffoldMessenger.of(context).showSnackBar(
      const SnackBar(
        content: Text('Simulando intrusión perimetral en Zona Roja...'),
        backgroundColor: AppTheme.dangerRed,
      ),
    );
    await _api.simularIntrusion(nombre: 'Alumno Demostración');
    await _cargarAlertas();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.transparent,
      floatingActionButton: FloatingActionButton.extended(
        onPressed: _simularIntrusion,
        backgroundColor: AppTheme.dangerRed,
        icon: const Icon(Icons.emergency_rounded, color: Colors.white),
        label: const Text('Simular Intrusión', style: TextStyle(color: Colors.white, fontWeight: FontWeight.w700)),
      ),
      body: Column(
        children: [
          // Filtros
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
            child: Row(
              children: [
                ChoiceChip(
                  label: const Text('Todas'),
                  selected: _filtroEstado == 'todas',
                  onSelected: (val) => setState(() => _filtroEstado = 'todas'),
                ),
                const SizedBox(width: 8),
                ChoiceChip(
                  label: const Text('⚠️ Pendientes'),
                  selected: _filtroEstado == 'pendientes',
                  onSelected: (val) => setState(() => _filtroEstado = 'pendientes'),
                ),
                const SizedBox(width: 8),
                ChoiceChip(
                  label: const Text('✓ Resueltas'),
                  selected: _filtroEstado == 'resueltas',
                  onSelected: (val) => setState(() => _filtroEstado = 'resueltas'),
                ),
              ],
            ),
          ),

          Expanded(
            child: _isLoading
                ? const Center(child: CircularProgressIndicator(color: AppTheme.agroPrimary))
                : RefreshIndicator(
                    onRefresh: _cargarAlertas,
                    color: AppTheme.agroPrimary,
                    child: _alertasFiltradas.isEmpty
                        ? const Center(
                            child: Text(
                              'No se encontraron alertas en esta categoría.',
                              style: TextStyle(color: Color(0xFF94A3B8)),
                            ),
                          )
                        : ListView.builder(
                            padding: const EdgeInsets.fromLTRB(16, 8, 16, 80),
                            itemCount: _alertasFiltradas.length,
                            itemBuilder: (ctx, idx) {
                              final alerta = _alertasFiltradas[idx];
                              return GlassCard(
                                margin: const EdgeInsets.only(bottom: 12),
                                glowing: !alerta.resuelta && alerta.severidad == 'CRITICA',
                                glowColor: AppTheme.dangerRed,
                                onTap: () {
                                  Navigator.push(
                                    context,
                                    MaterialPageRoute(
                                      builder: (_) => EvidenciaForenseScreen(alerta: alerta),
                                    ),
                                  ).then((_) => _cargarAlertas());
                                },
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Row(
                                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                                      children: [
                                        StatusBadge.severidad(alerta.severidad),
                                        Text(
                                          DateFormat('dd/MM HH:mm:ss').format(alerta.timestamp),
                                          style: AppTheme.monoStyle(fontSize: 11, color: const Color(0xFF94A3B8)),
                                        ),
                                      ],
                                    ),
                                    const SizedBox(height: 10),
                                    Text(
                                      alerta.descripcion,
                                      style: const TextStyle(
                                        fontSize: 14,
                                        fontWeight: FontWeight.w700,
                                        color: Colors.white,
                                      ),
                                    ),
                                    const SizedBox(height: 6),
                                    Row(
                                      children: [
                                        const Icon(Icons.location_on_outlined, size: 14, color: Color(0xFF64748B)),
                                        const SizedBox(width: 4),
                                        Text(
                                          '${alerta.zonaNombre ?? "Laboratorio"} (${alerta.camaraNombre ?? "CAM"})',
                                          style: const TextStyle(fontSize: 12, color: Color(0xFF94A3B8)),
                                        ),
                                      ],
                                    ),
                                    const SizedBox(height: 12),
                                    Row(
                                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                                      children: [
                                        Row(
                                          children: [
                                            Icon(
                                              alerta.resuelta ? Icons.check_circle : Icons.pending_actions,
                                              size: 16,
                                              color: alerta.resuelta ? AppTheme.successGreen : AppTheme.warningAmber,
                                            ),
                                            const SizedBox(width: 6),
                                            Text(
                                              alerta.resuelta ? 'Atendida' : 'Pendiente de supervisión',
                                              style: TextStyle(
                                                fontSize: 11,
                                                fontWeight: FontWeight.w600,
                                                color: alerta.resuelta ? AppTheme.successGreen : AppTheme.warningAmber,
                                              ),
                                            ),
                                          ],
                                        ),
                                        if (!alerta.resuelta)
                                          ElevatedButton.icon(
                                            onPressed: () => _resolverAlerta(alerta),
                                            icon: const Icon(Icons.done_all, size: 14),
                                            label: const Text('Resolver', style: TextStyle(fontSize: 11)),
                                            style: ElevatedButton.styleFrom(
                                              backgroundColor: AppTheme.surfaceElevated,
                                              foregroundColor: Colors.white,
                                              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                                              minimumSize: Size.zero,
                                            ),
                                          ),
                                      ],
                                    ),
                                  ],
                                ),
                              );
                            },
                          ),
                  ),
          ),
        ],
      ),
    );
  }
}
