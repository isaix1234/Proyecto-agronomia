/// Modelo para cámaras IP de monitoreo y supervisión (Tapo C200 / Webcam)
class Camara {
  final int id;
  final String nombre;
  final String ipCamara;
  final int puerto;
  final String usuarioRtsp;
  final String tipoStream;
  final String funcion; // ACCESO_PUERTA, SUPERVISION_LABORATORIO
  final String ubicacionZona;
  final bool activa;
  final bool isConnected;
  final String streamStatus;

  Camara({
    required this.id,
    required this.nombre,
    required this.ipCamara,
    required this.puerto,
    this.usuarioRtsp = 'laboratorio',
    this.tipoStream = 'stream2',
    required this.funcion,
    required this.ubicacionZona,
    required this.activa,
    this.isConnected = false,
    this.streamStatus = 'Inactivo',
  });

  bool get esAcceso => funcion == 'ACCESO_PUERTA';
  bool get esSupervision => funcion == 'SUPERVISION_LABORATORIO';

  factory Camara.fromJson(Map<String, dynamic> json) {
    return Camara(
      id: json['id'] is int ? json['id'] : int.tryParse('${json['id']}') ?? 0,
      nombre: (json['nombre'] ?? 'Cámara').toString(),
      ipCamara: (json['ip_camara'] ?? '127.0.0.1').toString(),
      puerto: json['puerto'] is int
          ? json['puerto']
          : int.tryParse('${json['puerto']}') ?? 554,
      usuarioRtsp: (json['usuario_rtsp'] ?? 'laboratorio').toString(),
      tipoStream: (json['tipo_stream'] ?? 'stream2').toString(),
      funcion: (json['funcion'] ?? 'SUPERVISION_LABORATORIO').toString(),
      ubicacionZona: (json['ubicacion_zona'] ?? 'Verde_Teoria').toString(),
      activa: json['activa'] != false,
      isConnected: json['is_connected'] == true,
      streamStatus: (json['stream_status'] ?? 'Inactivo').toString(),
    );
  }
}
