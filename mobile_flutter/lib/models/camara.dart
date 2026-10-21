/// Modelo para cámaras IP de monitoreo y supervisión (Tapo C200 / Webcam)
class Camara {
  final int id;
  final String nombre;
  final String ipCamara;
  final int puerto;
  final String funcion; // ACCESO_PUERTA, SUPERVISION_LABORATORIO
  final String ubicacionZona;
  final bool activa;

  Camara({
    required this.id,
    required this.nombre,
    required this.ipCamara,
    required this.puerto,
    required this.funcion,
    required this.ubicacionZona,
    required this.activa,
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
      funcion: (json['funcion'] ?? 'SUPERVISION_LABORATORIO').toString(),
      ubicacionZona: (json['ubicacion_zona'] ?? 'Verde_Teoria').toString(),
      activa: json['activa'] != false,
    );
  }
}
