import 'dart:convert';
import 'dart:math' as math;
import 'dart:typed_data';
import 'package:camera/camera.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:image_picker/image_picker.dart';
import '../services/api_service.dart';
import '../theme/app_theme.dart';

/// Definición de las 3 posiciones biométricas guiadas (6 fotos en ráfaga por posición = 18 fotos totales)
class _PoseGuide {
  final int paso;
  final String titulo;
  final String indicacion;
  final IconData icono;

  const _PoseGuide({
    required this.paso,
    required this.titulo,
    required this.indicacion,
    required this.icono,
  });
}

const List<_PoseGuide> _kPoseGuides = [
  _PoseGuide(
    paso: 1,
    titulo: 'Paso 1: Mira al frente',
    indicacion: 'Mantén la mirada fija en el centro',
    icono: Icons.face_retouching_natural_rounded,
  ),
  _PoseGuide(
    paso: 2,
    titulo: 'Paso 2: Gira a la derecha',
    indicacion: 'Gira la cabeza despacio hacia el lado indicado',
    icono: Icons.turn_right_rounded,
  ),
  _PoseGuide(
    paso: 3,
    titulo: 'Paso 3: Gira a la izquierda',
    indicacion: 'Ahora gira despacio hacia el otro lado',
    icono: Icons.turn_left_rounded,
  ),
];

/// Widget de Escaneo Facial Guiado por Ráfaga en 3 Posiciones (6 fotos × 3 = 18 fotos)
/// con cámara frontal/trasera embebida directamente dentro de AgroVision.
class BiometricScannerWidget extends StatefulWidget {
  final Function(Uint8List bytes, String base64) onFaceCaptured;
  final Function(List<Uint8List> bytesList, List<String> base64List)? onBurstCaptured;
  final VoidCallback? onReset;
  final ValueNotifier<String?>? resetNotifier;
  final String? initialImageBase64;
  final double height;
  final bool autoStartCamera;
  final int fotosPorPosicion;

  const BiometricScannerWidget({
    super.key,
    required this.onFaceCaptured,
    this.onBurstCaptured,
    this.onReset,
    this.resetNotifier,
    this.initialImageBase64,
    this.height = 340,
    this.autoStartCamera = false,
    this.fotosPorPosicion = 6,
  });

  @override
  State<BiometricScannerWidget> createState() => _BiometricScannerWidgetState();
}

