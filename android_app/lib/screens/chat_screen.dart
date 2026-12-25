import 'dart:async';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_tts/flutter_tts.dart';
import 'package:image_picker/image_picker.dart';
import 'package:path_provider/path_provider.dart';
import 'package:permission_handler/permission_handler.dart';
import 'package:record/record.dart';

import '../api_service.dart';
import '../app_settings.dart';
import '../models.dart';

class ChatScreen extends StatefulWidget {
  final AppSettings settings;
  final BackendStatus? status;
  final VoidCallback onRefreshStatus;

  const ChatScreen({
    super.key,
    required this.settings,
    required this.status,
    required this.onRefreshStatus,
  });

  @override
  State<ChatScreen> createState() => _ChatScreenState();
}

class _ChatScreenState extends State<ChatScreen> {
  final TextEditingController _textController = TextEditingController();
  final ScrollController _scrollController = ScrollController();
  final ImagePicker _picker = ImagePicker();
  final AudioRecorder _recorder = AudioRecorder();
  final FlutterTts _tts = FlutterTts();

  final List<ChatMessage> _messages = [];
  File? _pendingImage;
  bool _sending = false;
  bool _recording = false;
  int _recordSeconds = 0;
  Timer? _recordTimer;
  String? _busyActionId;

  @override
  void initState() {
    super.initState();
    _initTts();
    _loadHistoryOrWelcome();
  }

  Future<void> _initTts() async {
    try {
      await _tts.setSpeechRate(0.5);
      await _tts.setVolume(1.0);
    } catch (_) {}
  }

  Future<void> _loadHistoryOrWelcome() async {
    final cid = widget.settings.conversationId;
    if (cid != null && cid.isNotEmpty) {
      try {
        final history = await ApiService(widget.settings).fetchMessages(cid);
        if (history.isNotEmpty && mounted) {
          setState(() => _messages.addAll(history));
          _scrollToBottom();
          return;
        }
      } catch (_) {}
    }
    if (mounted) {
      setState(() {
        _messages.add(
          ChatMessage(
            id: 'welcome',
            role: 'assistant',
            text:
                'नमस्कार! मी तुमचा **Zoho Books AI Agent** आहे.\n\nतुम्ही मला मराठी किंवा इंग्रजीमध्ये **बोलू**, **टाईप करू**, किंवा बिलाचा / वस्तूचा **फोटो पाठवू** शकता.\n\nHello! Ask me to add inventory, check stock, create invoices, record bills/expenses, or pull P&L reports.',
          ),
        );
      });
    }
  }

  @override
  void dispose() {
    _recordTimer?.cancel();
    _recorder.dispose();
    _tts.stop();
    _textController.dispose();
    _scrollController.dispose();
    super.dispose();
  }

