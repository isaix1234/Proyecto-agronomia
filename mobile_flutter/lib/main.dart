import 'package:flutter/material.dart';
import 'models/usuario.dart';
import 'screens/login_screen.dart';
import 'screens/dashboard_screen.dart';
import 'screens/camaras_screen.dart';
import 'screens/insumos_screen.dart';
import 'screens/alertas_screen.dart';
import 'screens/credencial_screen.dart';
import 'screens/configuracion_screen.dart';
import 'screens/usuarios_screen.dart';
import 'services/api_service.dart';
import 'theme/app_theme.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const AgroVisionApp());
}

class AgroVisionApp extends StatelessWidget {
  const AgroVisionApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'AgroVision',
      debugShowCheckedModeBanner: false,
      theme: AppTheme.darkTheme,
      home: const LoginScreen(),
    );
  }
}

class _TabItem {
  final Widget screen;
  final String titulo;
  final NavigationDestination destination;

  const _TabItem({
    required this.screen,
    required this.titulo,
    required this.destination,
  });
}

class MainNavigationShell extends StatefulWidget {
  final Usuario usuario;

  const MainNavigationShell({super.key, required this.usuario});

  @override
  State<MainNavigationShell> createState() => _MainNavigationShellState();
}

class _MainNavigationShellState extends State<MainNavigationShell> {
  int _currentIndex = 0;

  void _onNavigate(int index) {
    setState(() => _currentIndex = index);
  }

