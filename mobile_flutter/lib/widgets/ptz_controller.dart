import 'package:flutter/material.dart';
import '../theme/app_theme.dart';

/// Controlador D-Pad táctil interactivo para movimiento PTZ de cámaras IP
class PtzControllerPad extends StatelessWidget {
  final Function(String action) onAction;
  final VoidCallback onAutoCentrar;
  final bool isBusy;

  const PtzControllerPad({
    super.key,
    required this.onAction,
    required this.onAutoCentrar,
    this.isBusy = false,
  });

  Widget _buildPtzButton({
    required IconData icon,
    required String action,
    required String tooltip,
  }) {
    return Material(
      color: Colors.transparent,
      child: InkWell(
        onTap: isBusy ? null : () => onAction(action),
        borderRadius: BorderRadius.circular(12),
        splashColor: AppTheme.agroPrimary.withOpacity(0.3),
        child: Container(
          width: 50,
          height: 50,
          decoration: BoxDecoration(
            color: const Color(0xFF1E293B),
            borderRadius: BorderRadius.circular(12),
            border: Border.all(color: AppTheme.borderHighlight),
          ),
          child: Icon(icon, color: Colors.white, size: 24),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: const Color(0xFF0F172A).withOpacity(0.9),
        shape: BoxShape.circle,
        border: Border.all(color: AppTheme.borderSubtle, width: 2),
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          _buildPtzButton(icon: Icons.keyboard_arrow_up_rounded, action: 'up', tooltip: 'Inclinar Arriba'),
          const SizedBox(height: 8),
          Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              _buildPtzButton(icon: Icons.keyboard_arrow_left_rounded, action: 'left', tooltip: 'Girar Izquierda'),
              const SizedBox(width: 8),
              // Botón central: Reset / Home
              Material(
                color: Colors.transparent,
                child: InkWell(
                  onTap: isBusy ? null : () => onAction('reset'),
                  borderRadius: BorderRadius.circular(25),
                  child: Container(
                    width: 50,
                    height: 50,
                    decoration: BoxDecoration(
                      color: AppTheme.agroPrimary.withOpacity(0.2),
                      shape: BoxShape.circle,
                      border: Border.all(color: AppTheme.agroPrimary.withOpacity(0.6)),
                    ),
                    child: const Icon(Icons.home_rounded, color: AppTheme.agroPrimary, size: 22),
                  ),
                ),
              ),
              const SizedBox(width: 8),
              _buildPtzButton(icon: Icons.keyboard_arrow_right_rounded, action: 'right', tooltip: 'Girar Derecha'),
            ],
          ),
          const SizedBox(height: 8),
          _buildPtzButton(icon: Icons.keyboard_arrow_down_rounded, action: 'down', tooltip: 'Inclinar Abajo'),
        ],
      ),
    );
  }
}
