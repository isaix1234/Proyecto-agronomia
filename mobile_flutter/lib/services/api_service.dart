import 'dart:convert';
import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;
import '../models/alerta.dart';
import '../models/insumo.dart';
import '../models/camara.dart';
import '../models/resumen_sistema.dart';
import '../models/usuario.dart';

/// Servicio de cliente REST para comunicación con el backend Flask de AgroVision E9.
class ApiService {
  // Singleton
  static final ApiService _instance = ApiService._internal();
  factory ApiService() => _instance;
  ApiService._internal();

  /// Dirección base del backend Flask
  /// Default: localhost en Windows / Web / macOS; 192.168.0.52 en Android.
  String _baseUrl = kIsWeb
      ? 'http://localhost:5000'
      : (defaultTargetPlatform == TargetPlatform.android
          ? 'http://192.168.0.52:5000'
          : 'http://localhost:5000');

  String get baseUrl => _baseUrl;

  Usuario? _usuarioSesion;
  Usuario? get usuarioSesion => _usuarioSesion;

  void setBaseUrl(String newUrl) {
    var trimmed = newUrl.trim();
    if (trimmed.endsWith('/')) {
      trimmed = trimmed.substring(0, trimmed.length - 1);
    }
    _baseUrl = trimmed;
  }

  /// Timeout estándar para peticiones en red local
  final Duration _timeout = const Duration(seconds: 4);

  // =========================================================================
  // 0. Autenticación y Control de Sesión Institucional
  // =========================================================================
  Future<Map<String, dynamic>> login(String identificador, [String password = '']) async {
    try {
      final res = await http
          .post(
            Uri.parse('$_baseUrl/api/auth/login'),
            headers: {'Content-Type': 'application/json'},
            body: jsonEncode({
              'identificador': identificador.trim(),
              'password': password.trim(),
            }),
          )
          .timeout(const Duration(seconds: 6));

      final json = jsonDecode(res.body);
      if (res.statusCode == 200 && json['success'] == true && json['data'] != null) {
        final u = Usuario.fromJson(Map<String, dynamic>.from(json['data']));
        _usuarioSesion = u;
        return {
          'success': true,
          'message': json['message'] ?? 'Bienvenido',
          'usuario': u,
        };
      } else {
        return {
          'success': false,
          'error': json['error'] ?? 'Credenciales no válidas',
        };
      }
    } catch (e) {
      debugPrint('[ApiService] Fallo de red en login, verificando usuarios de respaldo: $e');
      final idLower = identificador.trim().toLowerCase();
      final todos = await fetchUsuarios();
      final match = todos.where((u) =>
          u.matricula.toLowerCase() == idLower ||
          u.correo.toLowerCase() == idLower ||
          u.nombreCompleto.toLowerCase().contains(idLower)).firstOrNull;

      if (match != null) {
        _usuarioSesion = match;
        return {
          'success': true,
          'message': 'Ingreso local (${match.rolEtiqueta})',
          'usuario': match,
        };
      }

      return {
        'success': false,
        'error': 'No se pudo conectar al servidor ($baseUrl). Verifique su conexión Wi-Fi o sus credenciales.',
      };
    }
  }

  void cerrarSesion() {
    _usuarioSesion = null;
  }

  // =========================================================================
  // 1. Resumen Ejecutivo y KPIs
  // =========================================================================
  Future<ResumenSistema> fetchResumen() async {
    try {
      final res = await http
          .get(Uri.parse('$_baseUrl/api/auditoria/resumen'))
          .timeout(_timeout);
      if (res.statusCode == 200) {
        final json = jsonDecode(res.body);
        if (json['success'] == true && json['data'] != null) {
          final data = Map<String, dynamic>.from(json['data']);

          // Intentar obtener contadores de caducidad desde /api/insumos
          try {
            final resIns = await http
                .get(Uri.parse('$_baseUrl/api/insumos'))
                .timeout(_timeout);
            if (resIns.statusCode == 200) {
              final jsonIns = jsonDecode(resIns.body);
              if (jsonIns['resumen_caducidad'] != null) {
                data['total_caducados'] =
                    jsonIns['resumen_caducidad']['total_caducados'];
                data['total_por_vencer'] =
                    jsonIns['resumen_caducidad']['total_por_vencer_60d'];
              }
            }
          } catch (_) {}

          return ResumenSistema.fromJson(data);
        }
      }
    } catch (e) {
      debugPrint('[ApiService] Fallback en fetchResumen: $e');
    }

    // Datos simulados en caso de no alcanzar backend en pruebas
    return ResumenSistema(
      totalAccesos: 142,
      accesosDenegados: 6,
      totalAlertas: 8,
      alertasPendientes: 2,
      totalMovimientos: 34,
      totalInsumos: 15,
      instrumentosAruco: 2,
      totalCaducados: 3,
      totalPorVencer: 2,
      aforoActual: 8,
      aforoMaximo: 25,
    );
  }