  void _confirmarCerrarSesion() {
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
            Icon(Icons.logout_rounded, color: AppTheme.dangerRed, size: 22),
            SizedBox(width: 10),
            Text('Cerrar Sesión', style: TextStyle(color: Colors.white, fontSize: 16)),
          ],
        ),
        content: Text(
          '¿Desea salir de la cuenta de ${widget.usuario.nombreCompleto} (${widget.usuario.rolEtiqueta})?',
          style: const TextStyle(color: Color(0xFF94A3B8), fontSize: 13),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx),
            child: const Text('Cancelar', style: TextStyle(color: Colors.white60)),
          ),
          ElevatedButton(
            style: ElevatedButton.styleFrom(backgroundColor: AppTheme.dangerRed),
            onPressed: () {
              ApiService().cerrarSesion();
              Navigator.pop(ctx);
              Navigator.pushAndRemoveUntil(
                context,
                MaterialPageRoute(builder: (_) => const LoginScreen()),
                (route) => false,
              );
            },
            child: const Text('Cerrar Sesión', style: TextStyle(color: Colors.white, fontWeight: FontWeight.bold)),
          ),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final bool esAlumno = widget.usuario.esAlumno;
    final bool esDocente = widget.usuario.esDocente;
    final bool esLaboratorista = widget.usuario.esLaboratorista;
    final bool esAdmin = widget.usuario.esAdmin;

    // Configuración estricta de pestañas según control de acceso basado en roles (RBAC)
    final List<_TabItem> tabs = [];

    if (esAlumno) {
      // ROL ALUMNO: Acceso exclusivo a Aforo Dinámico y Credencial QR de Entrada
      tabs.addAll([
        _TabItem(
          screen: DashboardScreen(onNavigate: _onNavigate, esAlumno: true),
          titulo: 'Aforo del Laboratorio',
          destination: const NavigationDestination(
            icon: Icon(Icons.dashboard_outlined),
            selectedIcon: Icon(Icons.dashboard_rounded, color: AppTheme.agroCyan),
            label: 'Aforo',
          ),
        ),
        _TabItem(
          screen: CredencialScreen(usuarioInicial: widget.usuario, modoSoloLectura: true),
          titulo: 'Credencial Digital',
          destination: const NavigationDestination(
            icon: Icon(Icons.badge_outlined),
            selectedIcon: Icon(Icons.badge_rounded, color: AppTheme.agroCyan),
            label: 'Mi Carnet',
          ),
        ),
      ]);
    } else if (esDocente) {
      // ROL DOCENTE: Centro de Mando, Streaming de Cámaras, Alertas perimetrales y Credencial
      tabs.addAll([
        _TabItem(
          screen: DashboardScreen(onNavigate: _onNavigate, esAlumno: false),
          titulo: 'Centro de Mando',
          destination: const NavigationDestination(
            icon: Icon(Icons.dashboard_outlined),
            selectedIcon: Icon(Icons.dashboard_rounded, color: AppTheme.agroPrimary),
            label: 'Mando',
          ),
        ),
        _TabItem(
          screen: const CamarasScreen(),
          titulo: 'Cámaras y PTZ',
          destination: const NavigationDestination(
            icon: Icon(Icons.videocam_outlined),
            selectedIcon: Icon(Icons.videocam_rounded, color: AppTheme.agroPrimary),
            label: 'Cámaras',
          ),
        ),
        _TabItem(
          screen: const AlertasScreen(),
          titulo: 'Alertas de Bioseguridad',
          destination: const NavigationDestination(
            icon: Icon(Icons.shield_outlined),
            selectedIcon: Icon(Icons.shield_rounded, color: AppTheme.agroPrimary),
            label: 'Alertas',
          ),
        ),
        _TabItem(
          screen: CredencialScreen(usuarioInicial: widget.usuario, modoSoloLectura: false),
          titulo: 'Credencial Digital',
          destination: const NavigationDestination(
            icon: Icon(Icons.badge_outlined),
            selectedIcon: Icon(Icons.badge_rounded, color: AppTheme.agroPrimary),
            label: 'Credencial',
          ),
        ),
      ]);
    } else if (esLaboratorista) {
      // ROL LABORATORISTA: Mando, Inventario y Lotes ISO 17025, Supervisión de Mesas y Credencial
      tabs.addAll([
        _TabItem(
          screen: DashboardScreen(onNavigate: _onNavigate, esAlumno: false),
          titulo: 'Centro de Mando',
          destination: const NavigationDestination(
            icon: Icon(Icons.dashboard_outlined),
            selectedIcon: Icon(Icons.dashboard_rounded, color: AppTheme.agroPrimary),
            label: 'Mando',
          ),
        ),
        _TabItem(
          screen: const InsumosScreen(),
          titulo: 'Inventario y Lotes ISO 17025',
          destination: const NavigationDestination(
            icon: Icon(Icons.inventory_2_outlined),
            selectedIcon: Icon(Icons.inventory_2_rounded, color: AppTheme.agroPrimary),
            label: 'Insumos',
          ),
        ),
        _TabItem(
          screen: const CamarasScreen(),
          titulo: 'Supervisión de Mesas',
          destination: const NavigationDestination(
            icon: Icon(Icons.videocam_outlined),
            selectedIcon: Icon(Icons.videocam_rounded, color: AppTheme.agroPrimary),
            label: 'Cámaras',
          ),
        ),
        _TabItem(
          screen: CredencialScreen(usuarioInicial: widget.usuario, modoSoloLectura: false),
          titulo: 'Credencial Digital',
          destination: const NavigationDestination(
            icon: Icon(Icons.badge_outlined),
            selectedIcon: Icon(Icons.badge_rounded, color: AppTheme.agroPrimary),
            label: 'Credencial',
          ),
        ),
      ]);
    } else {
      // ROL ADMINISTRADOR: Acceso irrestricto a todas las herramientas
      tabs.addAll([
        _TabItem(
          screen: DashboardScreen(onNavigate: _onNavigate, esAlumno: false),
          titulo: 'Centro de Mando',
          destination: const NavigationDestination(
            icon: Icon(Icons.dashboard_outlined),
            selectedIcon: Icon(Icons.dashboard_rounded, color: AppTheme.agroPrimary),
            label: 'Mando',
          ),
        ),
        _TabItem(
          screen: const CamarasScreen(),
          titulo: 'Cámaras y PTZ',
          destination: const NavigationDestination(
            icon: Icon(Icons.videocam_outlined),
            selectedIcon: Icon(Icons.videocam_rounded, color: AppTheme.agroPrimary),
            label: 'Cámaras',
          ),
        ),
        _TabItem(
          screen: const InsumosScreen(),
          titulo: 'Inventario y Lotes',
          destination: const NavigationDestination(
            icon: Icon(Icons.inventory_2_outlined),
            selectedIcon: Icon(Icons.inventory_2_rounded, color: AppTheme.agroPrimary),
            label: 'Insumos',
          ),
        ),
        _TabItem(
          screen: const AlertasScreen(),
          titulo: 'Alertas de Bioseguridad',
          destination: const NavigationDestination(
            icon: Icon(Icons.shield_outlined),
            selectedIcon: Icon(Icons.shield_rounded, color: AppTheme.agroPrimary),
            label: 'Alertas',
          ),
        ),
        _TabItem(
          screen: CredencialScreen(usuarioInicial: widget.usuario, modoSoloLectura: false),
          titulo: 'Credencial Digital',
          destination: const NavigationDestination(
            icon: Icon(Icons.badge_outlined),
            selectedIcon: Icon(Icons.badge_rounded, color: AppTheme.agroPrimary),
            label: 'Credencial',
          ),
        ),
      ]);
    }

    final activeIndex = _currentIndex.clamp(0, tabs.length - 1);

    return Scaffold(
      appBar: AppBar(
        title: Row(
          children: [
            Container(
              width: 34,
              height: 34,
              decoration: BoxDecoration(
                color: Colors.white,
                borderRadius: BorderRadius.circular(10),
                border: Border.all(
                  color: (esAlumno
                          ? AppTheme.agroCyan
                          : (esDocente
                              ? const Color(0xFFF59E0B)
                              : (esAdmin ? AppTheme.agroPrimary : const Color(0xFF10B981))))
                      .withOpacity(0.6),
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
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(
                    tabs[activeIndex].titulo,
                    style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
                    overflow: TextOverflow.ellipsis,
                  ),
                  Text(
                    '${widget.usuario.nombreCompleto} • ${widget.usuario.rolEtiqueta}',
                    style: const TextStyle(fontSize: 10, color: Color(0xFF94A3B8)),
                    overflow: TextOverflow.ellipsis,
                  ),
                ],
              ),
            ),
          ],
        ),
        actions: [
          // Badge del Rol Activo
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
            decoration: BoxDecoration(
              color: esAlumno
                  ? AppTheme.agroCyan.withOpacity(0.18)
                  : (esDocente
                      ? const Color(0xFFF59E0B).withOpacity(0.18)
                      : AppTheme.agroPrimaryDark.withOpacity(0.35)),
              borderRadius: BorderRadius.circular(8),
              border: Border.all(
                color: esAlumno
                    ? AppTheme.agroCyan.withOpacity(0.5)
                    : (esDocente
                        ? const Color(0xFFF59E0B).withOpacity(0.5)
                        : AppTheme.agroPrimary.withOpacity(0.5)),
              ),
            ),
            child: Row(
              children: [
                Container(
                  width: 6,
                  height: 6,
                  decoration: BoxDecoration(
                    color: esAlumno
                        ? AppTheme.agroCyan
                        : (esDocente ? const Color(0xFFF59E0B) : AppTheme.agroPrimary),
                    shape: BoxShape.circle,
                  ),
                ),
                const SizedBox(width: 6),
                Text(
                  widget.usuario.rolEtiqueta.toUpperCase(),
                  style: AppTheme.monoStyle(
                    fontSize: 10,
                    fontWeight: FontWeight.w700,
                    color: esAlumno
                        ? AppTheme.agroCyan
                        : (esDocente ? const Color(0xFFFBBF24) : AppTheme.agroPrimaryLight),
                  ),
                ),
              ],
            ),
          ),

          // Botón Registro y Biometría Facial (Admin y Docente)
          if (!esAlumno)
            IconButton(
              icon: const Icon(Icons.face_retouching_natural_rounded, color: AppTheme.agroPrimary, size: 22),
              tooltip: 'Directorio y Registro Biométrico',
              onPressed: () {
                Navigator.push(
                  context,
                  MaterialPageRoute(builder: (_) => const UsuariosScreen()),
                );
              },
            ),

          // Botón Configuración y Diagnóstico (Solo personal autorizado, no alumnos)
          if (!esAlumno)
            IconButton(
              icon: const Icon(Icons.settings_outlined, color: Colors.white70, size: 20),
              tooltip: 'Configuración y Diagnóstico',
              onPressed: () {
                Navigator.push(
                  context,
                  MaterialPageRoute(builder: (_) => const ConfiguracionScreen()),
                );
              },
            ),

          // Botón Cerrar Sesión
          IconButton(
            icon: const Icon(Icons.logout_rounded, color: Colors.white60, size: 20),
            tooltip: 'Cerrar Sesión',
            onPressed: _confirmarCerrarSesion,
          ),
          const SizedBox(width: 6),
        ],
      ),
      body: IndexedStack(
        index: activeIndex,
        children: tabs.map((t) => t.screen).toList(),
      ),
      bottomNavigationBar: Container(
        decoration: BoxDecoration(
          color: const Color(0xEE080C14),
          border: const Border(top: BorderSide(color: AppTheme.borderSubtle)),
          boxShadow: [
            BoxShadow(
              color: Colors.black.withOpacity(0.5),
              blurRadius: 16,
              offset: const Offset(0, -4),
            ),
          ],
        ),
        child: NavigationBar(
          selectedIndex: activeIndex,
          onDestinationSelected: (idx) => setState(() => _currentIndex = idx),
          backgroundColor: Colors.transparent,
          indicatorColor: (esAlumno ? AppTheme.agroCyan : AppTheme.agroPrimary).withOpacity(0.2),
          destinations: tabs.map((t) => t.destination).toList(),
        ),
      ),
    );
  }
}
