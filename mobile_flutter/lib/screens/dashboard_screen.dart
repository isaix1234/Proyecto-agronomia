import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:intl/intl.dart';
import '../models/alerta.dart';
import '../models/camara.dart';
import '../models/resumen_sistema.dart';
import '../services/api_service.dart';
import '../theme/app_theme.dart';
import '../widgets/glass_card.dart';
import '../widgets/status_badge.dart';
import 'usuarios_screen.dart';
import 'evidencia_forense_screen.dart';

/// Pantalla Principal / Dashboard Ejecutivo de AgroVision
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
  int _aforoSimulado = 0;
  Timer? _aforoPollingTimer;
  Map<String, dynamic> _aforoDetalle = {
    'aforo_actual': 0,
    'aforo_maximo': 25,
    'modo_camara': 'LABORATORIO',
    'camara_activa_id': 2,
    'camara_activa_nombre': 'Cámara 2 — Laboratorio Mesas',
    'total_reconocidos': 0,
    'total_desconocidos': 0,
    'personas_presentes': [],
  };
  Map<String, dynamic> _estadoHibrido = {
    'modo': 'LOCAL',
    'nube_disponible': false,
    'detalle': 'Modo local edge',
  };
  bool _sincronizandoHibrido = false;

  @override
  void initState() {
    super.initState();
    _cargarDatos();
    // Auto-polling en tiempo real para actualización de aforo y presencia cada 1.8 segundos
    _aforoPollingTimer = Timer.periodic(const Duration(milliseconds: 1800), (_) {
      if (mounted) {
        _pollAforoEnTiempoReal();
      }
    });
  }

  @override
  void dispose() {
    _aforoPollingTimer?.cancel();
    super.dispose();
  }

  Future<void> _pollAforoEnTiempoReal() async {
    final aforoData = await _api.fetchAforoActual();
    if (aforoData != null && mounted) {
      final act = aforoData['aforo_actual'] as int? ?? _aforoSimulado;
      final max = aforoData['aforo_maximo'] as int? ?? (_resumen.aforoMaximo > 0 ? _resumen.aforoMaximo : 25);
      final bool alertaAnterior = _aforoSimulado >= (max * 0.8);
      final bool alertaNueva = act >= (max * 0.8);

      setState(() {
        _aforoDetalle = aforoData;
        _aforoSimulado = act;
        _resumen = ResumenSistema(
          totalAccesos: _resumen.totalAccesos,
          accesosDenegados: _resumen.accesosDenegados,
          totalAlertas: _resumen.totalAlertas,
          alertasPendientes: _resumen.alertasPendientes,
          totalMovimientos: _resumen.totalMovimientos,
          totalInsumos: _resumen.totalInsumos,
          instrumentosAruco: _resumen.instrumentosAruco,
          totalCaducados: _resumen.totalCaducados,
          totalPorVencer: _resumen.totalPorVencer,
          aforoActual: act,
          aforoMaximo: max,
        );
      });

      if (alertaNueva && !alertaAnterior && act > 0) {
        _dispararAlertaAforoCritico(act, max);
      }
    }
  }

  Future<void> _cargarDatos() async {
    setState(() => _isLoading = true);
    final resumen = await _api.fetchResumen();
    final alertas = await _api.fetchAlertasRecientes(limite: 3);
    final camaras = await _api.fetchCamaras();
    final hibrido = await _api.fetchEstadoHibrido();
    final aforoData = await _api.fetchAforoActual();
    if (mounted) {
      setState(() {
        _resumen = resumen;
        _alertas = alertas;
        _camaras = camaras;
        _estadoHibrido = hibrido;
        if (aforoData != null) {
          _aforoDetalle = aforoData;
          _aforoSimulado = aforoData['aforo_actual'] ?? resumen.aforoActual;
        } else {
          _aforoSimulado = resumen.aforoActual;
        }
        _isLoading = false;
      });
    }
  }

  Future<void> _sincronizarAhora() async {
    setState(() => _sincronizandoHibrido = true);
    HapticFeedback.lightImpact();
    final res = await _api.sincronizarHibrido();
    final nuevoHibrido = await _api.fetchEstadoHibrido();
    if (mounted) {
      setState(() {
        _estadoHibrido = nuevoHibrido;
        _sincronizandoHibrido = false;
      });
      final bool exito = res['success'] == true;
      final String msg = exito
          ? '¡Sincronización completada con Supabase!'
          : (res['detalle'] ?? 'Modo offline: Datos almacenados localmente de forma segura');
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Row(
            children: [
              Icon(
                exito ? Icons.cloud_done_rounded : Icons.cloud_off_rounded,
                color: Colors.white,
                size: 20,
              ),
              const SizedBox(width: 10),
              Expanded(child: Text(msg, style: const TextStyle(fontSize: 12))),
            ],
          ),
          backgroundColor: exito ? AppTheme.agroPrimary : AppTheme.warningAmber,
          duration: const Duration(seconds: 3),
        ),
      );
    }
  }

  void _dispararAlertaAforoCritico(int actual, int maximo) {
    HapticFeedback.heavyImpact();
    SystemSound.play(SystemSoundType.alert);
    final pct = ((actual / maximo) * 100).toInt();
    final bool sobrecupo = actual > maximo;

    ScaffoldMessenger.of(context).hideCurrentSnackBar();
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Row(
          children: [
            const Icon(Icons.warning_amber_rounded, color: Colors.white, size: 24),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    sobrecupo ? '¡SOBRECUPO DE BIOSEGURIDAD!' : '¡AFORO ALTO (>80%)!',
                    style: const TextStyle(fontWeight: FontWeight.w900, fontSize: 13),
                  ),
                  Text(
                    'Ocupación al $pct% ($actual/$maximo pers). Protocolo preventivo activado.',
                    style: const TextStyle(fontSize: 11),
                  ),
                ],
              ),
            ),
          ],
        ),
        backgroundColor: sobrecupo ? AppTheme.dangerRed : const Color(0xFFD97706),
        duration: const Duration(seconds: 4),
        action: SnackBarAction(
          label: 'ENTENDIDO',
          textColor: Colors.white,
          onPressed: () {},
        ),
      ),
    );
  }

  void _dispararAlertaZonaRoja(String descripcion) {
    HapticFeedback.vibrate();
    SystemSound.play(SystemSoundType.alert);
    ScaffoldMessenger.of(context).hideCurrentSnackBar();
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Row(
          children: [
            const Icon(Icons.shield_rounded, color: Colors.white, size: 24),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text(
                    '🚨 INTRUSIÓN EN ZONA ROJA',
                    style: TextStyle(fontWeight: FontWeight.w900, fontSize: 13),
                  ),
                  Text(
                    descripcion,
                    style: const TextStyle(fontSize: 11),
                  ),
                ],
              ),
            ),
          ],
        ),
        backgroundColor: AppTheme.dangerRed,
        duration: const Duration(seconds: 5),
        action: SnackBarAction(
          label: 'ATENDER',
          textColor: Colors.white,
          onPressed: () => widget.onNavigate(3), // Ir a pestaña Alertas
        ),
      ),
    );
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

    final int reconocidos = _aforoDetalle['total_reconocidos'] as int? ?? 0;
    final int desconocidos = _aforoDetalle['total_desconocidos'] as int? ?? 0;
    final String camNombre = _aforoDetalle['camara_activa_nombre'] as String? ?? 'Cámara 2 — Laboratorio Mesas';

    return GlassCard(
      margin: const EdgeInsets.only(bottom: 16),
      borderColor: aforoColor.withOpacity(0.35),
      glowing: excedido,
      glowColor: AppTheme.dangerRed,
      padding: const EdgeInsets.all(16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Encabezado del widget de aforo con selector de configuración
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
                          Row(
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
                              const SizedBox(width: 6),
                              Container(
                                width: 6,
                                height: 6,
                                decoration: const BoxDecoration(
                                  color: AppTheme.agroPrimary,
                                  shape: BoxShape.circle,
                                ),
                              ),
                            ],
                          ),
                          const SizedBox(height: 2),
                          Text(
                            camNombre,
                            style: const TextStyle(
                              fontSize: 12,
                              fontWeight: FontWeight.w600,
                              color: Color(0xFFCBD5E1),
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
              const SizedBox(width: 6),
              // Botón de configuración de aforo y cámara (Solo personal autorizado)
              if (!widget.esAlumno)
                IconButton(
                  iconSize: 20,
                  padding: const EdgeInsets.all(6),
                  constraints: const BoxConstraints(),
                  tooltip: 'Configurar cámara y aforo máximo',
                  icon: const Icon(Icons.tune_rounded, color: Color(0xFF94A3B8)),
                  onPressed: _mostrarModalConfiguracionAforo,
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

          // Desglose de personas rastreadas con ID (Reconocidos vs Desconocidos)
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
            decoration: BoxDecoration(
              color: const Color(0xFF0F172A).withOpacity(0.6),
              borderRadius: BorderRadius.circular(10),
              border: Border.all(color: const Color(0xFF1E293B)),
            ),
            child: Row(
              mainAxisAlignment: MainAxisAlignment.spaceAround,
              children: [
                Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    const Icon(Icons.check_circle_rounded,
                        color: Color(0xFF10B981), size: 16),
                    const SizedBox(width: 6),
                    Text(
                      '$reconocidos Registrados',
                      style: AppTheme.monoStyle(
                        fontSize: 11,
                        color: const Color(0xFF10B981),
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                  ],
                ),
                Container(width: 1, height: 16, color: const Color(0xFF334155)),
                Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    const Icon(Icons.person_search_rounded,
                        color: Color(0xFFF59E0B), size: 16),
                    const SizedBox(width: 6),
                    Text(
                      '$desconocidos No Registrados',
                      style: AppTheme.monoStyle(
                        fontSize: 11,
                        color: const Color(0xFFF59E0B),
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                  ],
                ),
              ],
            ),
          ),

          if (!widget.esAlumno) ...[
            const SizedBox(height: 12),
            _buildSeccionPresentesYReporte(),
          ],
        ],
      ),
    );
  }

  String _resolverUrlImagen(String? rawUrl) {
    if (rawUrl == null || rawUrl.isEmpty) return '';
    if (rawUrl.startsWith('http://') || rawUrl.startsWith('https://')) {
      return rawUrl;
    }
    return '${_api.baseUrl}$rawUrl';
  }

  Widget _buildSeccionPresentesYReporte() {
    final List<dynamic> listaRaw =
        (_aforoDetalle['personas_monitoreo'] as List?) ??
            (_aforoDetalle['personas_presentes'] as List?) ??
            [];
    final personas = listaRaw
        .map((e) => Map<String, dynamic>.from(e as Map))
        .toList();

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Text(
              'EN SALA POR ID (${personas.length})',
              style: const TextStyle(
                fontSize: 10,
                fontWeight: FontWeight.w700,
                color: Color(0xFF94A3B8),
                letterSpacing: 0.9,
              ),
            ),
            InkWell(
              onTap: _mostrarModalIdentificadosYBitacora,
              borderRadius: BorderRadius.circular(8),
              child: Container(
                padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                decoration: BoxDecoration(
                  color: AppTheme.agroCyan.withOpacity(0.14),
                  borderRadius: BorderRadius.circular(8),
                  border: Border.all(color: AppTheme.agroCyan.withOpacity(0.4)),
                ),
                child: const Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Icon(Icons.assignment_ind_rounded,
                        size: 13, color: AppTheme.agroCyan),
                    SizedBox(width: 5),
                    Text(
                      'Identificados / Reporte',
                      style: TextStyle(
                        fontSize: 11,
                        fontWeight: FontWeight.w700,
                        color: AppTheme.agroCyan,
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ],
        ),
        const SizedBox(height: 8),
        if (personas.isEmpty)
          Container(
            width: double.infinity,
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
            decoration: BoxDecoration(
              color: const Color(0xFF0F172A).withOpacity(0.45),
              borderRadius: BorderRadius.circular(10),
              border: Border.all(color: const Color(0xFF1E293B)),
            ),
            child: const Text(
              'Sin sujetos rastreados en cámara en este instante.',
              style: TextStyle(fontSize: 11, color: Color(0xFF64748B)),
            ),
          )
        else
          ...personas.take(4).map((p) => _buildMiniTarjetaSujeto(p, esVivo: true)),
        if (personas.length > 4)
          Padding(
            padding: const EdgeInsets.only(top: 4),
            child: Center(
              child: TextButton(
                onPressed: _mostrarModalIdentificadosYBitacora,
                child: Text(
                  'Ver los ${personas.length} detectados →',
                  style: const TextStyle(fontSize: 11, color: AppTheme.agroPrimary),
                ),
              ),
            ),
          ),
      ],
    );
  }

  Widget _buildMiniTarjetaSujeto(Map<String, dynamic> p, {required bool esVivo}) {
    final bool conocido = esVivo ? (p['es_conocido'] == true) : true;
    final dynamic trackId = p['track_id'];
    final String idBadge = trackId != null ? 'ID #$trackId' : (p['matricula']?.toString() ?? 'REG');
    final String nombre = (esVivo ? p['nombre'] : p['nombre_usuario'])?.toString() ?? 'Persona No Identificada';
    final String rol = (esVivo ? p['rol'] : p['rol_usuario'])?.toString() ?? 'Visitante';
    final String matricula = p['matricula']?.toString() ?? '--';
    final num conf = (p['confianza'] ?? p['nivel_confianza'] ?? 0) as num;
    final String fotoReg = _resolverUrlImagen(p['foto_referencia_url']?.toString());
    final String fotoCap = _resolverUrlImagen(p['captura_url']?.toString());
    final Color accent = conocido ? AppTheme.agroPrimary : AppTheme.warningAmber;

    return Container(
      margin: const EdgeInsets.only(bottom: 7),
      padding: const EdgeInsets.all(9),
      decoration: BoxDecoration(
        color: const Color(0xFF0F172A).withOpacity(0.75),
        borderRadius: BorderRadius.circular(10),
        border: Border.all(color: accent.withOpacity(0.3)),
      ),
      child: Row(
        children: [
          _buildThumbFoto(fotoReg, Icons.person_outline_rounded, const Color(0xFF334155)),
          const SizedBox(width: 5),
          _buildThumbFoto(fotoCap, Icons.camera_alt_outlined, accent),
          const SizedBox(width: 10),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Container(
                      padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                      decoration: BoxDecoration(
                        color: accent,
                        borderRadius: BorderRadius.circular(5),
                      ),
                      child: Text(
                        idBadge,
                        style: AppTheme.monoStyle(
                          fontSize: 10,
                          fontWeight: FontWeight.w800,
                          color: const Color(0xFF020617),
                        ),
                      ),
                    ),
                    const SizedBox(width: 6),
                    Expanded(
                      child: Text(
                        nombre,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: const TextStyle(
                          fontSize: 12,
                          fontWeight: FontWeight.w700,
                          color: Colors.white,
                        ),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 3),
                Text(
                  'Mat: $matricula • $rol',
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: const TextStyle(fontSize: 10, color: Color(0xFF94A3B8)),
                ),
              ],
            ),
          ),
          if (conocido)
            Text(
              '${conf.toStringAsFixed(0)}%',
              style: AppTheme.monoStyle(
                fontSize: 11,
                fontWeight: FontWeight.w700,
                color: AppTheme.agroPrimary,
              ),
            ),
        ],
      ),
    );
  }

  Widget _buildThumbFoto(String url, IconData fallbackIcon, Color borderColor) {
    return Container(
      width: 34,
      height: 34,
      decoration: BoxDecoration(
        color: const Color(0xFF020617),
        borderRadius: BorderRadius.circular(7),
        border: Border.all(color: borderColor.withOpacity(0.75)),
      ),
      clipBehavior: Clip.antiAlias,
      child: url.isNotEmpty
          ? Image.network(
              url,
              fit: BoxFit.cover,
              errorBuilder: (_, __, ___) =>
                  Icon(fallbackIcon, size: 16, color: const Color(0xFF64748B)),
            )
          : Icon(fallbackIcon, size: 16, color: const Color(0xFF64748B)),
    );
  }

  Future<void> _mostrarModalIdentificadosYBitacora() async {
    int tabIdx = 0; // 0: En Vivo, 1: Identificados Hoy, 2: Bitácora
    String query = '';
    bool cargando = true;
    List<Map<String, dynamic>> identificadosHoy = [];
    List<Map<String, dynamic>> bitacoraHoy = [];

    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: const Color(0xFF0F172A),
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
      ),
      builder: (ctx) {
        bool inicioDisparado = false;
        return StatefulBuilder(
          builder: (context, setModalState) {
            Future<void> recargar() async {
              setModalState(() => cargando = true);
              final hoy = DateFormat('yyyy-MM-dd').format(DateTime.now());
              final resIdent = await _api.fetchIdentificadosHoy(fecha: hoy);
              final resBit = await _api.fetchAuditoriaAccesos(
                fechaInicio: hoy,
                fechaFin: hoy,
                limite: 100,
              );
              if (context.mounted) {
                setModalState(() {
                  identificadosHoy = ((resIdent?['data'] as List?) ?? [])
                      .map((e) => Map<String, dynamic>.from(e as Map))
                      .toList();
                  bitacoraHoy = resBit;
                  cargando = false;
                });
              }
            }

            if (!inicioDisparado) {
              inicioDisparado = true;
              recargar();
            }

            final vivos = ((_aforoDetalle['personas_monitoreo'] as List?) ??
                    (_aforoDetalle['personas_presentes'] as List?) ??
                    [])
                .map((e) => Map<String, dynamic>.from(e as Map))
                .toList();

            final List<Map<String, dynamic>> fuente = tabIdx == 0
                ? vivos
                : (tabIdx == 1 ? identificadosHoy : bitacoraHoy);

            final filtrados = fuente.where((item) {
              if (query.isEmpty) return true;
              final q = query.toLowerCase();
              final hay = [
                'id #${item['track_id'] ?? ''}',
                item['nombre'],
                item['nombre_usuario'],
                item['matricula'],
                item['rol'],
                item['rol_usuario'],
                item['nombre_camara'],
                item['camara_nombre'],
              ].whereType<String>().join(' ').toLowerCase();
              return hay.contains(q);
            }).toList();

            return DraggableScrollableSheet(
              initialChildSize: 0.82,
              minChildSize: 0.5,
              maxChildSize: 0.95,
              expand: false,
              builder: (_, scrollCtrl) => Padding(
                padding: const EdgeInsets.fromLTRB(18, 14, 18, 18),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Center(
                      child: Container(
                        width: 40,
                        height: 4,
                        decoration: BoxDecoration(
                          color: Colors.white24,
                          borderRadius: BorderRadius.circular(10),
                        ),
                      ),
                    ),
                    const SizedBox(height: 12),
                    Row(
                      children: [
                        const Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                'Presencia e Identificaciones',
                                style: TextStyle(
                                  fontSize: 17,
                                  fontWeight: FontWeight.bold,
                                  color: Colors.white,
                                ),
                              ),
                              Text(
                                'Comparativa por ID, presentes y bitácora del día',
                                style: TextStyle(fontSize: 11, color: Colors.white60),
                              ),
                            ],
                          ),
                        ),
                        IconButton(
                          tooltip: 'Copiar enlace de reporte imprimible',
                          icon: const Icon(Icons.print_rounded, color: AppTheme.agroCyan),
                          onPressed: () {
                            final hoy = DateFormat('yyyy-MM-dd').format(DateTime.now());
                            final url = _api.getReporteAccesosImpresionUrl(
                              fechaInicio: hoy,
                              fechaFin: hoy,
                            );
                            Clipboard.setData(ClipboardData(text: url));
                            ScaffoldMessenger.of(context).showSnackBar(
                              SnackBar(
                                content: Text('Enlace del reporte imprimible copiado:\n$url'),
                                backgroundColor: AppTheme.agroPrimary,
                              ),
                            );
                          },
                        ),
                        IconButton(
                          icon: const Icon(Icons.refresh_rounded, color: Colors.white70),
                          onPressed: recargar,
                        ),
                      ],
                    ),
                    const SizedBox(height: 10),
                    Row(
                      children: [
                        for (final entry in [
                          (0, 'En Vivo (${vivos.length})'),
                          (1, 'Hoy (${identificadosHoy.length})'),
                          (2, 'Bitácora (${bitacoraHoy.length})'),
                        ])
                          Expanded(
                            child: Padding(
                              padding: const EdgeInsets.symmetric(horizontal: 3),
                              child: ChoiceChip(
                                label: SizedBox(
                                  width: double.infinity,
                                  child: Text(
                                    entry.$2,
                                    textAlign: TextAlign.center,
                                    style: TextStyle(
                                      fontSize: 11,
                                      fontWeight: FontWeight.w700,
                                      color: tabIdx == entry.$1
                                          ? const Color(0xFF020617)
                                          : Colors.white70,
                                    ),
                                  ),
                                ),
                                selected: tabIdx == entry.$1,
                                selectedColor: AppTheme.agroPrimary,
                                backgroundColor: const Color(0xFF0F172A),
                                onSelected: (_) => setModalState(() => tabIdx = entry.$1),
                              ),
                            ),
                          ),
                      ],
                    ),
                    const SizedBox(height: 10),
                    TextField(
                      onChanged: (v) => setModalState(() => query = v.trim()),
                      style: const TextStyle(color: Colors.white, fontSize: 13),
                      decoration: InputDecoration(
                        hintText: 'Buscar ID #, nombre, matrícula o rol...',
                        hintStyle: const TextStyle(color: Color(0xFF64748B), fontSize: 12),
                        prefixIcon: const Icon(Icons.search_rounded, size: 18, color: Color(0xFF94A3B8)),
                        filled: true,
                        fillColor: const Color(0xFF0F172A),
                        contentPadding: const EdgeInsets.symmetric(vertical: 10),
                        border: OutlineInputBorder(
                          borderRadius: BorderRadius.circular(12),
                          borderSide: const BorderSide(color: Color(0xFF1E293B)),
                        ),
                        enabledBorder: OutlineInputBorder(
                          borderRadius: BorderRadius.circular(12),
                          borderSide: const BorderSide(color: Color(0xFF1E293B)),
                        ),
                      ),
                    ),
                    const SizedBox(height: 10),
                    Expanded(
                      child: cargando && tabIdx != 0
                          ? const Center(child: CircularProgressIndicator())
                          : filtrados.isEmpty
                              ? const Center(
                                  child: Text(
                                    'No hay registros para mostrar.',
                                    style: TextStyle(color: Color(0xFF64748B), fontSize: 13),
                                  ),
                                )
                              : ListView.builder(
                                  controller: scrollCtrl,
                                  itemCount: filtrados.length,
                                  itemBuilder: (_, i) {
                                    final item = filtrados[i];
                                    if (tabIdx == 2) {
                                      final tipo = item['tipo_evento']?.toString() ?? 'ENTRADA';
                                      final fecha = (item['fecha_hora']?.toString() ?? '')
                                          .replaceAll('T', ' ');
                                      final hora = fecha.length >= 19 ? fecha.substring(11, 19) : fecha;
                                      return Container(
                                        margin: const EdgeInsets.only(bottom: 7),
                                        padding: const EdgeInsets.all(10),
                                        decoration: BoxDecoration(
                                          color: const Color(0xFF0F172A),
                                          borderRadius: BorderRadius.circular(10),
                                          border: Border.all(color: const Color(0xFF1E293B)),
                                        ),
                                        child: Row(
                                          children: [
                                            _buildThumbFoto(
                                              _resolverUrlImagen(item['captura_url']?.toString()),
                                              Icons.badge_outlined,
                                              tipo == 'ENTRADA' ? AppTheme.agroPrimary : AppTheme.dangerRed,
                                            ),
                                            const SizedBox(width: 10),
                                            Expanded(
                                              child: Column(
                                                crossAxisAlignment: CrossAxisAlignment.start,
                                                children: [
                                                  Text(
                                                    '${item['nombre_usuario'] ?? 'Desconocido'} (${item['matricula'] ?? '--'})',
                                                    style: const TextStyle(
                                                      fontSize: 12,
                                                      fontWeight: FontWeight.w700,
                                                      color: Colors.white,
                                                    ),
                                                  ),
                                                  Text(
                                                    '$tipo • ${item['nombre_camara'] ?? 'Cámara'} • $hora',
                                                    style: const TextStyle(
                                                      fontSize: 10,
                                                      color: Color(0xFF94A3B8),
                                                    ),
                                                  ),
                                                ],
                                              ),
                                            ),
                                            Text(
                                              '${(item['nivel_confianza'] ?? 0)}%',
                                              style: AppTheme.monoStyle(
                                                fontSize: 11,
                                                fontWeight: FontWeight.w700,
                                                color: tipo == 'ENTRADA'
                                                    ? AppTheme.agroPrimary
                                                    : AppTheme.dangerRed,
                                              ),
                                            ),
                                          ],
                                        ),
                                      );
                                    }
                                    return _buildMiniTarjetaSujeto(item, esVivo: tabIdx == 0);
                                  },
                                ),
                    ),
                  ],
                ),
              ),
            );
          },
        );
      },
    );
  }

  void _mostrarModalConfiguracionAforo() {
    String modoSeleccionado = _aforoDetalle['modo_camara'] as String? ?? 'LABORATORIO';
    int aforoMaximo = _aforoDetalle['aforo_maximo'] as int? ??
        (_resumen.aforoMaximo > 0 ? _resumen.aforoMaximo : 25);
    bool guardando = false;

    showModalBottomSheet(
      context: context,
      backgroundColor: const Color(0xFF0F172A),
      isScrollControlled: true,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
      ),
      builder: (ctx) => StatefulBuilder(
        builder: (context, setModalState) {
          return Padding(
            padding: EdgeInsets.only(
              left: 20,
              right: 20,
              top: 20,
              bottom: MediaQuery.of(context).viewInsets.bottom + 24,
            ),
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
                const SizedBox(height: 16),
                Row(
                  children: [
                    Container(
                      padding: const EdgeInsets.all(8),
                      decoration: BoxDecoration(
                        color: AppTheme.agroPrimary.withOpacity(0.15),
                        borderRadius: BorderRadius.circular(10),
                      ),
                      child: const Icon(Icons.tune_rounded,
                          color: AppTheme.agroPrimary, size: 22),
                    ),
                    const SizedBox(width: 12),
                    const Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            'Configuración de Aforo',
                            style: TextStyle(
                              fontSize: 16,
                              fontWeight: FontWeight.bold,
                              color: Colors.white,
                            ),
                          ),
                          Text(
                            'Cámara fuente de detección y límite nominal',
                            style: TextStyle(
                              fontSize: 12,
                              color: Color(0xFF94A3B8),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 20),
                const Text(
                  'CÁMARA DE DETECCIÓN Y RASTREO:',
                  style: TextStyle(
                    fontSize: 11,
                    fontWeight: FontWeight.w700,
                    color: Color(0xFF94A3B8),
                    letterSpacing: 1.0,
                  ),
                ),
                const SizedBox(height: 10),
                _buildOpcionCamara(
                  modoSeleccionado: modoSeleccionado,
                  modo: 'LABORATORIO',
                  titulo: 'Cámara 2 — Supervisión de Mesas',
                  subtitulo: 'Monitoreo interno en mesas de trabajo (192.168.43.223)',
                  icono: Icons.science_rounded,
                  onSelect: () => setModalState(() => modoSeleccionado = 'LABORATORIO'),
                ),
                const SizedBox(height: 8),
                _buildOpcionCamara(
                  modoSeleccionado: modoSeleccionado,
                  modo: 'ACCESO',
                  titulo: 'Cámara 1 — Puerta de Acceso',
                  subtitulo: 'Conteo en puerta principal del laboratorio (192.168.43.233)',
                  icono: Icons.door_front_door_rounded,
                  onSelect: () => setModalState(() => modoSeleccionado = 'ACCESO'),
                ),
                const SizedBox(height: 8),
                _buildOpcionCamara(
                  modoSeleccionado: modoSeleccionado,
                  modo: 'FUSION',
                  titulo: 'Fusión Multicámara Inteligente',
                  subtitulo: 'Suma coordinada de personas únicas en ambas cámaras',
                  icono: Icons.hub_rounded,
                  onSelect: () => setModalState(() => modoSeleccionado = 'FUSION'),
                ),
                const SizedBox(height: 20),
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    const Text(
                      'CAPACIDAD MÁXIMA DE AFORO:',
                      style: TextStyle(
                        fontSize: 11,
                        fontWeight: FontWeight.w700,
                        color: Color(0xFF94A3B8),
                        letterSpacing: 1.0,
                      ),
                    ),
                    Container(
                      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                      decoration: BoxDecoration(
                        color: AppTheme.agroPrimary.withOpacity(0.15),
                        borderRadius: BorderRadius.circular(8),
                      ),
                      child: Text(
                        '$aforoMaximo personas',
                        style: AppTheme.monoStyle(
                          fontSize: 13,
                          fontWeight: FontWeight.bold,
                          color: AppTheme.agroPrimary,
                        ),
                      ),
                    ),
                  ],
                ),
                SliderTheme(
                  data: SliderTheme.of(context).copyWith(
                    activeTrackColor: AppTheme.agroPrimary,
                    inactiveTrackColor: const Color(0xFF334155),
                    thumbColor: AppTheme.agroPrimary,
                    overlayColor: AppTheme.agroPrimary.withOpacity(0.2),
                  ),
                  child: Slider(
                    value: aforoMaximo.toDouble(),
                    min: 5,
                    max: 50,
                    divisions: 45,
                    label: '$aforoMaximo personas',
                    onChanged: (val) {
                      setModalState(() => aforoMaximo = val.round());
                    },
                  ),
                ),
                const SizedBox(height: 16),
                SizedBox(
                  width: double.infinity,
                  height: 48,
                  child: ElevatedButton(
                    style: ElevatedButton.styleFrom(
                      backgroundColor: AppTheme.agroPrimary,
                      foregroundColor: const Color(0xFF0F172A),
                      shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(12),
                      ),
                    ),
                    onPressed: guardando
                        ? null
                        : () async {
                            setModalState(() => guardando = true);
                            final ok = await _api.actualizarConfiguracionAforo(
                              modoCamara: modoSeleccionado,
                              aforoMaximo: aforoMaximo,
                            );
                            if (context.mounted) {
                              Navigator.pop(context);
                              if (ok) {
                                _pollAforoEnTiempoReal();
                                ScaffoldMessenger.of(context).showSnackBar(
                                  const SnackBar(
                                    content: Text('Configuración de aforo actualizada con éxito'),
                                    backgroundColor: AppTheme.agroPrimary,
                                    duration: Duration(seconds: 2),
                                  ),
                                );
                              }
                            }
                          },
                    child: guardando
                        ? const SizedBox(
                            width: 20,
                            height: 20,
                            child: CircularProgressIndicator(
                              strokeWidth: 2,
                              color: Color(0xFF0F172A),
                            ),
                          )
                        : const Text(
                            'GUARDAR CONFIGURACIÓN',
                            style: TextStyle(
                              fontWeight: FontWeight.bold,
                              letterSpacing: 1.0,
                            ),
                          ),
                  ),
                ),
              ],
            ),
          );
        },
      ),
    );
  }

  Widget _buildOpcionCamara({
    required String modoSeleccionado,
    required String modo,
    required String titulo,
    required String subtitulo,
    required IconData icono,
    required VoidCallback onSelect,
  }) {
    final bool esActivo = modoSeleccionado == modo;
    return InkWell(
      onTap: onSelect,
      borderRadius: BorderRadius.circular(12),
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
        decoration: BoxDecoration(
          color: esActivo
              ? AppTheme.agroPrimary.withOpacity(0.12)
              : const Color(0xFF1E293B),
          borderRadius: BorderRadius.circular(12),
          border: Border.all(
            color: esActivo ? AppTheme.agroPrimary : const Color(0xFF334155),
            width: esActivo ? 1.5 : 1.0,
          ),
        ),
        child: Row(
          children: [
            Icon(icono,
                color: esActivo ? AppTheme.agroPrimary : const Color(0xFF94A3B8),
                size: 22),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    titulo,
                    style: TextStyle(
                      fontSize: 13,
                      fontWeight: FontWeight.w700,
                      color: esActivo ? Colors.white : const Color(0xFFCBD5E1),
                    ),
                  ),
                  const SizedBox(height: 2),
                  Text(
                    subtitulo,
                    style: const TextStyle(
                      fontSize: 11,
                      color: Color(0xFF64748B),
                    ),
                  ),
                ],
              ),
            ),
            if (esActivo)
              const Icon(Icons.check_circle_rounded,
                  color: AppTheme.agroPrimary, size: 20),
          ],
        ),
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

    return LayoutBuilder(
      builder: (context, constraints) {
        final bool isTablet = constraints.maxWidth >= 768;

        return RefreshIndicator(
          onRefresh: _cargarDatos,
          color: AppTheme.agroPrimary,
          backgroundColor: AppTheme.surfaceDark,
          child: SingleChildScrollView(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: EdgeInsets.symmetric(
              horizontal: isTablet ? 24 : 16,
              vertical: isTablet ? 16 : 12,
            ),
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
            const SizedBox(height: 10),

            // =================================================================
            // Badge Dinámico del Modo Híbrido (Solo personal autorizado)
            // =================================================================
            if (!widget.esAlumno) ...[
              Builder(
                builder: (context) {
                  final bool esNube = _estadoHibrido['nube_disponible'] == true;
                  final String modoStr = esNube ? 'NUBE ONLINE (SUPABASE)' : 'MODO LOCAL (EDGE SQLITE)';
                  final Color colorModo = esNube ? AppTheme.agroPrimary : const Color(0xFFF59E0B);

                  return Container(
                    margin: const EdgeInsets.only(bottom: 14),
                    padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                    decoration: BoxDecoration(
                      color: colorModo.withOpacity(0.12),
                      borderRadius: BorderRadius.circular(12),
                      border: Border.all(color: colorModo.withOpacity(0.4)),
                    ),
                    child: Row(
                      children: [
                        Container(
                          padding: const EdgeInsets.all(6),
                          decoration: BoxDecoration(
                            color: colorModo.withOpacity(0.2),
                            shape: BoxShape.circle,
                          ),
                          child: Icon(
                            esNube ? Icons.cloud_done_rounded : Icons.cloud_off_rounded,
                            color: colorModo,
                            size: 16,
                          ),
                        ),
                        const SizedBox(width: 10),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Row(
                                children: [
                                  Container(
                                    width: 6,
                                    height: 6,
                                    decoration: BoxDecoration(
                                      color: colorModo,
                                      shape: BoxShape.circle,
                                    ),
                                  ),
                                  const SizedBox(width: 6),
                                  Text(
                                    modoStr,
                                    style: AppTheme.monoStyle(
                                      fontSize: 10.5,
                                      fontWeight: FontWeight.w800,
                                      color: colorModo,
                                    ),
                                  ),
                                ],
                              ),
                              const SizedBox(height: 2),
                              Text(
                                esNube
                                    ? 'Base de datos Supabase conectada'
                                    : 'Resiliencia offline activa • Sin conexión exterior',
                                style: const TextStyle(fontSize: 9.5, color: Color(0xFF94A3B8)),
                                overflow: TextOverflow.ellipsis,
                              ),
                            ],
                          ),
                        ),
                        InkWell(
                          onTap: _sincronizandoHibrido ? null : _sincronizarAhora,
                          borderRadius: BorderRadius.circular(8),
                          child: Container(
                            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                            decoration: BoxDecoration(
                              color: Colors.white.withOpacity(0.08),
                              borderRadius: BorderRadius.circular(8),
                              border: Border.all(color: Colors.white24),
                            ),
                            child: _sincronizandoHibrido
                                ? const SizedBox(
                                    width: 14,
                                    height: 14,
                                    child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white70),
                                  )
                                : const Row(
                                    mainAxisSize: MainAxisSize.min,
                                    children: [
                                      Icon(Icons.sync_rounded, color: Colors.white, size: 14),
                                      SizedBox(width: 4),
                                      Text(
                                        'Sincronizar',
                                        style: TextStyle(fontSize: 10, color: Colors.white, fontWeight: FontWeight.w700),
                                      ),
                                    ],
                                  ),
                          ),
                        ),
                      ],
                    ),
                  );
                },
              ),
              const SizedBox(height: 16),
            ] else
              const SizedBox(height: 8),

            // =================================================================
            // 2. Banner de Estado Crítico / Semaforización (Solo personal autorizado)
            // =================================================================
            if (!widget.esAlumno && _resumen.totalCaducados > 0)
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
            // 3. HU2 - Criterio 1: Indicador de Aforo y Cámaras (Responsive + RBAC)
            // =================================================================
            if (isTablet && !widget.esAlumno) ...[
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Expanded(child: _buildAforoCard()),
                  const SizedBox(width: 16),
                  Expanded(child: _buildCamarasStatusCard()),
                ],
              ),
              const SizedBox(height: 14),
            ] else ...[
              _buildAforoCard(),
            ],

            // =================================================================
            // 4. Grid de Métricas Principales (Solo personal autorizado)
            // =================================================================
            if (!widget.esAlumno) ...[
              if (isTablet)
                Row(
                  children: [
                    Expanded(
                      child: _buildKpiCard(
                        title: 'Aforo / Accesos',
                        value: '${_resumen.totalAccesos}',
                        icon: Icons.badge_outlined,
                        color: AppTheme.agroPrimary,
                        subtitle: '${_resumen.accesosDenegados} denegados',
                        onTap: _mostrarModalIdentificadosYBitacora,
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: _buildKpiCard(
                        title: 'Alertas Totales',
                        value: '${_resumen.totalAlertas}',
                        icon: Icons.shield_outlined,
                        color: AppTheme.dangerRed,
                        subtitle: '${_resumen.alertasPendientes} activas',
                        onTap: () => widget.onNavigate(3),
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: _buildKpiCard(
                        title: 'Reactivos Críticos',
                        value: '${_resumen.totalCaducados}',
                        icon: Icons.science_outlined,
                        color: AppTheme.warningAmber,
                        subtitle: 'Bloqueados para uso',
                        onTap: () => widget.onNavigate(2),
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: _buildKpiCard(
                        title: 'Instrumental ArUco',
                        value: '${_resumen.instrumentosAruco}',
                        icon: Icons.qr_code_scanner_rounded,
                        color: AppTheme.agroCyan,
                        subtitle: 'Supervisión en vivo',
                        onTap: () => widget.onNavigate(1),
                      ),
                    ),
                  ],
                )
              else ...[
                Row(
                  children: [
                    _buildKpiCard(
                      title: 'Aforo / Accesos',
                      value: '${_resumen.totalAccesos}',
                      icon: Icons.badge_outlined,
                      color: AppTheme.agroPrimary,
                      subtitle: '${_resumen.accesosDenegados} denegados',
                      onTap: _mostrarModalIdentificadosYBitacora,
                    ),
                    const SizedBox(width: 12),
                    _buildKpiCard(
                      title: 'Alertas Totales',
                      value: '${_resumen.totalAlertas}',
                      icon: Icons.shield_outlined,
                      color: AppTheme.dangerRed,
                      subtitle: '${_resumen.alertasPendientes} activas',
                      onTap: () => widget.onNavigate(3),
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
                      onTap: () => widget.onNavigate(2),
                    ),
                    const SizedBox(width: 12),
                    _buildKpiCard(
                      title: 'Instrumental ArUco',
                      value: '${_resumen.instrumentosAruco}',
                      icon: Icons.qr_code_scanner_rounded,
                      color: AppTheme.agroCyan,
                      subtitle: 'Supervisión en vivo',
                      onTap: () => widget.onNavigate(1),
                    ),
                  ],
                ),
              ],
              const SizedBox(height: 20),
            ],

            // 5. HU2 - Criterio 2: Tarjeta con Estado de Cámaras IP (Solo personal autorizado)
            if (!isTablet && !widget.esAlumno)
              _buildCamarasStatusCard(),

            // =================================================================
            // 6. HU2 - Criterio 3: Accesos Rápidos (Insumos, Alertas, Usuarios)
            // =================================================================
            _buildAccesosDirectos(),
            if (!widget.esAlumno) ...[
              const SizedBox(height: 22),

              // =================================================================
              // 7. Últimas Alertas e Incidentes (Solo personal autorizado)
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
                  Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      InkWell(
                        onTap: () => _dispararAlertaZonaRoja(
                          'Acceso no acreditado detectado por cámara en Zona Roja de Microbiología (Riesgo Biológico).',
                        ),
                        borderRadius: BorderRadius.circular(6),
                        child: Container(
                          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                          decoration: BoxDecoration(
                            color: AppTheme.dangerRed.withOpacity(0.15),
                            borderRadius: BorderRadius.circular(6),
                            border: Border.all(color: AppTheme.dangerRed.withOpacity(0.4)),
                          ),
                          child: const Row(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              Icon(Icons.vibration_rounded, color: AppTheme.dangerRed, size: 12),
                              SizedBox(width: 4),
                              Text(
                                'Test Zona Roja',
                                style: TextStyle(fontSize: 10, color: AppTheme.dangerRed, fontWeight: FontWeight.bold),
                              ),
                            ],
                          ),
                        ),
                      ),
                      const SizedBox(width: 6),
                      TextButton(
                        onPressed: () => widget.onNavigate(3),
                        child: const Text('Ver todas',
                            style: TextStyle(fontSize: 12, color: AppTheme.agroPrimary)),
                      ),
                    ],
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
                    onTap: () {
                      Navigator.push(
                        context,
                        MaterialPageRoute(builder: (_) => EvidenciaForenseScreen(alerta: alerta)),
                      ).then((_) => _cargarDatos());
                    },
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
            ] else
              const SizedBox(height: 16),
          ],
        ),
      ),
    );
      },
    );
  }
}
