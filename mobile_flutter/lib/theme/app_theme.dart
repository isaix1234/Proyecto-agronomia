import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';

/// Sistema de diseño y temas visuales para AgroVision E9
/// Inspirado fielmente en el panel web administrativo con estética Dark Glassmorphism.
class AppTheme {
  // Paleta de colores primarios (Verde Agro / Esmeralda)
  static const Color agroPrimary = Color(0xFF10B981); // Emerald 500
  static const Color agroPrimaryLight = Color(0xFF34D399); // Emerald 400
  static const Color agroPrimaryDark = Color(0xFF065F46); // Emerald 800
  static const Color agroAccent = Color(0xFF14B8A6); // Teal 500
  static const Color agroCyan = Color(0xFF06B6D4); // Cyan 500

  // Fondo y superficies oscuras
  static const Color bgDark = Color(0xFF080C14); // Fondo principal ultra oscuro
  static const Color surfaceDark = Color(0xFF0F172A); // Slate 900
  static const Color surfaceElevated = Color(0xFF1E293B); // Slate 800
  static const Color surfaceOverlay = Color(0xFF131D31);

  // Estados semafóricos y bioseguridad
  static const Color dangerRed = Color(0xFFEF4444); // Caducado / Intrusión Zona Roja
  static const Color dangerRedBg = Color(0x28EF4444);
  static const Color warningAmber = Color(0xFFF59E0B); // Por vencer (<=60 días)
  static const Color warningAmberBg = Color(0x28F59E0B);
  static const Color successGreen = Color(0xFF10B981); // Vigente / Acceso OK
  static const Color successGreenBg = Color(0x2810B981);
  static const Color infoBlue = Color(0xFF3B82F6);
  static const Color infoBlueBg = Color(0x283B82F6);

  // Zonas cromáticas del laboratorio
  static const Color zonaVerde = Color(0xFF10B981);
  static const Color zonaAmarilla = Color(0xFFEAB308);
  static const Color zonaRoja = Color(0xFFEF4444);

  // Bordes y separadores sutiles de vidrio
  static const Color borderSubtle = Color(0x33334155);
  static const Color borderHighlight = Color(0x55475569);

  /// Tema global oscuro de Material 3
  static ThemeData get darkTheme {
    return ThemeData(
      useMaterial3: true,
      brightness: Brightness.dark,
      scaffoldBackgroundColor: bgDark,
      primaryColor: agroPrimary,
      fontFamily: GoogleFonts.outfit().fontFamily,
      colorScheme: const ColorScheme.dark(
        primary: agroPrimary,
        secondary: agroAccent,
        surface: surfaceDark,
        error: dangerRed,
        onPrimary: Colors.white,
        onSecondary: Colors.white,
        onSurface: Color(0xFFF1F5F9),
      ),
      appBarTheme: AppBarTheme(
        backgroundColor: bgDark.withValues(alpha: 0.85),
        elevation: 0,
        centerTitle: false,
        scrolledUnderElevation: 0,
        titleTextStyle: GoogleFonts.outfit(
          fontSize: 20,
          fontWeight: FontWeight.w700,
          color: Colors.white,
        ),
        iconTheme: const IconThemeData(color: Colors.white70),
      ),
      cardTheme: CardThemeData(
        color: surfaceDark,
        elevation: 0,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(16),
          side: const BorderSide(color: borderSubtle, width: 1),
        ),
      ),
      dividerTheme: const DividerThemeData(
        color: borderSubtle,
        thickness: 1,
        space: 1,
      ),
    );
  }

  /// Decoración estándar para contenedores estilo Glassmorphism
  static BoxDecoration glassBoxDecoration({
    double radius = 16,
    Color? backgroundColor,
    Color? borderColor,
    bool glowing = false,
    Color? glowColor,
  }) {
    return BoxDecoration(
      color: backgroundColor ?? const Color(0xBB0F172A),
      borderRadius: BorderRadius.circular(radius),
      border: Border.all(
        color: borderColor ?? borderSubtle,
        width: 1,
      ),
      boxShadow: glowing
          ? [
              BoxShadow(
                color: (glowColor ?? agroPrimary).withValues(alpha: 0.20),
                blurRadius: 18,
                spreadRadius: 2,
              ),
            ]
          : [
              BoxShadow(
                color: Colors.black.withValues(alpha: 0.35),
                blurRadius: 10,
                offset: const Offset(0, 4),
              ),
            ],
    );
  }

  /// Estilo de fuente monoespaciada para números, SKUs y métricas
  static TextStyle monoStyle({
    double fontSize = 13,
    FontWeight fontWeight = FontWeight.w600,
    Color color = Colors.white,
  }) {
    return GoogleFonts.jetBrainsMono(
      fontSize: fontSize,
      fontWeight: fontWeight,
      color: color,
    );
  }
}