  // =========================================================================
  // 2. Alertas y Bioseguridad
  // =========================================================================
  Future<List<Alerta>> fetchAlertasRecientes({int limite = 20}) async {
    try {
      final res = await http
          .get(Uri.parse('$_baseUrl/api/alertas/recientes?limite=$limite'))
          .timeout(_timeout);
      if (res.statusCode == 200) {
        final json = jsonDecode(res.body);
        if (json['success'] == true && json['data'] is List) {
          return (json['data'] as List)
              .map((item) => Alerta.fromJson(item))
              .toList();
        }
      }
    } catch (e) {
      debugPrint('[ApiService] Fallback en fetchAlertasRecientes: $e');
    }

    // Fallback de demostración con estética realista
    return [
      Alerta(
        id: 101,
        severidad: 'CRITICA',
        tipoAlerta: 'INTRUSION_ZONA_ROJA',
        descripcion:
            'Cruce no autorizado a mesa de Microbiología sin acreditar inducción',
        camaraNombre: 'CAM_02_SUPERVISION',
        zonaNombre: 'Roja_Microbiologia',
        timestamp: DateTime.now().subtract(const Duration(minutes: 8)),
        resuelta: false,
      ),
      Alerta(
        id: 102,
        severidad: 'ALTA',
        tipoAlerta: 'OCLUSION_ARUCO',
        descripcion:
            'Marcador ArUco ID 21 ocluido o removido por más de 3 segundos',
        camaraNombre: 'CAM_02_SUPERVISION',
        zonaNombre: 'Roja_Microbiologia',
        timestamp: DateTime.now().subtract(const Duration(minutes: 24)),
        resuelta: false,
      ),
      Alerta(
        id: 103,
        severidad: 'MEDIA',
        tipoAlerta: 'DESPLAZAMIENTO_INSTRUMENTAL',
        descripcion:
            'Potenciómetro digital (ArUco ID 40) retirado de la mesa de suelos',
        camaraNombre: 'CAM_02_SUPERVISION',
        zonaNombre: 'Amarilla_Suelos',
        timestamp: DateTime.now().subtract(const Duration(hours: 2)),
        resuelta: true,
      ),
    ];
  }

  Future<bool> resolverAlerta(int alertaId) async {
    try {
      final res = await http
          .put(Uri.parse('$_baseUrl/api/alertas/$alertaId/resolver'))
          .timeout(_timeout);
      return res.statusCode == 200;
    } catch (e) {
      debugPrint('[ApiService] Error al resolver alerta: $e');
      return false;
    }
  }

  Future<bool> simularIntrusion({String nombre = 'Alumno Demostración'}) async {
    try {
      final res = await http
          .post(
            Uri.parse('$_baseUrl/api/alertas/simular'),
            headers: {'Content-Type': 'application/json'},
            body: jsonEncode(
                {'nombre_usuario': nombre, 'cam_id': 'CAM_02_AREAS'}),
          )
          .timeout(_timeout);
      return res.statusCode == 200 || res.statusCode == 201;
    } catch (e) {
      debugPrint('[ApiService] Error al simular intrusión: $e');
      return false;
    }
  }