class _BiometricScannerWidgetState extends State<BiometricScannerWidget>
    with TickerProviderStateMixin, WidgetsBindingObserver {
  final ImagePicker _picker = ImagePicker();

  CameraController? _cameraController;
  List<CameraDescription> _cameras = [];
  int _selectedCameraIndex = 0;
  bool _isCameraActive = false;
  bool _isInitializingCamera = false;
  String? _cameraError;

  late AnimationController _laserController;
  late Animation<double> _laserAnimation;

  late AnimationController _pulseController;
  late Animation<double> _pulseAnimation;

  // Estado de captura por ráfaga (3 pasos × 6 fotos = 18 fotos totales)
  int _poseIndex = 0; // 0: Frente, 1: Derecha, 2: Izquierda
  int _burstCountInPose = 0; // 0..6 de la posición actual
  bool _isCapturingBurst = false;
  bool _isValidatingYunet = false;
  bool _flashShutter = false;
  bool _completed = false;

  final List<Uint8List> _capturedBytesList = [];
  final List<String> _capturedBase64List = [];

  int get _totalObjetivo => _kPoseGuides.length * widget.fotosPorPosicion;

  void _onExternalReset() {
    final msg = widget.resetNotifier?.value;
    if (msg != null && mounted) {
      setState(() {
        _capturedBytesList.clear();
        _capturedBase64List.clear();
        _poseIndex = 0;
        _burstCountInPose = 0;
        _completed = false;
        _isCapturingBurst = false;
        _isValidatingYunet = false;
        _cameraError = msg;
      });
      widget.onReset?.call();
      _iniciarCamaraEnApp();
    }
  }

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);

    _laserController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1700),
    )..repeat(reverse: true);
    _laserAnimation = Tween<double>(begin: 0.08, end: 0.92).animate(
      CurvedAnimation(parent: _laserController, curve: Curves.easeInOut),
    );

    _pulseController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1400),
    )..repeat(reverse: true);
    _pulseAnimation = Tween<double>(begin: 0.96, end: 1.04).animate(
      CurvedAnimation(parent: _pulseController, curve: Curves.easeInOut),
    );

    if (widget.resetNotifier != null) {
      widget.resetNotifier!.addListener(_onExternalReset);
    }

    if (widget.initialImageBase64 != null) {
      try {
        final raw = widget.initialImageBase64!;
        final b64 = raw.contains(',') ? raw.split(',')[1] : raw;
        final bytes = base64Decode(b64);
        _capturedBytesList.add(bytes);
        _capturedBase64List.add(raw);
        _completed = true;
      } catch (_) {}
    } else if (widget.autoStartCamera) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) _iniciarCamaraEnApp();
      });
    }
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    final controller = _cameraController;
    if (controller == null || !controller.value.isInitialized) return;

    if (state == AppLifecycleState.inactive) {
      _detenerCamara();
    } else if (state == AppLifecycleState.resumed &&
        _isCameraActive &&
        !_completed) {
      _inicializarControlador(_cameras[_selectedCameraIndex]);
    }
  }

  @override
  void dispose() {
    widget.resetNotifier?.removeListener(_onExternalReset);
    WidgetsBinding.instance.removeObserver(this);
    _cameraController?.dispose();
    _laserController.dispose();
    _pulseController.dispose();
    super.dispose();
  }

  Future<void> _detenerCamara() async {
    final old = _cameraController;
    _cameraController = null;
    if (mounted) {
      setState(() {
        _isCameraActive = false;
        _isInitializingCamera = false;
        _isCapturingBurst = false;
      });
    }
    await old?.dispose();
  }

  Future<void> _iniciarCamaraEnApp() async {
    if (_isInitializingCamera) return;
    setState(() {
      _isInitializingCamera = true;
      _cameraError = null;
    });

    try {
      if (_cameras.isEmpty) {
        _cameras = await availableCameras();
      }
      if (_cameras.isEmpty) {
        if (mounted) {
          setState(() {
            _isInitializingCamera = false;
            _cameraError = 'No se detectó cámara disponible en el dispositivo.';
          });
        }
        return;
      }

      // Priorizar cámara frontal para el escaneo facial
      final frontIdx = _cameras.indexWhere(
        (c) => c.lensDirection == CameraLensDirection.front,
      );
      _selectedCameraIndex = frontIdx >= 0 ? frontIdx : 0;

      await _inicializarControlador(_cameras[_selectedCameraIndex]);
    } on CameraException catch (e) {
      if (mounted) {
        setState(() {
          _isInitializingCamera = false;
          _isCameraActive = false;
          _cameraError = e.code == 'CameraAccessDenied'
              ? 'Permiso de cámara denegado. Concédelo para escanear tu rostro.'
              : 'Error de cámara: ${e.description ?? e.code}';
        });
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _isInitializingCamera = false;
          _isCameraActive = false;
          _cameraError = 'No se pudo iniciar la cámara integrada ($e).';
        });
      }
    }
  }

  Future<void> _inicializarControlador(CameraDescription camDesc) async {
    final prev = _cameraController;
    _cameraController = null;
    await prev?.dispose();

    final controller = CameraController(
      camDesc,
      ResolutionPreset.medium,
      enableAudio: false,
      imageFormatGroup: ImageFormatGroup.jpeg,
    );

    _cameraController = controller;
    await controller.initialize();

    if (!mounted) {
      await controller.dispose();
      return;
    }

    setState(() {
      _isInitializingCamera = false;
      _isCameraActive = true;
      _cameraError = null;
    });
  }

  Future<void> _cambiarCamara() async {
    if (_cameras.length < 2 || _isInitializingCamera || _isCapturingBurst) return;
    setState(() => _isInitializingCamera = true);
    _selectedCameraIndex = (_selectedCameraIndex + 1) % _cameras.length;
    try {
      await _inicializarControlador(_cameras[_selectedCameraIndex]);
    } catch (e) {
      if (mounted) {
        setState(() {
          _isInitializingCamera = false;
          _cameraError = 'No se pudo cambiar de cámara ($e).';
        });
      }
    }
  }

  /// Toma una ráfaga de 6 fotografías consecutivas al presionar el disparador
  /// para la posición actual (1: Frente, 2: Derecha, 3: Izquierda = 18 fotos totales)
  /// y valida con YuNet si se detectó correctamente el rostro. Si YuNet rechaza o pierde
  /// detección, exige repetir el escaneo de ese paso sin avanzar.
  Future<void> _capturarRafagaDePosicion() async {
    final controller = _cameraController;
    if (controller == null ||
        !controller.value.isInitialized ||
        _isCapturingBurst ||
        _isValidatingYunet ||
        _completed) {
      return;
    }

    setState(() {
      _isCapturingBurst = true;
      _burstCountInPose = 0;
      _cameraError = null;
    });

    final List<Uint8List> poseBytes = [];
    final List<String> poseBase64 = [];

    try {
      for (int i = 0; i < widget.fotosPorPosicion; i++) {
        if (!mounted || _cameraController == null) return;

        final XFile photo = await controller.takePicture();
        final bytes = await photo.readAsBytes();
        final b64 = 'data:image/jpeg;base64,${base64Encode(bytes)}';

        poseBytes.add(bytes);
        poseBase64.add(b64);

        if (mounted) {
          setState(() {
            _burstCountInPose = i + 1;
            _flashShutter = true;
          });
          await Future.delayed(const Duration(milliseconds: 60));
          if (mounted) {
            setState(() => _flashShutter = false);
          }
        }

        if (i < widget.fotosPorPosicion - 1) {
          await Future.delayed(const Duration(milliseconds: 85));
        }
      }

      if (!mounted) return;

      // Validar la ráfaga en tiempo real con YuNet en el backend
      setState(() {
        _isCapturingBurst = false;
        _isValidatingYunet = true;
      });

      final yunetRes = await ApiService().validarRafagaBiometrica(
        poseBase64,
        paso: _poseIndex + 1,
      );

      if (!mounted) return;

      if (yunetRes['valido'] != true) {
        HapticFeedback.heavyImpact();
        SystemSound.play(SystemSoundType.alert);
        setState(() {
          _isValidatingYunet = false;
          _burstCountInPose = 0;
          _cameraError = yunetRes['mensaje']?.toString() ??
              'YuNet perdió la detección facial. Repite el escaneo de este paso.';
        });
        return;
      }

      // YuNet validó la detección: consolidar las 6 fotos del paso
      _capturedBytesList.addAll(poseBytes);
      _capturedBase64List.addAll(poseBase64);

      if (_poseIndex < _kPoseGuides.length - 1) {
        setState(() {
          _isValidatingYunet = false;
          _poseIndex += 1;
          _burstCountInPose = 0;
          _cameraError = null;
        });
      } else {
        // ¡Se completaron y validaron las 3 posiciones (18 fotos)!
        await controller.dispose();
        _cameraController = null;

        if (mounted) {
          setState(() {
            _isCameraActive = false;
            _isValidatingYunet = false;
            _completed = true;
            _cameraError = null;
          });

          if (_capturedBytesList.isNotEmpty) {
            widget.onFaceCaptured(_capturedBytesList.first, _capturedBase64List.first);
          }
          if (widget.onBurstCaptured != null) {
            widget.onBurstCaptured!(
              List<Uint8List>.from(_capturedBytesList),
              List<String>.from(_capturedBase64List),
            );
          }
        }
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _isCapturingBurst = false;
          _isValidatingYunet = false;
          _flashShutter = false;
          _burstCountInPose = 0;
          _cameraError = 'Error durante la ráfaga ($e). Repite el escaneo.';
        });
      }
    }
  }

  Future<void> _seleccionarDeGaleria() async {
    try {
      setState(() => _isCapturingBurst = true);
      final XFile? photo = await _picker.pickImage(
        source: ImageSource.gallery,
        imageQuality: 92,
        maxWidth: 1280,
      );

      if (photo != null) {
        final bytes = await photo.readAsBytes();
        final b64 = 'data:image/jpeg;base64,${base64Encode(bytes)}';
        await _detenerCamara();

        if (mounted) {
          _capturedBytesList
            ..clear()
            ..add(bytes);
          _capturedBase64List
            ..clear()
            ..add(b64);

          setState(() {
            _completed = true;
            _isCapturingBurst = false;
          });
          widget.onFaceCaptured(bytes, b64);
          if (widget.onBurstCaptured != null) {
            widget.onBurstCaptured!(
              List<Uint8List>.from(_capturedBytesList),
              List<String>.from(_capturedBase64List),
            );
          }
        }
      } else {
        if (mounted) setState(() => _isCapturingBurst = false);
      }
    } catch (_) {
      if (mounted) setState(() => _isCapturingBurst = false);
    }
  }

  void _reiniciarEscaneo() {
    setState(() {
      _capturedBytesList.clear();
      _capturedBase64List.clear();
      _poseIndex = 0;
      _burstCountInPose = 0;
      _completed = false;
      _isCapturingBurst = false;
      _cameraError = null;
    });
    if (widget.onReset != null) widget.onReset!();
    _iniciarCamaraEnApp();
  }

  @override
  Widget build(BuildContext context) {
    final bool hasLivePreview = _isCameraActive &&
        _cameraController != null &&
        _cameraController!.value.isInitialized;
    final _PoseGuide guiaActual = _kPoseGuides[_poseIndex];
    final double totalProgress = _completed
        ? 1.0
        : (_capturedBytesList.length / _totalObjetivo).clamp(0.0, 1.0);
    final double poseProgress = _completed
        ? 1.0
        : (_burstCountInPose / widget.fotosPorPosicion).clamp(0.0, 1.0);

    return Container(
      width: double.infinity,
      height: widget.height,
      decoration: BoxDecoration(
        color: const Color(0xFF090D16),
        borderRadius: BorderRadius.circular(20),
        border: Border.all(
          color: _completed
              ? AppTheme.successGreen.withValues(alpha: 0.65)
              : AppTheme.agroPrimary.withValues(alpha: 0.4),
          width: 1.5,
        ),
        boxShadow: [
          BoxShadow(
            color: (_completed ? AppTheme.successGreen : AppTheme.agroCyan)
                .withValues(alpha: 0.1),
            blurRadius: 20,
            spreadRadius: 2,
          ),
        ],
      ),
      child: ClipRRect(
        borderRadius: BorderRadius.circular(20),
        child: Stack(
          alignment: Alignment.center,
          children: [
            // 1. Vista en vivo de cámara integrada o foto frontal resultante
            if (_completed && _capturedBytesList.isNotEmpty)
              Positioned.fill(
                child: Image.memory(
                  _capturedBytesList.first,
                  fit: BoxFit.cover,
                ),
              )
            else if (hasLivePreview)
              Positioned.fill(
                child: LayoutBuilder(
                  builder: (context, constraints) {
                    final isLandscape =
                        MediaQuery.of(context).orientation == Orientation.landscape;
                    final rawAspect = _cameraController!.value.aspectRatio;
                    final previewAspect = isLandscape ? rawAspect : (1.0 / rawAspect);

                    return FittedBox(
                      fit: BoxFit.cover,
                      clipBehavior: Clip.hardEdge,
                      child: SizedBox(
                        width: constraints.maxWidth,
                        height: constraints.maxWidth / previewAspect,
                        child: CameraPreview(_cameraController!),
                      ),
                    );
                  },
                ),
              ),

            // 2. Viñeta sutil + flash visual al disparar cada foto de la ráfaga
            Positioned.fill(
              child: AnimatedContainer(
                duration: const Duration(milliseconds: 60),
                color: _flashShutter
                    ? Colors.white.withValues(alpha: 0.42)
                    : ((_completed || hasLivePreview)
                        ? Colors.black.withValues(alpha: 0.25)
                        : Colors.transparent),
              ),
            ),

            // 3. Óvalo Biométrico, Malla de Posición (Frente/Derecha/Izquierda) y Progreso
            IgnorePointer(
              child: AnimatedBuilder(
                animation: Listenable.merge([
                  _laserAnimation,
                  _pulseAnimation,
                ]),
                builder: (ctx, _) {
                  return CustomPaint(
                    size: Size(double.infinity, widget.height),
                    painter: _BiometricOvalPainter(
                      laserPosition: _laserAnimation.value,
                      pulseScale: _pulseAnimation.value,
                      progress: totalProgress,
                      poseIndex: _poseIndex,
                      isSuccess: _completed,
                    ),
                  );
                },
              ),
            ),

            // 4. Encabezado superior con las indicaciones de la posición actual (Pasos 1, 2 y 3)
            if (hasLivePreview && !_completed)
              Positioned(
                top: 10,
                left: 10,
                right: 90,
                child: Container(
                  padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 7),
                  decoration: BoxDecoration(
                    color: const Color(0xFF0F172A).withValues(alpha: 0.88),
                    borderRadius: BorderRadius.circular(14),
                    border: Border.all(
                      color: AppTheme.agroCyan.withValues(alpha: 0.45),
                    ),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Row(
                        children: [
                          Icon(guiaActual.icono, color: AppTheme.agroCyan, size: 16),
                          const SizedBox(width: 6),
                          Expanded(
                            child: Text(
                              guiaActual.titulo,
                              style: const TextStyle(
                                fontSize: 12.5,
                                fontWeight: FontWeight.w800,
                                color: Colors.white,
                              ),
                              overflow: TextOverflow.ellipsis,
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 4),
                      // Indicadores de los 3 pasos (6 fotos c/u = 18 fotos)
                      Row(
                        children: [
                          for (int s = 0; s < _kPoseGuides.length; s++) ...[
                            Expanded(
                              child: Container(
                                height: 4,
                                decoration: BoxDecoration(
                                  borderRadius: BorderRadius.circular(2),
                                  color: s < _poseIndex
                                      ? AppTheme.successGreen
                                      : (s == _poseIndex
                                          ? AppTheme.agroCyan
                                          : Colors.white24),
                                ),
                              ),
                            ),
                            if (s < _kPoseGuides.length - 1)
                              const SizedBox(width: 4),
                          ],
                          const SizedBox(width: 8),
                          Text(
                            '${_capturedBytesList.length}/$_totalObjetivo',
                            style: AppTheme.monoStyle(
                              fontSize: 10,
                              fontWeight: FontWeight.w800,
                              color: AppTheme.agroCyan,
                            ),
                          ),
                        ],
                      ),
                    ],
                  ),
                ),
              ),

            // 5. Botón inicial si aún no se activa la cámara ni hay captura completa
            if (!_completed &&
                !hasLivePreview &&
                !_isInitializingCamera &&
                !_isCapturingBurst)
              Positioned(
                child: Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 20),
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Container(
                        width: 62,
                        height: 62,
                        decoration: BoxDecoration(
                          shape: BoxShape.circle,
                          gradient: const LinearGradient(
                            colors: [AppTheme.agroCyan, AppTheme.agroPrimary],
                            begin: Alignment.topLeft,
                            end: Alignment.bottomRight,
                          ),
                          boxShadow: [
                            BoxShadow(
                              color: AppTheme.agroCyan.withValues(alpha: 0.4),
                              blurRadius: 16,
                            ),
                          ],
                        ),
                        child: IconButton(
                          icon: const Icon(Icons.camera_alt_rounded, color: Colors.black, size: 28),
                          onPressed: _iniciarCamaraEnApp,
                          tooltip: 'Activar cámara guiada en app',
                        ),
                      ),
                      const SizedBox(height: 10),
                      Text(
                        _cameraError ?? 'Toca para iniciar escaneo en 3 posiciones',
                        textAlign: TextAlign.center,
                        style: TextStyle(
                          fontSize: 12,
                          fontWeight: FontWeight.w700,
                          color: _cameraError != null ? AppTheme.dangerRed : Colors.white,
                        ),
                      ),
                      const SizedBox(height: 2),
                      const Text(
                        'Ráfaga automática: 6 fotos por posición (18 totales)',
                        textAlign: TextAlign.center,
                        style: TextStyle(fontSize: 10.5, color: Color(0xFF94A3B8)),
                      ),
                      const SizedBox(height: 4),
                      TextButton.icon(
                        onPressed: _seleccionarDeGaleria,
                        icon: const Icon(Icons.photo_library_outlined, size: 14, color: Colors.white60),
                        label: const Text(
                          'O cargar de galería',
                          style: TextStyle(fontSize: 11, color: Colors.white60),
                        ),
                      ),
                    ],
                  ),
                ),
              ),

            // 6. Indicador de inicialización de cámara
            if (_isInitializingCamera)
              Container(
                color: Colors.black54,
                child: const Center(
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      CircularProgressIndicator(color: AppTheme.agroCyan, strokeWidth: 3),
                      SizedBox(height: 12),
                      Text(
                        'Iniciando cámara integrada...',
                        style: TextStyle(
                          color: Colors.white,
                          fontSize: 12,
                          fontWeight: FontWeight.bold,
                        ),
                      ),
                    ],
                  ),
                ),
              ),

            // 7. Controles superiores cuando la cámara está en vivo (Cambiar cámara / Cerrar)
            if (hasLivePreview && !_isCapturingBurst && !_isValidatingYunet)
              Positioned(
                top: 10,
                right: 10,
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    if (_cameras.length > 1)
                      Material(
                        color: Colors.black54,
                        shape: const CircleBorder(),
                        child: IconButton(
                          icon: const Icon(Icons.flip_camera_android_rounded,
                              color: Colors.white, size: 20),
                          tooltip: 'Cambiar cámara (Frontal / Trasera)',
                          onPressed: _cambiarCamara,
                          constraints: const BoxConstraints(minWidth: 36, minHeight: 36),
                          padding: EdgeInsets.zero,
                        ),
                      ),
                    const SizedBox(width: 6),
                    Material(
                      color: Colors.black54,
                      shape: const CircleBorder(),
                      child: IconButton(
                        icon: const Icon(Icons.close_rounded, color: Colors.white70, size: 20),
                        tooltip: 'Cerrar cámara',
                        onPressed: _detenerCamara,
                        constraints: const BoxConstraints(minWidth: 36, minHeight: 36),
                        padding: EdgeInsets.zero,
                      ),
                    ),
                  ],
                ),
              ),

            // 8. Panel Inferior: Indicación / Alerta YuNet + barra de progreso + disparador de ráfaga
            Positioned(
              bottom: 10,
              left: 12,
              right: 12,
              child: hasLivePreview
                  ? Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        if (_cameraError != null && !_isCapturingBurst && !_isValidatingYunet)
                          Container(
                            width: double.infinity,
                            margin: const EdgeInsets.only(bottom: 6),
                            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                            decoration: BoxDecoration(
                              color: AppTheme.dangerRed.withValues(alpha: 0.92),
                              borderRadius: BorderRadius.circular(10),
                              border: Border.all(color: Colors.white54),
                            ),
                            child: Row(
                              children: [
                                const Icon(Icons.warning_amber_rounded, color: Colors.white, size: 16),
                                const SizedBox(width: 6),
                                Expanded(
                                  child: Text(
                                    _cameraError!,
                                    style: const TextStyle(
                                      fontSize: 10.5,
                                      fontWeight: FontWeight.w700,
                                      color: Colors.white,
                                    ),
                                    maxLines: 2,
                                    overflow: TextOverflow.ellipsis,
                                  ),
                                ),
                              ],
                            ),
                          ),
                        Container(
                          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                          decoration: BoxDecoration(
                            color: const Color(0xFF0F172A).withValues(alpha: 0.92),
                            borderRadius: BorderRadius.circular(16),
                            border: Border.all(
                              color: (_cameraError != null
                                      ? AppTheme.dangerRed
                                      : (_isCapturingBurst || _isValidatingYunet
                                          ? AppTheme.successGreen
                                          : AppTheme.agroCyan))
                                  .withValues(alpha: 0.65),
                            ),
                          ),
                          child: Column(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              Row(
                                children: [
                                  Expanded(
                                    child: Column(
                                      crossAxisAlignment: CrossAxisAlignment.start,
                                      children: [
                                        Text(
                                          _isValidatingYunet
                                              ? 'Validando detección facial con YuNet...'
                                              : (_isCapturingBurst
                                                  ? 'Capturando ráfaga: $_burstCountInPose/${widget.fotosPorPosicion} fotos...'
                                                  : guiaActual.indicacion),
                                          style: TextStyle(
                                            fontSize: 11.5,
                                            fontWeight: FontWeight.w700,
                                            color: (_isCapturingBurst || _isValidatingYunet)
                                                ? AppTheme.successGreen
                                                : Colors.white,
                                          ),
                                          maxLines: 1,
                                          overflow: TextOverflow.ellipsis,
                                        ),
                                        const SizedBox(height: 5),
                                        ClipRRect(
                                          borderRadius: BorderRadius.circular(4),
                                          child: LinearProgressIndicator(
                                            value: _isValidatingYunet
                                                ? null
                                                : (_isCapturingBurst ? poseProgress : totalProgress),
                                            minHeight: 5,
                                            backgroundColor: Colors.white12,
                                            valueColor: AlwaysStoppedAnimation<Color>(
                                              (_isCapturingBurst || _isValidatingYunet)
                                                  ? AppTheme.successGreen
                                                  : (_cameraError != null
                                                      ? AppTheme.warningAmber
                                                      : AppTheme.agroCyan),
                                            ),
                                          ),
                                        ),
                                      ],
                                    ),
                                  ),
                                  const SizedBox(width: 10),
                                  ElevatedButton.icon(
                                    onPressed: (_isCapturingBurst || _isValidatingYunet)
                                        ? null
                                        : _capturarRafagaDePosicion,
                                    icon: (_isCapturingBurst || _isValidatingYunet)
                                        ? const SizedBox(
                                            width: 14,
                                            height: 14,
                                            child: CircularProgressIndicator(
                                              strokeWidth: 2,
                                              color: Colors.black,
                                            ),
                                          )
                                        : Icon(
                                            _cameraError != null
                                                ? Icons.refresh_rounded
                                                : Icons.burst_mode_rounded,
                                            color: Colors.black,
                                            size: 18,
                                          ),
                                    label: Text(
                                      _isValidatingYunet
                                          ? 'YUNET...'
                                          : (_isCapturingBurst
                                              ? '$_burstCountInPose/${widget.fotosPorPosicion}'
                                              : (_cameraError != null
                                                  ? 'REPETIR'
                                                  : 'TOMAR ${widget.fotosPorPosicion}')),
                                      style: const TextStyle(
                                        color: Colors.black,
                                        fontWeight: FontWeight.w900,
                                        fontSize: 11.5,
                                      ),
                                    ),
                                    style: ElevatedButton.styleFrom(
                                      backgroundColor: _cameraError != null
                                          ? AppTheme.warningAmber
                                          : AppTheme.agroCyan,
                                      disabledBackgroundColor:
                                          AppTheme.successGreen.withValues(alpha: 0.75),
                                      padding: const EdgeInsets.symmetric(
                                          horizontal: 12, vertical: 8),
                                      shape: RoundedRectangleBorder(
                                        borderRadius: BorderRadius.circular(12),
                                      ),
                                      elevation: 2,
                                    ),
                                  ),
                                ],
                              ),
                            ],
                          ),
                        ),
                      ],
                    )
                  : Center(
                      child: Container(
                        padding: const EdgeInsets.symmetric(
                            horizontal: 14, vertical: 8),
                        decoration: BoxDecoration(
                          color: const Color(0xFF0F172A).withValues(alpha: 0.92),
                          borderRadius: BorderRadius.circular(24),
                          border: Border.all(
                            color: _completed
                                ? AppTheme.successGreen
                                : AppTheme.agroPrimary.withValues(alpha: 0.5),
                          ),
                        ),
                        child: Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            Icon(
                              _completed
                                  ? Icons.check_circle_rounded
                                  : Icons.face_retouching_natural_rounded,
                              color: _completed
                                  ? AppTheme.successGreen
                                  : AppTheme.agroPrimary,
                              size: 18,
                            ),
                            const SizedBox(width: 8),
                            Flexible(
                              child: Text(
                                _completed
                                    ? (_capturedBytesList.length > 1
                                        ? '¡${_capturedBytesList.length} fotos capturadas (3 posiciones)!'
                                        : '¡Rostro acreditado correctamente!')
                                    : 'Paso 1: Mira al frente • Paso 2: Derecha • Paso 3: Izquierda',
                                style: TextStyle(
                                  fontSize: 11.5,
                                  fontWeight: FontWeight.w700,
                                  color: _completed
                                      ? AppTheme.successGreen
                                      : Colors.white,
                                ),
                                overflow: TextOverflow.ellipsis,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
            ),

            // 9. Botón Repetir cuando ya terminó las 18 fotos
            if (_completed && !_isCapturingBurst)
              Positioned(
                top: 12,
                right: 12,
                child: InkWell(
                  onTap: _reiniciarEscaneo,
                  borderRadius: BorderRadius.circular(20),
                  child: Container(
                    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                    decoration: BoxDecoration(
                      color: Colors.black87,
                      borderRadius: BorderRadius.circular(20),
                      border: Border.all(color: Colors.white30),
                    ),
                    child: const Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Icon(Icons.refresh_rounded, size: 14, color: Colors.white),
                        SizedBox(width: 4),
                        Text('Repetir ráfaga', style: TextStyle(fontSize: 11, color: Colors.white)),
                      ],
                    ),
                  ),
                ),
              ),
          ],
        ),
      ),
    );
  }
}

