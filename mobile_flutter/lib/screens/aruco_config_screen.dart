import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import '../services/api_service.dart';
import '../theme/app_theme.dart';
import '../widgets/glass_card.dart';

/// Configurador de Marcadores y Zonas ArUco (DICT_4X4_50, IDs 0-49):
/// Permite asignar zona, color del polígono, medida física de impresión (cm)
/// y tamaño/expansión de zona virtual sobre el video en tiempo real.
class ArucoConfigScreen extends StatefulWidget {
  const ArucoConfigScreen({super.key});

  @override
  State<ArucoConfigScreen> createState() => _ArucoConfigScreenState();
}

class _ArucoConfigScreenState extends State<ArucoConfigScreen> {
  final ApiService _api = ApiService();
  bool _cargando = true;
  List<Map<String, dynamic>> _configs = [];

  static const List<Map<String, dynamic>> _zonasPresets = [
    {'codigo': 'Verde_Teoria', 'nombre': 'Zona Verde (Teoría)', 'color': '#10b981', 'critica': false},
    {'codigo': 'Amarilla_Suelos', 'nombre': 'Zona Amarilla (Suelos / pH)', 'color': '#f59e0b', 'critica': false},
    {'codigo': 'Roja_Microbiologia', 'nombre': 'Zona Roja (Microbiología)', 'color': '#ef4444', 'critica': true},
    {'codigo': 'Instrumental_Sensible', 'nombre': 'Instrumental / Reactivo', 'color': '#06b6d4', 'critica': false},
    {'codigo': 'Personalizada', 'nombre': 'Zona Personalizada', 'color': '#8b5cf6', 'critica': false},
  ];

  static const List<String> _coloresPreset = [
    '#10b981',
    '#f59e0b',
    '#ef4444',
    '#06b6d4',
    '#8b5cf6',
    '#3b82f6',
    '#ec4899',
    '#22c55e',
  ];

  @override
  void initState() {
    super.initState();
    _cargar();
  }

  Future<void> _cargar() async {
    setState(() => _cargando = true);
    final lista = await _api.fetchArucoConfigs();
    if (mounted) {
      setState(() {
        _configs = lista;
        _cargando = false;
      });
    }
  }

  Color _parseHex(String hexStr) {
    final clean = hexStr.replaceAll('#', '').trim();
    if (clean.length == 6) {
      final val = int.tryParse('FF$clean', radix: 16);
      if (val != null) return Color(val);
    }
    return AppTheme.agroPrimary;
  }

