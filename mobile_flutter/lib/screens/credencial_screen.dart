import 'package:flutter/material.dart';
import '../models/usuario.dart';
import '../services/api_service.dart';
import '../theme/app_theme.dart';
import '../widgets/glass_card.dart';
import 'usuarios_screen.dart';

/// Credencial Digital del Alumno / Laboratorista con código fiduciario ArUco y validación de bioseguridad (HU1)
class CredencialScreen extends StatefulWidget {
  final Usuario? usuarioInicial;
  final bool modoSoloLectura;

  const CredencialScreen({
    super.key,
    this.usuarioInicial,
    this.modoSoloLectura = false,
  });

  @override
  State<CredencialScreen> createState() => _CredencialScreenState();
}

class _CredencialScreenState extends State<CredencialScreen> {
  final ApiService _api = ApiService();
  List<Usuario> _usuariosDisponibles = [];
  late Usuario _usuarioActual;

  @override
  void initState() {
    super.initState();
    _usuarioActual = widget.usuarioInicial ??
        Usuario(
          id: 2,
          matricula: 'E9-RUSSELL-2026',
          nombreCompleto: 'Russell Méndez Lugo',
          correo: 'russell@it-tizimin.edu.mx',
          idRol: 1,
          rolNombre: 'Lead Developer / Alumno Agronomía',
          activo: true,
          tieneBiometria: true,
        );
    if (!widget.modoSoloLectura) {
      _cargarUsuariosBackend();
    }
  }

  Future<void> _cargarUsuariosBackend() async {
    final lista = await _api.fetchUsuarios();
    if (mounted) {
      setState(() {
        _usuariosDisponibles = lista;
        // Si el titular actual está en la lista obtenida, sincronizar
        final match = lista.where((u) => u.matricula == _usuarioActual.matricula).firstOrNull;
        if (match != null) {
          _usuarioActual = match;
        }
      });
    }
  }

