// Vietnamese number formatting helpers (no intl dependency).

String _group(int n) {
  final s = n.abs().toString();
  final b = StringBuffer();
  for (var i = 0; i < s.length; i++) {
    if (i > 0 && (s.length - i) % 3 == 0) b.write('.');
    b.write(s[i]);
  }
  return n < 0 ? '-$b' : b.toString();
}

/// 120000 -> "120.000 ₫"
String formatVnd(num v) => '${_group(v.round())} ₫';

/// 2000 -> "2.000"
String formatInt(num v) => _group(v.round());

/// 14.2 -> "14,2"; 14.0 -> "14"
String formatNum(num v, {int decimals = 1}) {
  final s = v.toStringAsFixed(decimals);
  final parts = s.split('.');
  final whole = _group(int.parse(parts[0]));
  final neg = v < 0 && !whole.startsWith('-') ? '-' : '';
  if (parts.length == 1 || int.parse(parts[1]) == 0) return '$neg$whole';
  return '$neg$whole,${parts[1]}';
}

/// Signed percentage deviation of [actual] from [target]: "+3,2%" / "-1%" / "0%".
String formatDeviation(num actual, num target) {
  if (target == 0) return '—';
  final pct = (actual - target) / target * 100;
  if (pct.abs() < 0.05) return '0%';
  return '${pct > 0 ? '+' : ''}${formatNum(pct)}%';
}

/// Parses user-typed numbers: "150.000", "150 000", "150,000" (thousands) -> 150000.
double? parseAmount(String raw) {
  final s = raw.trim().replaceAll(RegExp(r'[\s₫đ]'), '');
  if (s.isEmpty) return null;
  if (RegExp(r'^\d{1,3}([.,]\d{3})+$').hasMatch(s)) {
    return double.tryParse(s.replaceAll(RegExp(r'[.,]'), ''));
  }
  return double.tryParse(s.replaceAll(',', '.'));
}
