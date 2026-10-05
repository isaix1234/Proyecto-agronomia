import 'package:flutter/material.dart';
import '../models/usuario.dart';
import '../services/api_service.dart';
import '../theme/app_theme.dart';
import '../widgets/glass_card.dart';

/// Pantalla de Gestión de Personal, Directorio y Enrolamiento Biométrico Facial
class UsuariosScreen extends StatefulWidget {
  const UsuariosScreen({super.key});

  @override
  State<UsuariosScreen> createState() => _UsuariosScreenState();
}

class _UsuariosScreenState extends State<UsuariosScreen> {
  final ApiService _api = ApiService();
  List<Usuario> _usuarios = [];
  List<Map<String, dynamic>> _roles = [];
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
    if (mounted) {
      setState(() {
        _usuarios = users;
        _roles = roles;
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
    int rolSeleccionado = _roles.isNotEmpty ? (_roles.first['id'] as int) : 3;
    bool capturarConCamara = true;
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
                left: 20,
                right: 20,
                top: 20,
                bottom: MediaQuery.of(modalCtx).viewInsets.bottom + 20,
              ),
              child: SingleChildScrollView(
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        const Text(
                          'Nuevo Registro Biométrico',
                          style: TextStyle(fontSize: 18, fontWeight: FontWeight.w800, color: Colors.white),
                        ),
                        IconButton(
                          onPressed: () => Navigator.pop(ctx),
                          icon: const Icon(Icons.close, color: Colors.white60),
                        ),
                      ],
                    ),
                    const SizedBox(height: 14),

                    TextField(
                      controller: nombreCtrl,
                      decoration: const InputDecoration(
                        labelText: 'Nombre Completo',
                        hintText: 'Ej. Juan Manuel Pérez',
                        prefixIcon: Icon(Icons.person_outline, size: 20),
                      ),
                    ),
                    const SizedBox(height: 12),

                    TextField(
                      controller: matriculaCtrl,
                      decoration: const InputDecoration(
                        labelText: 'Matrícula / Código',
                        hintText: 'Ej. 2026-AGRO-08',
                        prefixIcon: Icon(Icons.badge_outlined, size: 20),
                      ),
                    ),
                    const SizedBox(height: 12),

                    TextField(
                      controller: correoCtrl,
                      keyboardType: TextInputType.emailAddress,
                      decoration: const InputDecoration(
                        labelText: 'Correo Electrónico',
                        hintText: 'usuario@agronomia.mx',
                        prefixIcon: Icon(Icons.email_outlined, size: 20),
                      ),
                    ),
                    const SizedBox(height: 12),

                    DropdownButtonFormField<int>(
                      initialValue: rolSeleccionado,
                      dropdownColor: AppTheme.surfaceElevated,
                      decoration: const InputDecoration(
                        labelText: 'Rol en Laboratorio',
                        prefixIcon: Icon(Icons.school_outlined, size: 20),
                      ),
                      items: _roles.map((r) {
                        return DropdownMenuItem<int>(
                          value: r['id'] as int,
                          child: Text(r['nombre'].toString()),
                        );
                      }).toList(),
                      onChanged: (val) {
                        if (val != null) setModalState(() => rolSeleccionado = val);
                      },
                    ),
                    const SizedBox(height: 16),

                    // Tarjeta de Enrolamiento Biométrico Tapo
                    Container(
                      padding: const EdgeInsets.all(12),
                      decoration: BoxDecoration(
                        color: AppTheme.agroPrimaryDark.withValues(alpha: 0.25),
                        borderRadius: BorderRadius.circular(12),
                        border: Border.all(color: AppTheme.agroPrimary.withValues(alpha: 0.5)),
                      ),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Row(
                            children: [
                              const Icon(Icons.camera_alt_rounded, color: AppTheme.agroPrimary, size: 20),
                              const SizedBox(width: 8),
                              const Expanded(
                                child: Text(
                                  'Enrolamiento Facial en Vivo',
                                  style: TextStyle(fontSize: 13, fontWeight: FontWeight.w700, color: Colors.white),
                                ),
                              ),
                              Switch(
                                value: capturarConCamara,
                                activeColor: AppTheme.agroPrimary,
                                onChanged: (val) => setModalState(() => capturarConCamara = val),
                              ),
                            ],
                          ),
                          const SizedBox(height: 4),
                          const Text(
                            'Pide al usuario colocarse frente a la Cámara 1 (Acceso). Al confirmar, el sistema extraerá su descriptor biométrico de 128 dimensiones.',
                            style: TextStyle(fontSize: 11, color: Color(0xFFCBD5E1)),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 20),

                    // Botón Guardar
                    SizedBox(
                      width: double.infinity,
                      child: ElevatedButton.icon(
                        onPressed: isSaving
                            ? null
                            : () async {
                                final nom = nombreCtrl.text.trim();
                                final mat = matriculaCtrl.text.trim();
                                final cor = correoCtrl.text.trim();

                                if (nom.isEmpty || mat.isEmpty) {
                                  ScaffoldMessenger.of(context).showSnackBar(
                                    const SnackBar(
                                      content: Text('Nombre y matrícula son obligatorios'),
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
                                  capturarDeCamaraId: capturarConCamara ? 1 : null,
                                );

                                if (mounted) {
                                  nav.pop();
                                  scaffold.showSnackBar(
                                    SnackBar(
                                      content: Text(res['message'] ?? 'Registro procesado'),
                                      backgroundColor:
                                          res['success'] ? AppTheme.successGreen : AppTheme.dangerRed,
                                    ),
                                  );
                                  _cargarDatos();
                                }
                              },
                        icon: isSaving
                            ? const SizedBox(
                                width: 16,
                                height: 16,
                                child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                              )
                            : const Icon(Icons.how_to_reg_rounded),
                        label: Text(isSaving ? 'Capturando biometría...' : 'Registrar y Acreditar'),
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
      _cargarDatos();
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text('Acceso de ${u.nombreCompleto} ${u.activo ? "suspendido" : "reactivado"}'),
            backgroundColor: AppTheme.surfaceElevated,
            duration: const Duration(seconds: 1),
          ),
        );
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.transparent,
      appBar: AppBar(
        title: const Text('Directorio de Personal', style: TextStyle(fontSize: 17, fontWeight: FontWeight.w700)),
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
              ),
            ),
          ),

          // Lista de Usuarios
          Expanded(
            child: _isLoading
                ? const Center(child: CircularProgressIndicator(color: AppTheme.agroPrimary))
                : RefreshIndicator(
                    onRefresh: _cargarDatos,
                    color: AppTheme.agroPrimary,
                    child: _usuariosFiltrados.isEmpty
                        ? const Center(
                            child: Text(
                              'No se encontró personal registrado.',
                              style: TextStyle(color: Color(0xFF94A3B8)),
                            ),
                          )
                        : ListView.builder(
                            padding: const EdgeInsets.fromLTRB(16, 8, 16, 80),
                            itemCount: _usuariosFiltrados.length,
                            itemBuilder: (ctx, idx) {
                              final u = _usuariosFiltrados[idx];
                              return GlassCard(
                                margin: const EdgeInsets.only(bottom: 10),
                                child: Row(
                                  children: [
                                    // Avatar
                                    Container(
                                      width: 48,
                                      height: 48,
                                      decoration: BoxDecoration(
                                        shape: BoxShape.circle,
                                        color: AppTheme.surfaceElevated,
                                        border: Border.all(
                                          color: u.activo ? AppTheme.agroPrimary : Colors.grey,
                                          width: 1.5,
                                        ),
                                      ),
                                      child: ClipOval(
                                        child: u.fotoUrl != null && u.fotoUrl!.isNotEmpty
                                            ? Image.network(
                                                '${_api.baseUrl}${u.fotoUrl}',
                                                fit: BoxFit.cover,
                                                errorBuilder: (context, error, stackTrace) =>
                                                    const Icon(Icons.person, color: Colors.white70),
                                              )
                                            : const Icon(Icons.person, color: Colors.white70),
                                      ),
                                    ),
                                    const SizedBox(width: 12),

                                    // Info
                                    Expanded(
                                      child: Column(
                                        crossAxisAlignment: CrossAxisAlignment.start,
                                        children: [
                                          Text(
                                            u.nombreCompleto,
                                            style: const TextStyle(
                                              fontSize: 14,
                                              fontWeight: FontWeight.w700,
                                              color: Colors.white,
                                            ),
                                          ),
                                          const SizedBox(height: 2),
                                          Text(
                                            '${u.matricula} • ${u.rolNombre}',
                                            style: AppTheme.monoStyle(fontSize: 11, color: const Color(0xFF94A3B8)),
                                          ),
                                          const SizedBox(height: 4),
                                          Row(
                                            children: [
                                              Container(
                                                padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                                                decoration: BoxDecoration(
                                                  color: u.activo
                                                      ? AppTheme.successGreenBg
                                                      : AppTheme.dangerRedBg,
                                                  borderRadius: BorderRadius.circular(4),
                                                ),
                                                child: Text(
                                                  u.activo ? 'ACTIVO' : 'SUSPENDIDO',
                                                  style: TextStyle(
                                                    fontSize: 9,
                                                    fontWeight: FontWeight.w700,
                                                    color: u.activo ? AppTheme.successGreen : AppTheme.dangerRed,
                                                  ),
                                                ),
                                              ),
                                              if (u.tieneBiometria) ...[
                                                const SizedBox(width: 6),
                                                Container(
                                                  padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                                                  decoration: BoxDecoration(
                                                    color: AppTheme.agroPrimaryDark.withValues(alpha: 0.3),
                                                    borderRadius: BorderRadius.circular(4),
                                                  ),
                                                  child: const Row(
                                                    mainAxisSize: MainAxisSize.min,
                                                    children: [
                                                      Icon(Icons.face_retouching_natural_rounded, size: 10, color: AppTheme.agroPrimaryLight),
                                                      SizedBox(width: 3),
                                                      Text(
                                                        'Biometría OK',
                                                        style: TextStyle(fontSize: 9, color: AppTheme.agroPrimaryLight, fontWeight: FontWeight.w600),
                                                      ),
                                                    ],
                                                  ),
                                                ),
                                              ],
                                            ],
                                          ),
                                        ],
                                      ),
                                    ),

                                    // Toggle Switch
                                    IconButton(
                                      icon: Icon(
                                        u.activo ? Icons.block_rounded : Icons.check_circle_outline_rounded,
                                        color: u.activo ? AppTheme.dangerRed.withValues(alpha: 0.7) : AppTheme.successGreen,
                                        size: 20,
                                      ),
                                      tooltip: u.activo ? 'Suspender acceso' : 'Reactivar acceso',
                                      onPressed: () => _toggleAcceso(u),
                                    ),
                                  ],
                                ),
                              );
                            },
                          ),
                  ),
          ),
        ],
      ),
    );
  }
}
