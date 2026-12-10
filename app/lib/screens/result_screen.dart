import 'package:flutter/material.dart';

import '../format.dart';
import '../models/plan.dart';
import '../services/api_client.dart';
import '../services/settings.dart';
import '../theme.dart';
import '../widgets/error_banner.dart';
import 'settings_screen.dart' show engineLabels;

const mealLabels = {
  'breakfast': 'Sáng',
  'lunch': 'Trưa',
  'dinner': 'Tối',
  'snack': 'Phụ',
};

const _mealIcons = {
  'breakfast': Icons.wb_twilight,
  'lunch': Icons.wb_sunny_outlined,
  'dinner': Icons.nights_stay_outlined,
  'snack': Icons.cookie_outlined,
};

class ResultScreen extends StatefulWidget {
  final ApiClient api;
  final AppSettings settings;
  final PlanRequest request;
  final PlanResponse initial;

  const ResultScreen({
    super.key,
    required this.api,
    required this.settings,
    required this.request,
    required this.initial,
  });

  @override
  State<ResultScreen> createState() => _ResultScreenState();
}

class _ResultScreenState extends State<ResultScreen> {
  late PlanResponse _plan = widget.initial;
  bool _loading = false;
  String? _error;

  Future<void> _regenerate() async {
    if (_loading) return;
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final plan = await widget.api.plan(
        widget.request.copyWith(engine: widget.settings.engine),
      );
      if (!mounted) return;
      setState(() {
        _plan = plan;
        _loading = false;
      });
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _loading = false;
        _error = e.message;
      });
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _loading = false;
        _error = 'Đã có lỗi không mong muốn. Vui lòng thử lại.';
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final plan = _plan;
    return Scaffold(
      appBar: AppBar(title: const Text('Thực đơn hôm nay')),
      body: SafeArea(
        bottom: false,
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 600),
            child: AnimatedOpacity(
              opacity: _loading ? 0.5 : 1,
              duration: const Duration(milliseconds: 200),
              child: ListView(
                padding: const EdgeInsets.fromLTRB(16, 4, 16, 24),
                children: [
                  if (_error != null) ...[
                    ErrorBanner(message: _error!),
                    const SizedBox(height: 12),
                  ],
                  _Badges(plan: plan),
                  if (plan.note != null) ...[
                    const SizedBox(height: 12),
                    _NoteBox(text: plan.note!),
                  ],
                  if (plan.verification.violations.isNotEmpty ||
                      plan.verification.unresolvedExclusions.isNotEmpty) ...[
                    const SizedBox(height: 12),
                    _Violations(v: plan.verification),
                  ],
                  const SizedBox(height: 12),
                  _SummaryCard(plan: plan, request: widget.request),
                  for (final key in PlanResponse.mealOrder) ...[
                    const SizedBox(height: 12),
                    _MealCard(mealKey: key, items: plan.meal(key)),
                  ],
                  const SizedBox(height: 16),
                  Text(
                    'Lên thực đơn bởi: ${engineLabels[plan.engine] ?? plan.engine}'
                    '  ·  ${formatNum(plan.latencyMs / 1000, decimals: 2)} giây',
                    textAlign: TextAlign.center,
                    style: Theme.of(context).textTheme.bodySmall?.copyWith(
                      color: Theme.of(context).colorScheme.onSurfaceVariant,
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
      bottomNavigationBar: SafeArea(
        child: Center(
          heightFactor: 1,
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 600),
            child: Padding(
              padding: const EdgeInsets.fromLTRB(16, 8, 16, 12),
              child: FilledButton.icon(
                key: const Key('regenerate'),
                onPressed: _loading ? null : _regenerate,
                icon: _loading
                    ? const SizedBox(
                        width: 20,
                        height: 20,
                        child: CircularProgressIndicator(strokeWidth: 2.5),
                      )
                    : const Icon(Icons.refresh),
                label: Text(_loading ? 'Đang tạo lại…' : 'Tạo lại'),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _Badges extends StatelessWidget {
  final PlanResponse plan;
  const _Badges({required this.plan});

  @override
  Widget build(BuildContext context) {
    final v = plan.verification;
    return Wrap(
      spacing: 8,
      runSpacing: 8,
      children: [
        _Badge(
          ok: v.withinBudget,
          pass: 'Trong ngân sách',
          fail: 'Vượt ngân sách',
        ),
        _Badge(ok: v.withinCalories, pass: 'Đạt calo', fail: 'Lệch calo'),
        _Badge(ok: v.withinProtein, pass: 'Đạt protein', fail: 'Lệch protein'),
        _Badge(
          ok: v.noExclusionHits,
          pass: 'Không món loại trừ',
          fail: 'Có món loại trừ',
        ),
      ],
    );
  }
}

class _Badge extends StatelessWidget {
  final bool ok;
  final String pass;
  final String fail;
  const _Badge({required this.ok, required this.pass, required this.fail});

  @override
  Widget build(BuildContext context) {
    final c = StatusColors.of(context);
    final bg = ok ? c.pass : c.fail;
    final fg = ok ? c.onPass : c.onFail;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
      decoration: BoxDecoration(
        color: bg,
        borderRadius: BorderRadius.circular(20),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(ok ? Icons.check_circle : Icons.cancel, size: 18, color: fg),
          const SizedBox(width: 6),
          Text(
            ok ? pass : fail,
            style: TextStyle(color: fg, fontWeight: FontWeight.w600),
          ),
        ],
      ),
    );
  }
}

class _NoteBox extends StatelessWidget {
  final String text;
  const _NoteBox({required this.text});

  @override
  Widget build(BuildContext context) {
    final s = Theme.of(context).colorScheme;
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: s.secondaryContainer,
        borderRadius: BorderRadius.circular(12),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(Icons.info_outline, color: s.onSecondaryContainer),
          const SizedBox(width: 10),
          Expanded(
            child: Text(text, style: TextStyle(color: s.onSecondaryContainer)),
          ),
        ],
      ),
    );
  }
}

class _Violations extends StatelessWidget {
  final Verification v;
  const _Violations({required this.v});

  @override
  Widget build(BuildContext context) {
    final lines = [
      ...v.violations,
      if (v.unresolvedExclusions.isNotEmpty)
        'Chưa nhận diện được món loại trừ: ${v.unresolvedExclusions.join(', ')}. '
            'Hãy tự kiểm tra thực đơn.',
    ];
    return ErrorBanner(
      icon: Icons.warning_amber_rounded,
      message: lines.map((l) => lines.length > 1 ? '• $l' : l).join('\n'),
    );
  }
}

class _SummaryCard extends StatelessWidget {
  final PlanResponse plan;
  final PlanRequest request;
  const _SummaryCard({required this.plan, required this.request});

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final t = plan.totals;
    final v = plan.verification;
    final remaining = request.maxBudget - t.cost;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'Tổng kết cả ngày',
              style: theme.textTheme.titleMedium?.copyWith(
                fontWeight: FontWeight.w700,
              ),
            ),
            const SizedBox(height: 14),
            _Meter(
              label: 'Calo',
              value:
                  '${formatInt(t.calories)} / ${formatInt(request.targetCalories)} kcal',
              trailing: formatDeviation(t.calories, request.targetCalories),
              ratio: t.calories / request.targetCalories,
              ok: v.withinCalories,
            ),
            const SizedBox(height: 14),
            _Meter(
              label: 'Protein',
              value:
                  '${formatNum(t.protein)} / ${formatNum(request.targetProtein)} g',
              trailing: formatDeviation(t.protein, request.targetProtein),
              ratio: t.protein / request.targetProtein,
              ok: v.withinProtein,
            ),
            const SizedBox(height: 14),
            _Meter(
              label: 'Chi phí',
              value: '${formatVnd(t.cost)} / ${formatVnd(request.maxBudget)}',
              trailing: remaining >= 0
                  ? 'còn ${formatVnd(remaining)}'
                  : 'vượt ${formatVnd(-remaining)}',
              ratio: t.cost / request.maxBudget,
              ok: v.withinBudget,
            ),
            const Divider(height: 28),
            Row(
              children: [
                Expanded(
                  child: _Stat(
                    label: 'Chất béo',
                    value: '${formatNum(t.fat)} g',
                  ),
                ),
                Expanded(
                  child: _Stat(
                    label: 'Tinh bột',
                    value: '${formatNum(t.carb)} g',
                  ),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

class _Meter extends StatelessWidget {
  final String label;
  final String value;
  final String trailing;
  final double ratio;
  final bool ok;
  const _Meter({
    required this.label,
    required this.value,
    required this.trailing,
    required this.ratio,
    required this.ok,
  });

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final s = theme.colorScheme;
    final color = ok ? s.tertiary : s.error;
    final safe = ratio.isFinite ? ratio.clamp(0.0, 1.0) : 0.0;
    return Semantics(
      label: '$label: $value, $trailing',
      excludeSemantics: true,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Text(
                label,
                style: theme.textTheme.bodyMedium?.copyWith(
                  color: s.onSurfaceVariant,
                ),
              ),
              const Spacer(),
              Text(
                trailing,
                style: theme.textTheme.bodyMedium?.copyWith(
                  color: ok ? s.onSurfaceVariant : s.error,
                  fontWeight: FontWeight.w600,
                ),
              ),
            ],
          ),
          const SizedBox(height: 2),
          Text(
            value,
            style: theme.textTheme.titleMedium?.copyWith(
              fontWeight: FontWeight.w600,
            ),
          ),
          const SizedBox(height: 6),
          LinearProgressIndicator(
            value: safe.toDouble(),
            minHeight: 8,
            borderRadius: BorderRadius.circular(4),
            color: color,
            backgroundColor: s.surfaceContainerHighest,
          ),
        ],
      ),
    );
  }
}

class _Stat extends StatelessWidget {
  final String label;
  final String value;
  const _Stat({required this.label, required this.value});

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          label,
          style: theme.textTheme.bodyMedium?.copyWith(
            color: theme.colorScheme.onSurfaceVariant,
          ),
        ),
        Text(
          value,
          style: theme.textTheme.titleMedium?.copyWith(
            fontWeight: FontWeight.w600,
          ),
        ),
      ],
    );
  }
}

