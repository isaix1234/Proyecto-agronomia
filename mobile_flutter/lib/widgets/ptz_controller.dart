import 'package:flutter/material.dart';
import '../theme/app_theme.dart';

/// Controlador D-Pad táctil interactivo para movimiento PTZ de cámaras IP ONVIF
class PtzControllerPad extends StatelessWidget {
  final Function(String action) onAction;
  final VoidCallback onAutoCentrar;
  final bool isBusy;
  final double buttonSize;
  final double spacing;

  const PtzControllerPad({
    super.key,
    required this.onAction,
    required this.onAutoCentrar,
    this.isBusy = false,
    this.buttonSize = 40,
    this.spacing = 6,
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
        borderRadius: BorderRadius.circular(buttonSize * 0.25),
        splashColor: AppTheme.agroPrimary.withValues(alpha: 0.35),
        child: Container(
          width: buttonSize,
          height: buttonSize,
          decoration: BoxDecoration(
            color: const Color(0xFF1E293B),
            borderRadius: BorderRadius.circular(buttonSize * 0.25),
            border: Border.all(color: AppTheme.borderHighlight),
            boxShadow: [
              BoxShadow(
                color: Colors.black.withValues(alpha: 0.3),
                blurRadius: 4,
                offset: const Offset(0, 2),
              ),
            ],
          ),
          child: Icon(icon, color: Colors.white, size: buttonSize * 0.55),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: EdgeInsets.all(spacing * 1.5),
      decoration: BoxDecoration(
        color: const Color(0xFF0F172A).withValues(alpha: 0.92),
        shape: BoxShape.circle,
        border: Border.all(color: AppTheme.borderSubtle, width: 1.5),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withValues(alpha: 0.4),
            blurRadius: 10,
            offset: const Offset(0, 4),
          ),
        ],
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          _buildPtzButton(icon: Icons.keyboard_arrow_up_rounded, action: 'up', tooltip: 'Inclinar Arriba'),
          SizedBox(height: spacing),
          Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              _buildPtzButton(icon: Icons.keyboard_arrow_left_rounded, action: 'left', tooltip: 'Girar Izquierda'),
              SizedBox(width: spacing),
              // Botón central: Reset / Home
              Material(
                color: Colors.transparent,
                child: InkWell(
                  onTap: isBusy ? null : () => onAction('reset'),
                  borderRadius: BorderRadius.circular(buttonSize * 0.5),
                  child: Container(
                    width: buttonSize,
                    height: buttonSize,
                    decoration: BoxDecoration(
                      color: AppTheme.agroPrimary.withValues(alpha: 0.22),
                      shape: BoxShape.circle,
                      border: Border.all(color: AppTheme.agroPrimary.withValues(alpha: 0.7)),
                    ),
                    child: Icon(Icons.home_rounded, color: AppTheme.agroPrimary, size: buttonSize * 0.52),
                  ),
                ),
              ),
              SizedBox(width: spacing),
              _buildPtzButton(icon: Icons.keyboard_arrow_right_rounded, action: 'right', tooltip: 'Girar Derecha'),
            ],
          ),
          SizedBox(height: spacing),
          _buildPtzButton(icon: Icons.keyboard_arrow_down_rounded, action: 'down', tooltip: 'Inclinar Abajo'),
        ],
      ),
    );
  }
}
