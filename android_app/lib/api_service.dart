import 'dart:convert';
import 'dart:io';

import 'package:http/http.dart' as http;
import 'package:http_parser/http_parser.dart';

import 'app_settings.dart';
import 'models.dart';

class ChatResponsePayload {
  final String conversationId;
  final String mode;
  final String aiMode;
  final ChatMessage message;

  ChatResponsePayload({
    required this.conversationId,
    required this.mode,
    required this.aiMode,
    required this.message,
  });
}

class ApiService {
  final AppSettings settings;

  ApiService(this.settings);

  Map<String, String> _headers() {
    final h = <String, String>{};
    if (settings.appToken.trim().isNotEmpty) {
      h['X-App-Token'] = settings.appToken.trim();
    }
    return h;
  }

  Uri _uri(String path) => Uri.parse('${settings.normalizedUrl}$path');

  Future<BackendStatus> fetchStatus() async {
    final resp = await http
        .get(_uri('/api/status'), headers: _headers())
        .timeout(const Duration(seconds: 12));
    if (resp.statusCode != 200) {
      throw Exception('Status check failed (${resp.statusCode}): ${resp.body}');
    }
    return BackendStatus.fromJson(jsonDecode(resp.body) as Map<String, dynamic>);
  }

  Future<DashboardData> fetchDashboard() async {
    final resp = await http
        .get(_uri('/api/dashboard'), headers: _headers())
        .timeout(const Duration(seconds: 20));
    if (resp.statusCode != 200) {
      throw Exception('Dashboard failed (${resp.statusCode}): ${resp.body}');
    }
    return DashboardData.fromJson(jsonDecode(resp.body) as Map<String, dynamic>);
  }

  Future<List<ChatMessage>> fetchMessages(String conversationId) async {
    final resp = await http
        .get(_uri('/api/conversations/$conversationId/messages'), headers: _headers())
        .timeout(const Duration(seconds: 15));
    if (resp.statusCode != 200) {
      return [];
    }
    final data = jsonDecode(resp.body) as Map<String, dynamic>;
    final list = data['messages'] as List<dynamic>? ?? [];
    return list
        .map((e) => ChatMessage.fromJson(Map<String, dynamic>.from(e as Map)))
        .toList();
  }

  Future<ChatResponsePayload> sendMessage({
    String text = '',
    String? conversationId,
    File? imageFile,
    File? audioFile,
  }) async {
    final req = http.MultipartRequest('POST', _uri('/api/chat'));
    req.headers.addAll(_headers());
    req.fields['message'] = text;
    req.fields['language'] = settings.languageMode;
    if (conversationId != null && conversationId.isNotEmpty) {
      req.fields['conversation_id'] = conversationId;
    }

    if (imageFile != null && await imageFile.exists()) {
      final ext = imageFile.path.split('.').last.toLowerCase();
      final subtype = ext == 'png' ? 'png' : (ext == 'webp' ? 'webp' : 'jpeg');
      req.files.add(
        await http.MultipartFile.fromPath(
          'image',
          imageFile.path,
          contentType: MediaType('image', subtype),
        ),
      );
    }

    if (audioFile != null && await audioFile.exists()) {
      final ext = audioFile.path.split('.').last.toLowerCase();
      final subtype = ext == 'wav' ? 'wav' : (ext == 'ogg' ? 'ogg' : 'mp4');
      req.files.add(
        await http.MultipartFile.fromPath(
          'audio',
          audioFile.path,
          contentType: MediaType('audio', subtype),
        ),
      );
    }

    final streamed = await req.send().timeout(const Duration(seconds: 90));
    final body = await streamed.stream.bytesToString();
    if (streamed.statusCode != 200) {
      throw Exception('Agent error (${streamed.statusCode}): $body');
    }
    final json = jsonDecode(body) as Map<String, dynamic>;
    return ChatResponsePayload(
      conversationId: json['conversation_id']?.toString() ?? '',
      mode: json['mode']?.toString() ?? 'demo',
      aiMode: json['ai_mode']?.toString() ?? 'demo_rules',
      message: ChatMessage.fromJson(Map<String, dynamic>.from(json['message'] as Map)),
    );
  }

  Future<Map<String, dynamic>> confirmAction(String actionId) async {
    final resp = await http
        .post(_uri('/api/actions/$actionId/confirm'), headers: _headers())
        .timeout(const Duration(seconds: 30));
    if (resp.statusCode != 200) {
      throw Exception('Confirm failed (${resp.statusCode}): ${resp.body}');
    }
    return jsonDecode(resp.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> rejectAction(String actionId) async {
    final resp = await http
        .post(_uri('/api/actions/$actionId/reject'), headers: _headers())
        .timeout(const Duration(seconds: 15));
    if (resp.statusCode != 200) {
      throw Exception('Reject failed (${resp.statusCode}): ${resp.body}');
    }
    return jsonDecode(resp.body) as Map<String, dynamic>;
  }

  String zohoLoginUrl() => '${settings.normalizedUrl}/auth/zoho/login';
}
