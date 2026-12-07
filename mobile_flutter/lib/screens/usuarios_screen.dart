import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import 'package:http/http.dart' as http;
import '../models/usuario.dart';
import '../models/camara.dart';
import '../services/api_service.dart';
import '../theme/app_theme.dart';
import '../widgets/glass_card.dart';
import '../widgets/biometric_scanner_widget.dart';

/// Pantalla de Gestión de Personal, Directorio y Enrolamiento Biométrico Facial
class UsuariosScreen extends StatefulWidget {
  const UsuariosScreen({super.key});

  @override
  State<UsuariosScreen> createState() => _UsuariosScreenState();
}

class _UsuariosScreenState extends State<UsuariosScreen> {
  final ApiService _api = ApiService();
  final ImagePicker _picker = ImagePicker();

  List<Usuario> _usuarios = [];
  List<Map<String, dynamic>> _roles = [];
  List<Camara> _camaras = [];
  bool _isLoading = true;
  String _busqueda = '';

  @override
  void initState() {
    super.initState();
    _cargarDatos();
  }

  Future<void> _cargarDatos() async {
    setState(() => _isLoading = true);
    final users = await _api.fetchUsuarios();
    final roles = await _api.fetchRoles();
    final cams = await _api.fetchCamaras();
    if (mounted) {
      setState(() {
        _usuarios = users;
        _roles = roles;
        _camaras = cams;
        _isLoading = false;
      });
    }
  }

  List<Usuario> get _usuariosFiltrados {
    if (_busqueda.isEmpty) return _usuarios;
    final q = _busqueda.toLowerCase();
    return _usuarios.where((u) {
      return u.nombreCompleto.toLowerCase().contains(q) ||
          u.matricula.toLowerCase().contains(q) ||
          u.rolNombre.toLowerCase().contains(q);
    }).toList();
  }

