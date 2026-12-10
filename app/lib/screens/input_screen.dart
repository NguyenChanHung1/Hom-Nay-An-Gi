import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../format.dart';
import '../models/plan.dart';
import '../services/api_client.dart';
import '../services/settings.dart';
import '../widgets/error_banner.dart';
import 'result_screen.dart';
import 'settings_screen.dart';

const exclusionSuggestions = [
  'hải sản',
  'đậu phộng',
  'sữa',
  'trứng',
  'gluten',
  'thịt heo',
  'thịt bò',
  'đậu nành',
  'nấm',
];

const maxExclusions = 20;

String? validateCalories(String? v) {
  final n = parseAmount(v ?? '');
  if (n == null) return 'Vui lòng nhập số calo';
  if (n <= 500 || n > 6000) return 'Calo phải lớn hơn 500 và không quá 6.000';
  return null;
}

String? validateProtein(String? v) {
  final n = parseAmount(v ?? '');
  if (n == null) return 'Vui lòng nhập lượng protein';
  if (n <= 10 || n > 400) return 'Protein phải lớn hơn 10 và không quá 400 g';
  return null;
}

String? validateBudget(String? v) {
  final n = parseAmount(v ?? '');
  if (n == null) return 'Vui lòng nhập ngân sách';
  if (n <= 10000 || n > 5000000) {
    return 'Ngân sách phải lớn hơn 10.000 ₫ và không quá 5.000.000 ₫';
  }
  return null;
}

class InputScreen extends StatefulWidget {
  final AppSettings settings;
  final ApiClient api;

  const InputScreen({super.key, required this.settings, required this.api});

  @override
  State<InputScreen> createState() => _InputScreenState();
}

class _InputScreenState extends State<InputScreen> {
  final _formKey = GlobalKey<FormState>();
  final _calories = TextEditingController(text: '2000');
  final _protein = TextEditingController(text: '120');
  final _budget = TextEditingController(text: '150000');
  final _customExclusion = TextEditingController();
  final List<String> _exclusions = [];
  bool _loading = false;
  String? _error;

  @override
  void dispose() {
    _calories.dispose();
    _protein.dispose();
    _budget.dispose();
    _customExclusion.dispose();
    super.dispose();
  }

  bool _has(String e) =>
      _exclusions.any((x) => x.toLowerCase() == e.toLowerCase());

  void _toggle(String e) {
    setState(() {
      if (_has(e)) {
        _exclusions.removeWhere((x) => x.toLowerCase() == e.toLowerCase());
      } else if (_exclusions.length < maxExclusions) {
        _exclusions.add(e);
      } else {
        _tooMany();
      }
    });
  }

  void _tooMany() {
    ScaffoldMessenger.of(context).showSnackBar(
      const SnackBar(
        content: Text('Chỉ được loại trừ tối đa $maxExclusions món.'),
      ),
    );
  }

  void _addCustom() {
    final text = _customExclusion.text.trim();
    if (text.isEmpty) return;
    if (!_has(text)) {
      if (_exclusions.length >= maxExclusions) {
        _tooMany();
        return;
      }
      setState(() => _exclusions.add(text));
    }
    _customExclusion.clear();
  }

