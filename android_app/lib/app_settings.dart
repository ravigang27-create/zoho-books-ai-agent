import 'package:shared_preferences/shared_preferences.dart';

class AppSettings {
  static const _kBackendUrl = 'backend_url';
  static const _kAppToken = 'app_token';
  static const _kLanguage = 'language_mode';
  static const _kTtsEnabled = 'tts_enabled';
  static const _kConversationId = 'conversation_id';

  // Default Android emulator loopback to host machine; user edits this to their
  // cloud HTTPS server URL (e.g., https://my-zoho-agent.onrender.com) for 24x7 use.
  String backendUrl;
  String appToken;
  String languageMode; // 'auto', 'mr', 'en'
  bool ttsEnabled;
  String? conversationId;

  AppSettings({
    this.backendUrl = 'http://10.0.2.2:8000',
    this.appToken = '',
    this.languageMode = 'auto',
    this.ttsEnabled = true,
    this.conversationId,
  });

  String get normalizedUrl {
    final trimmed = backendUrl.trim();
    return trimmed.endsWith('/') ? trimmed.substring(0, trimmed.length - 1) : trimmed;
  }

  static Future<AppSettings> load() async {
    final prefs = await SharedPreferences.getInstance();
    return AppSettings(
      backendUrl: prefs.getString(_kBackendUrl) ?? 'http://10.0.2.2:8000',
      appToken: prefs.getString(_kAppToken) ?? '',
      languageMode: prefs.getString(_kLanguage) ?? 'auto',
      ttsEnabled: prefs.getBool(_kTtsEnabled) ?? true,
      conversationId: prefs.getString(_kConversationId),
    );
  }

  Future<void> save() async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_kBackendUrl, normalizedUrl);
    await prefs.setString(_kAppToken, appToken.trim());
    await prefs.setString(_kLanguage, languageMode);
    await prefs.setBool(_kTtsEnabled, ttsEnabled);
    if (conversationId != null && conversationId!.isNotEmpty) {
      await prefs.setString(_kConversationId, conversationId!);
    } else {
      await prefs.remove(_kConversationId);
    }
  }
}