  void _mostrarSelectorUsuario() {
    showModalBottomSheet(
      context: context,
      backgroundColor: AppTheme.surfaceDark,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
      ),
      builder: (ctx) {
        return Container(
          padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 16),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  const Text(
                    'Cambiar Credencial Activa (HU1)',
                    style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold, color: Colors.white),
                  ),
                  IconButton(
                    icon: const Icon(Icons.close, color: Colors.white60),
                    onPressed: () => Navigator.pop(ctx),
                  ),
                ],
              ),
              const SizedBox(height: 6),
              const Text(
                'Selecciona un usuario registrado o valida credenciales institucionales:',
                style: TextStyle(fontSize: 12, color: Color(0xFF94A3B8)),
              ),
              const SizedBox(height: 14),
              Flexible(
                child: ListView.separated(
                  shrinkWrap: true,
                  itemCount: _usuariosDisponibles.length,
                  separatorBuilder: (_, __) => const Divider(color: Colors.white10),
                  itemBuilder: (context, idx) {
                    final u = _usuariosDisponibles[idx];
                    final isCurrent = u.id == _usuarioActual.id;
                    return ListTile(
                      contentPadding: EdgeInsets.zero,
                      leading: CircleAvatar(
                        backgroundColor: isCurrent ? AppTheme.agroPrimary : AppTheme.surfaceElevated,
                        child: Text(
                          u.nombreCompleto.isNotEmpty ? u.nombreCompleto[0] : 'U',
                          style: const TextStyle(color: Colors.white, fontWeight: FontWeight.bold),
                        ),
                      ),
                      title: Text(
                        u.nombreCompleto,
                        style: TextStyle(
                          fontSize: 14,
                          fontWeight: isCurrent ? FontWeight.w700 : FontWeight.w500,
                          color: isCurrent ? AppTheme.agroPrimary : Colors.white,
                        ),
                      ),
                      subtitle: Text(
                        '${u.matricula} • ${u.rolNombre}',
                        style: const TextStyle(fontSize: 11, color: Color(0xFF94A3B8)),
                      ),
                      trailing: isCurrent
                          ? const Icon(Icons.check_circle_rounded, color: AppTheme.agroPrimary, size: 20)
                          : const Icon(Icons.chevron_right_rounded, color: Colors.white30, size: 20),
                      onTap: () {
                        setState(() => _usuarioActual = u);
                        Navigator.pop(ctx);
                        ScaffoldMessenger.of(context).showSnackBar(
                          SnackBar(
                            content: Text('Credencial activa: ${u.nombreCompleto}'),
                            backgroundColor: AppTheme.agroPrimaryDark,
                          ),
                        );
                      },
                    );
                  },
                ),
              ),
              const SizedBox(height: 12),
            ],
          ),
        );
      },
    );
  }

  void _mostrarDialogoServidor() {
    final ipCtrl = TextEditingController(text: _api.baseUrl);
    showDialog(
      context: context,
      builder: (ctx) {
        return AlertDialog(
          backgroundColor: AppTheme.surfaceDark,
          title: const Text('Configurar Servidor Flask', style: TextStyle(fontSize: 16)),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const Text(
                'Ingresa la IP local de la computadora donde corre app.py (ej. http://192.168.1.100:5000):',
                style: TextStyle(fontSize: 12, color: Color(0xFFCBD5E1)),
              ),
              const SizedBox(height: 12),
              TextField(
                controller: ipCtrl,
                decoration: const InputDecoration(
                  labelText: 'URL Base del Backend',
                  hintText: 'http://192.168.x.x:5000',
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
              onPressed: () {
                _api.setBaseUrl(ipCtrl.text);
                Navigator.pop(ctx);
                _cargarUsuariosBackend();
                ScaffoldMessenger.of(context).showSnackBar(
                  SnackBar(
                    content: Text('Servidor actualizado a: ${_api.baseUrl}'),
                    backgroundColor: AppTheme.agroPrimaryDark,
                  ),
                );
              },
              style: ElevatedButton.styleFrom(
                backgroundColor: AppTheme.agroPrimary,
                foregroundColor: Colors.white,
              ),
              child: const Text('Guardar'),
            ),
          ],
        );
      },
    );
  }

  void _mostrarZoomFiduciario() {
    showDialog(
      context: context,
      builder: (ctx) {
        return Dialog(
          backgroundColor: Colors.black.withOpacity(0.9),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
          child: Padding(
            padding: const EdgeInsets.all(24),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                const Text(
                  'CÓDIGO FIDUCIARIO ARUCO (HU1)',
                  style: TextStyle(
                    fontSize: 14,
                    fontWeight: FontWeight.bold,
                    letterSpacing: 1.0,
                    color: Colors.white,
                  ),
                ),
                const SizedBox(height: 8),
                Text(
                  'Marcador ID: ${_usuarioActual.id} • Matrícula: ${_usuarioActual.matricula}',
                  style: AppTheme.monoStyle(fontSize: 11, color: AppTheme.agroCyan),
                ),
                const SizedBox(height: 20),
                Container(
                  width: 220,
                  height: 220,
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: Colors.white,
                    borderRadius: BorderRadius.circular(12),
                    border: Border.all(color: AppTheme.agroPrimary, width: 3),
                  ),
                  child: Image.network(
                    '${_api.baseUrl}/api/aruco/marker/${_usuarioActual.id}.png',
                    fit: BoxFit.contain,
                    errorBuilder: (_, __, ___) => _buildArucoFallbackMatrix(_usuarioActual.id, size: 190),
                  ),
                ),
                const SizedBox(height: 16),
                const Text(
                  'Apunta este marcador a la cámara Tapo C200 o escáner perimetral de acceso.',
                  textAlign: TextAlign.center,
                  style: TextStyle(fontSize: 11, color: Color(0xFF94A3B8)),
                ),
                const SizedBox(height: 16),
                ElevatedButton(
                  onPressed: () => Navigator.pop(ctx),
                  style: ElevatedButton.styleFrom(
                    backgroundColor: AppTheme.agroPrimary,
                    foregroundColor: Colors.white,
                  ),
                  child: const Text('Cerrar'),
                ),
              ],
            ),
          ),
        );
      },
    );
  }

  Widget _buildArucoFallbackMatrix(int id, {double size = 90}) {
    // Generador procedural de visualización de marcador ArUco 4x4
    final bitPattern = [
      (id & 1) != 0, ((id >> 1) & 1) != 0, ((id >> 2) & 1) != 0, true,
      false, ((id >> 3) & 1) != 0, true, ((id >> 4) & 1) != 0,
      true, false, ((id >> 5) & 1) != 0, false,
      ((id >> 2) & 1) != 0, true, false, true,
    ];

    return Container(
      width: size,
      height: size,
      color: Colors.black,
      padding: EdgeInsets.all(size * 0.12),
      child: GridView.builder(
        physics: const NeverScrollableScrollPhysics(),
        gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
          crossAxisCount: 4,
          mainAxisSpacing: 2,
          crossAxisSpacing: 2,
        ),
        itemCount: 16,
        itemBuilder: (_, i) {
          final isBlack = bitPattern[i % bitPattern.length];
          return Container(
            color: isBlack ? Colors.black : Colors.white,
          );
        },
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final bool esAcreditado = _usuarioActual.activo && _usuarioActual.tieneBiometria;

    return SingleChildScrollView(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
      child: Column(
        children: [
          // =================================================================
          // Tarjeta de Credencial Digital Holográfica (HU1)
          // =================================================================
          GlassCard(
            glowing: true,
            glowColor: esAcreditado ? AppTheme.agroPrimary : AppTheme.zonaRoja,
            backgroundColor: const Color(0xDD0F172A),
            borderColor: (esAcreditado ? AppTheme.agroPrimary : AppTheme.zonaRoja).withOpacity(0.5),
            padding: const EdgeInsets.all(20),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                // Cabecera institucional
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    Row(
                      children: [
                        Container(
                          width: 38,
                          height: 38,
                          decoration: BoxDecoration(
                            color: Colors.white,
                            borderRadius: BorderRadius.circular(10),
                            border: Border.all(
                              color: AppTheme.agroPrimary.withOpacity(0.45),
                              width: 1.5,
                            ),
                          ),
                          child: ClipRRect(
                            borderRadius: BorderRadius.circular(8.5),
                            child: Padding(
                              padding: const EdgeInsets.all(2),
                              child: Image.asset(
                                'assets/images/logo_agrovision.png',
                                fit: BoxFit.contain,
                              ),
                            ),
                          ),
                        ),
                        const SizedBox(width: 10),
                        const Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              'AGROVISION',
                              style: TextStyle(
                                fontSize: 13,
                                fontWeight: FontWeight.w800,
                                letterSpacing: 0.8,
                                color: Colors.white,
                              ),
                            ),
                            Text(
                              'Laboratorio de Agronomía',
                              style: TextStyle(fontSize: 10, color: Color(0xFF94A3B8)),
                            ),
                          ],
                        ),
                      ],
                    ),
                    Container(
                      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                      decoration: BoxDecoration(
                        color: (esAcreditado ? AppTheme.agroPrimary : AppTheme.zonaRoja).withOpacity(0.15),
                        borderRadius: BorderRadius.circular(20),
                        border: Border.all(
                          color: esAcreditado ? AppTheme.agroPrimary : AppTheme.zonaRoja,
                        ),
                      ),
                      child: Text(
                        esAcreditado ? 'ACREDITADO' : 'NO ACREDITADO',
                        style: TextStyle(
                          fontSize: 9,
                          fontWeight: FontWeight.w700,
                          color: esAcreditado ? AppTheme.agroPrimary : AppTheme.zonaRoja,
                        ),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 24),

                // Foto y Datos del Titular
                Row(
                  children: [
                    Container(
                      width: 76,
                      height: 76,
                      decoration: BoxDecoration(
                        shape: BoxShape.circle,
                        border: Border.all(
                          color: esAcreditado ? AppTheme.agroPrimary : AppTheme.zonaRoja,
                          width: 2.5,
                        ),
                        color: AppTheme.surfaceElevated,
                      ),
                      child: ClipOval(
                        child: _usuarioActual.fotoUrl != null && _usuarioActual.fotoUrl!.isNotEmpty
                            ? Image.network(
                                _usuarioActual.fotoUrl!,
                                fit: BoxFit.cover,
                                errorBuilder: (_, __, ___) => const Icon(Icons.person_rounded, size: 50, color: Colors.white70),
                              )
                            : const Icon(Icons.person_rounded, size: 50, color: Colors.white70),
                      ),
                    ),
                    const SizedBox(width: 16),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            _usuarioActual.nombreCompleto,
                            style: const TextStyle(
                              fontSize: 17,
                              fontWeight: FontWeight.w800,
                              color: Colors.white,
                            ),
                          ),
                          const SizedBox(height: 2),
                          Text(
                            'MATRÍCULA: ${_usuarioActual.matricula}',
                            style: AppTheme.monoStyle(fontSize: 11, color: AppTheme.agroCyan),
                          ),
                          const SizedBox(height: 4),
                          Container(
                            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                            decoration: BoxDecoration(
                              color: AppTheme.surfaceElevated,
                              borderRadius: BorderRadius.circular(6),
                            ),
                            child: Text(
                              _usuarioActual.rolNombre,
                              style: const TextStyle(fontSize: 11, color: Color(0xFFCBD5E1)),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 20),

                // Zonas Autorizadas
                const Text(
                  'ACREDITACIÓN DE ACCESO POR ZONA (BIOSEGURIDAD):',
                  style: TextStyle(fontSize: 10, fontWeight: FontWeight.w700, color: Color(0xFF64748B)),
                ),
                const SizedBox(height: 8),
                Row(
                  children: [
                    _buildZonePill('Verde (Teoría)', AppTheme.zonaVerde, true),
                    const SizedBox(width: 6),
                    _buildZonePill(
                      'Amarilla (Suelos)',
                      AppTheme.zonaAmarilla,
                      _usuarioActual.idRol != 3, // Solo Alumnos básicos no tienen suelos
                    ),
                    const SizedBox(width: 6),
                    _buildZonePill(
                      'Roja (Microbiología)',
                      AppTheme.zonaRoja,
                      _usuarioActual.idRol == 1 || _usuarioActual.idRol == 4, // Admins y laboratoristas
                    ),
                  ],
                ),
                const SizedBox(height: 20),

                // Visualización de Marcador ArUco / Código Fiduciario (HU1)
                GestureDetector(
                  onTap: _mostrarZoomFiduciario,
                  child: Container(
                    padding: const EdgeInsets.symmetric(vertical: 12, horizontal: 14),
                    decoration: BoxDecoration(
                      color: Colors.black.withOpacity(0.4),
                      borderRadius: BorderRadius.circular(10),
                      border: Border.all(color: AppTheme.borderSubtle),
                    ),
                    child: Row(
                      children: [
                        Container(
                          width: 48,
                          height: 48,
                          decoration: BoxDecoration(
                            color: Colors.white,
                            borderRadius: BorderRadius.circular(6),
                            border: Border.all(color: AppTheme.agroPrimary),
                          ),
                          child: ClipRRect(
                            borderRadius: BorderRadius.circular(4),
                            child: Image.network(
                              '${_api.baseUrl}/api/aruco/marker/${_usuarioActual.id}.png',
                              fit: BoxFit.contain,
                              errorBuilder: (_, __, ___) => _buildArucoFallbackMatrix(_usuarioActual.id, size: 40),
                            ),
                          ),
                        ),
                        const SizedBox(width: 14),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                'CÓDIGO FIDUCIARIO ARUCO #${_usuarioActual.id}',
                                style: AppTheme.monoStyle(fontSize: 11, color: Colors.white, fontWeight: FontWeight.w700),
                              ),
                              const SizedBox(height: 2),
                              Text(
                                esAcreditado
                                    ? 'Biometría facial activa • Toca para ampliar'
                                    : 'Sin vector facial • Requiere enrolamiento',
                                style: TextStyle(
                                  fontSize: 10,
                                  color: esAcreditado ? AppTheme.agroPrimary : AppTheme.zonaRoja,
                                ),
                              ),
                            ],
                          ),
                        ),
                        const Icon(Icons.fullscreen_rounded, color: Colors.white60, size: 22),
                      ],
                    ),
                  ),
                ),
              ],
            ),
          ),
          if (!widget.modoSoloLectura) ...[
            const SizedBox(height: 16),
            // Botón Cambiar Titular / Login Rápido (HU1)
            GlassCard(
              onTap: _mostrarSelectorUsuario,
              child: Row(
                children: [
                  Container(
                    padding: const EdgeInsets.all(10),
                    decoration: BoxDecoration(
                      color: AppTheme.agroCyan.withOpacity(0.15),
                      borderRadius: BorderRadius.circular(10),
                    ),
                    child: const Icon(Icons.badge_rounded, color: AppTheme.agroCyan, size: 22),
                  ),
                  const SizedBox(width: 14),
                  const Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          'Seleccionar Titular / Credencial Activa',
                          style: TextStyle(fontSize: 14, fontWeight: FontWeight.w700, color: Colors.white),
                        ),
                        SizedBox(height: 2),
                        Text(
                          'Cambia entre alumnos, docentes y laboratoristas autorizados',
                          style: TextStyle(fontSize: 11, color: Color(0xFF94A3B8)),
                        ),
                      ],
                    ),
                  ),
                  const Icon(Icons.swap_horiz_rounded, size: 20, color: Colors.white60),
                ],
              ),
            ),
            const SizedBox(height: 12),

            // Acceso a Gestión de Personal y Enrolamiento
            GlassCard(
              onTap: () {
                Navigator.push(
                  context,
                  MaterialPageRoute(builder: (_) => const UsuariosScreen()),
                );
              },
              child: Row(
                children: [
                  Container(
                    padding: const EdgeInsets.all(10),
                    decoration: BoxDecoration(
                      color: AppTheme.agroPrimary.withOpacity(0.15),
                      borderRadius: BorderRadius.circular(10),
                    ),
                    child: const Icon(Icons.people_alt_rounded, color: AppTheme.agroPrimary, size: 22),
                  ),
                  const SizedBox(width: 14),
                  const Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          'Directorio y Registro de Personal',
                          style: TextStyle(fontSize: 14, fontWeight: FontWeight.w700, color: Colors.white),
                        ),
                        SizedBox(height: 2),
                        Text(
                          'Alta de nuevos usuarios y enrolamiento con Cámara 1',
                          style: TextStyle(fontSize: 11, color: Color(0xFF94A3B8)),
                        ),
                      ],
                    ),
                  ),
                  const Icon(Icons.chevron_right_rounded, size: 20, color: Colors.white60),
                ],
              ),
            ),
          ],
          const SizedBox(height: 12),

          // Configuración de Servidor
          GlassCard(
            onTap: _mostrarDialogoServidor,
            child: Row(
              children: [
                Container(
                  padding: const EdgeInsets.all(10),
                  decoration: BoxDecoration(
                    color: AppTheme.agroPrimary.withOpacity(0.15),
                    borderRadius: BorderRadius.circular(10),
                  ),
                  child: const Icon(Icons.router_rounded, color: AppTheme.agroPrimary, size: 22),
                ),
                const SizedBox(width: 14),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text(
                        'Conexión con el Laboratorio',
                        style: TextStyle(fontSize: 14, fontWeight: FontWeight.w700, color: Colors.white),
                      ),
                      const SizedBox(height: 2),
                      Text(
                        _api.baseUrl,
                        style: AppTheme.monoStyle(fontSize: 11, color: const Color(0xFF94A3B8)),
                      ),
                    ],
                  ),
                ),
                const Icon(Icons.edit_rounded, size: 18, color: Colors.white60),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildZonePill(String name, Color color, bool authorized) {
    final finalColor = authorized ? color : Colors.white24;
    return Expanded(
      child: Container(
        padding: const EdgeInsets.symmetric(vertical: 6, horizontal: 4),
        decoration: BoxDecoration(
          color: finalColor.withOpacity(0.15),
          borderRadius: BorderRadius.circular(6),
          border: Border.all(color: finalColor.withOpacity(0.5)),
        ),
        child: Column(
          children: [
            Container(
              width: 6,
              height: 6,
              decoration: BoxDecoration(
                color: finalColor,
                shape: BoxShape.circle,
              ),
            ),
            const SizedBox(height: 4),
            Text(
              name,
              textAlign: TextAlign.center,
              style: TextStyle(
                fontSize: 9,
                fontWeight: FontWeight.w600,
                color: authorized ? Colors.white : Colors.white38,
              ),
            ),
          ],
        ),
      ),
    );
  }
}