/// Pintor Customizado para Óvalo Biométrico, Malla de Orientación (Frente/Derecha/Izquierda),
/// Flechas de Giro y Arco de Progreso Global (18 fotos)
class _BiometricOvalPainter extends CustomPainter {
  final double laserPosition;
  final double pulseScale;
  final double progress;
  final int poseIndex;
  final bool isSuccess;

  _BiometricOvalPainter({
    required this.laserPosition,
    required this.pulseScale,
    required this.progress,
    required this.poseIndex,
    required this.isSuccess,
  });

  @override
  void paint(Canvas canvas, Size size) {
    // Desplazar ligeramente el óvalo según el paso para guiar el giro lateral
    final double horizontalBias = isSuccess
        ? 0.0
        : (poseIndex == 1 ? 14.0 : (poseIndex == 2 ? -14.0 : 0.0));

    final center = Offset(size.width / 2 + horizontalBias, size.height / 2 - 4);
    final double maxHalfW = math.max(52.0, (size.width * 0.30)).clamp(52.0, 82.0);
    final double maxHalfH = math.max(66.0, (size.height * 0.32)).clamp(66.0, 102.0);
    final double radiusX = (poseIndex == 0 || isSuccess ? maxHalfW : maxHalfW * 0.86) * pulseScale;
    final double radiusY = maxHalfH * pulseScale;
    final Rect ovalRect = Rect.fromCenter(center: center, width: radiusX * 2, height: radiusY * 2);

    // 1. Halo difuso exterior (Glow)
    final glowPaint = Paint()
      ..color = (isSuccess ? const Color(0xFF00E676) : const Color(0xFF00E5FF))
          .withValues(alpha: 0.14)
      ..style = PaintingStyle.stroke
      ..strokeWidth = 12.0
      ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 9.0);
    canvas.drawOval(ovalRect, glowPaint);

