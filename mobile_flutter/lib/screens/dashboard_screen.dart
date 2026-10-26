import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import '../models/alerta.dart';
import '../models/camara.dart';
import '../models/resumen_sistema.dart';
import '../services/api_service.dart';
import '../theme/app_theme.dart';
import '../widgets/glass_card.dart';
import '../widgets/status_badge.dart';
import 'usuarios_screen.dart';

/// Pantalla Principal / Dashboard Ejecutivo de AgroVision E9
/// HU2: Visualización de aforo en tiempo real, cámaras de monitoreo y accesos directos
class DashboardScreen extends StatefulWidget {
  final Function(int tabIndex) onNavigate;
  final bool esAlumno;

  const DashboardScreen({
    super.key,
    required this.onNavigate,
    this.esAlumno = false,
  });

  @override
  State<DashboardScreen> createState() => _DashboardScreenState();
}

class _DashboardScreenState extends State<DashboardScreen> {
  final ApiService _api = ApiService();
  bool _isLoading = true;
  ResumenSistema _resumen = ResumenSistema();
  List<Alerta> _alertas = [];
  List<Camara> _camaras = [];
  int _aforoSimulado =
      8; // Variable interactiva para simular y demostrar el aforo en vivo

  @override
  void initState() {
    super.initState();
    _cargarDatos();
  }

  Future<void> _cargarDatos() async {
    setState(() => _isLoading = true);
    final resumen = await _api.fetchResumen();
    final alertas = await _api.fetchAlertasRecientes(limite: 3);
    final camaras = await _api.fetchCamaras();
    if (mounted) {
      setState(() {
        _resumen = resumen;
        _alertas = alertas;
        _camaras = camaras;
        _aforoSimulado = resumen.aforoActual;
        _isLoading = false;
      });
    }
  }