  void _scrollToBottom() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_scrollController.hasClients) {
        _scrollController.animateTo(
          _scrollController.position.maxScrollExtent + 120,
          duration: const Duration(milliseconds: 280),
          curve: Curves.easeOut,
        );
      }
    });
  }

  Future<void> _speakIfEnabled(String text) async {
    if (!widget.settings.ttsEnabled) return;
    await _speak(text);
  }

  Future<void> _speak(String text) async {
    try {
      final clean = text.replaceAll('*', '').replaceAll('#', '');
      final hasMarathi = RegExp(r'[\u0900-\u097F]').hasMatch(clean);
      await _tts.setLanguage(hasMarathi ? 'mr-IN' : 'en-IN');
      await _tts.stop();
      await _tts.speak(clean);
    } catch (_) {}
  }

  Future<void> _pickImage(ImageSource source) async {
    final perm = source == ImageSource.camera
        ? await Permission.camera.request()
        : await Permission.photos.request();
    if (perm.isPermanentlyDenied && mounted) {
      _showSnack('Please allow camera/photo permission in Android Settings.');
      return;
    }
    try {
      final picked = await _picker.pickImage(
        source: source,
        maxWidth: 1800,
        maxHeight: 1800,
        imageQuality: 85,
      );
      if (picked != null && mounted) {
        setState(() => _pendingImage = File(picked.path));
      }
    } catch (e) {
      _showSnack('Could not pick image: $e');
    }
  }

  Future<void> _toggleRecording() async {
    if (_sending) return;
    if (_recording) {
      _recordTimer?.cancel();
      final path = await _recorder.stop();
      setState(() {
        _recording = false;
        _recordSeconds = 0;
      });
      if (path != null && path.isNotEmpty) {
        await _send(audioFile: File(path));
      }
      return;
    }

    final micPerm = await Permission.microphone.request();
    if (!micPerm.isGranted) {
      _showSnack('माईकची परवानगी द्या (Microphone permission required).');
      return;
    }

    final ok = await _recorder.hasPermission();
    if (!ok) {
      _showSnack('Microphone permission unavailable.');
      return;
    }

    final dir = await getTemporaryDirectory();
    final outPath = '${dir.path}/voice_${DateTime.now().millisecondsSinceEpoch}.m4a';
    await _recorder.start(const RecordConfig(encoder: AudioEncoder.aacLc), path: outPath);
    setState(() {
      _recording = true;
      _recordSeconds = 0;
    });
    _recordTimer?.cancel();
    _recordTimer = Timer.periodic(const Duration(seconds: 1), (_) {
      if (mounted && _recording) {
        setState(() => _recordSeconds++);
      }
    });
  }

  Future<void> _send({String? overrideText, File? audioFile}) async {
    final text = (overrideText ?? _textController.text).trim();
    final image = _pendingImage;
    if (text.isEmpty && image == null && audioFile == null) return;
    if (_sending) return;

    await _tts.stop();
    setState(() {
      _sending = true;
      _textController.clear();
      _pendingImage = null;
      _messages.add(
        ChatMessage(
          id: 'local_${DateTime.now().millisecondsSinceEpoch}',
          role: 'user',
          text: text.isNotEmpty
              ? text
              : (audioFile != null && image != null
                  ? 'Voice + Photo sent'
                  : (audioFile != null ? 'Voice message sent' : 'Photo sent')),
          localImagePath: image?.path,
          isLocalAudio: audioFile != null,
        ),
      );
    });
    _scrollToBottom();

    try {
      final res = await ApiService(widget.settings).sendMessage(
        text: text,
        conversationId: widget.settings.conversationId,
        imageFile: image,
        audioFile: audioFile,
      );
      if (res.conversationId.isNotEmpty && widget.settings.conversationId != res.conversationId) {
        widget.settings.conversationId = res.conversationId;
        await widget.settings.save();
      }
      if (!mounted) return;
      setState(() {
        _messages.add(res.message);
      });
      _scrollToBottom();
      widget.onRefreshStatus();
      await _speakIfEnabled(res.message.text);
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _messages.add(
          ChatMessage(
            id: 'err_${DateTime.now().millisecondsSinceEpoch}',
            role: 'assistant',
            text:
                'सर्व्हरशी संपर्क झाला नाही (Could not reach backend):\n$e\n\nSettings टॅबमध्ये Backend URL तपासा.',
          ),
        );
      });
      _scrollToBottom();
    } finally {
      if (mounted) setState(() => _sending = false);
    }
  }

  Future<void> _handlePendingDecision(PendingAction action, bool approve) async {
    setState(() => _busyActionId = action.id);
    try {
      final api = ApiService(widget.settings);
      if (approve) {
        await api.confirmAction(action.id);
      } else {
        await api.rejectAction(action.id);
      }
      if (!mounted) return;
      setState(() {
        action.status = approve ? 'executed' : 'rejected';
        _messages.add(
          ChatMessage(
            id: 'res_${DateTime.now().millisecondsSinceEpoch}',
            role: 'assistant',
            text: approve
                ? 'मंजूर व पूर्ण झाले: ${action.summary}'
                : 'रद्द केले: ${action.summary}',
          ),
        );
      });
      _scrollToBottom();
      widget.onRefreshStatus();
    } catch (e) {
      _showSnack('Action failed: $e');
    } finally {
      if (mounted) setState(() => _busyActionId = null);
    }
  }

  Future<void> _startNewChat() async {
    await _tts.stop();
    widget.settings.conversationId = null;
    await widget.settings.save();
    setState(() {
      _messages.clear();
    });
    await _loadHistoryOrWelcome();
  }

  void _showSnack(String msg) {
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(msg)));
  }

  @override
  Widget build(BuildContext context) {
    final isDemo = (widget.status?.mode ?? 'demo') == 'demo';
    return Scaffold(
      appBar: AppBar(
        title: Row(
          children: [
            const Icon(Icons.auto_awesome, color: Color(0xFF0F766E), size: 22),
            const SizedBox(width: 8),
            const Text('Zoho Books AI', style: TextStyle(fontWeight: FontWeight.w700)),
            const SizedBox(width: 8),
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
              decoration: BoxDecoration(
                color: isDemo ? Colors.amber.shade100 : Colors.green.shade100,
                borderRadius: BorderRadius.circular(12),
              ),
              child: Text(
                isDemo ? 'DEMO' : 'LIVE',
                style: TextStyle(
                  fontSize: 10,
                  fontWeight: FontWeight.w800,
                  color: isDemo ? Colors.amber.shade900 : Colors.green.shade900,
                ),
              ),
            ),
          ],
        ),
        actions: [
          IconButton(
            tooltip: 'Stop voice reply',
            icon: const Icon(Icons.volume_off_outlined),
            onPressed: () => _tts.stop(),
          ),
          IconButton(
            tooltip: 'New chat',
            icon: const Icon(Icons.add_comment_outlined),
            onPressed: _startNewChat,
          ),
        ],
      ),
      body: Column(
        children: [
          // Quick bilingual action chips
          SingleChildScrollView(
            scrollDirection: Axis.horizontal,
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
            child: Row(
              children: [
                _QuickChip(
                  icon: Icons.inventory_2_outlined,
                  label: 'कमी स्टॉक / Low Stock',
                  onTap: () => _send(overrideText: 'कमी स्टॉक दाखवा'),
                ),
                const SizedBox(width: 8),
                _QuickChip(
                  icon: Icons.receipt_long_outlined,
                  label: 'इनव्हॉईस / Invoices',
                  onTap: () => _send(overrideText: 'List unpaid invoices'),
                ),
                const SizedBox(width: 8),
                _QuickChip(
                  icon: Icons.bar_chart_outlined,
                  label: 'नफा-तोटा / P&L',
                  onTap: () => _send(overrideText: 'नफा-तोटा रिपोर्ट सांगा'),
                ),
                const SizedBox(width: 8),
                _QuickChip(
                  icon: Icons.camera_alt_outlined,
                  label: 'बिल फोटो / Scan Bill',
                  onTap: () => _pickImage(ImageSource.camera),
                ),
              ],
            ),
          ),
          const Divider(height: 1),
          // Messages list
          Expanded(
            child: ListView.builder(
              controller: _scrollController,
              padding: const EdgeInsets.fromLTRB(12, 12, 12, 12),
              itemCount: _messages.length + (_sending ? 1 : 0),
              itemBuilder: (context, index) {
                if (_sending && index == _messages.length) {
                  return const _ThinkingBubble();
                }
                final msg = _messages[index];
                return _MessageBubble(
                  message: msg,
                  busyActionId: _busyActionId,
                  onSpeak: () => _speak(msg.text),
                  onDecision: _handlePendingDecision,
                );
              },
            ),
          ),
          // Pending image preview strip
          if (_pendingImage != null)
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
              color: Colors.teal.shade50,
              child: Row(
                children: [
                  ClipRRect(
                    borderRadius: BorderRadius.circular(8),
                    child: Image.file(_pendingImage!, width: 48, height: 48, fit: BoxFit.cover),
                  ),
                  const SizedBox(width: 10),
                  const Expanded(
                    child: Text(
                      'फोटो तयार आहे — संदेश बोला किंवा पाठवा\nPhoto attached — add note or send',
                      style: TextStyle(fontSize: 12),
                    ),
                  ),
                  IconButton(
                    icon: const Icon(Icons.close),
                    onPressed: () => setState(() => _pendingImage = null),
                  ),
                ],
              ),
            ),
          // Recording indicator bar
          if (_recording)
            Container(
              width: double.infinity,
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
              color: Colors.red.shade50,
              child: Row(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  const Icon(Icons.fiber_manual_record, color: Colors.red, size: 16),
                  const SizedBox(width: 8),
                  Text(
                    'ऐकत आहे... ${_recordSeconds}s  (थांबवून पाठवण्यासाठी माईक दाबा)',
                    style: TextStyle(color: Colors.red.shade900, fontWeight: FontWeight.w600),
                  ),
                ],
              ),
            ),
          // Composer bar
          SafeArea(
            top: false,
            child: Container(
              padding: const EdgeInsets.fromLTRB(8, 8, 8, 10),
              decoration: BoxDecoration(
                color: Theme.of(context).colorScheme.surface,
                boxShadow: [
                  BoxShadow(
                    color: Colors.black.withValues(alpha: 0.06),
                    blurRadius: 8,
                    offset: const Offset(0, -2),
                  ),
                ],
              ),
              child: Row(
                children: [
                  IconButton(
                    tooltip: 'Take photo',
                    icon: const Icon(Icons.camera_alt_outlined),
                    onPressed: _recording ? null : () => _pickImage(ImageSource.camera),
                  ),
                  IconButton(
                    tooltip: 'Gallery',
                    icon: const Icon(Icons.photo_library_outlined),
                    onPressed: _recording ? null : () => _pickImage(ImageSource.gallery),
                  ),
                  Expanded(
                    child: TextField(
                      controller: _textController,
                      minLines: 1,
                      maxLines: 4,
                      textInputAction: TextInputAction.send,
                      onSubmitted: (_) => _send(),
                      decoration: InputDecoration(
                        hintText: 'मराठी किंवा English मध्ये बोला/लिहा...',
                        isDense: true,
                        filled: true,
                        fillColor: Colors.grey.shade100,
                        border: OutlineInputBorder(
                          borderRadius: BorderRadius.circular(24),
                          borderSide: BorderSide.none,
                        ),
                        contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
                      ),
                    ),
                  ),
                  const SizedBox(width: 6),
                  // Mic button (big tactile primary control)
                  GestureDetector(
                    onTap: _toggleRecording,
                    child: AnimatedContainer(
                      duration: const Duration(milliseconds: 200),
                      width: 46,
                      height: 46,
                      decoration: BoxDecoration(
                        color: _recording ? Colors.red.shade600 : const Color(0xFF0F766E),
                        shape: BoxShape.circle,
                      ),
                      child: Icon(
                        _recording ? Icons.stop_rounded : Icons.mic_rounded,
                        color: Colors.white,
                        size: 24,
                      ),
                    ),
                  ),
                  const SizedBox(width: 4),
                  IconButton(
                    tooltip: 'Send',
                    icon: const Icon(Icons.send_rounded, color: Color(0xFF0F766E)),
                    onPressed: _sending || _recording ? null : () => _send(),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _QuickChip extends StatelessWidget {
  final IconData icon;
  final String label;
  final VoidCallback onTap;

  const _QuickChip({required this.icon, required this.label, required this.onTap});

  @override
  Widget build(BuildContext context) {
    return ActionChip(
      avatar: Icon(icon, size: 16, color: const Color(0xFF0F766E)),
      label: Text(label, style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w500)),
      onPressed: onTap,
      backgroundColor: Colors.teal.shade50,
      side: BorderSide(color: Colors.teal.shade100),
    );
  }
}

class _ThinkingBubble extends StatelessWidget {
  const _ThinkingBubble();

  @override
  Widget build(BuildContext context) {
    return Align(
      alignment: Alignment.centerLeft,
      child: Container(
        margin: const EdgeInsets.only(bottom: 10),
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
        decoration: BoxDecoration(
          color: Colors.grey.shade100,
          borderRadius: BorderRadius.circular(16),
        ),
        child: const Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            SizedBox(
              width: 14,
              height: 14,
              child: CircularProgressIndicator(strokeWidth: 2, color: Color(0xFF0F766E)),
            ),
            SizedBox(width: 10),
            Text('Zoho Books वर काम सुरू आहे...', style: TextStyle(fontSize: 13)),
          ],
        ),
      ),
    );
  }
}

class _MessageBubble extends StatelessWidget {
  final ChatMessage message;
  final String? busyActionId;
  final VoidCallback onSpeak;
  final void Function(PendingAction action, bool approve) onDecision;

  const _MessageBubble({
    required this.message,
    required this.busyActionId,
    required this.onSpeak,
    required this.onDecision,
  });

  @override
  Widget build(BuildContext context) {
    final isUser = message.role == 'user';
    final bg = isUser ? const Color(0xFF0F766E) : Colors.grey.shade100;
    final fg = isUser ? Colors.white : Colors.black87;

    return Align(
      alignment: isUser ? Alignment.centerRight : Alignment.centerLeft,
      child: ConstrainedBox(
        constraints: BoxConstraints(maxWidth: MediaQuery.of(context).size.width * 0.84),
        child: Column(
          crossAxisAlignment: isUser ? CrossAxisAlignment.end : CrossAxisAlignment.start,
          children: [
            Container(
              margin: const EdgeInsets.only(bottom: 8),
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
              decoration: BoxDecoration(
                color: bg,
                borderRadius: BorderRadius.only(
                  topLeft: const Radius.circular(16),
                  topRight: const Radius.circular(16),
                  bottomLeft: Radius.circular(isUser ? 16 : 4),
                  bottomRight: Radius.circular(isUser ? 4 : 16),
                ),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  if (message.localImagePath != null)
                    Padding(
                      padding: const EdgeInsets.only(bottom: 8),
                      child: ClipRRect(
                        borderRadius: BorderRadius.circular(10),
                        child: Image.file(
                          File(message.localImagePath!),
                          width: 200,
                          height: 150,
                          fit: BoxFit.cover,
                        ),
                      ),
                    ),
                  if (message.isLocalAudio)
                    Padding(
                      padding: const EdgeInsets.only(bottom: 6),
                      child: Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Icon(Icons.graphic_eq, size: 16, color: fg),
                          const SizedBox(width: 6),
                          Text('Voice clip', style: TextStyle(color: fg, fontSize: 12)),
                        ],
                      ),
                    ),
                  Text(
                    message.text.replaceAll('**', ''),
                    style: TextStyle(color: fg, fontSize: 14.5, height: 1.38),
                  ),
                  if (!isUser)
                    Padding(
                      padding: const EdgeInsets.only(top: 6),
                      child: Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          InkWell(
                            onTap: onSpeak,
                            child: Icon(Icons.volume_up_outlined, size: 16, color: Colors.teal.shade700),
                          ),
                        ],
                      ),
                    ),
                ],
              ),
            ),
            if (message.toolEvents.isNotEmpty)
              Padding(
                padding: const EdgeInsets.only(bottom: 8),
                child: Wrap(
                  spacing: 6,
                  runSpacing: 4,
                  children: message.toolEvents.map((ev) {
                    final ok = ev.status == 'ok';
                    final waiting = ev.status == 'awaiting_confirmation';
                    final color = ok ? Colors.teal : (waiting ? Colors.orange : Colors.red);
                    return Container(
                      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                      decoration: BoxDecoration(
                        color: color.withValues(alpha: 0.12),
                        borderRadius: BorderRadius.circular(10),
                        border: Border.all(color: color.withValues(alpha: 0.35)),
                      ),
                      child: Text(
                        '${ev.tool}: ${ev.summary}',
                        style: TextStyle(fontSize: 10.5, color: color.shade900),
                      ),
                    );
                  }).toList(),
                ),
              ),
            for (final action in message.pendingActions)
              _ConfirmationCard(
                action: action,
                busy: busyActionId == action.id,
                onApprove: () => onDecision(action, true),
                onReject: () => onDecision(action, false),
              ),
          ],
        ),
      ),
    );
  }
}

