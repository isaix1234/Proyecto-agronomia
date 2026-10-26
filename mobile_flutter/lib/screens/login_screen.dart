import 'package:flutter/material.dart';
import '../models/usuario.dart';
import '../services/api_service.dart';
import '../theme/app_theme.dart';
import '../widgets/glass_card.dart';
import '../main.dart';

/// Pantalla de Inicio de Sesión y Autenticación Institucional para AgroVision E9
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
  final _identificadorCtrl = TextEditingController(text: 'AGRO-2022-0101');
  final _passwordCtrl = TextEditingController(text: 'agro2026');
  bool _obscurePassword = true;
  bool _isLoading = false;
  String? _errorMessage;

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

  void _seleccionarPerfilRapido({
    required String identificador,
    required String password,
    required String rolNombre,
  }) {
    _identificadorCtrl.text = identificador;
    _passwordCtrl.text = password;
    _ejecutarLogin(identificador, password);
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
                hintText: 'http://192.168.0.52:5000',
              ),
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
                      width: 72,
                      height: 72,
                      decoration: BoxDecoration(
                        gradient: const LinearGradient(
                          colors: [AppTheme.agroPrimary, AppTheme.agroAccent],
                          begin: Alignment.topLeft,
                          end: Alignment.bottomRight,
                        ),
                        borderRadius: BorderRadius.circular(20),
                        boxShadow: [
                          BoxShadow(
                            color: AppTheme.agroPrimary.withOpacity(0.35),
                            blurRadius: 20,
                            offset: const Offset(0, 8),
                          ),
                        ],
                      ),
                      child: const Icon(Icons.eco_rounded, color: Colors.white, size: 40),
                    ),
                  ),
                  const SizedBox(height: 20),

                  const Text(
                    'AGROVISION E9',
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
                      ],
                    ),
                  ),
                  const SizedBox(height: 24),

                  // Accesos Rápidos para Evaluación y Demostración por Rol
                  const Text(
                    'ACCESO RÁPIDO PARA EVALUACIÓN POR ROL',
                    textAlign: TextAlign.center,
                    style: TextStyle(
                      fontSize: 11,
                      fontWeight: FontWeight.w700,
                      color: Color(0xFF64748B),
                      letterSpacing: 1.0,
                    ),
                  ),
                  const SizedBox(height: 12),

                  Row(
                    children: [
                      // Perfil Alumno
                      Expanded(
                        child: _buildRoleButton(
                          title: 'Alumno',
                          subtitle: 'Solo Lab. y Credencial',
                          icon: Icons.school_rounded,
                          color: AppTheme.agroCyan,
                          onTap: () => _seleccionarPerfilRapido(
                            identificador: 'AGRO-2022-0101',
                            password: 'agro2026',
                            rolNombre: 'Alumno Agronomía',
                          ),
                        ),
                      ),
                      const SizedBox(width: 10),

                      // Perfil Docente
                      Expanded(
                        child: _buildRoleButton(
                          title: 'Docente',
                          subtitle: 'Acceso Total',
                          icon: Icons.cast_for_education_rounded,
                          color: const Color(0xFFF59E0B),
                          onTap: () => _seleccionarPerfilRapido(
                            identificador: 'DOC-0107',
                            password: 'agro2026',
                            rolNombre: 'Docente Fitopatología',
                          ),
                        ),
                      ),
                      const SizedBox(width: 10),

                      // Perfil Administrador
                      Expanded(
                        child: _buildRoleButton(
                          title: 'Admin',
                          subtitle: 'Acceso Total',
                          icon: Icons.admin_panel_settings_rounded,
                          color: AppTheme.agroPrimary,
                          onTap: () => _seleccionarPerfilRapido(
                            identificador: 'isaix1234@gmail.com',
                            password: 'agro2026',
                            rolNombre: 'Administrador',
                          ),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 24),

                  // Botón de Configuración de Servidor
                  Center(
                    child: TextButton.icon(
                      onPressed: _abrirAjustesServidor,
                      icon: const Icon(Icons.settings_ethernet_rounded, size: 16, color: Colors.white38),
                      label: Text(
                        'Servidor: ${_api.baseUrl}',
                        style: const TextStyle(fontSize: 11, color: Colors.white38),
                      ),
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

  Widget _buildRoleButton({
    required String title,
    required String subtitle,
    required IconData icon,
    required Color color,
    required VoidCallback onTap,
  }) {
    return InkWell(
      onTap: _isLoading ? null : onTap,
      borderRadius: BorderRadius.circular(12),
      child: Container(
        padding: const EdgeInsets.symmetric(vertical: 12, horizontal: 8),
        decoration: BoxDecoration(
          color: color.withOpacity(0.08),
          borderRadius: BorderRadius.circular(12),
          border: Border.all(color: color.withOpacity(0.35)),
        ),
        child: Column(
          children: [
            Icon(icon, color: color, size: 22),
            const SizedBox(height: 6),
            Text(
              title,
              style: TextStyle(
                fontSize: 12,
                fontWeight: FontWeight.w700,
                color: color,
              ),
            ),
            const SizedBox(height: 2),
            Text(
              subtitle,
              textAlign: TextAlign.center,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: const TextStyle(
                fontSize: 9,
                color: Colors.white54,
              ),
            ),
          ],
        ),
      ),
    );
  }
}
