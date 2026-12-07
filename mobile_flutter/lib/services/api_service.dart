import 'dart:convert';
import 'dart:io';
import 'dart:async';
import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;
import 'package:path_provider/path_provider.dart';
import '../models/alerta.dart';
import '../models/insumo.dart';
import '../models/camara.dart';
import '../models/resumen_sistema.dart';
import '../models/usuario.dart';

/// Servicio de cliente REST para comunicación con el backend Flask de AgroVision.
class ApiService {
  // Singleton
  static final ApiService _instance = ApiService._internal();
  factory ApiService() => _instance;
  ApiService._internal() {
    // Iniciar auto-descubrimiento en segundo plano al instanciar
    if (!kIsWeb) {
      descubrirServidor();
    }
  }

  /// Dirección base del backend Flask
  /// Inicia priorizando el último servidor guardado o detectado automáticamente en la LAN.
  String _baseUrl = kIsWeb
      ? 'http://localhost:5000'
      : (defaultTargetPlatform == TargetPlatform.android
          ? 'http://192.168.43.175:5000'
          : 'http://localhost:5000');

  String get baseUrl => _baseUrl;

  final ValueNotifier<String> baseUrlNotifier = ValueNotifier<String>(
    kIsWeb
        ? 'http://localhost:5000'
        : (defaultTargetPlatform == TargetPlatform.android
            ? 'http://192.168.43.175:5000'
            : 'http://localhost:5000'),
  );
  final ValueNotifier<bool> buscandoNotifier = ValueNotifier<bool>(false);
  final ValueNotifier<bool> conectadoNotifier = ValueNotifier<bool>(false);

  Usuario? _usuarioSesion;
  Usuario? get usuarioSesion => _usuarioSesion;

  void setBaseUrl(String newUrl, {bool persistir = true}) {
    var trimmed = newUrl.trim();
    if (trimmed.isNotEmpty && !trimmed.startsWith('http://') && !trimmed.startsWith('https://')) {
      trimmed = 'http://$trimmed';
    }
    if (trimmed.endsWith('/')) {
      trimmed = trimmed.substring(0, trimmed.length - 1);
    }
    if (trimmed.isNotEmpty) {
      _baseUrl = trimmed;
      baseUrlNotifier.value = trimmed;
      if (persistir && !kIsWeb) {
        _guardarUrlLocal(trimmed);
      }
    }
  }

  /// Timeout estándar para peticiones en red local
  final Duration _timeout = const Duration(seconds: 4);

  // =========================================================================
  // Persistencia y Auto-descubrimiento dinámico del servidor en Wi-Fi / LAN
  // =========================================================================
  Future<String?>? _busquedaActiva;
  static const String _urlCacheFileName = 'agrovision_server_url.txt';

  Future<String?> _cargarUrlGuardada() async {
    try {
      final dir = await getApplicationDocumentsDirectory();
      final f = File('${dir.path}/$_urlCacheFileName');
      if (await f.exists()) {
        final raw = (await f.readAsString()).trim();
        if (raw.startsWith('http')) return raw;
      }
    } catch (_) {}
    return null;
  }

  Future<void> _guardarUrlLocal(String url) async {
    try {
      final dir = await getApplicationDocumentsDirectory();
      final f = File('${dir.path}/$_urlCacheFileName');
      await f.writeAsString(url, flush: true);
    } catch (_) {}
  }

  /// Verifica de forma ligera (<5ms en LAN) si la URL corresponde al backend AgroVision
  Future<bool> _probarEndpoint(String url, Duration timeout) async {
    try {
      final clean = url.endsWith('/') ? url.substring(0, url.length - 1) : url;
      final res = await http.get(Uri.parse('$clean/api/info')).timeout(timeout);
      if (res.statusCode == 200) {
        final json = jsonDecode(res.body);
        return json is Map && json['success'] == true && json['puerto'] == 5000;
      }
      return false;
    } catch (_) {
      return false;
    }
  }

  /// Obtiene las subredes IPv4 activas del dispositivo y las direcciones de broadcast
  Future<List<String>> _obtenerSubredesDispositivo() async {
    final subredes = <String>[];
    try {
      final interfaces = await NetworkInterface.list(
        includeLoopback: false,
        type: InternetAddressType.IPv4,
      );
      for (final iface in interfaces) {
        for (final addr in iface.addresses) {
          final partes = addr.address.split('.');
          if (partes.length == 4) {
            final prefix = '${partes[0]}.${partes[1]}.${partes[2]}';
            if (!subredes.contains(prefix)) {
              subredes.add(prefix);
            }
          }
        }
      }
    } catch (e) {
      debugPrint('[ApiService] Error leyendo interfaces locales: $e');
    }
    return subredes;
  }