  Future<void> _submit() async {
    if (_loading) return;
    FocusScope.of(context).unfocus();
    _addCustom(); // don't lose text typed but not yet added
    if (!_formKey.currentState!.validate()) return;
    final request = PlanRequest(
      targetCalories: parseAmount(_calories.text)!,
      targetProtein: parseAmount(_protein.text)!,
      maxBudget: parseAmount(_budget.text)!,
      exclusions: List.unmodifiable(_exclusions),
      engine: widget.settings.engine,
    );
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final plan = await widget.api.plan(request);
      if (!mounted) return;
      setState(() => _loading = false);
      await Navigator.of(context).push(
        MaterialPageRoute(
          builder: (_) => ResultScreen(
            api: widget.api,
            settings: widget.settings,
            request: request,
            initial: plan,
          ),
        ),
      );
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

  void _openSettings() {
    Navigator.of(context).push(
      MaterialPageRoute(
        builder: (_) =>
            SettingsScreen(settings: widget.settings, api: widget.api),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final custom = _exclusions
        .where((e) => !exclusionSuggestions.contains(e))
        .toList();

    return Scaffold(
      appBar: AppBar(
        title: const Text('Hôm Nay Ăn Gì?'),
        actions: [
          IconButton(
            tooltip: 'Cài đặt',
            icon: const Icon(Icons.settings_outlined),
            onPressed: _loading ? null : _openSettings,
          ),
        ],
      ),
      body: SafeArea(
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 600),
            child: Form(
              key: _formKey,
              child: ListView(
                padding: const EdgeInsets.fromLTRB(16, 4, 16, 24),
                children: [
                  Text(
                    'Nhập mục tiêu dinh dưỡng và ngân sách, bạn sẽ có ngay thực đơn cho cả ngày.',
                    style: theme.textTheme.bodyLarge?.copyWith(
                      color: theme.colorScheme.onSurfaceVariant,
                    ),
                  ),
                  const SizedBox(height: 20),
                  _SectionTitle(
                    icon: Icons.local_fire_department_outlined,
                    text: 'Mục tiêu trong ngày',
                  ),
                  const SizedBox(height: 12),
                  Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Expanded(
                        child: TextFormField(
                          key: const Key('calories'),
                          controller: _calories,
                          enabled: !_loading,
                          keyboardType: TextInputType.number,
                          inputFormatters: [_numberFormatter],
                          textInputAction: TextInputAction.next,
                          autovalidateMode: AutovalidateMode.onUserInteraction,
                          decoration: const InputDecoration(
                            labelText: 'Calo',
                            suffixText: 'kcal',
                            errorMaxLines: 3,
                          ),
                          validator: validateCalories,
                        ),
                      ),
                      const SizedBox(width: 12),
                      Expanded(
                        child: TextFormField(
                          key: const Key('protein'),
                          controller: _protein,
                          enabled: !_loading,
                          keyboardType: TextInputType.number,
                          inputFormatters: [_numberFormatter],
                          textInputAction: TextInputAction.next,
                          autovalidateMode: AutovalidateMode.onUserInteraction,
                          decoration: const InputDecoration(
                            labelText: 'Protein',
                            suffixText: 'g',
                            errorMaxLines: 3,
                          ),
                          validator: validateProtein,
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 16),
                  TextFormField(
                    key: const Key('budget'),
                    controller: _budget,
                    enabled: !_loading,
                    keyboardType: TextInputType.number,
                    inputFormatters: [_numberFormatter],
                    textInputAction: TextInputAction.done,
                    autovalidateMode: AutovalidateMode.onUserInteraction,
                    decoration: const InputDecoration(
                      labelText: 'Ngân sách tối đa',
                      suffixText: '₫',
                      helperText: 'Tổng chi cho cả ngày, tính bằng đồng',
                      errorMaxLines: 3,
                    ),
                    validator: validateBudget,
                  ),
                  const SizedBox(height: 24),
                  _SectionTitle(
                    icon: Icons.no_meals_outlined,
                    text: 'Món cần loại trừ',
                  ),
                  const SizedBox(height: 4),
                  Text(
                    'Chọn nhanh hoặc tự nhập món, nhóm thực phẩm bạn không ăn.',
                    style: theme.textTheme.bodyMedium?.copyWith(
                      color: theme.colorScheme.onSurfaceVariant,
                    ),
                  ),
                  const SizedBox(height: 8),
                  Wrap(
                    spacing: 8,
                    runSpacing: 4,
                    children: [
                      for (final s in exclusionSuggestions)
                        FilterChip(
                          label: Text(s),
                          selected: _has(s),
                          onSelected: _loading ? null : (_) => _toggle(s),
                        ),
                      for (final c in custom)
                        InputChip(
                          label: Text(c),
                          selected: true,
                          showCheckmark: false,
                          onDeleted: _loading ? null : () => _toggle(c),
                          deleteButtonTooltipMessage: 'Bỏ',
                        ),
                    ],
                  ),
                  const SizedBox(height: 12),
                  Row(
                    children: [
                      Expanded(
                        child: TextField(
                          key: const Key('customExclusion'),
                          controller: _customExclusion,
                          enabled: !_loading,
                          maxLength: 40,
                          textInputAction: TextInputAction.done,
                          onSubmitted: (_) => _addCustom(),
                          decoration: const InputDecoration(
                            labelText: 'Món khác',
                            hintText: 'Ví dụ: rau mùi, nội tạng',
                            counterText: '',
                            isDense: true,
                          ),
                        ),
                      ),
                      const SizedBox(width: 8),
                      IconButton.filledTonal(
                        tooltip: 'Thêm',
                        onPressed: _loading ? null : _addCustom,
                        icon: const Icon(Icons.add),
                      ),
                    ],
                  ),
                  const SizedBox(height: 24),
                  if (_error != null) ...[
                    ErrorBanner(message: _error!),
                    const SizedBox(height: 16),
                  ],
                  FilledButton.icon(
                    key: const Key('submit'),
                    onPressed: _loading ? null : _submit,
                    icon: _loading
                        ? const SizedBox(
                            width: 20,
                            height: 20,
                            child: CircularProgressIndicator(strokeWidth: 2.5),
                          )
                        : const Icon(Icons.restaurant_menu),
                    label: Text(
                      _loading ? 'Đang lên thực đơn…' : 'Lên thực đơn',
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

final _numberFormatter = FilteringTextInputFormatter.allow(
  RegExp(r'[0-9.,\s]'),
);

class _SectionTitle extends StatelessWidget {
  final IconData icon;
  final String text;
  const _SectionTitle({required this.icon, required this.text});

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Row(
      children: [
        Icon(icon, size: 22, color: theme.colorScheme.primary),
        const SizedBox(width: 8),
        Text(
          text,
          style: theme.textTheme.titleMedium?.copyWith(
            fontWeight: FontWeight.w700,
          ),
        ),
      ],
    );
  }
}