  // ===========================================================================
  // HU2 - CRITERIO 1: Indicador numérico de ocupación en tiempo real (personas vs aforo máximo)
  // ===========================================================================
  Widget _buildAforoCard() {
    final actual = _aforoSimulado;
    final maximo = _resumen.aforoMaximo > 0 ? _resumen.aforoMaximo : 25;
    final ratio = (actual / maximo).clamp(0.0, 1.0);
    final porcentaje = (ratio * 100).toInt();
    final bool excedido = actual > maximo;
    final bool advertencia = actual >= (maximo * 0.8) && !excedido;

    final Color aforoColor = excedido
        ? AppTheme.dangerRed
        : (advertencia ? AppTheme.warningAmber : AppTheme.agroPrimary);

    return GlassCard(
      margin: const EdgeInsets.only(bottom: 16),
      borderColor: aforoColor.withOpacity(0.35),
      glowing: excedido,
      glowColor: AppTheme.dangerRed,
      padding: const EdgeInsets.all(16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Encabezado del widget de aforo
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Expanded(
                child: Row(
                  children: [
                    Container(
                      padding: const EdgeInsets.all(8),
                      decoration: BoxDecoration(
                        color: aforoColor.withOpacity(0.15),
                        borderRadius: BorderRadius.circular(10),
                      ),
                      child: Icon(Icons.groups_rounded,
                          color: aforoColor, size: 22),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Text(
                            'AFORO EN TIEMPO REAL',
                            style: TextStyle(
                              fontSize: 11,
                              fontWeight: FontWeight.w700,
                              color: Color(0xFF94A3B8),
                              letterSpacing: 1.1,
                            ),
                          ),
                          const SizedBox(height: 2),
                          const Text(
                            'Capacidad Nominal de Bioseguridad',
                            style: TextStyle(
                              fontSize: 13,
                              fontWeight: FontWeight.w700,
                              color: Colors.white,
                            ),
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                          ),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(width: 8),
              // Badge de estado de semáforo de aforo
              Container(
                padding:
                    const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                decoration: BoxDecoration(
                  color: aforoColor.withOpacity(0.15),
                  borderRadius: BorderRadius.circular(20),
                  border: Border.all(color: aforoColor.withOpacity(0.4)),
                ),
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Container(
                      width: 6,
                      height: 6,
                      decoration: BoxDecoration(
                        color: aforoColor,
                        shape: BoxShape.circle,
                        boxShadow: [
                          BoxShadow(
                            color: aforoColor.withOpacity(0.6),
                            blurRadius: 4,
                            spreadRadius: 1,
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(width: 6),
                    Text(
                      excedido
                          ? 'SOBRECUPO'
                          : (advertencia ? 'ALTO AFORO' : 'AFORO SEGURO'),
                      style: AppTheme.monoStyle(
                        fontSize: 10,
                        fontWeight: FontWeight.w800,
                        color: aforoColor,
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
          const SizedBox(height: 16),

          // Indicador numérico principal: Personas presentes vs Aforo máximo
          Row(
            crossAxisAlignment: CrossAxisAlignment.baseline,
            textBaseline: TextBaseline.alphabetic,
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Row(
                crossAxisAlignment: CrossAxisAlignment.baseline,
                textBaseline: TextBaseline.alphabetic,
                children: [
                  Text(
                    '$actual',
                    style: AppTheme.monoStyle(
                      fontSize: 40,
                      fontWeight: FontWeight.w900,
                      color: Colors.white,
                    ),
                  ),
                  const SizedBox(width: 6),
                  Text(
                    '/ $maximo personas',
                    style: const TextStyle(
                      fontSize: 15,
                      fontWeight: FontWeight.w600,
                      color: Color(0xFF94A3B8),
                    ),
                  ),
                ],
              ),
              Container(
                padding:
                    const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                decoration: BoxDecoration(
                  color: AppTheme.surfaceElevated,
                  borderRadius: BorderRadius.circular(8),
                  border: Border.all(color: AppTheme.borderSubtle),
                ),
                child: Text(
                  '$porcentaje% ocupación',
                  style: AppTheme.monoStyle(
                    fontSize: 12,
                    fontWeight: FontWeight.w700,
                    color: aforoColor,
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),

          // Barra de ocupación visual
          ClipRRect(
            borderRadius: BorderRadius.circular(6),
            child: LinearProgressIndicator(
              value: ratio,
              minHeight: 8,
              backgroundColor: const Color(0x33334155),
              valueColor: AlwaysStoppedAnimation<Color>(aforoColor),
            ),
          ),
          const SizedBox(height: 14),

          // Controles de simulación y flujo en turno para el laboratorista
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              const Text(
                'Control de acceso en puerta:',
                style: TextStyle(
                  fontSize: 11,
                  color: Color(0xFF94A3B8),
                  fontWeight: FontWeight.w500,
                ),
              ),
              Row(
                children: [
                  IconButton(
                    iconSize: 20,
                    padding: const EdgeInsets.all(4),
                    constraints: const BoxConstraints(),
                    icon: const Icon(Icons.remove_circle_outline,
                        color: Color(0xFF94A3B8)),
                    tooltip: 'Registrar salida',
                    onPressed: actual > 0
                        ? () {
                            setState(() => _aforoSimulado--);
                          }
                        : null,
                  ),
                  const SizedBox(width: 8),
                  Text(
                    '$actual',
                    style: AppTheme.monoStyle(
                        fontSize: 12, fontWeight: FontWeight.w700),
                  ),
                  const SizedBox(width: 8),
                  IconButton(
                    iconSize: 20,
                    padding: const EdgeInsets.all(4),
                    constraints: const BoxConstraints(),
                    icon: const Icon(Icons.add_circle_outline,
                        color: AppTheme.agroPrimary),
                    tooltip: 'Registrar ingreso',
                    onPressed: () {
                      setState(() => _aforoSimulado++);
                      if (_aforoSimulado > maximo) {
                        ScaffoldMessenger.of(context).showSnackBar(
                          SnackBar(
                            content: Text(
                              '⚠️ ¡Alerta! Aforo excedido ($actual/$maximo). Supera la capacidad nominal de seguridad.',
                            ),
                            backgroundColor: AppTheme.dangerRed,
                            duration: const Duration(seconds: 2),
                          ),
                        );
                      }
                    },
                  ),
                ],
              ),
            ],
          ),
        ],
      ),
    );
  }

  // ===========================================================================
  // HU2 - CRITERIO 2: Tarjeta con estado de conexión de las cámaras IP (Online/Offline)
  // ===========================================================================
  Widget _buildCamarasStatusCard() {
    final camarasList = _camaras.isNotEmpty
        ? _camaras
        : [
            Camara(
              id: 1,
              nombre: 'Cámara 1 — Acceso y Reconocimiento Facial',
              ipCamara: '192.168.1.101',
              puerto: 554,
              funcion: 'ACCESO_PUERTA',
              ubicacionZona: 'Verde_Teoria',
              activa: true,
            ),
            Camara(
              id: 2,
              nombre: 'Cámara 2 — Supervisión ArUco y Colorimetría',
              ipCamara: '192.168.1.102',
              puerto: 554,
              funcion: 'SUPERVISION_LABORATORIO',
              ubicacionZona: 'Roja_Microbiologia',
              activa: true,
            ),
          ];

    final onlineCount = camarasList.where((c) => c.activa).length;
    final totalCount = camarasList.length;
    final todasOnline = onlineCount == totalCount;

    return GlassCard(
      margin: const EdgeInsets.only(bottom: 20),
      padding: const EdgeInsets.all(16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Encabezado de la tarjeta de cámaras
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Row(
                children: [
                  Container(
                    padding: const EdgeInsets.all(8),
                    decoration: BoxDecoration(
                      color: AppTheme.agroCyan.withOpacity(0.15),
                      borderRadius: BorderRadius.circular(10),
                    ),
                    child: const Icon(Icons.videocam_rounded,
                        color: AppTheme.agroCyan, size: 22),
                  ),
                  const SizedBox(width: 12),
                  Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text(
                        'CÁMARAS DE MONITOREO IP',
                        style: TextStyle(
                          fontSize: 11,
                          fontWeight: FontWeight.w700,
                          color: Color(0xFF64748B),
                          letterSpacing: 1.1,
                        ),
                      ),
                      const SizedBox(height: 2),
                      const Text(
                        'Supervisión y Streaming RTSP',
                        style: TextStyle(
                          fontSize: 13,
                          fontWeight: FontWeight.w700,
                          color: Colors.white,
                        ),
                      ),
                    ],
                  ),
                ],
              ),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 4),
                decoration: BoxDecoration(
                  color: todasOnline
                      ? AppTheme.successGreenBg
                      : AppTheme.warningAmberBg,
                  borderRadius: BorderRadius.circular(20),
                  border: Border.all(
                    color: (todasOnline
                            ? AppTheme.successGreen
                            : AppTheme.warningAmber)
                        .withOpacity(0.4),
                  ),
                ),
                child: Text(
                  '$onlineCount / $totalCount ONLINE',
                  style: AppTheme.monoStyle(
                    fontSize: 10,
                    fontWeight: FontWeight.w800,
                    color: todasOnline
                        ? AppTheme.successGreen
                        : AppTheme.warningAmber,
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 14),

          // Listado detallado de cámaras con estado de conexión Online/Offline
          ...camarasList.map((cam) {
            final isOnline = cam.activa;
            return Container(
              margin: const EdgeInsets.only(bottom: 8),
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
              decoration: BoxDecoration(
                color: AppTheme.surfaceDark.withOpacity(0.6),
                borderRadius: BorderRadius.circular(12),
                border: Border.all(
                  color: isOnline
                      ? AppTheme.borderSubtle
                      : AppTheme.dangerRed.withOpacity(0.4),
                ),
              ),
              child: Row(
                children: [
                  // Indicador visual de punto luminoso
                  Container(
                    width: 8,
                    height: 8,
                    decoration: BoxDecoration(
                      color:
                          isOnline ? AppTheme.successGreen : AppTheme.dangerRed,
                      shape: BoxShape.circle,
                      boxShadow: isOnline
                          ? [
                              BoxShadow(
                                color: AppTheme.successGreen.withOpacity(0.6),
                                blurRadius: 4,
                                spreadRadius: 1,
                              ),
                            ]
                          : null,
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          cam.nombre,
                          style: const TextStyle(
                            fontSize: 12,
                            fontWeight: FontWeight.w700,
                            color: Colors.white,
                          ),
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                        ),
                        const SizedBox(height: 2),
                        Text(
                          '${cam.ubicacionZona} • IP ${cam.ipCamara}:${cam.puerto}',
                          style: AppTheme.monoStyle(
                            fontSize: 10,
                            color: const Color(0xFF94A3B8),
                          ),
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(width: 8),
                  // Badge explícito de Online / Offline
                  Container(
                    padding:
                        const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                    decoration: BoxDecoration(
                      color: isOnline
                          ? AppTheme.successGreenBg
                          : AppTheme.dangerRedBg,
                      borderRadius: BorderRadius.circular(6),
                      border: Border.all(
                        color: isOnline
                            ? AppTheme.successGreen.withOpacity(0.3)
                            : AppTheme.dangerRed.withOpacity(0.3),
                      ),
                    ),
                    child: Text(
                      isOnline ? 'Online' : 'Offline',
                      style: AppTheme.monoStyle(
                        fontSize: 10,
                        fontWeight: FontWeight.w700,
                        color: isOnline
                            ? AppTheme.successGreen
                            : AppTheme.dangerRed,
                      ),
                    ),
                  ),
                ],
              ),
            );
          }),

          // Enlace directo al centro de control PTZ (Solo Administrador / Docente)
          if (!widget.esAlumno)
            InkWell(
              onTap: () => widget.onNavigate(1), // Pestaña de Cámaras
              borderRadius: BorderRadius.circular(8),
              child: Padding(
                padding: const EdgeInsets.only(top: 8, bottom: 2),
                child: Row(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    Text(
                      'Ver streaming en vivo y control PTZ',
                      style: TextStyle(
                        fontSize: 11,
                        fontWeight: FontWeight.w700,
                        color: AppTheme.agroCyan,
                      ),
                    ),
                    const SizedBox(width: 4),
                    Icon(Icons.arrow_forward_rounded,
                        size: 14, color: AppTheme.agroCyan),
                  ],
                ),
              ),
            )
          else
            Padding(
              padding: const EdgeInsets.only(top: 8, bottom: 2),
              child: Row(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  const Icon(Icons.shield_rounded, size: 13, color: AppTheme.agroPrimary),
                  const SizedBox(width: 6),
                  Text(
                    'Supervisión perimetral activa por seguridad institucional',
                    style: TextStyle(
                      fontSize: 10,
                      fontWeight: FontWeight.w600,
                      color: AppTheme.agroPrimary.withOpacity(0.8),
                    ),
                  ),
                ],
              ),
            ),
        ],
      ),
    );
  }

  // ===========================================================================
  // HU2 - CRITERIO 3: Desplegar accesos directos al módulo de insumos, alertas y usuarios
  // ===========================================================================
  Widget _buildAccesosDirectos() {
    if (widget.esAlumno) {
      return Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text(
            'ACCESO PERSONAL DEL ALUMNO',
            style: TextStyle(
              fontSize: 11,
              fontWeight: FontWeight.w700,
              color: Color(0xFF64748B),
              letterSpacing: 1.1,
            ),
          ),
          const SizedBox(height: 10),
          GlassCard(
            onTap: () => widget.onNavigate(1), // Credencial / Mi Acceso
            padding: const EdgeInsets.all(16),
            child: Row(
              children: [
                Container(
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: AppTheme.agroCyan.withOpacity(0.15),
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: const Icon(Icons.badge_rounded, color: AppTheme.agroCyan, size: 28),
                ),
                const SizedBox(width: 14),
                const Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'Mi Credencial Digital y Código ArUco',
                        style: TextStyle(fontSize: 14, fontWeight: FontWeight.bold, color: Colors.white),
                      ),
                      SizedBox(height: 3),
                      Text(
                        'Código fiduciario para ingreso a torniquetes y validación de bioseguridad',
                        style: TextStyle(fontSize: 11, color: Color(0xFF94A3B8)),
                      ),
                    ],
                  ),
                ),
                const Icon(Icons.arrow_forward_ios_rounded, color: Colors.white38, size: 16),
              ],
            ),
          ),
        ],
      );
    }

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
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

        // Fila 1: Accesos directos solicitados por HU2 (Insumos, Alertas, Usuarios)
        Row(
          children: [
            // 1. Acceso a Insumos
            Expanded(
              child: GlassCard(
                padding:
                    const EdgeInsets.symmetric(vertical: 14, horizontal: 8),
                onTap: () => widget.onNavigate(2), // Insumos
                child: Column(
                  children: [
                    Stack(
                      clipBehavior: Clip.none,
                      children: [
                        const Icon(Icons.inventory_2_rounded,
                            color: AppTheme.warningAmber, size: 26),
                        if (_resumen.totalCaducados > 0)
                          Positioned(
                            right: -6,
                            top: -4,
                            child: Container(
                              padding: const EdgeInsets.all(3),
                              decoration: const BoxDecoration(
                                color: AppTheme.dangerRed,
                                shape: BoxShape.circle,
                              ),
                              child: Text(
                                '${_resumen.totalCaducados}',
                                style: const TextStyle(
                                    fontSize: 8,
                                    fontWeight: FontWeight.w800,
                                    color: Colors.white),
                              ),
                            ),
                          ),
                      ],
                    ),
                    const SizedBox(height: 6),
                    const Text('Insumos',
                        style: TextStyle(
                            fontSize: 12, fontWeight: FontWeight.w700)),
                    const SizedBox(height: 2),
                    const Text('Catálogo y Lotes',
                        style:
                            TextStyle(fontSize: 9, color: Color(0xFF94A3B8))),
                  ],
                ),
              ),
            ),
            const SizedBox(width: 10),

            // 2. Acceso a Alertas
            Expanded(
              child: GlassCard(
                padding:
                    const EdgeInsets.symmetric(vertical: 14, horizontal: 8),
                onTap: () => widget.onNavigate(3), // Alertas
                child: Column(
                  children: [
                    Stack(
                      clipBehavior: Clip.none,
                      children: [
                        const Icon(Icons.shield_outlined,
                            color: AppTheme.dangerRed, size: 26),
                        if (_resumen.alertasPendientes > 0)
                          Positioned(
                            right: -6,
                            top: -4,
                            child: Container(
                              padding: const EdgeInsets.all(3),
                              decoration: const BoxDecoration(
                                color: AppTheme.dangerRed,
                                shape: BoxShape.circle,
                              ),
                              child: Text(
                                '${_resumen.alertasPendientes}',
                                style: const TextStyle(
                                    fontSize: 8,
                                    fontWeight: FontWeight.w800,
                                    color: Colors.white),
                              ),
                            ),
                          ),
                      ],
                    ),
                    const SizedBox(height: 6),
                    const Text('Alertas',
                        style: TextStyle(
                            fontSize: 12, fontWeight: FontWeight.w700)),
                    const SizedBox(height: 2),
                    const Text('Bioseguridad',
                        style:
                            TextStyle(fontSize: 9, color: Color(0xFF94A3B8))),
                  ],
                ),
              ),
            ),
            const SizedBox(width: 10),

            // 3. Acceso a Usuarios (Directorio y Enrolamiento Biométrico)
            Expanded(
              child: GlassCard(
                padding:
                    const EdgeInsets.symmetric(vertical: 14, horizontal: 8),
                onTap: () {
                  Navigator.push(
                    context,
                    MaterialPageRoute(builder: (_) => const UsuariosScreen()),
                  );
                },
                child: const Column(
                  children: [
                    Icon(Icons.manage_accounts_rounded,
                        color: AppTheme.agroPrimary, size: 26),
                    SizedBox(height: 6),
                    Text('Usuarios',
                        style: TextStyle(
                            fontSize: 12, fontWeight: FontWeight.w700)),
                    SizedBox(height: 2),
                    Text('Directorio & Face',
                        style:
                            TextStyle(fontSize: 9, color: Color(0xFF94A3B8))),
                  ],
                ),
              ),
            ),
          ],
        ),
        const SizedBox(height: 10),

        // Fila 2: Accesos complementarios a Cámaras y Credencial Digital
        Row(
          children: [
            Expanded(
              child: GlassCard(
                padding:
                    const EdgeInsets.symmetric(vertical: 10, horizontal: 10),
                onTap: () => widget.onNavigate(1), // Cámaras
                child: const Row(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    Icon(Icons.videocam_rounded,
                        color: AppTheme.agroCyan, size: 18),
                    SizedBox(width: 8),
                    Text('Cámaras PTZ',
                        style: TextStyle(
                            fontSize: 11, fontWeight: FontWeight.w600)),
                  ],
                ),
              ),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: GlassCard(
                padding:
                    const EdgeInsets.symmetric(vertical: 10, horizontal: 10),
                onTap: () => widget.onNavigate(4), // Credencial
                child: const Row(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    Icon(Icons.qr_code_rounded,
                        color: AppTheme.agroPrimaryLight, size: 18),
                    SizedBox(width: 8),
                    Text('Credencial Digital',
                        style: TextStyle(
                            fontSize: 11, fontWeight: FontWeight.w600)),
                  ],
                ),
              ),
            ),
          ],
        ),
      ],
    );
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
                  icon:
                      const Icon(Icons.refresh_rounded, color: Colors.white70),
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
                      child: const Icon(Icons.warning_rounded,
                          color: Colors.white, size: 22),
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
                    const Icon(Icons.chevron_right_rounded,
                        color: Colors.white70),
                  ],
                ),
              ),

            // =================================================================
            // 3. HU2 - Criterio 1: Indicador de Aforo en Tiempo Real
            // =================================================================
            _buildAforoCard(),

            // =================================================================
            // 4. Grid de Métricas Principales (KPIs)
            // =================================================================
            Row(
              children: [
                _buildKpiCard(
                  title: 'Aforo / Accesos',
                  value: '${_resumen.totalAccesos}',
                  icon: Icons.badge_outlined,
                  color: AppTheme.agroPrimary,
                  subtitle: '${_resumen.accesosDenegados} denegados',
                  onTap: () => widget.onNavigate(widget.esAlumno ? 1 : 4),
                ),
                const SizedBox(width: 12),
                _buildKpiCard(
                  title: 'Alertas Totales',
                  value: '${_resumen.totalAlertas}',
                  icon: Icons.shield_outlined,
                  color: AppTheme.dangerRed,
                  subtitle: '${_resumen.alertasPendientes} activas',
                  onTap: widget.esAlumno ? null : () => widget.onNavigate(3),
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
                  onTap: widget.esAlumno ? null : () => widget.onNavigate(2),
                ),
                const SizedBox(width: 12),
                _buildKpiCard(
                  title: 'Instrumental ArUco',
                  value: '${_resumen.instrumentosAruco}',
                  icon: Icons.qr_code_scanner_rounded,
                  color: AppTheme.agroCyan,
                  subtitle: 'Supervisión en vivo',
                  onTap: widget.esAlumno ? null : () => widget.onNavigate(1),
                ),
              ],
            ),
            const SizedBox(height: 20),

            // =================================================================
            // 5. HU2 - Criterio 2: Tarjeta con Estado de Cámaras IP (Online/Offline)
            // =================================================================
            _buildCamarasStatusCard(),

            // =================================================================
            // 6. HU2 - Criterio 3: Accesos Rápidos (Insumos, Alertas, Usuarios)
            // =================================================================
            _buildAccesosDirectos(),
            const SizedBox(height: 22),

            // =================================================================
            // 7. Últimas Alertas e Incidentes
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
                  child: const Text('Ver todas',
                      style:
                          TextStyle(fontSize: 12, color: AppTheme.agroPrimary)),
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
                        alerta.resuelta
                            ? Icons.check_circle_outline
                            : Icons.error_outline,
                        color: alerta.resuelta
                            ? AppTheme.successGreen
                            : AppTheme.dangerRed,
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