  /// Auto-descubrimiento instantáneo vía Broadcast UDP (puerto 5005)
  Future<String?> _descubrirViaUdp(List<String> subredes) async {
    RawDatagramSocket? sock;
    try {
      sock = await RawDatagramSocket.bind(InternetAddress.anyIPv4, 0);
      sock.broadcastEnabled = true;

      final completer = Completer<String?>();
      sock.listen((event) {
        if (event == RawSocketEvent.read) {
          final dg = sock?.receive();
          if (dg != null) {
            try {
              final text = utf8.decode(dg.data).trim();
              final json = jsonDecode(text);
              if (json is Map && json['url'] is String && !completer.isCompleted) {
                completer.complete(json['url'] as String);
              } else if (json is Map && json['ip'] is String && !completer.isCompleted) {
                completer.complete('http://${json['ip']}:5000');
              }
            } catch (_) {}
          }
        }
      });

      final payload = utf8.encode('AGROVISION_DISCOVER');
      final destinos = <InternetAddress>[
        InternetAddress('255.255.255.255'),
        for (final prefix in subredes) InternetAddress('$prefix.255'),
      ];

      for (int intento = 0; intento < 2; intento++) {
        for (final dest in destinos) {
          try {
            sock.send(payload, dest, 5005);
          } catch (_) {}
        }
        await Future.delayed(const Duration(milliseconds: 220));
        if (completer.isCompleted) break;
      }

      final candidato = await completer.future.timeout(
        const Duration(milliseconds: 700),
        onTimeout: () => null,
      );

      if (candidato != null && await _probarEndpoint(candidato, const Duration(milliseconds: 1200))) {
        return candidato;
      }
    } catch (e) {
      debugPrint('[ApiService] UDP discovery falló: $e');
    } finally {
      sock?.close();
    }
    return null;
  }

  /// Escanea una subred en lotes controlados de 32 hosts para evitar saturar ARP/sockets en Android
  Future<String?> _escanearSubredCompleta(String prefix) async {
    const int chunkSize = 32;
    for (int start = 1; start <= 254; start += chunkSize) {
      final int end = (start + chunkSize - 1).clamp(1, 254);
      final List<Future<String?>> lote = [];

      for (int i = start; i <= end; i++) {
        final ip = '$prefix.$i';
        lote.add(() async {
          Socket? s;
          try {
            s = await Socket.connect(ip, 5000, timeout: const Duration(milliseconds: 550));
            s.destroy();
            final url = 'http://$ip:5000';
            if (await _probarEndpoint(url, const Duration(milliseconds: 1200))) {
              return url;
            }
          } catch (_) {
            s?.destroy();
          }
          return null;
        }());
      }

      final resultados = await Future.wait(lote);
      for (final hit in resultados) {
        if (hit != null) return hit;
      }
    }
    return null;
  }

  /// Busca dinámicamente el servidor backend en cualquier red local actual
  /// usando: 1) caché/candidatos inmediatos, 2) UDP Broadcast, 3) barrido TCP por lotes.
  /// Garantiza ejecución única concurrente para no duplicar escaneos al iniciar.
  Future<String?> descubrirServidor({bool forzar = false}) {
    if (_busquedaActiva != null && !forzar) {
      return _busquedaActiva!;
    }
    if (_busquedaActiva != null && forzar) {
      // Si ya hay un escaneo activo al arrancar, esperar ese mismo resultado en lugar de colisionar sockets
      return _busquedaActiva!;
    }

    final future = _ejecutarDescubrimiento();
    _busquedaActiva = future;
    future.whenComplete(() {
      if (identical(_busquedaActiva, future)) {
        _busquedaActiva = null;
      }
    });
    return future;
  }

