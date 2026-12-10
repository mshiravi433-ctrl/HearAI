import 'package:flutter/material.dart';

/// Design tokens mirror the web app (Tailwind theme in apps/web/tailwind.config.ts)
/// so that a clinician moving between platforms sees one product.
const _ink950 = Color(0xFF070D16);
const _ink900 = Color(0xFF0B1220);
const _ink800 = Color(0xFF121A2B);
const _mint500 = Color(0xFF12C78B);
const _mint300 = Color(0xFF7FF0C8);
const _coral500 = Color(0xFFF2543D);

ThemeData cardioTheme(Brightness brightness) {
  final scheme = ColorScheme.fromSeed(
    seedColor: _mint500,
    brightness: Brightness.dark,
  ).copyWith(
    surface: _ink900,
    primary: _mint500,
    secondary: _mint300,
    error: _coral500,
  );

  return ThemeData(
    useMaterial3: true,
    brightness: Brightness.dark,
    colorScheme: scheme,
    scaffoldBackgroundColor: _ink950,
    cardTheme: CardTheme(
      color: _ink800.withValues(alpha: 0.72),
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(18),
        side: const BorderSide(color: Color(0x14FFFFFF)),
      ),
    ),
    appBarTheme: const AppBarTheme(
      backgroundColor: _ink950,
      surfaceTintColor: Colors.transparent,
      elevation: 0,
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: _ink950.withValues(alpha: 0.7),
      border: OutlineInputBorder(
        borderRadius: BorderRadius.circular(12),
        borderSide: const BorderSide(color: Color(0x1AFFFFFF)),
      ),
      enabledBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(12),
        borderSide: const BorderSide(color: Color(0x1AFFFFFF)),
      ),
      focusedBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(12),
        borderSide: const BorderSide(color: _mint500),
      ),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        backgroundColor: _mint500,
        foregroundColor: _ink950,
        padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 14),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
      ),
    ),
    navigationBarTheme: NavigationBarThemeData(
      backgroundColor: _ink900,
      indicatorColor: _mint500.withValues(alpha: 0.18),
      labelTextStyle: WidgetStateProperty.all(
        const TextStyle(fontSize: 11, fontWeight: FontWeight.w600),
      ),
    ),
  );
}