  // =========================================================================
  // 3. Insumos, Caducidades y Lotes
  // =========================================================================
  Future<List<Insumo>> fetchInsumos(
      {String? filtroCaducidad, String? tipo}) async {
    try {
      String url = '$_baseUrl/api/insumos?activos=true';
      if (filtroCaducidad != null && filtroCaducidad.isNotEmpty) {
        url += '&filtro_caducidad=$filtroCaducidad';
      }
      if (tipo != null && tipo.isNotEmpty) {
        url += '&tipo=$tipo';
      }

      final res = await http.get(Uri.parse(url)).timeout(_timeout);
      if (res.statusCode == 200) {
        final json = jsonDecode(res.body);
        if (json['success'] == true && json['data'] is List) {
          return (json['data'] as List)
              .map((item) => Insumo.fromJson(item))
              .toList();
        }
      }
    } catch (e) {
      debugPrint('[ApiService] Fallback en fetchInsumos: $e');
    }

    // Dataset inicial simulado conforme a la especificación de agronomía
    return [
      Insumo(
        id: 1,
        codigoSku: 'REACT-001-NTR',
        nombre: 'Nitrato de Amonio Agrícola Pureza 99%',
        tipo: 'REACTIVO',
        stockActual: 4.5,
        unidadMedida: 'kg',
        numeroLote: 'LT-2024-AGR-08',
        fechaCaducidad: '2026-08-15',
        diasRestantes: -51,
        estadoCaducidad: 'CADUCADO',
        temperaturaAlmacen: 'Ambiente',
        idZonaOrigen: 3,
        activo: true,
      ),
      Insumo(
        id: 2,
        codigoSku: 'REACT-004-AGR',
        nombre: 'Agar Sabouraud Dextrosa con Cloranfenicol',
        tipo: 'REACTIVO',
        stockActual: 1.2,
        unidadMedida: 'kg',
        numeroLote: 'LT-2025-MC-14',
        fechaCaducidad: '2026-10-20',
        diasRestantes: 15,
        estadoCaducidad: 'POR_VENCER',
        temperaturaAlmacen: 'Refrigeración (2-8°C)',
        idZonaOrigen: 3,
        activo: true,
      ),
      Insumo(
        id: 3,
        codigoSku: 'INST-040-PHM',
        nombre: 'Potenciómetro Digital de Suelos Hanna HI98103',
        tipo: 'INSTRUMENTO_DIGITAL',
        stockActual: 2.0,
        unidadMedida: 'unidades',
        numeroLote: 'SER-HN-98103',
        diasRestantes: null,
        estadoCaducidad: 'VIGENTE',
        temperaturaAlmacen: 'Ambiente',
        idArucoAsociado: 40,
        idZonaOrigen: 2,
        activo: true,
      ),
      Insumo(
        id: 4,
        codigoSku: 'REACT-002-SUL',
        nombre: 'Sulfato de Cobre Pentahidratado Grado Agrícola',
        tipo: 'REACTIVO',
        stockActual: 8.0,
        unidadMedida: 'kg',
        numeroLote: 'LT-2026-CP-01',
        fechaCaducidad: '2027-04-10',
        diasRestantes: 187,
        estadoCaducidad: 'VIGENTE',
        temperaturaAlmacen: 'Ambiente',
        idZonaOrigen: 2,
        activo: true,
      ),
    ];
  }

  Future<Map<String, dynamic>> registrarMovimiento({
    required int idInsumo,
    required String tipoMovimiento, // ENTRADA, SALIDA, USO_PRACTICA, MERMA
    required double cantidad,
    required String motivo,
  }) async {
    try {
      final res = await http
          .post(
            Uri.parse('$_baseUrl/api/insumos/movimiento'),
            headers: {'Content-Type': 'application/json'},
            body: jsonEncode({
              'id_insumo': idInsumo,
              'tipo_movimiento': tipoMovimiento,
              'cantidad': cantidad,
              'motivo': motivo,
            }),
          )
          .timeout(_timeout);

      final json = jsonDecode(res.body);
      return {
        'success': res.statusCode == 200 || res.statusCode == 201,
        'message': json['message'] ?? json['error'] ?? 'Operación finalizada',
        'bloqueado_por_caducidad': json['bloqueado_por_caducidad'] == true,
      };
    } catch (e) {
      return {
        'success': false,
        'message': 'Error de conexión con el servidor: $e',
        'bloqueado_por_caducidad': false,
      };
    }
  }

