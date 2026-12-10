import 'package:flutter/material.dart';

const _seed = Color(0xFFE2622B); // warm paprika orange

ThemeData buildTheme(Brightness brightness) {
  final scheme = ColorScheme.fromSeed(
    seedColor: _seed,
    brightness: brightness,
    tertiary: brightness == Brightness.light
        ? const Color(0xFF5E7D32)
        : const Color(0xFFB4D48A), // herb green
  );
  return ThemeData(
    useMaterial3: true,
    colorScheme: scheme,
    scaffoldBackgroundColor: scheme.surface,
    appBarTheme: AppBarTheme(
      backgroundColor: scheme.surface,
      foregroundColor: scheme.onSurface,
      centerTitle: false,
    ),
    cardTheme: CardThemeData(
      elevation: 0,
      color: scheme.surfaceContainerLow,
      margin: EdgeInsets.zero,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: BorderSide(color: scheme.outlineVariant),
      ),
    ),
    inputDecorationTheme: InputDecorationTheme(
      border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
      filled: true,
      fillColor: scheme.surfaceContainerLowest,
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        minimumSize: const Size.fromHeight(52),
        textStyle: const TextStyle(fontSize: 16, fontWeight: FontWeight.w600),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
      ),
    ),
  );
}

/// Semantic pass/fail colours that work in both themes.
class StatusColors {
  final Color pass;
  final Color onPass;
  final Color fail;
  final Color onFail;
  const StatusColors(this.pass, this.onPass, this.fail, this.onFail);

  factory StatusColors.of(BuildContext context) {
    final s = Theme.of(context).colorScheme;
    return s.brightness == Brightness.light
        ? StatusColors(
            const Color(0xFFDDEFD0),
            const Color(0xFF234A12),
            s.errorContainer,
            s.onErrorContainer,
          )
        : StatusColors(
            const Color(0xFF2C4A1E),
            const Color(0xFFCDEBB8),
            s.errorContainer,
            s.onErrorContainer,
          );
  }
}
