import 'package:flutter/material.dart';
import 'models/usuario.dart';
import 'screens/login_screen.dart';
import 'screens/dashboard_screen.dart';
import 'screens/camaras_screen.dart';
import 'screens/insumos_screen.dart';
import 'screens/alertas_screen.dart';
import 'screens/credencial_screen.dart';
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
      title: 'AgroVision E9',
      debugShowCheckedModeBanner: false,
      theme: AppTheme.darkTheme,
      home: const LoginScreen(),
    );
  }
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
    final maxIndex = widget.usuario.esAlumno ? 1 : 4;
    final target = index.clamp(0, maxIndex);
    setState(() => _currentIndex = target);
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
    final esAlumno = widget.usuario.esAlumno;

    // Vistas según rol institucional:
    // Alumno: Solo Laboratorio (Mando) y su Acceso (Credencial)
    // Docente / Admin: Acceso irrestricto (5 pestañas)
    final List<Widget> screens = esAlumno
        ? [
            DashboardScreen(onNavigate: _onNavigate, esAlumno: true),
            CredencialScreen(usuarioInicial: widget.usuario, modoSoloLectura: true),
          ]
        : [
            DashboardScreen(onNavigate: _onNavigate, esAlumno: false),
            const CamarasScreen(),
            const InsumosScreen(),
            const AlertasScreen(),
            CredencialScreen(usuarioInicial: widget.usuario, modoSoloLectura: false),
          ];

    final List<String> titulos = esAlumno
        ? [
            'Laboratorio de Agronomía',
            'Mi Credencial y Acceso',
          ]
        : [
            'Centro de Mando',
            'Cámaras y PTZ',
            'Inventario y Lotes',
            'Alertas de Bioseguridad',
            'Credencial Digital',
          ];

    final List<NavigationDestination> destinations = esAlumno
        ? const [
            NavigationDestination(
              icon: Icon(Icons.dashboard_outlined),
              selectedIcon: Icon(Icons.dashboard_rounded, color: AppTheme.agroCyan),
              label: 'Laboratorio',
            ),
            NavigationDestination(
              icon: Icon(Icons.badge_outlined),
              selectedIcon: Icon(Icons.badge_rounded, color: AppTheme.agroCyan),
              label: 'Mi Acceso',
            ),
          ]
        : const [
            NavigationDestination(
              icon: Icon(Icons.dashboard_outlined),
              selectedIcon: Icon(Icons.dashboard_rounded, color: AppTheme.agroPrimary),
              label: 'Mando',
            ),
            NavigationDestination(
              icon: Icon(Icons.videocam_outlined),
              selectedIcon: Icon(Icons.videocam_rounded, color: AppTheme.agroPrimary),
              label: 'Cámaras',
            ),
            NavigationDestination(
              icon: Icon(Icons.inventory_2_outlined),
              selectedIcon: Icon(Icons.inventory_2_rounded, color: AppTheme.agroPrimary),
              label: 'Insumos',
            ),
            NavigationDestination(
              icon: Icon(Icons.shield_outlined),
              selectedIcon: Icon(Icons.shield_rounded, color: AppTheme.agroPrimary),
              label: 'Alertas',
            ),
            NavigationDestination(
              icon: Icon(Icons.badge_outlined),
              selectedIcon: Icon(Icons.badge_rounded, color: AppTheme.agroPrimary),
              label: 'Credencial',
            ),
          ];

    final activeIndex = _currentIndex.clamp(0, screens.length - 1);

    return Scaffold(
      appBar: AppBar(
        title: Row(
          children: [
            Container(
              width: 28,
              height: 28,
              decoration: BoxDecoration(
                gradient: LinearGradient(
                  colors: esAlumno
                      ? [AppTheme.agroCyan, const Color(0xFF0284C7)]
                      : [AppTheme.agroPrimary, AppTheme.agroAccent],
                ),
                borderRadius: BorderRadius.circular(8),
              ),
              child: Icon(
                esAlumno ? Icons.school_rounded : Icons.eco_rounded,
                color: Colors.white,
                size: 18,
              ),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(
                    titulos[activeIndex],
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
                  : AppTheme.agroPrimaryDark.withOpacity(0.35),
              borderRadius: BorderRadius.circular(8),
              border: Border.all(
                color: esAlumno
                    ? AppTheme.agroCyan.withOpacity(0.5)
                    : AppTheme.agroPrimary.withOpacity(0.5),
              ),
            ),
            child: Row(
              children: [
                Container(
                  width: 6,
                  height: 6,
                  decoration: BoxDecoration(
                    color: esAlumno ? AppTheme.agroCyan : AppTheme.agroPrimary,
                    shape: BoxShape.circle,
                  ),
                ),
                const SizedBox(width: 6),
                Text(
                  esAlumno ? 'ALUMNO' : (widget.usuario.esAdmin ? 'ADMIN' : 'DOCENTE'),
                  style: AppTheme.monoStyle(
                    fontSize: 10,
                    fontWeight: FontWeight.w700,
                    color: esAlumno ? AppTheme.agroCyan : AppTheme.agroPrimaryLight,
                  ),
                ),
              ],
            ),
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
        children: screens,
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
          destinations: destinations,
        ),
      ),
    );
  }
}
