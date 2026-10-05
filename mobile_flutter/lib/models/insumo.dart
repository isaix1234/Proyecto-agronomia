/// Modelo de datos para reactivos químicos, instrumental ArUco y vidriería
class Insumo {
  final int id;
  final String codigoSku;
  final String nombre;
  final String tipo; // REACTIVO, INSTRUMENTO_DIGITAL, VIDRIERIA
  final double stockActual;
  final String unidadMedida;
  final String? numeroLote;
  final String? fechaCaducidad;
  final int? diasRestantes;
  final String estadoCaducidad; // CADUCADO, POR_VENCER, VIGENTE
  final String temperaturaAlmacen;
  final int? idArucoAsociado;
  final int? idZonaOrigen;
  final bool activo;
  final String? hojaSeguridadUrl;

  Insumo({
    required this.id,
    required this.codigoSku,
    required this.nombre,
    required this.tipo,
    required this.stockActual,
    required this.unidadMedida,
    this.numeroLote,
    this.fechaCaducidad,
    this.diasRestantes,
    required this.estadoCaducidad,
    this.temperaturaAlmacen = 'Ambiente',
    this.idArucoAsociado,
    this.idZonaOrigen,
    required this.activo,
    this.hojaSeguridadUrl,
  });

  bool get esCaducado => estadoCaducidad == 'CADUCADO';
  bool get esPorVencer => estadoCaducidad == 'POR_VENCER';
  bool get esVigente => estadoCaducidad == 'VIGENTE';
  bool get esInstrumento => tipo == 'INSTRUMENTO_DIGITAL';
  bool get esReactivo => tipo == 'REACTIVO';

  factory Insumo.fromJson(Map<String, dynamic> json) {
    return Insumo(
      id: json['id'] is int ? json['id'] : int.tryParse('${json['id']}') ?? 0,
      codigoSku: (json['codigo_sku'] ?? 'SKU-000').toString(),
      nombre: (json['nombre'] ?? 'Sin nombre').toString(),
      tipo: (json['tipo'] ?? 'REACTIVO').toString().toUpperCase(),
      stockActual: (json['stock_actual'] is num)
          ? (json['stock_actual'] as num).toDouble()
          : double.tryParse('${json['stock_actual']}') ?? 0.0,
      unidadMedida: (json['unidad_medida'] ?? 'unidades').toString(),
      numeroLote: json['numero_lote']?.toString(),
      fechaCaducidad: json['fecha_caducidad']?.toString(),
      diasRestantes: json['dias_restantes'] is int
          ? json['dias_restantes']
          : int.tryParse('${json['dias_restantes']}'),
      estadoCaducidad: (json['estado_caducidad'] ?? 'VIGENTE').toString().toUpperCase(),
      temperaturaAlmacen: (json['temperatura_almacen'] ?? 'Ambiente').toString(),
      idArucoAsociado: json['id_aruco_asociado'] is int
          ? json['id_aruco_asociado']
          : int.tryParse('${json['id_aruco_asociado']}'),
      idZonaOrigen: json['id_zona_origen'] is int
          ? json['id_zona_origen']
          : int.tryParse('${json['id_zona_origen']}'),
      activo: json['activo'] != false,
      hojaSeguridadUrl: json['hoja_seguridad_url']?.toString(),
    );
  }
}
