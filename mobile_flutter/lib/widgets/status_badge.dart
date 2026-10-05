import 'package:flutter/material.dart';
import '../theme/app_theme.dart';

/// Badge semafórico con micro-indicador pulsante para estados de bioseguridad
class StatusBadge extends StatelessWidget {
  final String text;
  final Color color;
  final Color? backgroundColor;
  final IconData? icon;
  final bool isPulsing;

  const StatusBadge({
    super.key,
    required this.text,
    required this.color,
    this.backgroundColor,
    this.icon,
    this.isPulsing = false,
  });

  factory StatusBadge.caducidad(String estado, {int? diasRestantes}) {
    switch (estado.toUpperCase()) {
      case 'CADUCADO':
        final label = diasRestantes != null ? 'CADUCADO (${diasRestantes.abs()}d)' : 'CADUCADO';
        return StatusBadge(
          text: label,
          color: AppTheme.dangerRed,
          backgroundColor: AppTheme.dangerRedBg,
          icon: Icons.cancel_outlined,
          isPulsing: true,
        );
      case 'POR_VENCER':
        final label = diasRestantes != null ? 'POR VENCER ($diasRestantes d)' : 'POR VENCER';
        return StatusBadge(
          text: label,
          color: AppTheme.warningAmber,
          backgroundColor: AppTheme.warningAmberBg,
          icon: Icons.warning_amber_rounded,
        );
      case 'VIGENTE':
      default:
        return const StatusBadge(
          text: 'VIGENTE',
          color: AppTheme.successGreen,
          backgroundColor: AppTheme.successGreenBg,
          icon: Icons.check_circle_outline_rounded,
        );
    }
  }

  factory StatusBadge.severidad(String severidad) {
    switch (severidad.toUpperCase()) {
      case 'CRITICA':
        return const StatusBadge(
          text: 'CRÍTICA',
          color: AppTheme.dangerRed,
          backgroundColor: AppTheme.dangerRedBg,
          icon: Icons.shield_outlined,
          isPulsing: true,
        );
      case 'ALTA':
        return const StatusBadge(
          text: 'ALTA',
          color: AppTheme.warningAmber,
          backgroundColor: AppTheme.warningAmberBg,
          icon: Icons.warning_amber_rounded,
        );
      case 'MEDIA':
        return const StatusBadge(
          text: 'MEDIA',
          color: AppTheme.infoBlue,
          backgroundColor: AppTheme.infoBlueBg,
          icon: Icons.info_outline_rounded,
        );
      default:
        return const StatusBadge(
          text: 'BAJA',
          color: Colors.grey,
          backgroundColor: Color(0x22888888),
          icon: Icons.circle_outlined,
        );
    }
  }

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 4),
      decoration: BoxDecoration(
        color: backgroundColor ?? color.withOpacity(0.12),
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: color.withOpacity(0.40), width: 1),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (isPulsing) ...[
            Container(
              width: 6,
              height: 6,
              decoration: BoxDecoration(
                color: color,
                shape: BoxShape.circle,
                boxShadow: [
                  BoxShadow(color: color.withOpacity(0.6), blurRadius: 4, spreadRadius: 1),
                ],
              ),
            ),
            const SizedBox(width: 6),
          ] else if (icon != null) ...[
            Icon(icon, size: 12, color: color),
            const SizedBox(width: 5),
          ],
          Text(
            text,
            style: AppTheme.monoStyle(
              fontSize: 11,
              fontWeight: FontWeight.w700,
              color: color,
            ),
          ),
        ],
      ),
    );
  }
}