    // 2. Malla geométrica sutil en pasos de giro lateral (Paso 2 derecha / Paso 3 izquierda)
    if (!isSuccess && (poseIndex == 1 || poseIndex == 2)) {
      canvas.save();
      canvas.clipPath(Path()..addOval(ovalRect));
      final meshPaint = Paint()
        ..color = const Color(0xFF00E5FF).withValues(alpha: 0.22)
        ..style = PaintingStyle.stroke
        ..strokeWidth = 1.0;
      const double step = 14.0;
      for (double x = ovalRect.left; x <= ovalRect.right; x += step) {
        canvas.drawLine(Offset(x, ovalRect.top), Offset(x, ovalRect.bottom), meshPaint);
      }
      for (double y = ovalRect.top; y <= ovalRect.bottom; y += step) {
        canvas.drawLine(Offset(ovalRect.left, y), Offset(ovalRect.right, y), meshPaint);
      }
      canvas.restore();
    }

    // 3. Borde guía base del óvalo
    final baseBorderPaint = Paint()
      ..color = Colors.white.withValues(alpha: 0.28)
      ..style = PaintingStyle.stroke
      ..strokeWidth = 2.0;
    canvas.drawOval(ovalRect, baseBorderPaint);

    // 4. Arco de progreso perimetral (0/18 -> 18/18)
    if (progress > 0) {
      final sweepAngle = 2 * math.pi * progress;
      final progressPaint = Paint()
        ..shader = const SweepGradient(
          colors: [Color(0xFF00E5FF), Color(0xFF00E676), Color(0xFF00E5FF)],
          stops: [0.0, 0.7, 1.0],
        ).createShader(ovalRect)
        ..style = PaintingStyle.stroke
        ..strokeWidth = 4.2
        ..strokeCap = StrokeCap.round;

      canvas.drawArc(ovalRect, -math.pi / 2, sweepAngle, false, progressPaint);
    }