  Future<void> _abrirEditor({Map<String, dynamic>? existente}) async {
    int markerId = (existente?['marker_id'] as int?) ?? 1;
    final idCtrl = TextEditingController(text: '$markerId');
    final etiquetaCtrl = TextEditingController(
      text: existente?['etiqueta']?.toString() ?? 'Mesa Zona Verde',
    );
    String zonaCodigo = existente?['zona_codigo']?.toString() ?? 'Verde_Teoria';
    String colorHex = existente?['color_hex']?.toString() ?? '#10b981';
    bool esCritica = existente?['es_critica'] == true;
    double medidaCm = ((existente?['medida_cm'] as num?) ?? 10.0).toDouble();
    double escalaZona = ((existente?['escala_zona'] as num?) ?? 4.8).toDouble();
    double factorAncho = ((existente?['factor_ancho'] as num?) ?? 1.15).toDouble();
    double factorAlto = ((existente?['factor_alto'] as num?) ?? 1.10).toDouble();
    bool guardando = false;
    final messenger = ScaffoldMessenger.of(context);

    await showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: const Color(0xFF0F172A),
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
      ),
      builder: (ctx) => StatefulBuilder(
        builder: (modalCtx, setModalState) {
          final colorActual = _parseHex(colorHex);
          return Padding(
            padding: EdgeInsets.only(
              left: 18,
              right: 18,
              top: 14,
              bottom: MediaQuery.of(modalCtx).viewInsets.bottom + 24,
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
                  const SizedBox(height: 12),
                  Row(
                    children: [
                      Container(
                        width: 54,
                        height: 54,
                        padding: const EdgeInsets.all(4),
                        decoration: BoxDecoration(
                          color: Colors.white,
                          borderRadius: BorderRadius.circular(10),
                          border: Border.all(color: colorActual, width: 2),
                        ),
                        child: Image.network(
                          _api.getArucoMarkerUrl(markerId.clamp(0, 49)),
                          fit: BoxFit.contain,
                          errorBuilder: (_, __, ___) => const Icon(
                            Icons.qr_code_2_rounded,
                            color: Colors.black87,
                          ),
                        ),
                      ),
                      const SizedBox(width: 12),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              existente == null
                                  ? 'Configurar Marcador ArUco'
                                  : 'Editar ArUco #$markerId',
                              style: const TextStyle(
                                fontSize: 16,
                                fontWeight: FontWeight.bold,
                                color: Colors.white,
                              ),
                            ),
                            const Text(
                              'Diccionario DICT_4X4_50 (IDs 0 a 49)',
                              style: TextStyle(fontSize: 11, color: Color(0xFF94A3B8)),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 14),
                  Row(
                    children: [
                      SizedBox(
                        width: 105,
                        child: TextField(
                          controller: idCtrl,
                          keyboardType: TextInputType.number,
                          style: const TextStyle(color: Colors.white, fontSize: 13),
                          decoration: InputDecoration(
                            labelText: 'ID (0-49)',
                            labelStyle: const TextStyle(color: Color(0xFF94A3B8), fontSize: 12),
                            filled: true,
                            fillColor: const Color(0xFF020617),
                            border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
                          ),
                          onChanged: (v) {
                            final parsed = int.tryParse(v);
                            if (parsed != null && parsed >= 0 && parsed <= 49) {
                              setModalState(() => markerId = parsed);
                            }
                          },
                        ),
                      ),
                      const SizedBox(width: 10),
                      Expanded(
                        child: TextField(
                          controller: etiquetaCtrl,
                          style: const TextStyle(color: Colors.white, fontSize: 13),
                          decoration: InputDecoration(
                            labelText: 'Nombre / Mesa',
                            labelStyle: const TextStyle(color: Color(0xFF94A3B8), fontSize: 12),
                            filled: true,
                            fillColor: const Color(0xFF020617),
                            border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
                          ),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 10),
                  DropdownButtonFormField<String>(
                    value: _zonasPresets.any((z) => z['codigo'] == zonaCodigo)
                        ? zonaCodigo
                        : 'Personalizada',
                    dropdownColor: const Color(0xFF0F172A),
                    style: const TextStyle(color: Colors.white, fontSize: 13),
                    decoration: InputDecoration(
                      labelText: 'Zona Asignada',
                      labelStyle: const TextStyle(color: Color(0xFF94A3B8), fontSize: 12),
                      filled: true,
                      fillColor: const Color(0xFF020617),
                      border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
                    ),
                    items: _zonasPresets
                        .map((z) => DropdownMenuItem<String>(
                              value: z['codigo'] as String,
                              child: Text(z['nombre'] as String),
                            ))
                        .toList(),
                    onChanged: (val) {
                      if (val == null) return;
                      final p = _zonasPresets.firstWhere(
                        (z) => z['codigo'] == val,
                        orElse: () => _zonasPresets.first,
                      );
                      setModalState(() {
                        zonaCodigo = val;
                        colorHex = p['color'] as String;
                        esCritica = p['critica'] == true;
                      });
                    },
                  ),
                  const SizedBox(height: 12),
                  const Text(
                    'COLOR DEL POLÍGONO',
                    style: TextStyle(
                      fontSize: 10,
                      fontWeight: FontWeight.w700,
                      color: Color(0xFF94A3B8),
                      letterSpacing: 0.8,
                    ),
                  ),
                  const SizedBox(height: 6),
                  Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: _coloresPreset.map((hex) {
                      final selected = colorHex.toLowerCase() == hex.toLowerCase();
                      final c = _parseHex(hex);
                      return GestureDetector(
                        onTap: () => setModalState(() => colorHex = hex),
                        child: Container(
                          width: 30,
                          height: 30,
                          decoration: BoxDecoration(
                            color: c,
                            shape: BoxShape.circle,
                            border: Border.all(
                              color: selected ? Colors.white : Colors.transparent,
                              width: 2.5,
                            ),
                          ),
                          child: selected
                              ? const Icon(Icons.check, size: 16, color: Colors.black)
                              : null,
                        ),
                      );
                    }).toList(),
                  ),
                  const SizedBox(height: 10),
                  SwitchListTile.adaptive(
                    contentPadding: EdgeInsets.zero,
                    title: const Text(
                      'Zona Crítica (alerta automática por intrusión)',
                      style: TextStyle(fontSize: 12, color: Colors.white),
                    ),
                    activeColor: AppTheme.dangerRed,
                    value: esCritica,
                    onChanged: (v) => setModalState(() => esCritica = v),
                  ),
                  const SizedBox(height: 6),
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      const Text(
                        'MEDIDA FÍSICA IMPRESIÓN',
                        style: TextStyle(
                          fontSize: 10,
                          fontWeight: FontWeight.w700,
                          color: Color(0xFF94A3B8),
                        ),
                      ),
                      Text(
                        '${medidaCm.toStringAsFixed(1)} × ${medidaCm.toStringAsFixed(1)} cm',
                        style: AppTheme.monoStyle(
                          fontSize: 12,
                          fontWeight: FontWeight.bold,
                          color: AppTheme.agroCyan,
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 6),
                  Wrap(
                    spacing: 6,
                    children: [3.5, 5.0, 7.5, 10.0, 12.0, 15.0, 20.0].map((cm) {
                      final sel = (medidaCm - cm).abs() < 0.05;
                      return ChoiceChip(
                        label: Text('${cm.toStringAsFixed(cm == 3.5 || cm == 7.5 ? 1 : 0)} cm',
                            style: TextStyle(
                              fontSize: 11,
                              color: sel ? Colors.black : Colors.white70,
                              fontWeight: FontWeight.w700,
                            )),
                        selected: sel,
                        selectedColor: AppTheme.agroCyan,
                        backgroundColor: const Color(0xFF020617),
                        onSelected: (_) => setModalState(() => medidaCm = cm),
                      );
                    }).toList(),
                  ),
                  const SizedBox(height: 12),
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      const Text(
                        'TAMAÑO DE ZONA VIRTUAL EN CÁMARA',
                        style: TextStyle(
                          fontSize: 10,
                          fontWeight: FontWeight.w700,
                          color: Color(0xFF94A3B8),
                        ),
                      ),
                      Text(
                        '${escalaZona.toStringAsFixed(1)}x (${factorAncho.toStringAsFixed(2)}×${factorAlto.toStringAsFixed(2)})',
                        style: AppTheme.monoStyle(
                          fontSize: 11,
                          fontWeight: FontWeight.bold,
                          color: colorActual,
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 8),
                  // Previsualización proporcional del tamaño de zona alrededor del ArUco
                  Center(
                    child: Container(
                      width: 170,
                      height: 92,
                      decoration: BoxDecoration(
                        color: const Color(0xFF020617),
                        borderRadius: BorderRadius.circular(10),
                        border: Border.all(color: const Color(0xFF1E293B)),
                      ),
                      alignment: Alignment.center,
                      child: Container(
                        width: (30 + (escalaZona * factorAncho * 10)).clamp(32, 160),
                        height: (24 + (escalaZona * factorAlto * 6)).clamp(24, 84),
                        decoration: BoxDecoration(
                          color: colorActual.withValues(alpha: 0.22),
                          border: Border.all(color: colorActual, width: 1.8),
                          borderRadius: BorderRadius.circular(4),
                        ),
                        alignment: Alignment.center,
                        child: Container(
                          width: 16,
                          height: 16,
                          color: Colors.white,
                          child: const Icon(Icons.qr_code_2, size: 14, color: Colors.black),
                        ),
                      ),
                    ),
                  ),
                  Slider(
                    value: escalaZona.clamp(1.2, 10.0),
                    min: 1.2,
                    max: 10.0,
                    divisions: 44,
                    label: '${escalaZona.toStringAsFixed(1)}x',
                    activeColor: colorActual,
                    onChanged: (v) => setModalState(() => escalaZona = v),
                  ),
                  Row(
                    children: [
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text('Ancho: ${factorAncho.toStringAsFixed(2)}',
                                style: const TextStyle(fontSize: 10, color: Color(0xFFCBD5E1))),
                            Slider(
                              value: factorAncho.clamp(0.5, 3.0),
                              min: 0.5,
                              max: 3.0,
                              divisions: 25,
                              activeColor: AppTheme.agroCyan,
                              onChanged: (v) => setModalState(() => factorAncho = v),
                            ),
                          ],
                        ),
                      ),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text('Alto: ${factorAlto.toStringAsFixed(2)}',
                                style: const TextStyle(fontSize: 10, color: Color(0xFFCBD5E1))),
                            Slider(
                              value: factorAlto.clamp(0.5, 3.0),
                              min: 0.5,
                              max: 3.0,
                              divisions: 25,
                              activeColor: AppTheme.agroCyan,
                              onChanged: (v) => setModalState(() => factorAlto = v),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 10),
                  Row(
                    children: [
                      Expanded(
                        child: OutlinedButton(
                          onPressed: guardando ? null : () => Navigator.pop(modalCtx),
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
                                  setModalState(() => guardando = true);
                                  final res = await _api.guardarArucoConfig(
                                    markerId: markerId.clamp(0, 49),
                                    etiqueta: etiquetaCtrl.text.isEmpty
                                        ? 'Marcador #$markerId'
                                        : etiquetaCtrl.text,
                                    zonaCodigo: zonaCodigo,
                                    colorHex: colorHex,
                                    esCritica: esCritica,
                                    medidaCm: medidaCm,
                                    escalaZona: escalaZona,
                                    factorAncho: factorAncho,
                                    factorAlto: factorAlto,
                                  );
                                  if (!modalCtx.mounted) return;
                                  setModalState(() => guardando = false);
                                  Navigator.pop(modalCtx);
                                  messenger.showSnackBar(
                                    SnackBar(
                                      content: Text(res['message']?.toString() ?? 'Guardado'),
                                      backgroundColor: res['success'] == true
                                          ? AppTheme.agroPrimaryDark
                                          : AppTheme.dangerRed,
                                    ),
                                  );
                                  if (res['success'] == true) {
                                    await _cargar();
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
          );
        },
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: const Color(0xFF060B14),
      appBar: AppBar(
        backgroundColor: const Color(0xFF060B14),
        title: const Text('Códigos y Zonas ArUco', style: TextStyle(fontSize: 17)),
        actions: [
          IconButton(
            tooltip: 'Copiar enlace de hoja de impresión',
            icon: const Icon(Icons.print_rounded, color: AppTheme.agroCyan),
            onPressed: () {
              final url = _api.getArucoHojaImpresionUrl();
              Clipboard.setData(ClipboardData(text: url));
              ScaffoldMessenger.of(context).showSnackBar(
                SnackBar(
                  content: Text('URL de hoja imprimible ArUco copiada:\n$url'),
                  backgroundColor: AppTheme.agroPrimaryDark,
                ),
              );
            },
          ),
          IconButton(
            icon: const Icon(Icons.refresh_rounded),
            onPressed: _cargar,
          ),
        ],
      ),
      floatingActionButton: FloatingActionButton.extended(
        backgroundColor: AppTheme.agroPrimary,
        foregroundColor: const Color(0xFF020617),
        onPressed: () => _abrirEditor(),
        icon: const Icon(Icons.add_rounded),
        label: const Text('Configurar ID', style: TextStyle(fontWeight: FontWeight.bold)),
      ),
      body: _cargando
          ? const Center(child: CircularProgressIndicator(color: AppTheme.agroPrimary))
          : _configs.isEmpty
              ? Center(
                  child: TextButton.icon(
                    onPressed: () => _abrirEditor(),
                    icon: const Icon(Icons.qr_code_2_rounded),
                    label: const Text('Configurar primer marcador ArUco'),
                  ),
                )
              : ListView.builder(
                  padding: const EdgeInsets.fromLTRB(16, 14, 16, 90),
                  itemCount: _configs.length,
                  itemBuilder: (_, i) {
                    final c = _configs[i];
                    final int mid = c['marker_id'] as int? ?? 0;
                    final String hex = c['color_hex']?.toString() ?? '#10b981';
                    final col = _parseHex(hex);
                    return GlassCard(
                      margin: const EdgeInsets.only(bottom: 10),
                      borderColor: col.withValues(alpha: 0.4),
                      padding: const EdgeInsets.all(12),
                      onTap: () => _abrirEditor(existente: c),
                      child: Row(
                        children: [
                          Container(
                            width: 52,
                            height: 52,
                            padding: const EdgeInsets.all(3),
                            decoration: BoxDecoration(
                              color: Colors.white,
                              borderRadius: BorderRadius.circular(8),
                              border: Border.all(color: col, width: 2),
                            ),
                            child: Image.network(
                              _api.getArucoMarkerUrl(mid),
                              fit: BoxFit.contain,
                              errorBuilder: (_, __, ___) =>
                                  const Icon(Icons.qr_code_2, color: Colors.black87),
                            ),
                          ),
                          const SizedBox(width: 12),
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Row(
                                  children: [
                                    Container(
                                      padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                                      decoration: BoxDecoration(
                                        color: col,
                                        borderRadius: BorderRadius.circular(5),
                                      ),
                                      child: Text(
                                        'ID #$mid',
                                        style: AppTheme.monoStyle(
                                          fontSize: 10,
                                          fontWeight: FontWeight.w800,
                                          color: Colors.black,
                                        ),
                                      ),
                                    ),
                                    const SizedBox(width: 8),
                                    Expanded(
                                      child: Text(
                                        c['etiqueta']?.toString() ?? 'Marcador #$mid',
                                        maxLines: 1,
                                        overflow: TextOverflow.ellipsis,
                                        style: const TextStyle(
                                          fontSize: 13,
                                          fontWeight: FontWeight.bold,
                                          color: Colors.white,
                                        ),
                                      ),
                                    ),
                                  ],
                                ),
                                const SizedBox(height: 4),
                                Text(
                                  '${c['zona_codigo']} • Impresión: ${c['medida_cm']} cm • Zona: ${c['escala_zona']}x',
                                  style: const TextStyle(fontSize: 11, color: Color(0xFF94A3B8)),
                                ),
                              ],
                            ),
                          ),
                          IconButton(
                            icon: const Icon(Icons.delete_outline, color: AppTheme.dangerRed, size: 19),
                            onPressed: () async {
                              final messenger = ScaffoldMessenger.of(context);
                              final ok = await _api.eliminarArucoConfig(mid);
                              if (!mounted) return;
                              if (ok) {
                                messenger.showSnackBar(
                                  SnackBar(content: Text('Regla ArUco #$mid eliminada')),
                                );
                                _cargar();
                              }
                            },
                          ),
                        ],
                      ),
                    );
                  },
                ),
    );
  }
}
