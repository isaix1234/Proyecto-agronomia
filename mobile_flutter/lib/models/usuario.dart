/// Modelo de datos para personal, alumnos y docentes registrados en el sistema biométrico
class Usuario {
  final int id;
  final String matricula;
  final String nombreCompleto;
  final String correo;
  final int? idRol;
  final String rolNombre;
  final bool activo;
  final String? fotoUrl;
  final bool tieneBiometria;

  Usuario({
    required this.id,
    required this.matricula,
    required this.nombreCompleto,
    required this.correo,
    this.idRol,
    required this.rolNombre,
    required this.activo,
    this.fotoUrl,
    this.tieneBiometria = false,
  });

  factory Usuario.fromJson(Map<String, dynamic> json) {
    return Usuario(
      id: json['id'] is int ? json['id'] : int.tryParse('${json['id']}') ?? 0,
      matricula: (json['matricula'] ?? 'S/M').toString(),
      nombreCompleto: (json['nombre_completo'] ?? 'Sin Nombre').toString(),
      correo: (json['correo'] ?? '').toString(),
      idRol: json['id_rol'] is int ? json['id_rol'] : int.tryParse('${json['id_rol']}'),
      rolNombre: (json['rol_nombre'] ?? json['rol'] ?? 'Alumno').toString(),
      activo: json['activo'] != false,
      fotoUrl: json['foto_referencia_url']?.toString(),
      tieneBiometria: json['tiene_vector_facial'] == true || json['vector_facial'] != null || json['tiene_biometria'] == true,
    );
  }

  /// Retorna true si el usuario es alumno de agronomía
  bool get esAlumno => (idRol == 3) || rolNombre.toLowerCase().contains('alumno');

  /// Retorna true si el usuario es docente
  bool get esDocente => (idRol == 2) || rolNombre.toLowerCase().contains('docente');

  /// Retorna true si el usuario es administrador
  bool get esAdmin => (idRol == 1) || rolNombre.toLowerCase().contains('admin');

  /// Retorna true si el usuario es laboratorista
  bool get esLaboratorista => (idRol == 4) || rolNombre.toLowerCase().contains('laboratorio') || rolNombre.toLowerCase().contains('laboratorista');

  /// Retorna true si tiene privilegios para acceder a toda la plataforma (Admin, Docente, Laboratorista)
  bool get tieneAccesoTotal => !esAlumno;

  /// Retorna la etiqueta legible del rol
  String get rolEtiqueta {
    if (esAdmin) return 'Administrador';
    if (esDocente) return 'Docente';
    if (esLaboratorista) return 'Laboratorista';
    if (esAlumno) return 'Alumno Agronomía';
    return rolNombre.isNotEmpty ? rolNombre : 'Personal';
  }
}