    // 5. Flechas direccionales en Paso 2 (Derecha) y Paso 3 (Izquierda)
    if (!isSuccess && (poseIndex == 1 || poseIndex == 2)) {
      final arrowPaint = Paint()
        ..color = const Color(0xFF00E5FF).withValues(alpha: 0.9)
        ..style = PaintingStyle.stroke
        ..strokeWidth = 2.8
        ..strokeCap = StrokeCap.round;
      final bool toRight = poseIndex == 1;
      final double ax = toRight ? ovalRect.right + 18 : ovalRect.left - 18;
      final double ay = center.dy;
      final double dir = toRight ? 1.0 : -1.0;

      // Flecha horizontal con cabeza direccional
      canvas.drawLine(Offset(ax - dir * 10, ay), Offset(ax + dir * 10, ay), arrowPaint);
      canvas.drawLine(Offset(ax + dir * 10, ay), Offset(ax + dir * 3, ay - 7), arrowPaint);
      canvas.drawLine(Offset(ax + dir * 10, ay), Offset(ax + dir * 3, ay + 7), arrowPaint);
    }

    // 6. Haz láser horizontal animado
    if (!isSuccess) {
      final double laserY = ovalRect.top + (ovalRect.height * laserPosition);
      final double dy = laserY - center.dy;
      final double term = 1.0 - (dy * dy) / (radiusY * radiusY);

      if (term > 0) {
        final double halfChord = radiusX * math.sqrt(term);
        final laserStart = Offset(center.dx - halfChord, laserY);
        final laserEnd = Offset(center.dx + halfChord, laserY);

        final laserPaint = Paint()
          ..shader = LinearGradient(
            colors: [
              Colors.transparent,
              const Color(0xFF00E5FF).withValues(alpha: 0.85),
              Colors.white,
              const Color(0xFF00E5FF).withValues(alpha: 0.85),
              Colors.transparent,
            ],
            stops: const [0.0, 0.2, 0.5, 0.8, 1.0],
          ).createShader(Rect.fromPoints(laserStart, laserEnd))
          ..strokeWidth = 2.2
          ..strokeCap = StrokeCap.round;

        canvas.drawLine(laserStart, laserEnd, laserPaint);
      }
    }