class _MealCard extends StatelessWidget {
  final String mealKey;
  final List<MealItem> items;
  const _MealCard({required this.mealKey, required this.items});

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final s = theme.colorScheme;
    final kcal = items.fold<double>(0, (a, i) => a + i.calories);
    final cost = items.fold<double>(0, (a, i) => a + i.cost);
    final muted = theme.textTheme.bodyMedium?.copyWith(
      color: s.onSurfaceVariant,
    );
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(_mealIcons[mealKey], color: s.primary),
                const SizedBox(width: 8),
                Text(
                  mealLabels[mealKey] ?? mealKey,
                  style: theme.textTheme.titleMedium?.copyWith(
                    fontWeight: FontWeight.w700,
                  ),
                ),
                const Spacer(),
                if (items.isNotEmpty)
                  Text(
                    '${formatInt(kcal)} kcal · ${formatVnd(cost)}',
                    style: muted,
                  ),
              ],
            ),
            if (items.isEmpty)
              Padding(
                padding: const EdgeInsets.only(top: 8),
                child: Text('Không có món cho bữa này.', style: muted),
              ),
            for (final (i, item) in items.indexed) ...[
              if (i == 0)
                const SizedBox(height: 10)
              else
                const Divider(height: 18),
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          item.name,
                          style: theme.textTheme.bodyLarge?.copyWith(
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                        const SizedBox(height: 2),
                        Text(
                          '${formatNum(item.grams)} g · ${formatInt(item.calories)} kcal · '
                          '${formatNum(item.protein)} g protein',
                          style: muted,
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(width: 12),
                  Text(formatVnd(item.cost), style: theme.textTheme.bodyLarge),
                ],
              ),
            ],
          ],
        ),
      ),
    );
  }
}
