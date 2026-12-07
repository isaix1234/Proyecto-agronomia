import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:intl/intl.dart';
import '../models/insumo.dart';
import '../services/api_service.dart';
import '../theme/app_theme.dart';
import '../widgets/glass_card.dart';
import '../widgets/status_badge.dart';

/// Pantalla de Gestión de Insumos, Trazabilidad de Lotes y Semaforización de Caducidades
class InsumosScreen extends StatefulWidget {
  const InsumosScreen({super.key});

  @override
  State<InsumosScreen> createState() => _InsumosScreenState();
}

class _InsumosScreenState extends State<InsumosScreen> {
  final ApiService _api = ApiService();
  List<Insumo> _insumos = [];
  bool _isLoading = true;
  String _filtroCaducidad = 'todos';
  String _tipoFiltro = '';
  String _busqueda = '';

  // Modo Trazabilidad ISO/IEC 17025
  int _tabVistaInsumos = 0; // 0 = Catálogo, 1 = Trazabilidad de Movimientos
  List<Map<String, dynamic>> _movimientos = [];
  bool _cargandoMovs = false;
  String _filtroTipoMov = '';

  @override
  void initState() {
    super.initState();
    _cargarInsumos();
  }

  Future<void> _cargarInsumos() async {
    setState(() => _isLoading = true);
    final lista = await _api.fetchInsumos(
      filtroCaducidad: _filtroCaducidad == 'todos' ? null : _filtroCaducidad,
      tipo: _tipoFiltro.isEmpty ? null : _tipoFiltro,
    );
    if (mounted) {
      setState(() {
        _insumos = lista;
        _isLoading = false;
      });
    }
  }

  Future<void> _cargarMovimientos() async {
    setState(() => _cargandoMovs = true);
    final movs = await _api.fetchMovimientosInsumos(tipo: _filtroTipoMov.isEmpty ? null : _filtroTipoMov);
    if (mounted) {
      setState(() {
        _movimientos = movs;
        _cargandoMovs = false;
      });
    }
  }

  List<Insumo> get _insumosFiltrados {
    if (_busqueda.isEmpty) return _insumos;
    final q = _busqueda.toLowerCase();
    return _insumos.where((i) {
      return i.nombre.toLowerCase().contains(q) ||
          i.codigoSku.toLowerCase().contains(q) ||
          (i.numeroLote?.toLowerCase().contains(q) ?? false);
    }).toList();
  }

  int get _conteoCaducados => _insumos.where((i) => i.esCaducado).length;
  int get _conteoPorVencer => _insumos.where((i) => i.esPorVencer).length;
  int get _conteoVigentes => _insumos.where((i) => i.esVigente).length;