  Future<String?> _ejecutarDescubrimiento() async {
    buscandoNotifier.value = true;
    try {
      final savedUrl = kIsWeb ? null : await _cargarUrlGuardada();

      // 1. Verificación rápida de candidatos directos en paralelo (< 1.2s)
      final candidatos = <String>{
        if (savedUrl != null) savedUrl,
        _baseUrl,
        'http://127.0.0.1:5000',
        'http://localhost:5000',
        'http://10.0.2.2:5000',
      }.toList();

      final checks = await Future.wait(
        candidatos.map((u) async => (await _probarEndpoint(u, const Duration(milliseconds: 1000))) ? u : null),
      );
      for (final okUrl in checks) {
        if (okUrl != null) {
          setBaseUrl(okUrl);
          conectadoNotifier.value = true;
          debugPrint('[ApiService] [SERVIDOR INMEDIATO ACTIVO]: $_baseUrl');
          return _baseUrl;
        }
      }

      if (!kIsWeb) {
        final subredesDispositivo = await _obtenerSubredesDispositivo();

        // 2. Descubrimiento instantáneo vía Broadcast UDP (puerto 5005)
        final viaUdp = await _descubrirViaUdp(subredesDispositivo);
        if (viaUdp != null) {
          setBaseUrl(viaUdp);
          conectadoNotifier.value = true;
          debugPrint('[ApiService] [SERVIDOR DETECTADO POR UDP]: $_baseUrl');
          return _baseUrl;
        }

        // 3. Respaldo TCP por lotes: priorizar la subred real del dispositivo primero
        final ordenSubredes = <String>[
          ...subredesDispositivo,
          '192.168.0',
          '192.168.1',
          '192.168.43',
          '192.168.100',
        ];
        final yaEscaneadas = <String>{};

        for (final prefix in ordenSubredes) {
          if (!yaEscaneadas.add(prefix)) continue;
          final encontrado = await _escanearSubredCompleta(prefix);
          if (encontrado != null) {
            setBaseUrl(encontrado);
            conectadoNotifier.value = true;
            debugPrint('[ApiService] [SERVIDOR LOCALIZADO EN SUBRED $prefix]: $_baseUrl');
            return _baseUrl;
          }
        }
      }

      conectadoNotifier.value = false;
      debugPrint('[ApiService] No se detectó servidor activo. Manteniendo: $_baseUrl');
      return null;
    } finally {
      buscandoNotifier.value = false;
    }
  }

  // =========================================================================
  // 0. Autenticación y Control de Sesión Institucional
  // =========================================================================
  Future<Map<String, dynamic>> login(String identificador, [String password = '']) async {
    // 1. Probar login con la URL configurada actualmente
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
          .timeout(const Duration(seconds: 4));

      final json = jsonDecode(res.body);
      if (res.statusCode == 200 && json['success'] == true && json['data'] != null) {
        final u = Usuario.fromJson(Map<String, dynamic>.from(json['data']));
        _usuarioSesion = u;
        return {
          'success': true,
          'message': json['message'] ?? 'Bienvenido',
          'usuario': u,
        };
      } else if (res.statusCode == 400 ||
          res.statusCode == 401 ||
          res.statusCode == 403 ||
          res.statusCode == 404) {
        return {
          'success': false,
          'error': json['error'] ?? 'Credenciales no válidas',
        };
      }
    } catch (e) {
      debugPrint('[ApiService] Falló petición a $_baseUrl: $e. Escaneando la red...');
    }

    // 2. Si la conexión falló, buscar automáticamente el servidor en la red actual
    final nuevoServidor = await descubrirServidor(forzar: true);
    if (nuevoServidor != null && nuevoServidor.isNotEmpty) {
      try {
        final res2 = await http
            .post(
              Uri.parse('$nuevoServidor/api/auth/login'),
              headers: {'Content-Type': 'application/json'},
              body: jsonEncode({
                'identificador': identificador.trim(),
                'password': password.trim(),
              }),
            )
            .timeout(const Duration(seconds: 4));

        final json2 = jsonDecode(res2.body);
        if (res2.statusCode == 200 && json2['success'] == true && json2['data'] != null) {
          final u = Usuario.fromJson(Map<String, dynamic>.from(json2['data']));
          _usuarioSesion = u;
          return {
            'success': true,
            'message': json2['message'] ?? 'Bienvenido',
            'usuario': u,
          };
        } else if (res2.statusCode == 400 ||
            res2.statusCode == 401 ||
            res2.statusCode == 403 ||
            res2.statusCode == 404) {
          return {
            'success': false,
            'error': json2['error'] ?? 'Credenciales no válidas',
          };
        }
      } catch (_) {}
    }