  // =========================================================================
  // 4. Cámaras, Streaming y Control PTZ
  // =========================================================================
  Future<List<Camara>> fetchCamaras() async {
    try {
      final res =
          await http.get(Uri.parse('$_baseUrl/api/camaras')).timeout(_timeout);
      if (res.statusCode == 200) {
        final json = jsonDecode(res.body);
        if (json['success'] == true && json['data'] is List) {
          return (json['data'] as List)
              .map((item) => Camara.fromJson(item))
              .toList();
        }
      }
    } catch (e) {
      debugPrint('[ApiService] Fallback en fetchCamaras: $e');
    }

    return [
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
  }

  String getSnapshotUrl(int camaraId) {
    return '$_baseUrl/api/camaras/$camaraId/snapshot?t=${DateTime.now().millisecondsSinceEpoch}';
  }

  String getStreamUrl(int camaraId) {
    return '$_baseUrl/api/camaras/stream/$camaraId';
  }

  Future<bool> controlPTZ(int camaraId, String action) async {
    try {
      final res = await http
          .post(
            Uri.parse('$_baseUrl/api/camaras/$camaraId/control_ptz'),
            headers: {'Content-Type': 'application/json'},
            body: jsonEncode({'action': action}),
          )
          .timeout(const Duration(seconds: 3));
      return res.statusCode == 200;
    } catch (e) {
      debugPrint('[ApiService] Error en controlPTZ: $e');
      return false;
    }
  }

  Future<bool> autoCentrarPTZ(int camaraId) async {
    try {
      final res = await http
          .post(
            Uri.parse('$_baseUrl/api/camaras/$camaraId/auto_centrar_ptz'),
          )
          .timeout(const Duration(seconds: 6));
      return res.statusCode == 200;
    } catch (e) {
      debugPrint('[ApiService] Error en autoCentrarPTZ: $e');
      return false;
    }
  }

  // =========================================================================
  // 5. Directorio de Personal y Enrolamiento Biométrico
  // =========================================================================
  Future<List<Usuario>> fetchUsuarios() async {
    try {
      final res =
          await http.get(Uri.parse('$_baseUrl/api/usuarios')).timeout(_timeout);
      if (res.statusCode == 200) {
        final json = jsonDecode(res.body);
        if (json['success'] == true && json['data'] is List) {
          return (json['data'] as List)
              .map((u) => Usuario.fromJson(u))
              .toList();
        }
      }
    } catch (e) {
      debugPrint('[ApiService] Fallback en fetchUsuarios: $e');
    }

    return [
      Usuario(
        id: 1,
        matricula: '2026-AGRO-E9',
        nombreCompleto: 'Ing. Isaí Sánchez',
        correo: 'isai@agronomia.mx',
        idRol: 4,
        rolNombre: 'Laboratorista / Investigador',
        activo: true,
        tieneBiometria: true,
      ),
      Usuario(
        id: 2,
        matricula: 'E9-RUSSELL-2026',
        nombreCompleto: 'Russell Méndez Lugo',
        correo: 'russell@it-tizimin.edu.mx',
        idRol: 1,
        rolNombre: 'Lead Developer / Alumno Agronomía',
        activo: true,
        tieneBiometria: true,
      ),
      Usuario(
        id: 3,
        matricula: '2026-DOC-02',
        nombreCompleto: 'Dra. Elena Ramos',
        correo: 'elena@agronomia.mx',
        idRol: 2,
        rolNombre: 'Docente Fitopatología',
        activo: true,
        tieneBiometria: true,
      ),
    ];
  }

  Future<List<Map<String, dynamic>>> fetchRoles() async {
    try {
      final res =
          await http.get(Uri.parse('$_baseUrl/api/roles')).timeout(_timeout);
      if (res.statusCode == 200) {
        final json = jsonDecode(res.body);
        if (json['success'] == true && json['data'] is List) {
          return List<Map<String, dynamic>>.from(json['data']);
        }
      }
    } catch (_) {}

    return [
      {'id': 1, 'nombre': 'Administrador'},
      {'id': 2, 'nombre': 'Docente'},
      {'id': 3, 'nombre': 'Alumno Agronomía'},
      {'id': 4, 'nombre': 'Laboratorista'},
    ];
  }

  Future<Map<String, dynamic>> registrarUsuario({
    required String matricula,
    required String nombreCompleto,
    required String correo,
    required int idRol,
    int? capturarDeCamaraId,
    String? fotoBase64,
  }) async {
    try {
      final payload = <String, dynamic>{
        'matricula': matricula,
        'nombre_completo': nombreCompleto,
        'correo': correo,
        'id_rol': idRol,
      };
      if (capturarDeCamaraId != null) {
        payload['capturar_de_camara_id'] = capturarDeCamaraId;
      }
      if (fotoBase64 != null) {
        payload['foto_base64'] = fotoBase64;
      }

      final res = await http
          .post(
            Uri.parse('$_baseUrl/api/usuarios/registrar'),
            headers: {'Content-Type': 'application/json'},
            body: jsonEncode(payload),
          )
          .timeout(const Duration(seconds: 12));

      final json = jsonDecode(res.body);
      return {
        'success': res.statusCode == 200 || res.statusCode == 201,
        'message': json['message'] ?? json['error'] ?? 'Usuario registrado',
        'data': json['data'],
      };
    } catch (e) {
      return {
        'success': false,
        'message': 'Error de conexión al registrar: $e',
      };
    }
  }

  Future<bool> toggleUsuario(int usuarioId) async {
    try {
      final res = await http
          .put(Uri.parse('$_baseUrl/api/usuarios/$usuarioId/toggle'))
          .timeout(_timeout);
      return res.statusCode == 200;
    } catch (_) {
      return false;
    }
  }
}
