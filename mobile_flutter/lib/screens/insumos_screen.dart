import 'package:flutter/material.dart';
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

  void _mostrarDialogoMovimiento(Insumo insumo) {
    final cantidadCtrl = TextEditingController(text: '1.0');
    final motivoCtrl = TextEditingController(text: 'Práctica académica');
    String tipoMov = insumo.esCaducado ? 'MERMA' : 'USO_PRACTICA';
    final scaffold = ScaffoldMessenger.of(context);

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

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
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

        // Lista de Insumos
        Expanded(
          child: _isLoading
              ? const Center(child: CircularProgressIndicator(color: AppTheme.agroPrimary))
              : RefreshIndicator(
                  onRefresh: _cargarInsumos,
                  color: AppTheme.agroPrimary,
                  child: ListView.builder(
                    padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
                    itemCount: _insumosFiltrados.length,
                    itemBuilder: (ctx, idx) {
                      final item = _insumosFiltrados[idx];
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
                    },
                  ),
                ),
        ),
      ],
    );
  }
}