    return {
      'success': false,
      'error': 'No se pudo conectar con el servidor en $_baseUrl. Verifica que el servidor backend esté encendido y que el dispositivo esté en la misma red Wi-Fi.',
    };
  }

  void cerrarSesion() {
    _usuarioSesion = null;
  }

  // =========================================================================
  // 1. Resumen Ejecutivo y KPIs
  // =========================================================================
  Future<Map<String, dynamic>> fetchEstadoHibrido() async {
    try {
      final res = await http
          .get(Uri.parse('$_baseUrl/api/hibrido/estado'))
          .timeout(_timeout);
      if (res.statusCode == 200) {
        final json = jsonDecode(res.body);
        if (json['success'] == true && json['hibrido'] != null) {
          return Map<String, dynamic>.from(json['hibrido']);
        }
      }
    } catch (e) {
      debugPrint('[ApiService] Fallback en fetchEstadoHibrido: $e');
    }
    return {
      'modo': 'LOCAL',
      'nube_disponible': false,
      'detalle': 'Operando en Edge Local SQLite sin conexión a la nube.',
    };
  }

  Future<Map<String, dynamic>> sincronizarHibrido() async {
    try {
      final res = await http
          .post(Uri.parse('$_baseUrl/api/hibrido/sincronizar'))
          .timeout(const Duration(seconds: 15));
      final json = jsonDecode(res.body);
      return Map<String, dynamic>.from(json);
    } catch (e) {
      debugPrint('[ApiService] Error al sincronizar híbrido: $e');
      return {
        'success': false,
        'error': 'No se pudo contactar con el servicio de sincronización ($e)',
      };
    }
  }

  Future<Map<String, dynamic>?> registrarPasoAforo(String tipo, {int? idUsuario}) async {
    try {
      final res = await http.post(
        Uri.parse('$_baseUrl/api/aforo/registrar_evento'),
        headers: {'Content-Type': 'application/json'},
        body: jsonEncode({
          'tipo': tipo,
          'id_usuario': idUsuario,
        }),
      ).timeout(_timeout);
      if (res.statusCode == 200) {
        final json = jsonDecode(res.body);
        if (json['success'] == true && json['data'] != null) {
          return Map<String, dynamic>.from(json['data']);
        }
      }
    } catch (e) {
      debugPrint('[ApiService] Error al registrar paso de aforo: $e');
    }
    return null;
  }

  Future<Map<String, dynamic>?> fetchAforoActual() async {
    try {
      final res = await http
          .get(Uri.parse('$_baseUrl/api/aforo/actual'))
          .timeout(const Duration(seconds: 4));
      if (res.statusCode == 200) {
        final json = jsonDecode(res.body);
        if (json['success'] == true && json['data'] != null) {
          return Map<String, dynamic>.from(json['data']);
        }
      }
    } catch (e) {
      debugPrint('[ApiService] Error al consultar aforo actual: $e');
    }
    return null;
  }

  Future<Map<String, dynamic>?> fetchAforoConfiguracion() async {
    try {
      final res = await http
          .get(Uri.parse('$_baseUrl/api/aforo/configuracion'))
          .timeout(const Duration(seconds: 4));
      if (res.statusCode == 200) {
        final json = jsonDecode(res.body);
        if (json['success'] == true && json['data'] != null) {
          return Map<String, dynamic>.from(json['data']);
        }
      }
    } catch (e) {
      debugPrint('[ApiService] Error al consultar configuración de aforo: $e');
    }
    return null;
  }

  Future<bool> actualizarConfiguracionAforo({
    String? modoCamara,
    int? aforoMaximo,
    int? camaraId,
  }) async {
    try {
      final res = await http.post(
        Uri.parse('$_baseUrl/api/aforo/configuracion'),
        headers: {'Content-Type': 'application/json'},
        body: jsonEncode({
          if (modoCamara != null) 'modo_camara': modoCamara,
          if (aforoMaximo != null) 'aforo_maximo': aforoMaximo,
          if (camaraId != null) 'camara_id': camaraId,
        }),
      ).timeout(const Duration(seconds: 5));
      if (res.statusCode == 200) {
        final json = jsonDecode(res.body);
        return json['success'] == true;
      }
    } catch (e) {
      debugPrint('[ApiService] Error al actualizar configuración de aforo: $e');
    }
    return false;
  }

  Future<Map<String, dynamic>?> fetchIdentificadosHoy({
    String? fecha,
    String? query,
  }) async {
    try {
      final params = <String, String>{};
      if (fecha != null && fecha.isNotEmpty) params['fecha'] = fecha;
      if (query != null && query.isNotEmpty) params['q'] = query;
      final uri = Uri.parse('$_baseUrl/api/auditoria/identificados_hoy')
          .replace(queryParameters: params.isEmpty ? null : params);
      final res = await http.get(uri).timeout(_timeout);
      if (res.statusCode == 200) {
        final json = jsonDecode(res.body);
        if (json['success'] == true) {
          return Map<String, dynamic>.from(json);
        }
      }
    } catch (e) {
      debugPrint('[ApiService] Error consultando identificados hoy: $e');
    }
    return null;
  }

  Future<List<Map<String, dynamic>>> fetchAuditoriaAccesos({
    String? fechaInicio,
    String? fechaFin,
    String? tipoEvento,
    String? query,
    int limite = 100,
  }) async {
    try {
      final params = <String, String>{'limite': '$limite'};
      if (fechaInicio != null && fechaInicio.isNotEmpty) {
        params['fecha_inicio'] = fechaInicio;
      }
      if (fechaFin != null && fechaFin.isNotEmpty) {
        params['fecha_fin'] = fechaFin;
      }
      if (tipoEvento != null && tipoEvento.isNotEmpty) {
        params['tipo_evento'] = tipoEvento;
      }
      if (query != null && query.isNotEmpty) {
        params['q'] = query;
      }
      final uri = Uri.parse('$_baseUrl/api/auditoria/accesos')
          .replace(queryParameters: params);
      final res = await http.get(uri).timeout(_timeout);
      if (res.statusCode == 200) {
        final json = jsonDecode(res.body);
        if (json['success'] == true && json['data'] is List) {
          return (json['data'] as List)
              .map((e) => Map<String, dynamic>.from(e as Map))
              .toList();
        }
      }
    } catch (e) {
      debugPrint('[ApiService] Error consultando auditoría de accesos: $e');
    }
    return [];
  }

  String getReporteAccesosImpresionUrl({String? fechaInicio, String? fechaFin}) {
    final params = <String, String>{};
    if (fechaInicio != null && fechaInicio.isNotEmpty) {
      params['fecha_inicio'] = fechaInicio;
    }
    if (fechaFin != null && fechaFin.isNotEmpty) {
      params['fecha_fin'] = fechaFin;
    }
    return Uri.parse('$_baseUrl/api/auditoria/reporte_accesos_impresion')
        .replace(queryParameters: params.isEmpty ? null : params)
        .toString();
  }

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

  Future<Map<String, dynamic>> crearInsumo(Map<String, dynamic> payload) async {
    try {
      final res = await http
          .post(
            Uri.parse('$_baseUrl/api/insumos'),
            headers: {'Content-Type': 'application/json'},
            body: jsonEncode(payload),
          )
          .timeout(_timeout);

      final json = jsonDecode(res.body);
      return {
        'success': res.statusCode == 200 || res.statusCode == 201,
        'message': json['message'] ?? json['error'] ?? 'Insumo registrado con éxito',
        'data': json['data'],
      };
    } catch (e) {
      return {
        'success': false,
        'message': 'Error de conexión con el servidor: $e',
      };
    }
  }

  Future<Map<String, dynamic>> registrarMovimiento({
    required int idInsumo,
    required String tipoMovimiento, // ENTRADA, SALIDA, USO_PRACTICA, MERMA
    required double cantidad,
    required String motivo,
    int? idUsuario,
  }) async {
    try {
      final payload = {
        'id_insumo': idInsumo,
        'tipo_movimiento': tipoMovimiento,
        'cantidad': cantidad,
        'motivo': motivo,
      };
      if (idUsuario != null) {
        payload['id_usuario'] = idUsuario;
      }

      final res = await http
          .post(
            Uri.parse('$_baseUrl/api/insumos/movimiento'),
            headers: {'Content-Type': 'application/json'},
            body: jsonEncode(payload),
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

  Future<List<Map<String, dynamic>>> fetchMovimientosInsumos({int? idInsumo, String? tipo}) async {
    try {
      String url = '$_baseUrl/api/insumos/movimientos?limite=100';
      if (idInsumo != null) url += '&id_insumo=$idInsumo';
      if (tipo != null && tipo.isNotEmpty) url += '&tipo=$tipo';
      final res = await http.get(Uri.parse(url)).timeout(_timeout);
      if (res.statusCode == 200) {
        final json = jsonDecode(res.body);
        if (json['success'] == true && json['data'] is List) {
          return List<Map<String, dynamic>>.from(json['data']);
        }
      }
    } catch (e) {
      debugPrint('[ApiService] Error al obtener movimientos: $e');
    }
    return [];
  }

  /// Consulta el docente o laboratorista responsable activo en el laboratorio (según visión/acceso)
  Future<Map<String, dynamic>?> fetchDocenteActivo() async {
    try {
      final res = await http
          .get(Uri.parse('$_baseUrl/api/acceso/docente_activo'))
          .timeout(_timeout);
      if (res.statusCode == 200) {
        final json = jsonDecode(res.body);
        if (json['success'] == true && json['docente'] != null) {
          return Map<String, dynamic>.from(json['docente']);
        }
      }
    } catch (e) {
      debugPrint('[ApiService] Fallback en fetchDocenteActivo: $e');
    }
    return null;
  }

  /// Escanea la subred local actual y actualiza automáticamente las IPs de las cámaras Tapo/RTSP
  Future<Map<String, dynamic>> autoSincronizarCamaras() async {
    try {
      final res = await http
          .post(Uri.parse('$_baseUrl/api/camaras/auto_sincronizar'))
          .timeout(const Duration(seconds: 12));
      final json = jsonDecode(res.body);
      return {
        'success': json['success'] == true,
        'message': json['message'] ?? 'Escaneo completado',
        'actualizaciones': json['actualizaciones'] ?? [],
      };
    } catch (e) {
      return {
        'success': false,
        'message': 'Error al escanear la red: $e',
        'actualizaciones': [],
      };
    }
  }

  // =========================================================================
  // 4. Cámaras, Streaming y Control PTZ
  // =========================================================================
  List<Camara> _cachedCamaras = [];

  Future<List<Camara>> fetchCamaras() async {
    try {
      final res =
          await http.get(Uri.parse('$_baseUrl/api/camaras')).timeout(_timeout);
      if (res.statusCode == 200) {
        final json = jsonDecode(res.body);
        if (json['success'] == true && json['data'] is List) {
          final parsed = (json['data'] as List)
              .map((item) => Camara.fromJson(item))
              .toList();
          _cachedCamaras = parsed;
          return parsed;
        }
      }
    } catch (e) {
      debugPrint('[ApiService] Fallback en fetchCamaras: $e');
    }

    if (_cachedCamaras.isNotEmpty) {
      return _cachedCamaras;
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

  Future<Map<String, dynamic>> actualizarCamara(
    int camaraId, {
    required String nombre,
    required String ipCamara,
    required int puerto,
    required String usuarioRtsp,
    String? passwordRtsp,
    String? tipoStream,
    String? funcion,
    String? ubicacionZona,
    bool? activa,
  }) async {
    try {
      final body = <String, dynamic>{
        'nombre': nombre.trim(),
        'ip_camara': ipCamara.trim(),
        'puerto': puerto,
        'usuario_rtsp': usuarioRtsp.trim(),
        if (passwordRtsp != null && passwordRtsp.trim().isNotEmpty)
          'password_rtsp': passwordRtsp.trim(),
        if (tipoStream != null) 'tipo_stream': tipoStream,
        if (funcion != null) 'funcion': funcion,
        if (ubicacionZona != null) 'ubicacion_zona': ubicacionZona,
        if (activa != null) 'activa': activa,
      };
      final res = await http
          .put(
            Uri.parse('$_baseUrl/api/camaras/$camaraId'),
            headers: {'Content-Type': 'application/json'},
            body: jsonEncode(body),
          )
          .timeout(const Duration(seconds: 10));
      final json = jsonDecode(res.body);
      return {
        'success': res.statusCode == 200 && json['success'] == true,
        'message': json['message'] ?? json['error'] ?? 'Cámara actualizada',
        'data': json['data'],
      };
    } catch (e) {
      return {
        'success': false,
        'message': 'Error de conexión al actualizar cámara: $e',
      };
    }
  }

  Future<List<Map<String, dynamic>>> fetchArucoConfigs() async {
    try {
      final res = await http
          .get(Uri.parse('$_baseUrl/api/aruco/config'))
          .timeout(_timeout);
      if (res.statusCode == 200) {
        final json = jsonDecode(res.body);
        if (json['success'] == true && json['data'] is List) {
          return (json['data'] as List)
              .map((e) => Map<String, dynamic>.from(e as Map))
              .toList();
        }
      }
    } catch (e) {
      debugPrint('[ApiService] Error consultando config ArUco: $e');
    }
    return [];
  }

  Future<Map<String, dynamic>> guardarArucoConfig({
    required int markerId,
    required String etiqueta,
    required String zonaCodigo,
    required String colorHex,
    required bool esCritica,
    required double medidaCm,
    required double escalaZona,
    required double factorAncho,
    required double factorAlto,
    bool activo = true,
  }) async {
    try {
      final res = await http
          .post(
            Uri.parse('$_baseUrl/api/aruco/config'),
            headers: {'Content-Type': 'application/json'},
            body: jsonEncode({
              'marker_id': markerId,
              'etiqueta': etiqueta.trim(),
              'zona_codigo': zonaCodigo,
              'color_hex': colorHex,
              'es_critica': esCritica,
              'medida_cm': medidaCm,
              'escala_zona': escalaZona,
              'factor_ancho': factorAncho,
              'factor_alto': factorAlto,
              'activo': activo,
            }),
          )
          .timeout(_timeout);
      final json = jsonDecode(res.body);
      return {
        'success': (res.statusCode == 200 || res.statusCode == 201) &&
            json['success'] == true,
        'message': json['message'] ?? json['error'] ?? 'Guardado',
      };
    } catch (e) {
      return {
        'success': false,
        'message': 'Error de conexión guardando ArUco: $e',
      };
    }
  }

  Future<bool> eliminarArucoConfig(int markerId) async {
    try {
      final res = await http
          .delete(Uri.parse('$_baseUrl/api/aruco/config/$markerId'))
          .timeout(_timeout);
      return res.statusCode == 200;
    } catch (e) {
      debugPrint('[ApiService] Error eliminando config ArUco: $e');
      return false;
    }
  }

  String getArucoMarkerUrl(int markerId) =>
      '$_baseUrl/api/aruco/marker/$markerId.png?size=400';

  String getArucoHojaImpresionUrl() =>
      '$_baseUrl/api/aruco/generar_hoja_impresion';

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
    String? password,
    int? capturarDeCamaraId,
    String? fotoBase64,
    List<String>? fotosBase64,
  }) async {
    try {
      final payload = <String, dynamic>{
        'matricula': matricula,
        'nombre_completo': nombreCompleto,
        'correo': correo,
        'id_rol': idRol,
      };
      if (password != null && password.trim().isNotEmpty) {
        payload['password'] = password.trim();
      }
      if (capturarDeCamaraId != null) {
        payload['capturar_de_camara_id'] = capturarDeCamaraId;
      }
      if (fotoBase64 != null) {
        payload['foto_base64'] = fotoBase64;
      }
      if (fotosBase64 != null && fotosBase64.isNotEmpty) {
        payload['fotos_base64'] = fotosBase64;
      }

      final res = await http
          .post(
            Uri.parse('$_baseUrl/api/usuarios/registrar'),
            headers: {'Content-Type': 'application/json'},
            body: jsonEncode(payload),
          )
          .timeout(const Duration(seconds: 45));

      final json = jsonDecode(res.body);
      return {
        'success': res.statusCode == 200 || res.statusCode == 201,
        'message': json['message'] ?? json['error'] ?? 'Usuario registrado',
        'requiere_reescaneo': json['requiere_reescaneo'] == true,
        'data': json['data'],
      };
    } catch (e) {
      return {
        'success': false,
        'requiere_reescaneo': false,
        'message': 'Error de conexión al registrar: $e',
      };
    }
  }

  /// Valida en tiempo real con YuNet en el backend una ráfaga de captura por paso
  Future<Map<String, dynamic>> validarRafagaBiometrica(
    List<String> fotosBase64, {
    int paso = 1,
  }) async {
    try {
      final res = await http
          .post(
            Uri.parse('$_baseUrl/api/biometria/validar_rafaga'),
            headers: {'Content-Type': 'application/json'},
            body: jsonEncode({
              'fotos_base64': fotosBase64,
              'paso': paso,
            }),
          )
          .timeout(const Duration(seconds: 10));

      if (res.statusCode == 200) {
        final json = jsonDecode(res.body);
        return {
          'valido': json['valido'] == true,
          'requiere_reescaneo': json['requiere_reescaneo'] == true,
          'detectadas': json['detectadas'] ?? 0,
          'total': json['total'] ?? fotosBase64.length,
          'mensaje': json['mensaje']?.toString() ?? '',
        };
      } else if (res.statusCode == 404 || res.statusCode == 500) {
        return {
          'valido': false,
          'requiere_reescaneo': true,
          'mensaje': 'El servidor backend en $_baseUrl necesita reiniciarse (HTTP ${res.statusCode}).',
        };
      }
    } catch (e) {
      debugPrint('[ApiService] validarRafagaBiometrica error: $e');
      return {
        'valido': false,
        'requiere_reescaneo': true,
        'offline': true,
        'mensaje': 'No se pudo validar con YuNet (sin conexión al servidor). Verifica tu red y repite el escaneo.',
      };
    }
    return {
      'valido': false,
      'requiere_reescaneo': true,
      'mensaje': 'YuNet no pudo validar la ráfaga. Repite el escaneo.',
    };
  }

  /// Auto-registro exclusivo para Alumnos de Agronomía desde la pantalla de Login
  Future<Map<String, dynamic>> registrarAlumno({
    required String matricula,
    required String nombreCompleto,
    required String correo,
    required String password,
    String? fotoBase64,
    List<String>? fotosBase64,
  }) async {
    try {
      final payload = <String, dynamic>{
        'matricula': matricula,
        'nombre_completo': nombreCompleto,
        'correo': correo,
        'password': password,
      };
      if (fotoBase64 != null) {
        payload['foto_base64'] = fotoBase64;
      }
      if (fotosBase64 != null && fotosBase64.isNotEmpty) {
        payload['fotos_base64'] = fotosBase64;
      }

      final res = await http
          .post(
            Uri.parse('$_baseUrl/api/auth/registro-alumno'),
            headers: {'Content-Type': 'application/json'},
            body: jsonEncode(payload),
          )
          .timeout(const Duration(seconds: 45));

      final json = jsonDecode(res.body);
      final ok = res.statusCode == 200 || res.statusCode == 201;
      return {
        'success': ok && json['success'] == true,
        'message': json['message'] ?? json['error'] ?? (ok ? 'Alumno registrado con éxito' : 'Error en registro'),
        'requiere_reescaneo': json['requiere_reescaneo'] == true,
        'data': json['data'],
      };
    } catch (e) {
      return {
        'success': false,
        'requiere_reescaneo': false,
        'message': 'Error de conexión con el servidor: $e',
      };
    }
  }

  /// Actualización de datos administrativos o re-enrolamiento biométrico de un usuario
  Future<Map<String, dynamic>> updateUsuario({
    required int id,
    required String matricula,
    required String nombreCompleto,
    required String correo,
    required int idRol,
    bool? activo,
    String? password,
    String? fotoBase64,
    List<String>? fotosBase64,
  }) async {
    try {
      final payload = <String, dynamic>{
        'matricula': matricula,
        'nombre_completo': nombreCompleto,
        'correo': correo,
        'id_rol': idRol,
      };
      if (password != null && password.trim().isNotEmpty) {
        payload['password'] = password.trim();
      }
      if (activo != null) {
        payload['activo'] = activo;
      }
      if (fotoBase64 != null) {
        payload['foto_base64'] = fotoBase64;
      }
      if (fotosBase64 != null && fotosBase64.isNotEmpty) {
        payload['fotos_base64'] = fotosBase64;
      }

      final res = await http
          .put(
            Uri.parse('$_baseUrl/api/usuarios/$id'),
            headers: {'Content-Type': 'application/json'},
            body: jsonEncode(payload),
          )
          .timeout(const Duration(seconds: 45));

      final json = jsonDecode(res.body);
      final ok = res.statusCode == 200;
      return {
        'success': ok && json['success'] == true,
        'message': json['message'] ?? json['error'] ?? (ok ? 'Usuario actualizado' : 'Error al actualizar'),
        'requiere_reescaneo': json['requiere_reescaneo'] == true,
        'data': json['data'],
      };
    } catch (e) {
      return {
        'success': false,
        'requiere_reescaneo': false,
        'message': 'Error al comunicar con el servidor: $e',
      };
    }
  }

  Future<bool> toggleUsuario(int usuarioId) async {
    try {
      final res = await http
          .put(Uri.parse('$_baseUrl/api/usuarios/$usuarioId/toggle'))
          .timeout(_timeout);
      if (res.statusCode == 200) {
        final json = jsonDecode(res.body);
        return json['success'] == true;
      }
      debugPrint('[ApiService] toggleUsuario code: ${res.statusCode}');
      return false;
    } catch (e) {
      debugPrint('[ApiService] toggleUsuario error: $e');
      return false;
    }
  }
}
