import 'package:flutter/material.dart';

import 'api_service.dart';
import 'app_settings.dart';
import 'models.dart';
import 'screens/chat_screen.dart';
import 'screens/dashboard_screen.dart';
import 'screens/settings_screen.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const ZohoBooksAgentApp());
}

class ZohoBooksAgentApp extends StatelessWidget {
  const ZohoBooksAgentApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Zoho Books AI',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        useMaterial3: true,
        colorSchemeSeed: const Color(0xFF0F766E),
        scaffoldBackgroundColor: Colors.white,
      ),
      home: const _HomeShell(),
    );
  }
}

class _HomeShell extends StatefulWidget {
  const _HomeShell();

  @override
  State<_HomeShell> createState() => _HomeShellState();
}

class _HomeShellState extends State<_HomeShell> {
  int _tab = 0;
  AppSettings? _settings;
  BackendStatus? _status;

  @override
  void initState() {
    super.initState();
    _bootstrap();
  }

  Future<void> _bootstrap() async {
    final s = await AppSettings.load();
    if (!mounted) return;
    setState(() => _settings = s);
    await _refreshStatus();
  }

  Future<void> _refreshStatus() async {
    if (_settings == null) return;
    try {
      final st = await ApiService(_settings!).fetchStatus();
      if (mounted) setState(() => _status = st);
    } catch (_) {
      if (mounted) setState(() => _status = null);
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_settings == null) {
      return const Scaffold(body: Center(child: CircularProgressIndicator()));
    }

    final screens = [
      ChatScreen(
        settings: _settings!,
        status: _status,
        onRefreshStatus: _refreshStatus,
      ),
      DashboardScreen(settings: _settings!),
      SettingsScreen(
        settings: _settings!,
        status: _status,
        onSettingsUpdated: _refreshStatus,
      ),
    ];

    return Scaffold(
      body: IndexedStack(index: _tab, children: screens),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _tab,
        onDestinationSelected: (i) {
          setState(() => _tab = i);
          if (i != 0) _refreshStatus();
        },
        destinations: const [
          NavigationDestination(
            icon: Icon(Icons.mic_none_rounded),
            selectedIcon: Icon(Icons.mic_rounded),
            label: 'Agent',
          ),
          NavigationDestination(
            icon: Icon(Icons.dashboard_outlined),
            selectedIcon: Icon(Icons.dashboard_rounded),
            label: 'Dashboard',
          ),
          NavigationDestination(
            icon: Icon(Icons.settings_outlined),
            selectedIcon: Icon(Icons.settings_rounded),
            label: 'Settings',
          ),
        ],
      ),
    );
  }
}
