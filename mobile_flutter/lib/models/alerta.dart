/// Modelo de datos para alertas perimetrales e intrusiones en laboratorio (HU6, HU7)
class Alerta {
  final int id;
  final String severidad; // CRITICA, ALTA, MEDIA, BAJA
  final String tipoAlerta;
  final String descripcion;
  final String? camaraNombre;
  final String? zonaNombre;
  final DateTime timestamp;
  final bool resuelta;
  final String? evidenciaUrl;

  Alerta({
    required this.id,
    required this.severidad,
    required this.tipoAlerta,
    required this.descripcion,
    this.camaraNombre,
    this.zonaNombre,
    required this.timestamp,
    required this.resuelta,
    this.evidenciaUrl,
  });

  factory Alerta.fromJson(Map<String, dynamic> json) {
    DateTime ts;
    try {
      ts = DateTime.parse(json['timestamp_alerta'] ?? json['timestamp'] ?? '');
    } catch (_) {
      ts = DateTime.now();
    }

    final evRaw = json['evidencia_fotografica_url'] ??
        json['evidencia_foto_path'] ??
        json['foto_evidencia'] ??
        json['evidencia_url'];

    return Alerta(
      id: json['id'] is int ? json['id'] : int.tryParse('${json['id']}') ?? 0,
      severidad: (json['nivel_severidad'] ?? json['severidad'] ?? 'MEDIA').toString().toUpperCase(),
      tipoAlerta: (json['tipo_alerta'] ?? 'INTRUSION').toString(),
      descripcion: (json['descripcion'] ?? json['mensaje'] ?? 'Alerta perimetral registrada').toString(),
      camaraNombre: json['camara_nombre']?.toString() ?? json['cam_id']?.toString() ?? 'CAM_02_AREAS',
      zonaNombre: json['zona_nombre']?.toString() ?? json['zona']?.toString() ?? 'Zona Roja',
      timestamp: ts,
      resuelta: json['resuelta'] == true,
      evidenciaUrl: evRaw?.toString(),
    );
  }
}
