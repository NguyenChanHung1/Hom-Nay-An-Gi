import 'package:flutter/material.dart';

import 'screens/input_screen.dart';
import 'services/api_client.dart';
import 'services/settings.dart';
import 'theme.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final settings = AppSettings();
  await settings.load();
  runApp(HomNayAnGiApp(settings: settings));
}

class HomNayAnGiApp extends StatelessWidget {
  final AppSettings settings;
  final ApiClient? api;

  const HomNayAnGiApp({super.key, required this.settings, this.api});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Hôm Nay Ăn Gì?',
      debugShowCheckedModeBanner: false,
      theme: buildTheme(Brightness.light),
      darkTheme: buildTheme(Brightness.dark),
      themeMode: ThemeMode.system,
      home: InputScreen(
        settings: settings,
        api: api ?? ApiClient(baseUrl: () => settings.baseUrl),
      ),
    );
  }
}