  void _abrirModalRegistro() {
    final matriculaCtrl = TextEditingController();
    final nombreCtrl = TextEditingController();
    final correoCtrl = TextEditingController();
    final passwordCtrl = TextEditingController();
    bool obscurePassword = true;
    int rolSeleccionado = _roles.isNotEmpty ? (_roles.first['id'] as int) : 3;

    // Origen de biometría: 'dispositivo' (cámara frontal/selfie), 'tapo' (cámara IP del lab), 'archivo' (galería)
    String origenBiometria = 'dispositivo';
    int camaraTapoId = _camaras.isNotEmpty ? _camaras.first.id : 1;

    Uint8List? fotoCapturadaBytes;
    String? fotoBase64;
    List<String>? fotosBurstBase64;
    final scannerResetNotifier = ValueNotifier<String?>(null);
    Uint8List? tapoFrameBytes;
    bool isSaving = false;
    bool isPtzCentering = false;

    Timer? tapoStreamTimer;

    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: AppTheme.surfaceDark,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
      ),
      builder: (ctx) {
        return StatefulBuilder(
          builder: (modalCtx, setModalState) {
            void iniciarStreamTapo() {
              tapoStreamTimer?.cancel();
              tapoStreamTimer = Timer.periodic(const Duration(milliseconds: 350), (timer) async {
                try {
                  final url = Uri.parse(_api.getSnapshotUrl(camaraTapoId));
                  final res = await http.get(url).timeout(const Duration(milliseconds: 1200));
                  if (res.statusCode == 200 && modalCtx.mounted) {
                    setModalState(() {
                      tapoFrameBytes = res.bodyBytes;
                    });
                  }
                } catch (_) {}
              });
            }

            void detenerStreamTapo() {
              tapoStreamTimer?.cancel();
              tapoStreamTimer = null;
            }

            return Padding(
              padding: EdgeInsets.only(
                left: 18,
                right: 18,
                top: 18,
                bottom: MediaQuery.of(modalCtx).viewInsets.bottom + 20,
              ),
              child: SingleChildScrollView(
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    // Encabezado
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        const Row(
                          children: [
                            Icon(Icons.face_retouching_natural_rounded, color: AppTheme.agroPrimary, size: 22),
                            SizedBox(width: 8),
                            Text(
                              'Enrolamiento Biométrico Facial',
                              style: TextStyle(fontSize: 17, fontWeight: FontWeight.w800, color: Colors.white),
                            ),
                          ],
                        ),
                        IconButton(
                          onPressed: () {
                            detenerStreamTapo();
                            Navigator.pop(ctx);
                          },
                          icon: const Icon(Icons.close, color: Colors.white60),
                        ),
                      ],
                    ),
                    const SizedBox(height: 12),

                    // Campos de Identidad
                    TextField(
                      controller: nombreCtrl,
                      decoration: const InputDecoration(
                        labelText: 'Nombre Completo *',
                        hintText: 'Ej. Juan Manuel Pérez López',
                        prefixIcon: Icon(Icons.person_outline, size: 20),
                      ),
                    ),
                    const SizedBox(height: 10),

                    Row(
                      children: [
                        Expanded(
                          flex: 5,
                          child: TextField(
                            controller: matriculaCtrl,
                            decoration: const InputDecoration(
                              labelText: 'Matrícula / Código *',
                              hintText: 'AGRO-2026-08',
                              prefixIcon: Icon(Icons.badge_outlined, size: 20),
                            ),
                          ),
                        ),
                        const SizedBox(width: 10),
                        Expanded(
                          flex: 5,
                          child: DropdownButtonFormField<int>(
                            initialValue: rolSeleccionado,
                            dropdownColor: AppTheme.surfaceElevated,
                            decoration: const InputDecoration(
                              labelText: 'Rol en Laboratorio',
                              prefixIcon: Icon(Icons.school_outlined, size: 20),
                            ),
                            items: _roles.map((r) {
                              return DropdownMenuItem<int>(
                                value: r['id'] as int,
                                child: Text(r['nombre'].toString(), overflow: TextOverflow.ellipsis),
                              );
                            }).toList(),
                            onChanged: (val) {
                              if (val != null) setModalState(() => rolSeleccionado = val);
                            },
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 10),

                    TextField(
                      controller: correoCtrl,
                      keyboardType: TextInputType.emailAddress,
                      decoration: const InputDecoration(
                        labelText: 'Correo Institucional *',
                        hintText: 'usuario@agronomia.mx',
                        prefixIcon: Icon(Icons.email_outlined, size: 20),
                      ),
                    ),
                    const SizedBox(height: 10),

                    TextField(
                      controller: passwordCtrl,
                      obscureText: obscurePassword,
                      decoration: InputDecoration(
                        labelText: 'Contraseña de Acceso *',
                        hintText: 'Mínimo 6 caracteres',
                        prefixIcon: const Icon(Icons.lock_outline_rounded, size: 20),
                        suffixIcon: IconButton(
                          icon: Icon(
                            obscurePassword ? Icons.visibility_off_rounded : Icons.visibility_rounded,
                            size: 18,
                            color: Colors.white54,
                          ),
                          onPressed: () => setModalState(() => obscurePassword = !obscurePassword),
                        ),
                      ),
                    ),
                    const SizedBox(height: 16),

                    // =========================================================
                    // SELECTOR DE ORIGEN DE CAPTURA BIOMÉTRICA
                    // =========================================================
                    const Text(
                      'ORIGEN DE LA CAPTURA FACIAL',
                      style: TextStyle(fontSize: 11, fontWeight: FontWeight.w700, color: AppTheme.agroPrimary, letterSpacing: 0.8),
                    ),
                    const SizedBox(height: 8),

                    Row(
                      children: [
                        // Opción 1: Cámara del dispositivo (Selfie / Web)
                        Expanded(
                          child: InkWell(
                            onTap: () {
                              detenerStreamTapo();
                              setModalState(() => origenBiometria = 'dispositivo');
                            },
                            borderRadius: BorderRadius.circular(10),
                            child: Container(
                              padding: const EdgeInsets.symmetric(vertical: 8, horizontal: 4),
                              decoration: BoxDecoration(
                                color: origenBiometria == 'dispositivo'
                                    ? AppTheme.agroPrimary.withValues(alpha: 0.25)
                                    : AppTheme.surfaceElevated,
                                borderRadius: BorderRadius.circular(10),
                                border: Border.all(
                                  color: origenBiometria == 'dispositivo' ? AppTheme.agroPrimary : Colors.transparent,
                                ),
                              ),
                              child: Column(
                                children: [
                                  Icon(
                                    Icons.camera_front_rounded,
                                    size: 20,
                                    color: origenBiometria == 'dispositivo' ? AppTheme.agroPrimary : Colors.white60,
                                  ),
                                  const SizedBox(height: 4),
                                  Text(
                                    'Cámara App',
                                    style: TextStyle(
                                      fontSize: 11,
                                      fontWeight: FontWeight.w600,
                                      color: origenBiometria == 'dispositivo' ? Colors.white : Colors.white60,
                                    ),
                                  ),
                                ],
                              ),
                            ),
                          ),
                        ),
                        const SizedBox(width: 8),

                        // Opción 2: Cámara Tapo IP (Laboratorio)
                        Expanded(
                          child: InkWell(
                            onTap: () {
                              setModalState(() => origenBiometria = 'tapo');
                              iniciarStreamTapo();
                            },
                            borderRadius: BorderRadius.circular(10),
                            child: Container(
                              padding: const EdgeInsets.symmetric(vertical: 8, horizontal: 4),
                              decoration: BoxDecoration(
                                color: origenBiometria == 'tapo'
                                    ? AppTheme.agroPrimary.withValues(alpha: 0.25)
                                    : AppTheme.surfaceElevated,
                                borderRadius: BorderRadius.circular(10),
                                border: Border.all(
                                  color: origenBiometria == 'tapo' ? AppTheme.agroPrimary : Colors.transparent,
                                ),
                              ),
                              child: Column(
                                children: [
                                  Icon(
                                    Icons.videocam_rounded,
                                    size: 20,
                                    color: origenBiometria == 'tapo' ? AppTheme.agroPrimary : Colors.white60,
                                  ),
                                  const SizedBox(height: 4),
                                  Text(
                                    'Cámara Tapo IP',
                                    style: TextStyle(
                                      fontSize: 11,
                                      fontWeight: FontWeight.w600,
                                      color: origenBiometria == 'tapo' ? Colors.white : Colors.white60,
                                    ),
                                  ),
                                ],
                              ),
                            ),
                          ),
                        ),
                        const SizedBox(width: 8),

                        // Opción 3: Archivo / Galería
                        Expanded(
                          child: InkWell(
                            onTap: () {
                              detenerStreamTapo();
                              setModalState(() => origenBiometria = 'archivo');
                            },
                            borderRadius: BorderRadius.circular(10),
                            child: Container(
                              padding: const EdgeInsets.symmetric(vertical: 8, horizontal: 4),
                              decoration: BoxDecoration(
                                color: origenBiometria == 'archivo'
                                    ? AppTheme.agroPrimary.withValues(alpha: 0.25)
                                    : AppTheme.surfaceElevated,
                                borderRadius: BorderRadius.circular(10),
                                border: Border.all(
                                  color: origenBiometria == 'archivo' ? AppTheme.agroPrimary : Colors.transparent,
                                ),
                              ),
                              child: Column(
                                children: [
                                  Icon(
                                    Icons.photo_library_rounded,
                                    size: 20,
                                    color: origenBiometria == 'archivo' ? AppTheme.agroPrimary : Colors.white60,
                                  ),
                                  const SizedBox(height: 4),
                                  Text(
                                    'Galería / Foto',
                                    style: TextStyle(
                                      fontSize: 11,
                                      fontWeight: FontWeight.w600,
                                      color: origenBiometria == 'archivo' ? Colors.white : Colors.white60,
                                    ),
                                  ),
                                ],
                              ),
                            ),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 14),

                    // Selector de Cámara Tapo si se eligió Modo Tapo
                    if (origenBiometria == 'tapo') ...[
                      Row(
                        children: [
                          Expanded(
                            child: DropdownButtonFormField<int>(
                              initialValue: camaraTapoId,
                              dropdownColor: AppTheme.surfaceElevated,
                              decoration: const InputDecoration(
                                labelText: 'Seleccionar Cámara del Laboratorio',
                                prefixIcon: Icon(Icons.linked_camera_rounded, size: 20),
                                contentPadding: EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                              ),
                              items: _camaras.map((c) {
                                return DropdownMenuItem<int>(
                                  value: c.id,
                                  child: Text('${c.nombre} (${c.esAcceso ? "Puerta" : "Mesas"})', overflow: TextOverflow.ellipsis),
                                );
                              }).toList(),
                              onChanged: (val) {
                                if (val != null) {
                                  setModalState(() {
                                    camaraTapoId = val;
                                    tapoFrameBytes = null;
                                  });
                                  iniciarStreamTapo();
                                }
                              },
                            ),
                          ),
                          const SizedBox(width: 8),
                          ElevatedButton.icon(
                            onPressed: isPtzCentering
                                ? null
                                : () async {
                                    setModalState(() => isPtzCentering = true);
                                    await _api.controlPTZ(camaraTapoId, 'center_face');
                                    if (modalCtx.mounted) {
                                      setModalState(() => isPtzCentering = false);
                                    }
                                  },
                            icon: isPtzCentering
                                ? const SizedBox(width: 14, height: 14, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                                : const Icon(Icons.filter_center_focus_rounded, size: 16),
                            label: const Text('Centrar PTZ', style: TextStyle(fontSize: 11)),
                            style: ElevatedButton.styleFrom(
                              backgroundColor: AppTheme.surfaceElevated,
                              foregroundColor: AppTheme.agroPrimary,
                              side: const BorderSide(color: AppTheme.agroPrimary),
                              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 12),
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 12),
                    ],

                    // =========================================================
                    // VISOR EN VIVO CON CÁMARA INTEGRADA / TAPO / GALERÍA
                    // =========================================================
                    if (origenBiometria == 'dispositivo')
                      BiometricScannerWidget(
                        height: 340,
                        resetNotifier: scannerResetNotifier,
                        onFaceCaptured: (bytes, b64) {
                          setModalState(() {
                            fotoCapturadaBytes = bytes;
                            fotoBase64 = b64;
                          });
                        },
                        onBurstCaptured: (bytesList, b64List) {
                          setModalState(() {
                            fotosBurstBase64 = b64List;
                            if (bytesList.isNotEmpty) fotoCapturadaBytes = bytesList.first;
                            if (b64List.isNotEmpty) fotoBase64 = b64List.first;
                          });
                        },
                        onReset: () {
                          setModalState(() {
                            fotoCapturadaBytes = null;
                            fotoBase64 = null;
                            fotosBurstBase64 = null;
                          });
                        },
                      )
                    else
                      ClipRRect(
                        borderRadius: BorderRadius.circular(16),
                        child: Container(
                          height: 220,
                          width: double.infinity,
                          decoration: BoxDecoration(
                            color: Colors.black,
                            border: Border.all(color: AppTheme.agroPrimary.withValues(alpha: 0.4)),
                            borderRadius: BorderRadius.circular(16),
                          ),
                          child: Stack(
                            alignment: Alignment.center,
                            children: [
                              // 1. Imagen / Frame de Video
                              if (origenBiometria == 'archivo') ...[
                                if (fotoCapturadaBytes != null)
                                  Image.memory(
                                    fotoCapturadaBytes!,
                                    width: double.infinity,
                                    height: double.infinity,
                                    fit: BoxFit.cover,
                                  )
                                else
                                  Center(
                                    child: Column(
                                      mainAxisSize: MainAxisSize.min,
                                      children: [
                                        const Icon(
                                          Icons.photo_library_outlined,
                                          size: 44,
                                          color: Colors.white38,
                                        ),
                                        const SizedBox(height: 10),
                                        ElevatedButton.icon(
                                          onPressed: () async {
                                            final XFile? photo = await _picker.pickImage(
                                              source: ImageSource.gallery,
                                              imageQuality: 92,
                                            );
                                            if (photo != null) {
                                              final bytes = await photo.readAsBytes();
                                              final b64 = base64Encode(bytes);
                                              setModalState(() {
                                                fotoCapturadaBytes = bytes;
                                                fotoBase64 = 'data:image/jpeg;base64,$b64';
                                              });
                                            }
                                          },
                                          icon: const Icon(Icons.photo_library_rounded, size: 18),
                                          label: const Text(
                                            'Seleccionar Foto de Galería',
                                            style: TextStyle(fontWeight: FontWeight.w700, fontSize: 12),
                                          ),
                                          style: ElevatedButton.styleFrom(
                                            backgroundColor: AppTheme.agroPrimary,
                                            foregroundColor: Colors.white,
                                          ),
                                        ),
                                      ],
                                    ),
                                  ),
                              ] else if (origenBiometria == 'tapo') ...[
                                if (tapoFrameBytes != null)
                                  Image.memory(
                                    tapoFrameBytes!,
                                    width: double.infinity,
                                    height: double.infinity,
                                    fit: BoxFit.cover,
                                    gaplessPlayback: true,
                                  )
                                else
                                  const Center(
                                    child: Column(
                                      mainAxisSize: MainAxisSize.min,
                                      children: [
                                        CircularProgressIndicator(color: AppTheme.agroPrimary),
                                        SizedBox(height: 10),
                                        Text('Conectando con stream de cámara Tapo...', style: TextStyle(color: Colors.white70, fontSize: 12)),
                                      ],
                                    ),
                                  ),
                              ],

                              // 2. Guía Óvalo Facial Superpuesta (Centra tu rostro)
                              IgnorePointer(
                                child: Container(
                                  width: 140,
                                  height: 180,
                                  decoration: BoxDecoration(
                                    shape: BoxShape.rectangle,
                                    borderRadius: const BorderRadius.all(Radius.elliptical(70, 90)),
                                    border: Border.all(
                                      color: (fotoCapturadaBytes != null || tapoFrameBytes != null)
                                          ? AppTheme.agroPrimary
                                          : Colors.white24,
                                      width: 2.5,
                                    ),
                                    boxShadow: [
                                      BoxShadow(
                                        color: AppTheme.agroPrimary.withValues(alpha: 0.15),
                                        blurRadius: 16,
                                        spreadRadius: 2,
                                      ),
                                    ],
                                  ),
                                ),
                              ),

                              // 3. Indicador Flotante Inferior de Postura
                              Positioned(
                                bottom: 10,
                                child: Container(
                                  padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 4),
                                  decoration: BoxDecoration(
                                    color: Colors.black.withValues(alpha: 0.75),
                                    borderRadius: BorderRadius.circular(16),
                                    border: Border.all(color: AppTheme.agroPrimary.withValues(alpha: 0.5)),
                                  ),
                                  child: Row(
                                    mainAxisSize: MainAxisSize.min,
                                    children: [
                                      Container(
                                        width: 6,
                                        height: 6,
                                        decoration: const BoxDecoration(
                                          color: AppTheme.agroPrimary,
                                          shape: BoxShape.circle,
                                        ),
                                      ),
                                      const SizedBox(width: 6),
                                      Text(
                                        origenBiometria == 'tapo'
                                            ? 'En vivo: Colócate frente a la cámara'
                                            : (fotoCapturadaBytes != null ? 'Rostro encuadrado correctamente' : 'Centra tu rostro dentro del óvalo'),
                                        style: const TextStyle(fontSize: 10.5, fontWeight: FontWeight.w700, color: Colors.white),
                                      ),
                                    ],
                                  ),
                                ),
                              ),

                              // 4. Botón Repetir si ya se cargó foto de galería
                              if (fotoCapturadaBytes != null && origenBiometria == 'archivo')
                                Positioned(
                                  top: 8,
                                  right: 8,
                                  child: InkWell(
                                    onTap: () async {
                                      final XFile? photo = await _picker.pickImage(
                                        source: ImageSource.gallery,
                                        imageQuality: 92,
                                      );
                                      if (photo != null) {
                                        final bytes = await photo.readAsBytes();
                                        final b64 = base64Encode(bytes);
                                        setModalState(() {
                                          fotoCapturadaBytes = bytes;
                                          fotoBase64 = 'data:image/jpeg;base64,$b64';
                                        });
                                      }
                                    },
                                    child: Container(
                                      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                                      decoration: BoxDecoration(
                                        color: Colors.black87,
                                        borderRadius: BorderRadius.circular(12),
                                        border: Border.all(color: Colors.white38),
                                      ),
                                      child: const Row(
                                        mainAxisSize: MainAxisSize.min,
                                        children: [
                                          Icon(Icons.refresh_rounded, size: 14, color: Colors.white),
                                          SizedBox(width: 4),
                                          Text('Volver a elegir', style: TextStyle(fontSize: 10, color: Colors.white)),
                                        ],
                                      ),
                                    ),
                                  ),
                                ),
                            ],
                          ),
                        ),
                      ),
                    const SizedBox(height: 18),

                    // =========================================================
                    // BOTÓN GUARDAR Y ENROLAR
                    // =========================================================
                    SizedBox(
                      width: double.infinity,
                      child: ElevatedButton.icon(
                        onPressed: isSaving
                            ? null
                            : () async {
                                final nom = nombreCtrl.text.trim();
                                final mat = matriculaCtrl.text.trim();
                                final cor = correoCtrl.text.trim();
                                final pass = passwordCtrl.text.trim();

                                if (nom.isEmpty || mat.isEmpty) {
                                  ScaffoldMessenger.of(context).showSnackBar(
                                    const SnackBar(
                                      content: Text('Nombre y matrícula son obligatorios'),
                                      backgroundColor: AppTheme.dangerRed,
                                    ),
                                  );
                                  return;
                                }

                                if (pass.length < 6) {
                                  ScaffoldMessenger.of(context).showSnackBar(
                                    const SnackBar(
                                      content: Text('Asigne una contraseña de al menos 6 caracteres'),
                                      backgroundColor: AppTheme.dangerRed,
                                    ),
                                  );
                                  return;
                                }

                                if (origenBiometria != 'tapo' && fotoBase64 == null) {
                                  ScaffoldMessenger.of(context).showSnackBar(
                                    const SnackBar(
                                      content: Text('Toma una foto con la cámara del dispositivo antes de guardar'),
                                      backgroundColor: AppTheme.dangerRed,
                                    ),
                                  );
                                  return;
                                }

                                final nav = Navigator.of(ctx);
                                final scaffold = ScaffoldMessenger.of(context);
                                setModalState(() => isSaving = true);

                                final res = await _api.registrarUsuario(
                                  matricula: mat,
                                  nombreCompleto: nom,
                                  correo: cor,
                                  idRol: rolSeleccionado,
                                  password: pass,
                                  capturarDeCamaraId: origenBiometria == 'tapo' ? camaraTapoId : null,
                                  fotoBase64: origenBiometria != 'tapo' ? fotoBase64 : null,
                                  fotosBase64: origenBiometria == 'dispositivo' ? fotosBurstBase64 : null,
                                );

                                detenerStreamTapo();

                                if (mounted) {
                                  if (res['success'] == true) {
                                    nav.pop();
                                    scaffold.showSnackBar(
                                      SnackBar(
                                        content: Text(res['message'] ?? 'Registro procesado con éxito'),
                                        backgroundColor: AppTheme.successGreen,
                                      ),
                                    );
                                    _cargarDatos();
                                  } else {
                                    setModalState(() => isSaving = false);
                                    if (res['requiere_reescaneo'] == true) {
                                      setModalState(() {
                                        fotoCapturadaBytes = null;
                                        fotoBase64 = null;
                                        fotosBurstBase64 = null;
                                      });
                                      scannerResetNotifier.value = res['message']?.toString() ??
                                          'YuNet rechazó las fotos. Repite el escaneo por favor.';
                                    }
                                    scaffold.showSnackBar(
                                      SnackBar(
                                        content: Text(res['message'] ?? 'Error al procesar registro'),
                                        backgroundColor: AppTheme.dangerRed,
                                        duration: const Duration(seconds: 4),
                                      ),
                                    );
                                  }
                                }
                              },
                        icon: isSaving
                            ? const SizedBox(
                                width: 16,
                                height: 16,
                                child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                              )
                            : const Icon(Icons.how_to_reg_rounded),
                        label: Text(isSaving ? 'Extrayendo vector biométrico...' : 'Registrar y Acreditar'),
                        style: ElevatedButton.styleFrom(
                          backgroundColor: AppTheme.agroPrimary,
                          foregroundColor: Colors.white,
                          padding: const EdgeInsets.symmetric(vertical: 14),
                          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            );
          },
        );
      },
    );
  }

  Future<void> _toggleAcceso(Usuario u) async {
    final ok = await _api.toggleUsuario(u.id);
    if (ok) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text('Acceso de ${u.nombreCompleto} ${u.activo ? "suspendido" : "reactivado"}'),
            backgroundColor: u.activo ? AppTheme.dangerRed : AppTheme.successGreen,
            duration: const Duration(seconds: 2),
          ),
        );
      }
      _cargarDatos();
    } else {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text('No se pudo cambiar el estado del usuario en el servidor'),
            backgroundColor: AppTheme.dangerRed,
          ),
        );
      }
    }
  }

  void _abrirModalEdicion(Usuario u) {
    final nombreCtrl = TextEditingController(text: u.nombreCompleto);
    final matriculaCtrl = TextEditingController(text: u.matricula);
    final correoCtrl = TextEditingController(text: u.correo);
    final passwordCtrl = TextEditingController();
    bool obscurePassword = true;
    int rolSeleccionado = u.idRol ?? 3;
    bool activoSeleccionado = u.activo;

    Uint8List? nuevaFotoBytes;
    String? nuevaFotoBase64;
    List<String>? nuevasFotosBurstBase64;
    bool isSaving = false;

    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: AppTheme.surfaceDark,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
      ),
      builder: (ctx) {
        return StatefulBuilder(
          builder: (modalCtx, setModalState) {
            return Padding(
              padding: EdgeInsets.only(
                left: 18,
                right: 18,
                top: 18,
                bottom: MediaQuery.of(modalCtx).viewInsets.bottom + 20,
              ),
              child: SingleChildScrollView(
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    // Encabezado
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        const Row(
                          children: [
                            Icon(Icons.edit_note_rounded, color: AppTheme.agroPrimary, size: 24),
                            SizedBox(width: 8),
                            Text(
                              'Editar Usuario y Biometría',
                              style: TextStyle(fontSize: 17, fontWeight: FontWeight.w800, color: Colors.white),
                            ),
                          ],
                        ),
                        IconButton(
                          onPressed: () => Navigator.pop(ctx),
                          icon: const Icon(Icons.close, color: Colors.white60),
                        ),
                      ],
                    ),
                    const SizedBox(height: 14),

                    // Nombre Completo
                    TextField(
                      controller: nombreCtrl,
                      decoration: const InputDecoration(
                        labelText: 'Nombre Completo *',
                        prefixIcon: Icon(Icons.person_outline, size: 20),
                      ),
                    ),
                    const SizedBox(height: 10),

                    // Matrícula y Rol
                    Row(
                      children: [
                        Expanded(
                          flex: 5,
                          child: TextField(
                            controller: matriculaCtrl,
                            decoration: const InputDecoration(
                              labelText: 'Matrícula / Código *',
                              prefixIcon: Icon(Icons.badge_outlined, size: 20),
                            ),
                          ),
                        ),
                        const SizedBox(width: 10),
                        Expanded(
                          flex: 5,
                          child: DropdownButtonFormField<int>(
                            value: _roles.any((r) => r['id'] == rolSeleccionado) ? rolSeleccionado : (_roles.isNotEmpty ? _roles.first['id'] as int : 3),
                            dropdownColor: AppTheme.surfaceElevated,
                            decoration: const InputDecoration(
                              labelText: 'Rol Asignado',
                              prefixIcon: Icon(Icons.school_outlined, size: 20),
                            ),
                            items: _roles.map((r) {
                              return DropdownMenuItem<int>(
                                value: r['id'] as int,
                                child: Text(r['nombre'].toString(), overflow: TextOverflow.ellipsis),
                              );
                            }).toList(),
                            onChanged: (val) {
                              if (val != null) setModalState(() => rolSeleccionado = val);
                            },
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 10),

                    // Correo Institucional
                    TextField(
                      controller: correoCtrl,
                      keyboardType: TextInputType.emailAddress,
                      decoration: const InputDecoration(
                        labelText: 'Correo Institucional *',
                        prefixIcon: Icon(Icons.email_outlined, size: 20),
                      ),
                    ),
                    const SizedBox(height: 10),

                    // Nueva Contraseña (opcional)
                    TextField(
                      controller: passwordCtrl,
                      obscureText: obscurePassword,
                      decoration: InputDecoration(
                        labelText: 'Nueva Contraseña (opcional)',
                        hintText: 'Dejar vacío para mantener la actual',
                        prefixIcon: const Icon(Icons.lock_outline_rounded, size: 20),
                        suffixIcon: IconButton(
                          icon: Icon(
                            obscurePassword ? Icons.visibility_off_rounded : Icons.visibility_rounded,
                            size: 18,
                            color: Colors.white54,
                          ),
                          onPressed: () => setModalState(() => obscurePassword = !obscurePassword),
                        ),
                      ),
                    ),
                    const SizedBox(height: 12),

                    // Switch Estado de Acceso
                    Container(
                      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
                      decoration: BoxDecoration(
                        color: AppTheme.surfaceElevated,
                        borderRadius: BorderRadius.circular(12),
                        border: Border.all(color: AppTheme.borderSubtle),
                      ),
                      child: Row(
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          Row(
                            children: [
                              Icon(
                                activoSeleccionado ? Icons.check_circle_rounded : Icons.block_rounded,
                                color: activoSeleccionado ? AppTheme.successGreen : AppTheme.dangerRed,
                                size: 20,
                              ),
                              const SizedBox(width: 10),
                              Text(
                                activoSeleccionado ? 'Acceso Autorizado (Activo)' : 'Acceso Bloqueado (Suspendido)',
                                style: TextStyle(
                                  fontSize: 13,
                                  fontWeight: FontWeight.w600,
                                  color: activoSeleccionado ? Colors.white : Colors.white70,
                                ),
                              ),
                            ],
                          ),
                          Switch(
                            value: activoSeleccionado,
                            activeColor: AppTheme.agroPrimary,
                            onChanged: (val) => setModalState(() => activoSeleccionado = val),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 14),

                    // Actualización de Biometría Facial Opcional
                    Container(
                      padding: const EdgeInsets.all(12),
                      decoration: BoxDecoration(
                        color: AppTheme.surfaceElevated.withValues(alpha: 0.6),
                        borderRadius: BorderRadius.circular(12),
                        border: Border.all(color: AppTheme.agroPrimary.withValues(alpha: 0.3)),
                      ),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Row(
                            mainAxisAlignment: MainAxisAlignment.spaceBetween,
                            children: [
                              const Row(
                                children: [
                                  Icon(Icons.face_retouching_natural_rounded, color: AppTheme.agroPrimary, size: 18),
                                  SizedBox(width: 8),
                                  Text(
                                    'Biometría Facial Registrada',
                                    style: TextStyle(fontSize: 13, fontWeight: FontWeight.w700, color: Colors.white),
                                  ),
                                ],
                              ),
                              Text(
                                u.tieneBiometria ? 'Válida' : 'Sin enrolar',
                                style: TextStyle(
                                  fontSize: 11,
                                  color: u.tieneBiometria ? AppTheme.agroPrimary : Colors.white38,
                                  fontWeight: FontWeight.bold,
                                ),
                              ),
                            ],
                          ),
                          const SizedBox(height: 8),
                          if (nuevaFotoBytes != null) ...[
                            ClipRRect(
                              borderRadius: BorderRadius.circular(8),
                              child: Image.memory(nuevaFotoBytes!, height: 100, width: double.infinity, fit: BoxFit.cover),
                            ),
                            const SizedBox(height: 8),
                          ],
                          Row(
                            children: [
                              Expanded(
                                child: OutlinedButton.icon(
                                  onPressed: () {
                                    showDialog(
                                      context: modalCtx,
                                      builder: (camDialogCtx) => Dialog(
                                        backgroundColor: AppTheme.surfaceDark,
                                        shape: RoundedRectangleBorder(
                                          borderRadius: BorderRadius.circular(20),
                                          side: const BorderSide(color: AppTheme.borderSubtle),
                                        ),
                                        child: Padding(
                                          padding: const EdgeInsets.all(14),
                                          child: Column(
                                            mainAxisSize: MainAxisSize.min,
                                            children: [
                                              Row(
                                                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                                                children: [
                                                  const Text(
                                                    'Captura Biométrica en App',
                                                    style: TextStyle(
                                                      fontSize: 14,
                                                      fontWeight: FontWeight.w800,
                                                      color: Colors.white,
                                                    ),
                                                  ),
                                                  IconButton(
                                                    onPressed: () => Navigator.pop(camDialogCtx),
                                                    icon: const Icon(Icons.close, color: Colors.white60, size: 20),
                                                    padding: EdgeInsets.zero,
                                                    constraints: const BoxConstraints(),
                                                  ),
                                                ],
                                              ),
                                              const SizedBox(height: 10),
                                              BiometricScannerWidget(
                                                height: 340,
                                                autoStartCamera: true,
                                                onFaceCaptured: (bytes, b64) {
                                                  setModalState(() {
                                                    nuevaFotoBytes = bytes;
                                                    nuevaFotoBase64 = b64;
                                                  });
                                                },
                                                onBurstCaptured: (bytesList, b64List) {
                                                  setModalState(() {
                                                    nuevasFotosBurstBase64 = b64List;
                                                    if (bytesList.isNotEmpty) nuevaFotoBytes = bytesList.first;
                                                    if (b64List.isNotEmpty) nuevaFotoBase64 = b64List.first;
                                                  });
                                                  Navigator.pop(camDialogCtx);
                                                },
                                              ),
                                            ],
                                          ),
                                        ),
                                      ),
                                    );
                                  },
                                  icon: const Icon(Icons.camera_front_rounded, size: 16),
                                  label: const Text('Cámara Integrada', style: TextStyle(fontSize: 11)),
                                  style: OutlinedButton.styleFrom(
                                    foregroundColor: AppTheme.agroPrimary,
                                    side: const BorderSide(color: AppTheme.agroPrimary),
                                  ),
                                ),
                              ),
                              const SizedBox(width: 8),
                              Expanded(
                                child: OutlinedButton.icon(
                                  onPressed: () async {
                                    final XFile? photo = await _picker.pickImage(
                                      source: ImageSource.gallery,
                                      imageQuality: 90,
                                    );
                                    if (photo != null) {
                                      final bytes = await photo.readAsBytes();
                                      final b64 = base64Encode(bytes);
                                      setModalState(() {
                                        nuevaFotoBytes = bytes;
                                        nuevaFotoBase64 = 'data:image/jpeg;base64,$b64';
                                      });
                                    }
                                  },
                                  icon: const Icon(Icons.photo_library_rounded, size: 16),
                                  label: const Text('Subir Foto', style: TextStyle(fontSize: 11)),
                                  style: OutlinedButton.styleFrom(
                                    foregroundColor: Colors.white70,
                                    side: const BorderSide(color: Colors.white24),
                                  ),
                                ),
                              ),
                            ],
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 18),

                    // Botón Guardar Cambios
                    SizedBox(
                      width: double.infinity,
                      child: ElevatedButton.icon(
                        onPressed: isSaving
                            ? null
                            : () async {
                                final nom = nombreCtrl.text.trim();
                                final mat = matriculaCtrl.text.trim();
                                final cor = correoCtrl.text.trim();
                                final pass = passwordCtrl.text.trim();

                                if (nom.isEmpty || mat.isEmpty || cor.isEmpty) {
                                  ScaffoldMessenger.of(context).showSnackBar(
                                    const SnackBar(
                                      content: Text('Todos los campos son obligatorios'),
                                      backgroundColor: AppTheme.dangerRed,
                                    ),
                                  );
                                  return;
                                }

                                if (pass.isNotEmpty && pass.length < 6) {
                                  ScaffoldMessenger.of(context).showSnackBar(
                                    const SnackBar(
                                      content: Text('La nueva contraseña debe tener al menos 6 caracteres'),
                                      backgroundColor: AppTheme.dangerRed,
                                    ),
                                  );
                                  return;
                                }

                                final nav = Navigator.of(ctx);
                                final scaffold = ScaffoldMessenger.of(context);
                                setModalState(() => isSaving = true);

                                final res = await _api.updateUsuario(
                                  id: u.id,
                                  matricula: mat,
                                  nombreCompleto: nom,
                                  correo: cor,
                                  idRol: rolSeleccionado,
                                  activo: activoSeleccionado,
                                  password: pass.isNotEmpty ? pass : null,
                                  fotoBase64: nuevaFotoBase64,
                                  fotosBase64: nuevasFotosBurstBase64,
                                );

                                if (mounted) {
                                  if (res['success'] == true) {
                                    nav.pop();
                                    scaffold.showSnackBar(
                                      SnackBar(
                                        content: Text(res['message'] ?? 'Usuario actualizado correctamente'),
                                        backgroundColor: AppTheme.successGreen,
                                      ),
                                    );
                                    _cargarDatos();
                                  } else {
                                    setModalState(() => isSaving = false);
                                    if (res['requiere_reescaneo'] == true) {
                                      setModalState(() {
                                        nuevaFotoBytes = null;
                                        nuevaFotoBase64 = null;
                                        nuevasFotosBurstBase64 = null;
                                      });
                                    }
                                    scaffold.showSnackBar(
                                      SnackBar(
                                        content: Text(res['message'] ?? 'Error al actualizar usuario'),
                                        backgroundColor: AppTheme.dangerRed,
                                        duration: const Duration(seconds: 4),
                                      ),
                                    );
                                  }
                                }
                              },
                        icon: isSaving
                            ? const SizedBox(width: 16, height: 16, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                            : const Icon(Icons.save_rounded),
                        label: Text(isSaving ? 'Guardando cambios...' : 'Guardar Actualizaciones'),
                        style: ElevatedButton.styleFrom(
                          backgroundColor: AppTheme.agroPrimary,
                          foregroundColor: Colors.white,
                          padding: const EdgeInsets.symmetric(vertical: 14),
                          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            );
          },
        );
      },
    );
  }

  Widget _buildTarjetaUsuario(Usuario u) {
    return GlassCard(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
      child: Row(
        children: [
          // Avatar o estado biométrico
          Container(
            width: 44,
            height: 44,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              color: u.activo
                  ? AppTheme.agroPrimary.withValues(alpha: 0.2)
                  : AppTheme.dangerRed.withValues(alpha: 0.2),
              border: Border.all(
                color: u.activo ? AppTheme.agroPrimary : AppTheme.dangerRed,
                width: 1.5,
              ),
            ),
            child: Icon(
              u.tieneBiometria ? Icons.face_rounded : Icons.person_rounded,
              color: u.activo ? AppTheme.agroPrimary : AppTheme.dangerRed,
              size: 24,
            ),
          ),
          const SizedBox(width: 12),

          // Información
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                Text(
                  u.nombreCompleto,
                  style: const TextStyle(
                    fontSize: 14,
                    fontWeight: FontWeight.w700,
                    color: Colors.white,
                  ),
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                ),
                const SizedBox(height: 2),
                Text(
                  '${u.matricula} • ${u.rolNombre}',
                  style: const TextStyle(fontSize: 12, color: Color(0xFF94A3B8)),
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                ),
                const SizedBox(height: 4),
                Row(
                  children: [
                    if (u.tieneBiometria) ...[
                      Container(
                        padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                        decoration: BoxDecoration(
                          color: AppTheme.agroPrimary.withValues(alpha: 0.15),
                          borderRadius: BorderRadius.circular(6),
                          border: Border.all(color: AppTheme.agroPrimary.withValues(alpha: 0.3)),
                        ),
                        child: const Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            Icon(Icons.verified_user_rounded, size: 10, color: AppTheme.agroPrimary),
                            SizedBox(width: 4),
                            Text(
                              'Biometría OK',
                              style: TextStyle(fontSize: 9.5, color: AppTheme.agroPrimary, fontWeight: FontWeight.w600),
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(width: 6),
                    ],
                    Text(
                      u.activo ? 'Activo' : 'Suspendido',
                      style: TextStyle(
                        fontSize: 11,
                        fontWeight: FontWeight.w600,
                        color: u.activo ? AppTheme.successGreen : AppTheme.dangerRed,
                      ),
                    ),
                  ],
                ),
              ],
            ),
          ),

          // Acciones: Editar usuario y Switch de activar/desactivar
          Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              IconButton(
                icon: const Icon(Icons.edit_note_rounded, color: AppTheme.agroPrimary, size: 22),
                tooltip: 'Editar datos y biometría',
                onPressed: () => _abrirModalEdicion(u),
                padding: EdgeInsets.zero,
                constraints: const BoxConstraints(),
              ),
              const SizedBox(width: 6),
              Switch(
                value: u.activo,
                activeColor: AppTheme.agroPrimary,
                onChanged: (_) => _toggleAcceso(u),
              ),
            ],
          ),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.transparent,
      appBar: AppBar(
        title: const Text('Directorio de Personal & Biometría', style: TextStyle(fontSize: 17, fontWeight: FontWeight.w700)),
        backgroundColor: Colors.transparent,
      ),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: _abrirModalRegistro,
        backgroundColor: AppTheme.agroPrimary,
        icon: const Icon(Icons.person_add_alt_1_rounded, color: Colors.white),
        label: const Text('Registrar Personal', style: TextStyle(color: Colors.white, fontWeight: FontWeight.w700)),
      ),
      body: Column(
        children: [
          // Buscador
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
            child: TextField(
              onChanged: (val) => setState(() => _busqueda = val),
              decoration: InputDecoration(
                hintText: 'Buscar por nombre, matrícula o rol...',
                prefixIcon: const Icon(Icons.search, size: 20, color: Color(0xFF94A3B8)),
                filled: true,
                fillColor: AppTheme.surfaceDark,
                contentPadding: const EdgeInsets.symmetric(vertical: 10),
                border: OutlineInputBorder(
                  borderRadius: BorderRadius.circular(12),
                  borderSide: const BorderSide(color: AppTheme.borderSubtle),
                ),
                enabledBorder: OutlineInputBorder(
                  borderRadius: BorderRadius.circular(12),
                  borderSide: const BorderSide(color: AppTheme.borderSubtle),
                ),
                focusedBorder: OutlineInputBorder(
                  borderRadius: BorderRadius.circular(12),
                  borderSide: const BorderSide(color: AppTheme.agroPrimary),
                ),
              ),
            ),
          ),

          // Lista de Usuarios Responsive (Grid en tablets, ListView en móviles)
          Expanded(
            child: _isLoading
                ? const Center(child: CircularProgressIndicator(color: AppTheme.agroPrimary))
                : _usuariosFiltrados.isEmpty
                    ? const Center(
                        child: Text(
                          'No se encontraron usuarios registrados.',
                          style: TextStyle(color: Colors.white54, fontSize: 13),
                        ),
                      )
                    : LayoutBuilder(
                        builder: (ctx, constraints) {
                          final bool isTablet = constraints.maxWidth >= 768;

                          if (isTablet) {
                            return RefreshIndicator(
                              onRefresh: _cargarDatos,
                              color: AppTheme.agroPrimary,
                              child: GridView.builder(
                                padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 12),
                                gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
                                  crossAxisCount: 2,
                                  childAspectRatio: 3.4,
                                  crossAxisSpacing: 14,
                                  mainAxisSpacing: 12,
                                ),
                                itemCount: _usuariosFiltrados.length,
                                itemBuilder: (ctx, i) {
                                  final u = _usuariosFiltrados[i];
                                  return _buildTarjetaUsuario(u);
                                },
                              ),
                            );
                          } else {
                            return RefreshIndicator(
                              onRefresh: _cargarDatos,
                              color: AppTheme.agroPrimary,
                              child: ListView.separated(
                                padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
                                itemCount: _usuariosFiltrados.length,
                                separatorBuilder: (_, __) => const SizedBox(height: 10),
                                itemBuilder: (ctx, i) {
                                  final u = _usuariosFiltrados[i];
                                  return _buildTarjetaUsuario(u);
                                },
                              ),
                            );
                          }
                        },
                      ),
          ),
        ],
      ),
    );
  }
}
