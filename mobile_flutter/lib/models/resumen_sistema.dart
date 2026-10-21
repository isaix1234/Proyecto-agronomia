/// KPIs e indicadores ejecutivos del laboratorio
class ResumenSistema {
  final int totalAccesos;
  final int accesosDenegados;
  final int totalAlertas;
  final int alertasPendientes;
  final int totalMovimientos;
  final int totalInsumos;
  final int instrumentosAruco;
  final int totalCaducados;
  final int totalPorVencer;
  final int aforoActual;
  final int aforoMaximo;

  ResumenSistema({
    this.totalAccesos = 0,
    this.accesosDenegados = 0,
    this.totalAlertas = 0,
    this.alertasPendientes = 0,
    this.totalMovimientos = 0,
    this.totalInsumos = 0,
    this.instrumentosAruco = 0,
    this.totalCaducados = 0,
    this.totalPorVencer = 0,
    this.aforoActual = 10,
    this.aforoMaximo = 35,
  });

  factory ResumenSistema.fromJson(Map<String, dynamic> json) {
    return ResumenSistema(
      totalAccesos: json['total_accesos'] ?? 0,
      accesosDenegados: json['accesos_denegados'] ?? 0,
      totalAlertas: json['total_alertas'] ?? 0,
      alertasPendientes: json['alertas_pendientes'] ?? 0,
      totalMovimientos: json['total_movimientos_inventario'] ?? 0,
      totalInsumos: json['total_insumos_catalogo'] ?? 0,
      instrumentosAruco: json['instrumentos_con_aruco'] ?? 0,
      totalCaducados: json['total_caducados'] ?? 0,
      totalPorVencer: json['total_por_vencer'] ?? 0,
      aforoActual: json['aforo_actual'] ?? json['personas_presentes'] ?? 8,
      aforoMaximo: json['aforo_maximo'] ?? 25,
    );
  }
}
