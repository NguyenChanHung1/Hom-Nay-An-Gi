import 'package:flutter/material.dart';

import '../services/api_client.dart';
import '../services/settings.dart';

const engineLabels = {
  'auto': 'Tự động',
  'model': 'Mô hình AI',
  'solver': 'Bộ giải',
};

const _engineHelp = {
  'auto':
      'Ưu tiên mô hình AI, tự chuyển sang bộ giải nếu mô hình không dùng được.',
  'model': 'Chỉ dùng mô hình AI. Báo lỗi nếu máy chủ chưa cấu hình mô hình.',
  'solver':
      'Chỉ dùng bộ giải tối ưu. Luôn sẵn sàng, mỗi lần cho một thực đơn khác.',
};

class SettingsScreen extends StatefulWidget {
  final AppSettings settings;
  final ApiClient api;
  const SettingsScreen({super.key, required this.settings, required this.api});

  @override
  State<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends State<SettingsScreen> {
  late final _url = TextEditingController(text: widget.settings.baseUrl);
  late String _engine = widget.settings.engine;
  final _formKey = GlobalKey<FormState>();
  bool _checking = false;
  String? _checkMessage;
  bool _checkOk = false;

  @override
  void dispose() {
    _url.dispose();
    super.dispose();
  }

  Future<void> _check() async {
    if (!_formKey.currentState!.validate()) return;
    setState(() {
      _checking = true;
      _checkMessage = null;
    });
    String msg;
    bool ok;
    try {
      final h = await widget.api.health(
        baseUrlOverride: AppSettings.normalizeUrl(_url.text),
      );
      ok = h.ok;
      msg = ok
          ? 'Kết nối thành công. Có ${h.foods} thực phẩm, '
                'mô hình AI ${h.modelConfigured ? 'đã' : 'chưa'} được cấu hình.'
          : 'Máy chủ phản hồi nhưng trạng thái không ổn: ${h.status}';
    } on ApiException catch (e) {
      ok = false;
      msg = e.message;
    }
    if (!mounted) return;
    setState(() {
      _checking = false;
      _checkOk = ok;
      _checkMessage = msg;
    });
  }

  Future<void> _save() async {
    if (!_formKey.currentState!.validate()) return;
    await widget.settings.save(baseUrl: _url.text, engine: _engine);
    if (!mounted) return;
    ScaffoldMessenger.of(
      context,
    ).showSnackBar(const SnackBar(content: Text('Đã lưu cài đặt.')));
    Navigator.of(context).pop();
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final s = theme.colorScheme;
    return Scaffold(
      appBar: AppBar(title: const Text('Cài đặt')),
      body: SafeArea(
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 600),
            child: Form(
              key: _formKey,
              child: ListView(
                padding: const EdgeInsets.all(16),
                children: [
                  Text(
                    'Máy chủ',
                    style: theme.textTheme.titleMedium?.copyWith(
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                  const SizedBox(height: 12),
                  TextFormField(
                    controller: _url,
                    keyboardType: TextInputType.url,
                    autocorrect: false,
                    decoration: InputDecoration(
                      labelText: 'Địa chỉ máy chủ',
                      hintText: 'http://192.168.1.10:8000',
                      helperText:
                          'Máy ảo Android: http://10.0.2.2:8000. Điện thoại thật: IP mạng LAN của máy tính.',
                      helperMaxLines: 3,
                      suffixIcon: IconButton(
                        tooltip: 'Dùng địa chỉ mặc định',
                        icon: const Icon(Icons.restart_alt),
                        onPressed: () => setState(() {
                          _url.text = AppSettings.defaultBaseUrl;
                          _checkMessage = null;
                        }),
                      ),
                    ),
                    validator: (v) =>
                        AppSettings.isValidUrl(v ?? '') &&
                            (v ?? '').trim().isNotEmpty
                        ? null
                        : 'Địa chỉ không hợp lệ. Ví dụ: http://192.168.1.10:8000',
                  ),
                  const SizedBox(height: 12),
                  OutlinedButton.icon(
                    onPressed: _checking ? null : _check,
                    icon: _checking
                        ? const SizedBox(
                            width: 18,
                            height: 18,
                            child: CircularProgressIndicator(strokeWidth: 2.5),
                          )
                        : const Icon(Icons.wifi_tethering),
                    label: Text(
                      _checking ? 'Đang kiểm tra…' : 'Kiểm tra kết nối',
                    ),
                  ),
                  if (_checkMessage != null) ...[
                    const SizedBox(height: 12),
                    Semantics(
                      liveRegion: true,
                      child: Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Icon(
                            _checkOk
                                ? Icons.check_circle_outline
                                : Icons.error_outline,
                            color: _checkOk ? s.tertiary : s.error,
                          ),
                          const SizedBox(width: 8),
                          Expanded(
                            child: Text(
                              _checkMessage!,
                              style: TextStyle(
                                color: _checkOk ? s.onSurface : s.error,
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ],
                  const SizedBox(height: 28),
                  Text(
                    'Cách lên thực đơn',
                    style: theme.textTheme.titleMedium?.copyWith(
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                  const SizedBox(height: 12),
                  SegmentedButton<String>(
                    segments: [
                      for (final e in AppSettings.engines)
                        ButtonSegment(value: e, label: Text(engineLabels[e]!)),
                    ],
                    selected: {_engine},
                    showSelectedIcon: false,
                    onSelectionChanged: (v) =>
                        setState(() => _engine = v.first),
                  ),
                  const SizedBox(height: 8),
                  Text(
                    _engineHelp[_engine]!,
                    style: theme.textTheme.bodyMedium?.copyWith(
                      color: s.onSurfaceVariant,
                    ),
                  ),
                  const SizedBox(height: 28),
                  FilledButton(onPressed: _save, child: const Text('Lưu')),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