class _ConfirmationCard extends StatelessWidget {
  final PendingAction action;
  final bool busy;
  final VoidCallback onApprove;
  final VoidCallback onReject;

  const _ConfirmationCard({
    required this.action,
    required this.busy,
    required this.onApprove,
    required this.onReject,
  });

  @override
  Widget build(BuildContext context) {
    final isPending = action.status == 'pending';
    final isHigh = action.riskLevel == 'high';
    final accent = isHigh ? Colors.red.shade700 : Colors.orange.shade800;

    return Card(
      margin: const EdgeInsets.only(bottom: 10),
      elevation: 0,
      color: isHigh ? Colors.red.shade50 : Colors.orange.shade50,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(14),
        side: BorderSide(color: accent.withValues(alpha: 0.35)),
      ),
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(Icons.shield_outlined, size: 18, color: accent),
                const SizedBox(width: 6),
                Text(
                  isPending
                      ? 'परवानगी हवी / Confirm Action'
                      : (action.status == 'executed' ? '✓ पूर्ण झाले / Executed' : '✕ रद्द / Cancelled'),
                  style: TextStyle(fontWeight: FontWeight.w700, color: accent, fontSize: 13),
                ),
              ],
            ),
            const SizedBox(height: 6),
            Text(action.summary, style: const TextStyle(fontSize: 13.5, fontWeight: FontWeight.w500)),
            if (isPending) ...[
              const SizedBox(height: 10),
              Row(
                children: [
                  Expanded(
                    child: OutlinedButton(
                      onPressed: busy ? null : onReject,
                      child: const Text('रद्द करा / Cancel'),
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: FilledButton(
                      style: FilledButton.styleFrom(backgroundColor: accent),
                      onPressed: busy ? null : onApprove,
                      child: busy
                          ? const SizedBox(
                              width: 16,
                              height: 16,
                              child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                            )
                          : const Text('मंजूर / Confirm'),
                    ),
                  ),
                ],
              ),
            ],
          ],
        ),
      ),
    );
  }
}