  void _mostrarModalDetalles(Insumo insumo) {
    showModalBottomSheet(
      context: context,
      backgroundColor: AppTheme.surfaceDark,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
      ),
      builder: (ctx) {
        return Padding(
          padding: const EdgeInsets.all(20),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  StatusBadge.caducidad(insumo.estadoCaducidad, diasRestantes: insumo.diasRestantes),
                  Text(
                    insumo.codigoSku,
                    style: AppTheme.monoStyle(fontSize: 12, color: const Color(0xFF94A3B8)),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              Text(
                insumo.nombre,
                style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700, color: Colors.white),
              ),
              const SizedBox(height: 14),

              // Metadatos
              Row(
                children: [
                  Expanded(
                    child: _buildModalItem('Lote', insumo.numeroLote ?? 'S/L'),
                  ),
                  Expanded(
                    child: _buildModalItem('Caducidad', insumo.fechaCaducidad ?? 'N/A'),
                  ),
                ],
              ),
              const SizedBox(height: 10),
              Row(
                children: [
                  Expanded(
                    child: _buildModalItem('Stock', '${insumo.stockActual} ${insumo.unidadMedida}'),
                  ),
                  Expanded(
                    child: _buildModalItem('Almacén', insumo.temperaturaAlmacen),
                  ),
                ],
              ),
              if (insumo.idArucoAsociado != null) ...[
                const SizedBox(height: 10),
                _buildModalItem('Marcador ArUco ID', '#${insumo.idArucoAsociado} (Fiduciario en mesa)'),
              ],
              const SizedBox(height: 20),

              // Botón de acción: Registrar Movimiento
              SizedBox(
                width: double.infinity,
                child: ElevatedButton.icon(
                  onPressed: () {
                    Navigator.pop(ctx);
                    _mostrarDialogoMovimiento(insumo);
                  },
                  icon: const Icon(Icons.swap_horiz_rounded),
                  label: const Text('Registrar Movimiento / Merma'),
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
        );
      },
    );
  }

  Widget _buildModalItem(String label, String value) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(label, style: const TextStyle(fontSize: 11, color: Color(0xFF64748B))),
        const SizedBox(height: 2),
        Text(value, style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600, color: Colors.white)),
      ],
    );
  }

  void _mostrarDialogoMovimiento(Insumo insumo) async {
    final cantidadCtrl = TextEditingController(text: '1.0');
    final motivoCtrl = TextEditingController(text: 'Práctica académica');
    String tipoMov = insumo.esCaducado ? 'MERMA' : 'USO_PRACTICA';
    final scaffold = ScaffoldMessenger.of(context);

    // Consultar docente detectado por visión en el laboratorio
    final Map<String, dynamic>? docenteActivo = await _api.fetchDocenteActivo();
    if (docenteActivo != null && !insumo.esCaducado) {
      motivoCtrl.text = 'Práctica supervisada por ${docenteActivo['nombre_completo']}';
    }

    if (!mounted) return;

    showDialog(
      context: context,
      builder: (dCtx) {
        return StatefulBuilder(
          builder: (context, setModalState) {
            return AlertDialog(
              backgroundColor: AppTheme.surfaceDark,
              title: Text('Movimiento: ${insumo.codigoSku}', style: const TextStyle(fontSize: 16)),
              content: SingleChildScrollView(
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    if (insumo.esCaducado)
                      Container(
                        padding: const EdgeInsets.all(10),
                        margin: const EdgeInsets.only(bottom: 12),
                        decoration: BoxDecoration(
                          color: AppTheme.dangerRedBg,
                          borderRadius: BorderRadius.circular(8),
                          border: Border.all(color: AppTheme.dangerRed.withValues(alpha: 0.5)),
                        ),
                        child: const Text(
                          '⚠️ REACTIVO CADUCADO: Solo se permite transacción de MERMA por normativa de bioseguridad.',
                          style: TextStyle(fontSize: 11, color: Color(0xFFFCA5A5)),
                        ),
                      ),

                    if (docenteActivo != null)
                      Container(
                        padding: const EdgeInsets.all(8),
                        margin: const EdgeInsets.only(bottom: 12),
                        decoration: BoxDecoration(
                          color: AppTheme.agroPrimaryDark.withValues(alpha: 0.3),
                          borderRadius: BorderRadius.circular(8),
                          border: Border.all(color: AppTheme.agroPrimary.withValues(alpha: 0.5)),
                        ),
                        child: Row(
                          children: [
                            const Icon(Icons.verified_user_rounded, color: AppTheme.agroPrimary, size: 18),
                            const SizedBox(width: 8),
                            Expanded(
                              child: Text(
                                'Docente activo detectado:\n${docenteActivo['nombre_completo']} (${docenteActivo['rol'] ?? 'Docente'})',
                                style: const TextStyle(fontSize: 11, color: Colors.white, fontWeight: FontWeight.w600),
                              ),
                            ),
                          ],
                        ),
                      ),

                    if (insumo.esCaducado)
                      Container(
                        margin: const EdgeInsets.only(bottom: 12),
                        padding: const EdgeInsets.all(10),
                        decoration: BoxDecoration(
                          color: AppTheme.dangerRedBg,
                          borderRadius: BorderRadius.circular(8),
                          border: Border.all(color: AppTheme.dangerRed.withOpacity(0.5)),
                        ),
                        child: Row(
                          children: [
                            const Icon(Icons.block_rounded, color: AppTheme.dangerRed, size: 20),
                            const SizedBox(width: 8),
                            Expanded(
                              child: Text(
                                'BLOQUEO DE BIOSEGURIDAD: Reactivo caducado (${insumo.fechaCaducidad}). Prohibido su despacho o uso en prácticas. Únicamente se permite darlo de baja como MERMA.',
                                style: const TextStyle(fontSize: 11, color: Color(0xFFFCA5A5), fontWeight: FontWeight.w600),
                              ),
                            ),
                          ],
                        ),
                      ),

                    DropdownButtonFormField<String>(
                      initialValue: tipoMov,
                      dropdownColor: AppTheme.surfaceElevated,
                      decoration: const InputDecoration(labelText: 'Tipo de Movimiento'),
                      items: [
                        if (!insumo.esCaducado) ...[
                          const DropdownMenuItem(value: 'USO_PRACTICA', child: Text('Uso en Práctica')),
                          const DropdownMenuItem(value: 'SALIDA', child: Text('Salida / Despacho')),
                          const DropdownMenuItem(value: 'ENTRADA', child: Text('Entrada / Reabastecimiento')),
                        ],
                        const DropdownMenuItem(value: 'MERMA', child: Text('Baja por Merma / Caducado')),
                      ],
                      onChanged: (val) {
                        if (val != null) setModalState(() => tipoMov = val);
                      },
                    ),
                    const SizedBox(height: 12),
                    TextField(
                      controller: cantidadCtrl,
                      keyboardType: const TextInputType.numberWithOptions(decimal: true),
                      decoration: InputDecoration(
                        labelText: 'Cantidad (${insumo.unidadMedida})',
                      ),
                    ),
                    const SizedBox(height: 12),
                    TextField(
                      controller: motivoCtrl,
                      decoration: const InputDecoration(labelText: 'Motivo o Observación'),
                    ),
                  ],
                ),
              ),
              actions: [
                TextButton(
                  onPressed: () => Navigator.pop(dCtx),
                  child: const Text('Cancelar', style: TextStyle(color: Colors.white60)),
                ),
                ElevatedButton(
                  onPressed: () async {
                    final cant = double.tryParse(cantidadCtrl.text) ?? 1.0;
                    Navigator.pop(dCtx);

                    final res = await _api.registrarMovimiento(
                      idInsumo: insumo.id,
                      tipoMovimiento: tipoMov,
                      cantidad: cant,
                      motivo: motivoCtrl.text,
                      idUsuario: docenteActivo != null ? (docenteActivo['id'] as int?) : null,
                    );

                    scaffold.showSnackBar(
                      SnackBar(
                        content: Text(res['message']),
                        backgroundColor: res['success'] ? AppTheme.agroPrimaryDark : AppTheme.dangerRed,
                      ),
                    );
                    _cargarInsumos();
                  },
                  style: ElevatedButton.styleFrom(
                    backgroundColor: AppTheme.agroPrimary,
                    foregroundColor: Colors.white,
                  ),
                  child: const Text('Confirmar'),
                ),
              ],
            );
          },
        );
      },
    );
  }

  void _mostrarModalNuevoInsumo(BuildContext context) {
    final scaffold = ScaffoldMessenger.of(context);
    final formKey = GlobalKey<FormState>();

    String tipo = 'REACTIVO';
    final nombreCtrl = TextEditingController();
    final skuCtrl = TextEditingController(text: 'REACT-AGRO-${DateTime.now().millisecondsSinceEpoch % 10000}');
    final stockCtrl = TextEditingController(text: '1.0');
    String unidad = 'kg';
    final loteCtrl = TextEditingController(text: 'LT-${DateTime.now().year}-AGR-01');
    DateTime? fechaCaducidad = DateTime.now().add(const Duration(days: 365));
    String tempAlmacen = 'Ambiente';
    int zonaOrigen = 2; // Zona 2 Amarilla Suelos por defecto
    final arucoCtrl = TextEditingController();
    bool guardando = false;

    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (bCtx) {
        return StatefulBuilder(
          builder: (context, setModalState) {
            return Padding(
              padding: EdgeInsets.only(bottom: MediaQuery.of(context).viewInsets.bottom),
              child: Container(
                constraints: BoxConstraints(maxHeight: MediaQuery.of(context).size.height * 0.85),
                decoration: const BoxDecoration(
                  color: AppTheme.surfaceDark,
                  borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
                  border: Border(top: BorderSide(color: AppTheme.borderSubtle)),
                ),
                padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 16),
                child: Form(
                  key: formKey,
                  child: SingleChildScrollView(
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Center(
                          child: Container(
                            width: 36,
                            height: 4,
                            decoration: BoxDecoration(
                              color: Colors.white24,
                              borderRadius: BorderRadius.circular(2),
                            ),
                          ),
                        ),
                        const SizedBox(height: 12),
                        Row(
                          children: [
                            Container(
                              padding: const EdgeInsets.all(8),
                              decoration: BoxDecoration(
                                color: AppTheme.agroPrimary.withOpacity(0.15),
                                borderRadius: BorderRadius.circular(10),
                              ),
                              child: const Icon(Icons.add_box_rounded, color: AppTheme.agroPrimary, size: 20),
                            ),
                            const SizedBox(width: 12),
                            const Expanded(
                              child: Text(
                                'Registrar Nuevo Insumo',
                                style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold, color: Colors.white),
                              ),
                            ),
                            IconButton(
                              icon: const Icon(Icons.close_rounded, color: Colors.white60),
                              onPressed: () => Navigator.pop(bCtx),
                            ),
                          ],
                        ),
                        const SizedBox(height: 16),

                        // Tipo de Insumo
                        DropdownButtonFormField<String>(
                          initialValue: tipo,
                          dropdownColor: AppTheme.surfaceElevated,
                          decoration: const InputDecoration(labelText: 'Tipo de Insumo / Material'),
                          items: const [
                            DropdownMenuItem(value: 'REACTIVO', child: Text('🧪 Reactivo Químico')),
                            DropdownMenuItem(value: 'INSTRUMENTO_DIGITAL', child: Text('📟 Instrumental de Precisión')),
                            DropdownMenuItem(value: 'VIDRIERIA', child: Text('🧪 Vidriería de Laboratorio')),
                          ],
                          onChanged: (val) {
                            if (val != null) {
                              setModalState(() {
                                tipo = val;
                                if (tipo == 'REACTIVO') {
                                  skuCtrl.text = 'REACT-AGRO-${DateTime.now().millisecondsSinceEpoch % 10000}';
                                  unidad = 'kg';
                                } else if (tipo == 'INSTRUMENTO_DIGITAL') {
                                  skuCtrl.text = 'INST-DIG-${DateTime.now().millisecondsSinceEpoch % 10000}';
                                  unidad = 'unidad';
                                } else {
                                  skuCtrl.text = 'VIDR-LAB-${DateTime.now().millisecondsSinceEpoch % 10000}';
                                  unidad = 'unidad';
                                }
                              });
                            }
                          },
                        ),
                        const SizedBox(height: 12),

                        // Nombre
                        TextFormField(
                          controller: nombreCtrl,
                          decoration: const InputDecoration(
                            labelText: 'Nombre del Insumo / Reactivo *',
                            hintText: 'Ej. Sulfato de Cobre Pentahidratado 99%',
                          ),
                          validator: (val) => (val == null || val.trim().isEmpty) ? 'Ingrese el nombre' : null,
                        ),
                        const SizedBox(height: 12),

                        // SKU y Botón Sugerir
                        Row(
                          children: [
                            Expanded(
                              child: TextFormField(
                                controller: skuCtrl,
                                decoration: const InputDecoration(
                                  labelText: 'Código SKU *',
                                  hintText: 'SKU único',
                                ),
                                validator: (val) => (val == null || val.trim().isEmpty) ? 'Requerido' : null,
                              ),
                            ),
                            const SizedBox(width: 8),
                            IconButton(
                              icon: const Icon(Icons.auto_fix_high_rounded, color: AppTheme.agroPrimaryLight),
                              tooltip: 'Auto-generar SKU',
                              onPressed: () {
                                setModalState(() {
                                  skuCtrl.text = '${tipo.substring(0, 4)}-${DateTime.now().millisecondsSinceEpoch % 10000}';
                                });
                              },
                            ),
                          ],
                        ),
                        const SizedBox(height: 12),

                        // Stock Inicial y Unidad de Medida
                        Row(
                          children: [
                            Expanded(
                              flex: 2,
                              child: TextFormField(
                                controller: stockCtrl,
                                keyboardType: const TextInputType.numberWithOptions(decimal: true),
                                decoration: const InputDecoration(labelText: 'Stock Inicial *'),
                                validator: (val) => (double.tryParse(val ?? '') == null) ? 'Inválido' : null,
                              ),
                            ),
                            const SizedBox(width: 12),
                            Expanded(
                              flex: 2,
                              child: DropdownButtonFormField<String>(
                                initialValue: unidad,
                                dropdownColor: AppTheme.surfaceElevated,
                                decoration: const InputDecoration(labelText: 'Unidad'),
                                items: const [
                                  DropdownMenuItem(value: 'kg', child: Text('kg')),
                                  DropdownMenuItem(value: 'g', child: Text('g')),
                                  DropdownMenuItem(value: 'L', child: Text('L')),
                                  DropdownMenuItem(value: 'ml', child: Text('ml')),
                                  DropdownMenuItem(value: 'frasco', child: Text('frasco')),
                                  DropdownMenuItem(value: 'unidad', child: Text('unidad')),
                                ],
                                onChanged: (val) {
                                  if (val != null) setModalState(() => unidad = val);
                                },
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 12),

                        // Lote y Temperatura de Almacén
                        Row(
                          children: [
                            Expanded(
                              child: TextFormField(
                                controller: loteCtrl,
                                decoration: const InputDecoration(labelText: 'Número de Lote'),
                              ),
                            ),
                            const SizedBox(width: 12),
                            Expanded(
                              child: DropdownButtonFormField<String>(
                                initialValue: tempAlmacen,
                                dropdownColor: AppTheme.surfaceElevated,
                                decoration: const InputDecoration(labelText: 'Almacén'),
                                items: const [
                                  DropdownMenuItem(value: 'Ambiente', child: Text('Ambiente')),
                                  DropdownMenuItem(value: 'Refrigeración (2-8°C)', child: Text('2-8°C')),
                                  DropdownMenuItem(value: 'Congelación (-20°C)', child: Text('-20°C')),
                                ],
                                onChanged: (val) {
                                  if (val != null) setModalState(() => tempAlmacen = val);
                                },
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 12),

                        // Fecha de Caducidad (DatePicker)
                        if (tipo == 'REACTIVO') ...[
                          Row(
                            children: [
                              Expanded(
                                child: Text(
                                  fechaCaducidad != null
                                      ? 'Caduca: ${DateFormat('yyyy-MM-dd').format(fechaCaducidad!)}'
                                      : 'Sin fecha de caducidad',
                                  style: const TextStyle(fontSize: 13, color: Colors.white70),
                                ),
                              ),
                              OutlinedButton.icon(
                                icon: const Icon(Icons.calendar_today_rounded, size: 14),
                                label: const Text('Elegir Fecha', style: TextStyle(fontSize: 12)),
                                onPressed: () async {
                                  final pick = await showDatePicker(
                                    context: context,
                                    initialDate: fechaCaducidad ?? DateTime.now().add(const Duration(days: 180)),
                                    firstDate: DateTime.now().subtract(const Duration(days: 365)),
                                    lastDate: DateTime.now().add(const Duration(days: 365 * 5)),
                                  );
                                  if (pick != null) {
                                    setModalState(() => fechaCaducidad = pick);
                                  }
                                },
                              ),
                            ],
                          ),
                          const SizedBox(height: 12),
                        ],

                        // Zona de Origen y ArUco Asociado
                        Row(
                          children: [
                            Expanded(
                              flex: 3,
                              child: DropdownButtonFormField<int>(
                                initialValue: zonaOrigen,
                                dropdownColor: AppTheme.surfaceElevated,
                                decoration: const InputDecoration(labelText: 'Zona de Laboratorio'),
                                items: const [
                                  DropdownMenuItem(value: 1, child: Text('Zona Verde (Teoría)')),
                                  DropdownMenuItem(value: 2, child: Text('Zona Amarilla (Suelos)')),
                                  DropdownMenuItem(value: 3, child: Text('Zona Roja (Microbiología)')),
                                ],
                                onChanged: (val) {
                                  if (val != null) setModalState(() => zonaOrigen = val);
                                },
                              ),
                            ),
                            if (tipo == 'INSTRUMENTO_DIGITAL') ...[
                              const SizedBox(width: 12),
                              Expanded(
                                flex: 2,
                                child: TextFormField(
                                  controller: arucoCtrl,
                                  keyboardType: TextInputType.number,
                                  decoration: const InputDecoration(labelText: 'ArUco ID (40-49)'),
                                ),
                              ),
                            ],
                          ],
                        ),
                        const SizedBox(height: 20),

                        // Botón de Envío
                        SizedBox(
                          width: double.infinity,
                          height: 46,
                          child: ElevatedButton(
                            onPressed: guardando
                                ? null
                                : () async {
                                    if (!formKey.currentState!.validate()) return;
                                    setModalState(() => guardando = true);
                                    HapticFeedback.lightImpact();

                                    final payload = {
                                      'tipo': tipo,
                                      'nombre': nombreCtrl.text.trim(),
                                      'codigo_sku': skuCtrl.text.trim(),
                                      'stock_actual': double.tryParse(stockCtrl.text) ?? 1.0,
                                      'unidad_medida': unidad,
                                      'numero_lote': loteCtrl.text.trim().isEmpty ? null : loteCtrl.text.trim(),
                                      'fecha_caducidad': fechaCaducidad != null
                                          ? DateFormat('yyyy-MM-dd').format(fechaCaducidad!)
                                          : null,
                                      'temperatura_almacen': tempAlmacen,
                                      'id_zona_origen': zonaOrigen,
                                      'id_aruco_asociado': int.tryParse(arucoCtrl.text.trim()),
                                    };

                                    final res = await _api.crearInsumo(payload);
                                    if (context.mounted) Navigator.pop(bCtx);

                                    final bool ok = res['success'] == true;
                                    if (ok) {
                                      HapticFeedback.mediumImpact();
                                      scaffold.showSnackBar(
                                        SnackBar(
                                          content: Text('✅ ${res['message']}'),
                                          backgroundColor: AppTheme.agroPrimary,
                                        ),
                                      );
                                      _cargarInsumos();
                                    } else {
                                      HapticFeedback.heavyImpact();
                                      scaffold.showSnackBar(
                                        SnackBar(
                                          content: Text('❌ Error: ${res['message']}'),
                                          backgroundColor: AppTheme.dangerRed,
                                        ),
                                      );
                                    }
                                  },
                            style: ElevatedButton.styleFrom(
                              backgroundColor: AppTheme.agroPrimary,
                              foregroundColor: Colors.white,
                              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
                            ),
                            child: guardando
                                ? const SizedBox(
                                    width: 20,
                                    height: 20,
                                    child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                                  )
                                : const Text('Guardar Insumo en Catálogo', style: TextStyle(fontWeight: FontWeight.bold)),
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
              ),
            );
          },
        );
      },
    );
  }

  Widget _buildTrazabilidadView() {
    return Expanded(
      child: Column(
        children: [
          SingleChildScrollView(
            scrollDirection: Axis.horizontal,
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
            child: Row(
              children: [
                ChoiceChip(
                  label: const Text('Todos'),
                  selected: _filtroTipoMov.isEmpty,
                  onSelected: (val) {
                    setState(() => _filtroTipoMov = '');
                    _cargarMovimientos();
                  },
                ),
                const SizedBox(width: 8),
                ChoiceChip(
                  label: const Text('🧪 Prácticas'),
                  selected: _filtroTipoMov == 'USO_PRACTICA',
                  onSelected: (val) {
                    setState(() => _filtroTipoMov = 'USO_PRACTICA');
                    _cargarMovimientos();
                  },
                ),
                const SizedBox(width: 8),
                ChoiceChip(
                  label: const Text('📤 Salidas'),
                  selected: _filtroTipoMov == 'SALIDA',
                  onSelected: (val) {
                    setState(() => _filtroTipoMov = 'SALIDA');
                    _cargarMovimientos();
                  },
                ),
                const SizedBox(width: 8),
                ChoiceChip(
                  label: const Text('🗑️ Mermas'),
                  selected: _filtroTipoMov == 'MERMA',
                  onSelected: (val) {
                    setState(() => _filtroTipoMov = 'MERMA');
                    _cargarMovimientos();
                  },
                ),
                const SizedBox(width: 8),
                ChoiceChip(
                  label: const Text('📥 Entradas'),
                  selected: _filtroTipoMov == 'ENTRADA',
                  onSelected: (val) {
                    setState(() => _filtroTipoMov = 'ENTRADA');
                    _cargarMovimientos();
                  },
                ),
              ],
            ),
          ),
          Expanded(
            child: _cargandoMovs
                ? const Center(child: CircularProgressIndicator(color: AppTheme.agroPrimary))
                : RefreshIndicator(
                    onRefresh: _cargarMovimientos,
                    color: AppTheme.agroPrimary,
                    child: _movimientos.isEmpty
                        ? const Center(
                            child: Text(
                              'No hay movimientos de inventario registrados.',
                              style: TextStyle(color: Color(0xFF94A3B8)),
                            ),
                          )
                        : ListView.builder(
                            padding: const EdgeInsets.fromLTRB(16, 6, 16, 80),
                            itemCount: _movimientos.length,
                            itemBuilder: (ctx, idx) {
                              final m = _movimientos[idx];
                              final tipo = (m['tipo_movimiento'] ?? 'MOVIMIENTO').toString();
                              Color colorTipo = AppTheme.agroPrimary;
                              IconData iconTipo = Icons.swap_horiz_rounded;

                              if (tipo == 'MERMA') {
                                colorTipo = AppTheme.dangerRed;
                                iconTipo = Icons.delete_forever_rounded;
                              } else if (tipo == 'USO_PRACTICA') {
                                colorTipo = AppTheme.agroCyan;
                                iconTipo = Icons.school_rounded;
                              } else if (tipo == 'SALIDA') {
                                colorTipo = const Color(0xFF38BDF8);
                                iconTipo = Icons.arrow_upward_rounded;
                              } else if (tipo == 'ENTRADA') {
                                colorTipo = AppTheme.successGreen;
                                iconTipo = Icons.arrow_downward_rounded;
                              }

                              return GlassCard(
                                margin: const EdgeInsets.only(bottom: 10),
                                padding: const EdgeInsets.all(12),
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Row(
                                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                                      children: [
                                        Container(
                                          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                                          decoration: BoxDecoration(
                                            color: colorTipo.withOpacity(0.15),
                                            borderRadius: BorderRadius.circular(6),
                                            border: Border.all(color: colorTipo.withOpacity(0.4)),
                                          ),
                                          child: Row(
                                            mainAxisSize: MainAxisSize.min,
                                            children: [
                                              Icon(iconTipo, color: colorTipo, size: 12),
                                              const SizedBox(width: 4),
                                              Text(
                                                tipo,
                                                style: AppTheme.monoStyle(
                                                  fontSize: 10,
                                                  fontWeight: FontWeight.bold,
                                                  color: colorTipo,
                                                ),
                                              ),
                                            ],
                                          ),
                                        ),
                                        Text(
                                          m['fecha_formateada'] ?? m['fecha_hora'] ?? '',
                                          style: AppTheme.monoStyle(fontSize: 10.5, color: const Color(0xFF94A3B8)),
                                        ),
                                      ],
                                    ),
                                    const SizedBox(height: 8),
                                    Text(
                                      '${m['nombre_insumo'] ?? "Insumo Desconocido"}',
                                      style: const TextStyle(fontSize: 13.5, fontWeight: FontWeight.bold, color: Colors.white),
                                    ),
                                    const SizedBox(height: 4),
                                    Row(
                                      children: [
                                        Text(
                                          'Cantidad: ${m['cantidad']} ${m['unidad_medida'] ?? ""}',
                                          style: AppTheme.monoStyle(fontSize: 12, color: colorTipo, fontWeight: FontWeight.bold),
                                        ),
                                        const SizedBox(width: 12),
                                        Expanded(
                                          child: Text(
                                            'Por: ${m['nombre_usuario'] ?? "Sistema"}',
                                            style: const TextStyle(fontSize: 11, color: Color(0xFF94A3B8)),
                                            overflow: TextOverflow.ellipsis,
                                          ),
                                        ),
                                      ],
                                    ),
                                    if (m['motivo'] != null && (m['motivo'] as String).isNotEmpty) ...[
                                      const SizedBox(height: 6),
                                      Text(
                                        'Motivo: ${m['motivo']}',
                                        style: const TextStyle(fontSize: 11, fontStyle: FontStyle.italic, color: Color(0xFFCBD5E1)),
                                      ),
                                    ],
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

  Widget _buildTarjetaInsumo(Insumo item) {
    return GlassCard(
      margin: const EdgeInsets.only(bottom: 10),
      onTap: () => _mostrarModalDetalles(item),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(
                item.codigoSku,
                style: AppTheme.monoStyle(fontSize: 11, color: AppTheme.agroCyan),
              ),
              StatusBadge.caducidad(item.estadoCaducidad, diasRestantes: item.diasRestantes),
            ],
          ),
          const SizedBox(height: 8),
          Text(
            item.nombre,
            style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w700, color: Colors.white),
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
          ),
          const SizedBox(height: 8),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(
                'Lote: ${item.numeroLote ?? "S/L"}',
                style: const TextStyle(fontSize: 11, color: Color(0xFF94A3B8)),
              ),
              Text(
                '${item.stockActual} ${item.unidadMedida}',
                style: AppTheme.monoStyle(fontSize: 13, color: Colors.white),
              ),
            ],
          ),
          if (item.idArucoAsociado != null) ...[
            const SizedBox(height: 6),
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
              decoration: BoxDecoration(
                color: AppTheme.agroPrimaryDark.withValues(alpha: 0.3),
                borderRadius: BorderRadius.circular(4),
              ),
              child: Text(
                'Fiduciario ArUco ID #${item.idArucoAsociado}',
                style: AppTheme.monoStyle(fontSize: 10, color: AppTheme.agroPrimaryLight),
              ),
            ),
          ],
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.transparent,
      floatingActionButton: FloatingActionButton.extended(
        onPressed: () => _mostrarModalNuevoInsumo(context),
        backgroundColor: AppTheme.agroPrimary,
        icon: const Icon(Icons.add_rounded, color: Colors.white),
        label: const Text(
          'Nuevo Insumo',
          style: TextStyle(color: Colors.white, fontWeight: FontWeight.bold),
        ),
      ),
      body: Column(
        children: [
          // Selector de Vista: Catálogo vs Trazabilidad ISO 17025
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 8, 16, 4),
            child: Row(
              children: [
                Expanded(
                  child: ChoiceChip(
                    label: const Row(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: [
                        Icon(Icons.inventory_2_rounded, size: 14),
                        SizedBox(width: 6),
                        Text('Catálogo'),
                      ],
                    ),
                    selected: _tabVistaInsumos == 0,
                    onSelected: (val) {
                      if (val) setState(() => _tabVistaInsumos = 0);
                    },
                  ),
                ),
                const SizedBox(width: 8),
                Expanded(
                  child: ChoiceChip(
                    label: const Row(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: [
                        Icon(Icons.history_edu_rounded, size: 14),
                        SizedBox(width: 6),
                        Text('Trazabilidad (ISO)'),
                      ],
                    ),
                    selected: _tabVistaInsumos == 1,
                    onSelected: (val) {
                      if (val) {
                        setState(() => _tabVistaInsumos = 1);
                        _cargarMovimientos();
                      }
                    },
                  ),
                ),
              ],
            ),
          ),

          if (_tabVistaInsumos == 1)
            _buildTrazabilidadView()
          else ...[
        // =====================================================================
        // Resumen Semafórico Superior
        // =====================================================================
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
          child: Row(
            children: [
              Expanded(
                child: GlassCard(
                  padding: const EdgeInsets.symmetric(vertical: 10, horizontal: 8),
                  backgroundColor: AppTheme.dangerRedBg,
                  borderColor: AppTheme.dangerRed.withValues(alpha: 0.4),
                  child: Column(
                    children: [
                      Text('$_conteoCaducados', style: AppTheme.monoStyle(fontSize: 18, color: AppTheme.dangerRed)),
                      const Text('Caducados', style: TextStyle(fontSize: 11, color: Color(0xFFCBD5E1))),
                    ],
                  ),
                ),
              ),
              const SizedBox(width: 8),
              Expanded(
                child: GlassCard(
                  padding: const EdgeInsets.symmetric(vertical: 10, horizontal: 8),
                  backgroundColor: AppTheme.warningAmberBg,
                  borderColor: AppTheme.warningAmber.withValues(alpha: 0.4),
                  child: Column(
                    children: [
                      Text('$_conteoPorVencer', style: AppTheme.monoStyle(fontSize: 18, color: AppTheme.warningAmber)),
                      const Text('Por vencer', style: TextStyle(fontSize: 11, color: Color(0xFFCBD5E1))),
                    ],
                  ),
                ),
              ),
              const SizedBox(width: 8),
              Expanded(
                child: GlassCard(
                  padding: const EdgeInsets.symmetric(vertical: 10, horizontal: 8),
                  backgroundColor: AppTheme.successGreenBg,
                  borderColor: AppTheme.successGreen.withValues(alpha: 0.4),
                  child: Column(
                    children: [
                      Text('$_conteoVigentes', style: AppTheme.monoStyle(fontSize: 18, color: AppTheme.successGreen)),
                      const Text('Vigentes', style: TextStyle(fontSize: 11, color: Color(0xFFCBD5E1))),
                    ],
                  ),
                ),
              ),
            ],
          ),
        ),

        // Barra de Búsqueda
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 6),
          child: TextField(
            onChanged: (val) => setState(() => _busqueda = val),
            decoration: InputDecoration(
              hintText: 'Buscar por nombre, SKU o lote...',
              prefixIcon: const Icon(Icons.search, size: 20, color: Color(0xFF94A3B8)),
              filled: true,
              fillColor: AppTheme.surfaceDark,
              contentPadding: const EdgeInsets.symmetric(vertical: 10),
              border: OutlineInputBorder(
                borderRadius: BorderRadius.circular(12),
                borderSide: const BorderSide(color: AppTheme.borderSubtle),
              ),
            ),
          ),
        ),

        // Chips de Filtro
        SingleChildScrollView(
          scrollDirection: Axis.horizontal,
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 4),
          child: Row(
            children: [
              FilterChip(
                label: const Text('Todos', style: TextStyle(fontSize: 11)),
                selected: _filtroCaducidad == 'todos' && _tipoFiltro.isEmpty,
                onSelected: (_) {
                  setState(() {
                    _filtroCaducidad = 'todos';
                    _tipoFiltro = '';
                  });
                  _cargarInsumos();
                },
              ),
              const SizedBox(width: 6),
              FilterChip(
                label: const Text('🔴 Caducados', style: TextStyle(fontSize: 11)),
                selected: _filtroCaducidad == 'caducados',
                onSelected: (_) {
                  setState(() => _filtroCaducidad = 'caducados');
                  _cargarInsumos();
                },
              ),
              const SizedBox(width: 6),
              FilterChip(
                label: const Text('🟡 Por Vencer (60d)', style: TextStyle(fontSize: 11)),
                selected: _filtroCaducidad == 'por_vencer',
                onSelected: (_) {
                  setState(() => _filtroCaducidad = 'por_vencer');
                  _cargarInsumos();
                },
              ),
              const SizedBox(width: 6),
              FilterChip(
                label: const Text('🔬 Instrumental ArUco', style: TextStyle(fontSize: 11)),
                selected: _tipoFiltro == 'INSTRUMENTO_DIGITAL',
                onSelected: (_) {
                  setState(() => _tipoFiltro = _tipoFiltro.isEmpty ? 'INSTRUMENTO_DIGITAL' : '');
                  _cargarInsumos();
                },
              ),
            ],
          ),
        ),

        // Lista de Insumos Responsive (Grid en tablets, ListView en móviles)
        Expanded(
          child: _isLoading
              ? const Center(child: CircularProgressIndicator(color: AppTheme.agroPrimary))
              : LayoutBuilder(
                  builder: (ctx, constraints) {
                    final bool isTablet = constraints.maxWidth >= 768;

                    if (isTablet) {
                      return RefreshIndicator(
                        onRefresh: _cargarInsumos,
                        color: AppTheme.agroPrimary,
                        child: GridView.builder(
                          padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 12),
                          gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
                            crossAxisCount: 2,
                            childAspectRatio: 2.6,
                            crossAxisSpacing: 14,
                            mainAxisSpacing: 12,
                          ),
                          itemCount: _insumosFiltrados.length,
                          itemBuilder: (ctx, idx) {
                            final item = _insumosFiltrados[idx];
                            return _buildTarjetaInsumo(item);
                          },
                        ),
                      );
                    } else {
                      return RefreshIndicator(
                        onRefresh: _cargarInsumos,
                        color: AppTheme.agroPrimary,
                        child: ListView.builder(
                          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
                          itemCount: _insumosFiltrados.length,
                          itemBuilder: (ctx, idx) {
                            final item = _insumosFiltrados[idx];
                            return _buildTarjetaInsumo(item);
                          },
                        ),
                      );
                    }
                  },
                ),
        ),
      ],
    ],
  ),
);
}
}