    // 7. Retículas HUD en las 4 esquinas
    final hudPaint = Paint()
      ..color = (isSuccess ? const Color(0xFF00E676) : const Color(0xFF00E5FF))
      ..style = PaintingStyle.stroke
      ..strokeWidth = 3.0
      ..strokeCap = StrokeCap.round;

    const double cornerLen = 13.0;
    final double left = ovalRect.left - 6;
    final double right = ovalRect.right + 6;
    final double top = ovalRect.top - 6;
    final double bottom = ovalRect.bottom + 6;

    canvas.drawLine(Offset(left, top + cornerLen), Offset(left, top), hudPaint);
    canvas.drawLine(Offset(left, top), Offset(left + cornerLen, top), hudPaint);

    canvas.drawLine(Offset(right - cornerLen, top), Offset(right, top), hudPaint);
    canvas.drawLine(Offset(right, top), Offset(right, top + cornerLen), hudPaint);

    canvas.drawLine(Offset(left, bottom - cornerLen), Offset(left, bottom), hudPaint);
    canvas.drawLine(Offset(left, bottom), Offset(left + cornerLen, bottom), hudPaint);

    canvas.drawLine(Offset(right - cornerLen, bottom), Offset(right, bottom), hudPaint);
    canvas.drawLine(Offset(right, bottom), Offset(right, bottom - cornerLen), hudPaint);
  }

  @override
  bool shouldRepaint(covariant _BiometricOvalPainter oldDelegate) {
    return oldDelegate.laserPosition != laserPosition ||
        oldDelegate.pulseScale != pulseScale ||
        oldDelegate.progress != progress ||
        oldDelegate.poseIndex != poseIndex ||
        oldDelegate.isSuccess != isSuccess;
  }
}
