import 'package:flutter/material.dart';
import '../models/usuario.dart';
import '../services/api_service.dart';
import '../theme/app_theme.dart';
import '../widgets/glass_card.dart';
import '../widgets/biometric_scanner_widget.dart';
import '../main.dart';

/// Pantalla de Inicio de Sesión y Autenticación Institucional para AgroVision
/// Valida el perfil y aplica control de acceso basado en roles (RBAC):
/// - Alumnos: Acceso restringido únicamente al Aforo del Laboratorio y su Credencial Personal.
/// - Administradores y Docentes: Acceso irrestricto a todas las herramientas (Cámaras PTZ, Insumos, Alertas).
class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key});

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final ApiService _api = ApiService();
  final _identificadorCtrl = TextEditingController();
  final _passwordCtrl = TextEditingController();
  bool _obscurePassword = true;
  bool _isLoading = false;
  String? _errorMessage;

  @override
  void initState() {
    super.initState();
    _iniciarAutoDescubrimiento();
  }

  Future<void> _iniciarAutoDescubrimiento() async {
    await _api.descubrirServidor();
    if (mounted) {
      setState(() {});
    }
  }

  @override
  void dispose() {
    _identificadorCtrl.dispose();
    _passwordCtrl.dispose();
    super.dispose();
  }

  Future<void> _ejecutarLogin([String? idDirecto, String? passDirecto]) async {
    final id = (idDirecto ?? _identificadorCtrl.text).trim();
    final pass = (passDirecto ?? _passwordCtrl.text).trim();

    if (id.isEmpty) {
      setState(() => _errorMessage = 'Por favor ingrese su matrícula o correo institucional.');
      return;
    }

    setState(() {
      _isLoading = true;
      _errorMessage = null;
    });

    final res = await _api.login(id, pass);

    if (!mounted) return;

    if (res['success'] == true && res['usuario'] is Usuario) {
      final Usuario u = res['usuario'] as Usuario;
      setState(() => _isLoading = false);

      // Mostrar confirmación visual de bienvenida
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          backgroundColor: AppTheme.surfaceDark,
          behavior: SnackBarBehavior.floating,
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(12),
            side: BorderSide(
              color: u.esAlumno ? AppTheme.agroCyan : AppTheme.agroPrimary,
              width: 1.5,
            ),
          ),
          content: Row(
            children: [
              Icon(
                u.esAlumno ? Icons.school_rounded : Icons.verified_user_rounded,
                color: u.esAlumno ? AppTheme.agroCyan : AppTheme.agroPrimary,
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Bienvenido, ${u.nombreCompleto}',
                      style: const TextStyle(fontWeight: FontWeight.bold, color: Colors.white),
                    ),
                    Text(
                      'Rol: ${u.rolEtiqueta} • ${u.esAlumno ? "Vista Alumno (Laboratorio y Acceso)" : "Acceso Total Autorizado"}',
                      style: const TextStyle(fontSize: 11, color: Color(0xFF94A3B8)),
                    ),
                  ],
                ),
              ),
            ],
          ),
          duration: const Duration(seconds: 3),
        ),
      );

      // Redirigir al Shell Principal pasando el usuario autenticado
      Navigator.pushReplacement(
        context,
        MaterialPageRoute(
          builder: (_) => MainNavigationShell(usuario: u),
        ),
      );
    } else {
      setState(() {
        _isLoading = false;
        _errorMessage = res['error']?.toString() ?? 'Error al iniciar sesión.';
      });
    }
  }

  void _abrirAjustesServidor() {
    final ipCtrl = TextEditingController(text: _api.baseUrl);
    showDialog(
      context: context,
      builder: (ctx) => AlertDialog(
        backgroundColor: AppTheme.surfaceDark,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(16),
          side: const BorderSide(color: AppTheme.borderSubtle),
        ),
        title: const Row(
          children: [
            Icon(Icons.dns_rounded, color: AppTheme.agroPrimary, size: 22),
            SizedBox(width: 10),
            Text('Servidor Backend', style: TextStyle(color: Colors.white, fontSize: 16)),
          ],
        ),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Indique la dirección IP y puerto del backend Flask:',
              style: TextStyle(color: Color(0xFF94A3B8), fontSize: 13),
            ),
            const SizedBox(height: 12),
            TextField(
              controller: ipCtrl,
              style: AppTheme.monoStyle(fontSize: 14),
              decoration: InputDecoration(
                filled: true,
                fillColor: AppTheme.surfaceElevated,
                border: OutlineInputBorder(borderRadius: BorderRadius.circular(10)),
                hintText: 'http://192.168.43.175:5000',
              ),
            ),
            const SizedBox(height: 10),
            OutlinedButton.icon(
              style: OutlinedButton.styleFrom(
                foregroundColor: AppTheme.agroPrimary,
                side: const BorderSide(color: AppTheme.agroPrimary),
              ),
              onPressed: () async {
                final found = await _api.descubrirServidor(forzar: true);
                if (found != null) {
                  ipCtrl.text = found;
                  if (ctx.mounted) {
                    ScaffoldMessenger.of(ctx).showSnackBar(
                      SnackBar(content: Text('Servidor detectado en: $found')),
                    );
                  }
                } else {
                  if (ctx.mounted) {
                    ScaffoldMessenger.of(ctx).showSnackBar(
                      const SnackBar(content: Text('Búsqueda finalizada. No se detectó otro servidor en la subred.')),
                    );
                  }
                }
              },
              icon: const Icon(Icons.wifi_find_rounded, size: 18),
              label: const Text('Auto-detectar en la red'),
            ),
          ],
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx),
            child: const Text('Cancelar', style: TextStyle(color: Colors.white60)),
          ),
          ElevatedButton(
            style: ElevatedButton.styleFrom(backgroundColor: AppTheme.agroPrimary),
            onPressed: () {
              _api.setBaseUrl(ipCtrl.text);
              Navigator.pop(ctx);
              ScaffoldMessenger.of(context).showSnackBar(
                SnackBar(content: Text('Servidor configurado en: ${_api.baseUrl}')),
              );
            },
            child: const Text('Guardar', style: TextStyle(color: Colors.black, fontWeight: FontWeight.bold)),
          ),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppTheme.bgDark,
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 20),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 480),
              child: Column(
                mainAxisAlignment: MainAxisAlignment.center,
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  // Logo e Identidad Visual del Sistema
                  Center(
                    child: Container(
                      width: 112,
                      height: 112,
                      decoration: BoxDecoration(
                        color: Colors.white,
                        borderRadius: BorderRadius.circular(28),
                        border: Border.all(
                          color: AppTheme.agroPrimary.withOpacity(0.35),
                          width: 2,
                        ),
                        boxShadow: [
                          BoxShadow(
                            color: AppTheme.agroPrimary.withOpacity(0.28),
                            blurRadius: 22,
                            offset: const Offset(0, 8),
                          ),
                        ],
                      ),
                      child: ClipRRect(
                        borderRadius: BorderRadius.circular(26),
                        child: Padding(
                          padding: const EdgeInsets.all(6),
                          child: Image.asset(
                            'assets/images/logo_agrovision.png',
                            fit: BoxFit.contain,
                          ),
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(height: 20),

                  const Text(
                    'AGROVISION',
                    textAlign: TextAlign.center,
                    style: TextStyle(
                      fontSize: 24,
                      fontWeight: FontWeight.w900,
                      letterSpacing: 2.0,
                      color: Colors.white,
                    ),
                  ),
                  const SizedBox(height: 4),
                  const Text(
                    'Laboratorio de Agronomía • Control Biométrico y Aforo',
                    textAlign: TextAlign.center,
                    style: TextStyle(
                      fontSize: 12,
                      fontWeight: FontWeight.w500,
                      color: Color(0xFF94A3B8),
                    ),
                  ),
                  const SizedBox(height: 32),

                  // Tarjeta Principal de Login
                  GlassCard(
                    padding: const EdgeInsets.all(24),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text(
                          'Iniciar Sesión Institucional',
                          style: TextStyle(
                            fontSize: 18,
                            fontWeight: FontWeight.bold,
                            color: Colors.white,
                          ),
                        ),
                        const SizedBox(height: 6),
                        const Text(
                          'Ingrese con su matrícula o correo para acceder según su rol',
                          style: TextStyle(fontSize: 12, color: Color(0xFF64748B)),
                        ),
                        const SizedBox(height: 20),

                        // Campo Matrícula / Correo
                        const Text(
                          'MATRÍCULA O CORREO INSTITUCIONAL',
                          style: TextStyle(fontSize: 11, fontWeight: FontWeight.w700, color: Color(0xFF94A3B8)),
                        ),
                        const SizedBox(height: 6),
                        TextField(
                          controller: _identificadorCtrl,
                          style: const TextStyle(color: Colors.white, fontSize: 14),
                          decoration: InputDecoration(
                            filled: true,
                            fillColor: AppTheme.surfaceElevated.withOpacity(0.6),
                            prefixIcon: const Icon(Icons.badge_outlined, color: AppTheme.agroPrimary, size: 20),
                            hintText: 'Ej. AGRO-2024-001 o correo',
                            hintStyle: const TextStyle(color: Colors.white24, fontSize: 13),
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
                              borderSide: const BorderSide(color: AppTheme.agroPrimary, width: 1.5),
                            ),
                          ),
                        ),
                        const SizedBox(height: 16),

                        // Campo Contraseña
                        const Text(
                          'CONTRASEÑA / PIN DE ACCESO',
                          style: TextStyle(fontSize: 11, fontWeight: FontWeight.w700, color: Color(0xFF94A3B8)),
                        ),
                        const SizedBox(height: 6),
                        TextField(
                          controller: _passwordCtrl,
                          obscureText: _obscurePassword,
                          style: const TextStyle(color: Colors.white, fontSize: 14),
                          decoration: InputDecoration(
                            filled: true,
                            fillColor: AppTheme.surfaceElevated.withOpacity(0.6),
                            prefixIcon: const Icon(Icons.lock_outline_rounded, color: AppTheme.agroPrimary, size: 20),
                            suffixIcon: IconButton(
                              icon: Icon(
                                _obscurePassword ? Icons.visibility_off_rounded : Icons.visibility_rounded,
                                color: Colors.white38,
                                size: 20,
                              ),
                              onPressed: () => setState(() => _obscurePassword = !_obscurePassword),
                            ),
                            hintText: '••••••••',
                            hintStyle: const TextStyle(color: Colors.white24, fontSize: 13),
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
                              borderSide: const BorderSide(color: AppTheme.agroPrimary, width: 1.5),
                            ),
                          ),
                        ),

                        // Mensaje de Error si ocurre
                        if (_errorMessage != null) ...[
                          const SizedBox(height: 14),
                          Container(
                            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
                            decoration: BoxDecoration(
                              color: AppTheme.dangerRedBg,
                              borderRadius: BorderRadius.circular(8),
                              border: Border.all(color: AppTheme.dangerRed.withOpacity(0.5)),
                            ),
                            child: Row(
                              children: [
                                const Icon(Icons.error_outline_rounded, color: AppTheme.dangerRed, size: 18),
                                const SizedBox(width: 8),
                                Expanded(
                                  child: Text(
                                    _errorMessage!,
                                    style: const TextStyle(color: AppTheme.dangerRed, fontSize: 12),
                                  ),
                                ),
                              ],
                            ),
                          ),
                        ],
                        const SizedBox(height: 22),

                        // Botón de Ingreso
                        SizedBox(
                          width: double.infinity,
                          height: 48,
                          child: ElevatedButton(
                            onPressed: _isLoading ? null : () => _ejecutarLogin(),
                            style: ElevatedButton.styleFrom(
                              backgroundColor: AppTheme.agroPrimary,
                              foregroundColor: Colors.black,
                              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                              elevation: 0,
                            ),
                            child: _isLoading
                                ? const SizedBox(
                                    width: 22,
                                    height: 22,
                                    child: CircularProgressIndicator(strokeWidth: 2.5, color: Colors.black),
                                  )
                                : const Text(
                                    'INGRESAR AL SISTEMA',
                                    style: TextStyle(
                                      fontSize: 14,
                                      fontWeight: FontWeight.w800,
                                      letterSpacing: 0.8,
                                    ),
                                  ),
                          ),
                        ),
                        const SizedBox(height: 16),

                        // Separador Estudiantil
                        const Row(
                          children: [
                            Expanded(child: Divider(color: AppTheme.borderSubtle)),
                            Padding(
                              padding: EdgeInsets.symmetric(horizontal: 10),
                              child: Text(
                                '¿ERES NUEVO ALUMNO?',
                                style: TextStyle(
                                  fontSize: 10,
                                  fontWeight: FontWeight.w800,
                                  color: Colors.white38,
                                  letterSpacing: 1.0,
                                ),
                              ),
                            ),
                            Expanded(child: Divider(color: AppTheme.borderSubtle)),
                          ],
                        ),
                        const SizedBox(height: 14),

                        // Botón de Auto-registro para Alumnos con Escaneo Facial Bancario
                        SizedBox(
                          width: double.infinity,
                          height: 46,
                          child: OutlinedButton.icon(
                            onPressed: _isLoading ? null : _abrirModalRegistroAlumno,
                            icon: const Icon(Icons.face_retouching_natural_rounded, color: AppTheme.agroCyan, size: 20),
                            label: const Text(
                              'Crear cuenta y escanear rostro',
                              style: TextStyle(
                                fontSize: 13,
                                fontWeight: FontWeight.w700,
                                color: AppTheme.agroCyan,
                              ),
                            ),
                            style: OutlinedButton.styleFrom(
                              side: const BorderSide(color: AppTheme.agroCyan, width: 1.3),
                              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                              backgroundColor: AppTheme.agroCyan.withValues(alpha: 0.08),
                            ),
                          ),
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(height: 20),

                  // Indicador Dinámico de Conexión al Servidor (Live State)
                  Center(
                    child: ValueListenableBuilder<bool>(
                      valueListenable: _api.buscandoNotifier,
                      builder: (context, buscando, _) {
                        return ValueListenableBuilder<bool>(
                          valueListenable: _api.conectadoNotifier,
                          builder: (context, conectado, _) {
                            return ValueListenableBuilder<String>(
                              valueListenable: _api.baseUrlNotifier,
                              builder: (context, url, _) {
                                final Color dotColor = buscando
                                    ? AppTheme.warningAmber
                                    : (conectado ? AppTheme.agroPrimary : AppTheme.dangerRed);
                                return InkWell(
                                  onTap: _abrirAjustesServidor,
                                  borderRadius: BorderRadius.circular(20),
                                  child: Container(
                                    padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
                                    decoration: BoxDecoration(
                                      color: AppTheme.surfaceElevated,
                                      borderRadius: BorderRadius.circular(20),
                                      border: Border.all(
                                        color: dotColor.withValues(alpha: 0.45),
                                      ),
                                    ),
                                    child: Row(
                                      mainAxisSize: MainAxisSize.min,
                                      children: [
                                        if (buscando)
                                          const SizedBox(
                                            width: 10,
                                            height: 10,
                                            child: CircularProgressIndicator(
                                              strokeWidth: 1.8,
                                              color: AppTheme.warningAmber,
                                            ),
                                          )
                                        else
                                          Container(
                                            width: 8,
                                            height: 8,
                                            decoration: BoxDecoration(
                                              color: dotColor,
                                              shape: BoxShape.circle,
                                            ),
                                          ),
                                        const SizedBox(width: 8),
                                        Text(
                                          buscando
                                              ? 'Buscando servidor en la red...'
                                              : (conectado
                                                  ? 'Conectado: $url'
                                                  : 'Sin conexión ($url)'),
                                          style: const TextStyle(
                                            fontSize: 11.5,
                                            color: Colors.white70,
                                            fontWeight: FontWeight.w600,
                                          ),
                                        ),
                                        const SizedBox(width: 6),
                                        const Icon(Icons.tune_rounded, size: 14, color: AppTheme.agroPrimary),
                                      ],
                                    ),
                                  ),
                                );
                              },
                            );
                          },
                        );
                      },
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }

  void _abrirModalRegistroAlumno() {
    final nombreCtrl = TextEditingController();
    final matriculaCtrl = TextEditingController();
    final correoCtrl = TextEditingController();
    final passCtrl = TextEditingController();
    final confirmPassCtrl = TextEditingController();
    bool obscurePass = true;
    bool obscureConfirm = true;
    String? fotoBase64Capturada;
    List<String>? fotosBurstBase64;
    final scannerResetNotifier = ValueNotifier<String?>(null);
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
                            Icon(Icons.school_rounded, color: AppTheme.agroCyan, size: 24),
                            SizedBox(width: 8),
                            Text(
                              'Registro Estudiantil de Alumno',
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
                    const SizedBox(height: 6),
                    Container(
                      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                      decoration: BoxDecoration(
                        color: AppTheme.agroCyan.withValues(alpha: 0.12),
                        borderRadius: BorderRadius.circular(8),
                        border: Border.all(color: AppTheme.agroCyan.withValues(alpha: 0.3)),
                      ),
                      child: const Row(
                        children: [
                          Icon(Icons.verified_user_outlined, color: AppTheme.agroCyan, size: 16),
                          SizedBox(width: 8),
                          Expanded(
                            child: Text(
                              'Matriculación exclusiva de Alumno para acceso al Laboratorio y Aforo.',
                              style: TextStyle(fontSize: 11, color: Colors.white70),
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 14),

                    // Nombre Completo
                    TextField(
                      controller: nombreCtrl,
                      decoration: const InputDecoration(
                        labelText: 'Nombre Completo del Alumno *',
                        hintText: 'Ej. Juan Manuel Pérez López',
                        prefixIcon: Icon(Icons.person_outline, size: 20),
                      ),
                    ),
                    const SizedBox(height: 10),

                    // Matrícula y Correo
                    Row(
                      children: [
                        Expanded(
                          flex: 5,
                          child: TextField(
                            controller: matriculaCtrl,
                            decoration: const InputDecoration(
                              labelText: 'Matrícula Estudiantil *',
                              hintText: '2026-AGRO-09',
                              prefixIcon: Icon(Icons.badge_outlined, size: 20),
                            ),
                          ),
                        ),
                        const SizedBox(width: 10),
                        Expanded(
                          flex: 6,
                          child: TextField(
                            controller: correoCtrl,
                            keyboardType: TextInputType.emailAddress,
                            decoration: const InputDecoration(
                              labelText: 'Correo Institucional *',
                              hintText: 'alumno@agronomia.mx',
                              prefixIcon: Icon(Icons.email_outlined, size: 20),
                            ),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 10),

                    // Creación y Confirmación de Contraseña
                    Row(
                      children: [
                        Expanded(
                          child: TextField(
                            controller: passCtrl,
                            obscureText: obscurePass,
                            decoration: InputDecoration(
                              labelText: 'Contraseña *',
                              hintText: 'Mín. 6 caracteres',
                              prefixIcon: const Icon(Icons.lock_outline_rounded, size: 20),
                              suffixIcon: IconButton(
                                icon: Icon(
                                  obscurePass ? Icons.visibility_off_rounded : Icons.visibility_rounded,
                                  size: 18,
                                  color: Colors.white54,
                                ),
                                onPressed: () => setModalState(() => obscurePass = !obscurePass),
                              ),
                            ),
                          ),
                        ),
                        const SizedBox(width: 10),
                        Expanded(
                          child: TextField(
                            controller: confirmPassCtrl,
                            obscureText: obscureConfirm,
                            decoration: InputDecoration(
                              labelText: 'Confirmar *',
                              hintText: 'Repetir contraseña',
                              prefixIcon: const Icon(Icons.lock_reset_rounded, size: 20),
                              suffixIcon: IconButton(
                                icon: Icon(
                                  obscureConfirm ? Icons.visibility_off_rounded : Icons.visibility_rounded,
                                  size: 18,
                                  color: Colors.white54,
                                ),
                                onPressed: () => setModalState(() => obscureConfirm = !obscureConfirm),
                              ),
                            ),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 16),

                    // Título del Escáner Biométrico Bancario
                    const Row(
                      children: [
                        Icon(Icons.face_retouching_natural_rounded, color: AppTheme.agroPrimary, size: 18),
                        SizedBox(width: 6),
                        Text(
                          'ESCÁNER Y REGISTRO FACIAL BIOMÉTRICO',
                          style: TextStyle(
                            fontSize: 11,
                            fontWeight: FontWeight.w800,
                            color: AppTheme.agroPrimary,
                            letterSpacing: 0.8,
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 8),

                    // Widget de Escaneo Facial Guiado (3 posiciones × 6 fotos en ráfaga = 18 fotos)
                    BiometricScannerWidget(
                      height: 340,
                      resetNotifier: scannerResetNotifier,
                      onFaceCaptured: (bytes, b64) {
                        setModalState(() {
                          fotoBase64Capturada = b64;
                        });
                      },
                      onBurstCaptured: (_, b64List) {
                        setModalState(() {
                          fotosBurstBase64 = b64List;
                          if (b64List.isNotEmpty) {
                            fotoBase64Capturada = b64List.first;
                          }
                        });
                      },
                      onReset: () {
                        setModalState(() {
                          fotoBase64Capturada = null;
                          fotosBurstBase64 = null;
                        });
                      },
                    ),
                    const SizedBox(height: 18),

                    // Botón Final de Completar Registro
                    SizedBox(
                      width: double.infinity,
                      height: 48,
                      child: ElevatedButton.icon(
                        onPressed: isSaving
                            ? null
                            : () async {
                                final nom = nombreCtrl.text.trim();
                                final mat = matriculaCtrl.text.trim();
                                final cor = correoCtrl.text.trim();
                                final pass = passCtrl.text.trim();
                                final confirmPass = confirmPassCtrl.text.trim();

                                if (nom.isEmpty || mat.isEmpty || cor.isEmpty) {
                                  ScaffoldMessenger.of(context).showSnackBar(
                                    const SnackBar(
                                      content: Text('Por favor completa tu nombre, matrícula y correo.'),
                                      backgroundColor: AppTheme.dangerRed,
                                    ),
                                  );
                                  return;
                                }

                                if (pass.length < 6) {
                                  ScaffoldMessenger.of(context).showSnackBar(
                                    const SnackBar(
                                      content: Text('Crea una contraseña de al menos 6 caracteres.'),
                                      backgroundColor: AppTheme.dangerRed,
                                    ),
                                  );
                                  return;
                                }

                                if (pass != confirmPass) {
                                  ScaffoldMessenger.of(context).showSnackBar(
                                    const SnackBar(
                                      content: Text('Las contraseñas no coinciden.'),
                                      backgroundColor: AppTheme.dangerRed,
                                    ),
                                  );
                                  return;
                                }

                                if (fotoBase64Capturada == null) {
                                  ScaffoldMessenger.of(context).showSnackBar(
                                    const SnackBar(
                                      content: Text('Escanea tu rostro con la cámara antes de continuar.'),
                                      backgroundColor: AppTheme.dangerRed,
                                    ),
                                  );
                                  return;
                                }

                                final nav = Navigator.of(ctx);
                                final scaffold = ScaffoldMessenger.of(context);
                                setModalState(() => isSaving = true);

                                final res = await _api.registrarAlumno(
                                  matricula: mat,
                                  nombreCompleto: nom,
                                  correo: cor,
                                  password: pass,
                                  fotoBase64: fotoBase64Capturada,
                                  fotosBase64: fotosBurstBase64,
                                );

                                if (mounted) {
                                  if (res['success'] == true) {
                                    nav.pop();
                                    _identificadorCtrl.text = mat;
                                    _passwordCtrl.text = pass;
                                    scaffold.showSnackBar(
                                      SnackBar(
                                        content: Text(res['message'] ?? '¡Cuenta de Alumno creada con éxito!'),
                                        backgroundColor: AppTheme.successGreen,
                                        duration: const Duration(seconds: 4),
                                      ),
                                    );
                                    // Intentar auto-login de cortesía con la contraseña recién creada
                                    _ejecutarLogin(mat, pass);
                                  } else {
                                    setModalState(() => isSaving = false);
                                    if (res['requiere_reescaneo'] == true) {
                                      setModalState(() {
                                        fotoBase64Capturada = null;
                                        fotosBurstBase64 = null;
                                      });
                                      scannerResetNotifier.value = res['message']?.toString() ??
                                          'YuNet rechazó el escaneo. Repite el escaneo por favor.';
                                    }
                                    scaffold.showSnackBar(
                                      SnackBar(
                                        content: Text(res['message'] ?? 'Error al registrar la cuenta.'),
                                        backgroundColor: AppTheme.dangerRed,
                                        duration: const Duration(seconds: 4),
                                      ),
                                    );
                                  }
                                }
                              },
                        icon: isSaving
                            ? const SizedBox(
                                width: 18,
                                height: 18,
                                child: CircularProgressIndicator(strokeWidth: 2, color: Colors.black),
                              )
                            : const Icon(Icons.check_circle_rounded, color: Colors.black),
                        label: Text(
                          isSaving ? 'Registrando y vinculando biometría...' : 'REGISTRARME COMO ALUMNO',
                          style: const TextStyle(fontWeight: FontWeight.w800, color: Colors.black, fontSize: 13),
                        ),
                        style: ElevatedButton.styleFrom(
                          backgroundColor: AppTheme.agroCyan,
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
}
