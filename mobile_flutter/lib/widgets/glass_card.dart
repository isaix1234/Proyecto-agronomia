import 'dart:ui';
import 'package:flutter/material.dart';
import '../theme/app_theme.dart';

/// Tarjeta con efecto Glassmorphism (difuminado y bordes traslúcidos)
class GlassCard extends StatelessWidget {
  final Widget child;
  final EdgeInsetsGeometry padding;
  final EdgeInsetsGeometry? margin;
  final double borderRadius;
  final Color? backgroundColor;
  final Color? borderColor;
  final VoidCallback? onTap;
  final bool glowing;
  final Color? glowColor;

  const GlassCard({
    super.key,
    required this.child,
    this.padding = const EdgeInsets.all(16),
    this.margin,
    this.borderRadius = 16,
    this.backgroundColor,
    this.borderColor,
    this.onTap,
    this.glowing = false,
    this.glowColor,
  });

  @override
  Widget build(BuildContext context) {
    Widget content = ClipRRect(
      borderRadius: BorderRadius.circular(borderRadius),
      child: BackdropFilter(
        filter: ImageFilter.blur(sigmaX: 12, sigmaY: 12),
        child: Container(
          padding: padding,
          decoration: AppTheme.glassBoxDecoration(
            radius: borderRadius,
            backgroundColor: backgroundColor ?? const Color(0xB50F172A),
            borderColor: borderColor ?? AppTheme.borderSubtle,
            glowing: glowing,
            glowColor: glowColor,
          ),
          child: child,
        ),
      ),
    );

    if (margin != null) {
      content = Padding(padding: margin!, child: content);
    }

    if (onTap != null) {
      return Material(
        color: Colors.transparent,
        child: InkWell(
          borderRadius: BorderRadius.circular(borderRadius),
          onTap: onTap,
          splashColor: AppTheme.agroPrimary.withOpacity(0.15),
          highlightColor: AppTheme.agroPrimary.withOpacity(0.08),
          child: content,
        ),
      );
    }

    return content;
  }
}
