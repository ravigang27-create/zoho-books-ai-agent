import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';

import '../api_service.dart';
import '../app_settings.dart';
import '../models.dart';

class SettingsScreen extends StatefulWidget {
  final AppSettings settings;
  final BackendStatus? status;
  final Future<void> Function() onSettingsUpdated;

  const SettingsScreen({
    super.key,
    required this.settings,
    required this.status,
    required this.onSettingsUpdated,
  });

  @override
  State<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends State<SettingsScreen> {
  late TextEditingController _urlCtrl;
  late TextEditingController _tokenCtrl;
  late String _language;
  late bool _ttsEnabled;
  bool _saving = false;

  @override
  void initState() {
    super.initState();
    _urlCtrl = TextEditingController(text: widget.settings.backendUrl);
    _tokenCtrl = TextEditingController(text: widget.settings.appToken);
    _language = widget.settings.languageMode;
    _ttsEnabled = widget.settings.ttsEnabled;
  }

  @override
  void dispose() {
    _urlCtrl.dispose();
    _tokenCtrl.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    setState(() => _saving = true);
    widget.settings.backendUrl = _urlCtrl.text.trim();
    widget.settings.appToken = _tokenCtrl.text.trim();
    widget.settings.languageMode = _language;
    widget.settings.ttsEnabled = _ttsEnabled;
    await widget.settings.save();
    await widget.onSettingsUpdated();
    if (mounted) {
      setState(() => _saving = false);
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Settings saved & connection checked.')),
      );
    }
  }

  Future<void> _openZohoLogin() async {
    final uri = Uri.parse(ApiService(widget.settings).zohoLoginUrl());
    final ok = await launchUrl(uri, mode: LaunchMode.externalApplication);
    if (!ok && mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Could not open browser for: $uri')),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = widget.status;
    return Scaffold(
      appBar: AppBar(
        title: const Text('Settings / सेटिंग्ज', style: TextStyle(fontWeight: FontWeight.w700)),
      ),
      body: ListView(
        padding: const EdgeInsets.all(14),
        children: [
          // Connection status card
          Card(
            elevation: 0,
            color: (s != null) ? Colors.teal.shade50 : Colors.red.shade50,
            child: Padding(
              padding: const EdgeInsets.all(14),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Icon(
                        s != null ? Icons.check_circle_outline : Icons.error_outline,
                        color: s != null ? Colors.teal.shade800 : Colors.red.shade700,
                      ),
                      const SizedBox(width: 8),
                      Text(
                        s != null
                            ? 'Connected (${s.mode.toUpperCase()} • zoho.${s.zohoDc})'
                            : 'Backend unreachable',
                        style: const TextStyle(fontWeight: FontWeight.w700),
                      ),
                    ],
                  ),
                  if (s != null) ...[
                    const SizedBox(height: 6),
                    Text('Gemini AI: ${s.geminiConfigured ? "Active (${s.geminiModel})" : "Demo Rules Mode"}'),
                    Text('Zoho Books OAuth: ${s.zohoConnected ? "Connected" : "Not connected yet"}'),
                    if (s.organizationId.isNotEmpty) Text('Org ID: ${s.organizationId}'),
                  ],
                  const SizedBox(height: 10),
                  FilledButton.icon(
                    onPressed: _openZohoLogin,
                    icon: const Icon(Icons.link),
                    label: const Text('Connect Zoho Books (OAuth)'),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 14),
          // 24x7 info banner
          Card(
            elevation: 0,
            color: Colors.indigo.shade50,
            child: const Padding(
              padding: EdgeInsets.all(12),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Icon(Icons.cloud_done_outlined, color: Colors.indigo),
                  SizedBox(width: 10),
                  Expanded(
                    child: Text(
                      'स्क्रीन बंद किंवा मोबाईल बंद असतानाही काम चालू राहण्यासाठी बॅकएंड सर्व्हर क्लाउडवर (24x7 HTTPS) होस्ट करा आणि खाली त्याची URL टाका.',
                      style: TextStyle(fontSize: 12.5, height: 1.35),
                    ),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 16),
          TextField(
            controller: _urlCtrl,
            decoration: const InputDecoration(
              labelText: 'Backend Server URL',
              hintText: 'https://your-agent.onrender.com',
              border: OutlineInputBorder(),
            ),
          ),
          const SizedBox(height: 12),
          TextField(
            controller: _tokenCtrl,
            obscureText: true,
            decoration: const InputDecoration(
              labelText: 'Optional App Auth Token (X-App-Token)',
              border: OutlineInputBorder(),
            ),
          ),
          const SizedBox(height: 16),
          const Text('Language / भाषा', style: TextStyle(fontWeight: FontWeight.w600)),
          const SizedBox(height: 8),
          SegmentedButton<String>(
            segments: const [
              ButtonSegment(value: 'auto', label: Text('Auto')),
              ButtonSegment(value: 'mr', label: Text('मराठी')),
              ButtonSegment(value: 'en', label: Text('English')),
            ],
            selected: {_language},
            onSelectionChanged: (val) => setState(() => _language = val.first),
          ),
          const SizedBox(height: 10),
          SwitchListTile(
            contentPadding: EdgeInsets.zero,
            title: const Text('Speak replies aloud (आवाजात उत्तर द्या)'),
            subtitle: const Text('Uses Marathi/English Text-to-Speech'),
            value: _ttsEnabled,
            onChanged: (v) => setState(() => _ttsEnabled = v),
          ),
          const SizedBox(height: 14),
          FilledButton(
            onPressed: _saving ? null : _save,
            child: _saving
                ? const SizedBox(
                    width: 18,
                    height: 18,
                    child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                  )
                : const Text('Save & Test Connection'),
          ),
        ],
      ),
    );
  }
}
