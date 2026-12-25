class ToolEvent {
  final String tool;
  final String status;
  final String summary;

  ToolEvent({
    required this.tool,
    required this.status,
    required this.summary,
  });

  factory ToolEvent.fromJson(Map<String, dynamic> json) => ToolEvent(
        tool: json['tool']?.toString() ?? '',
        status: json['status']?.toString() ?? 'ok',
        summary: json['summary']?.toString() ?? '',
      );
}

class PendingAction {
  final String id;
  final String toolName;
  final String summary;
  final String riskLevel;
  final Map<String, dynamic> arguments;
  String status;

  PendingAction({
    required this.id,
    required this.toolName,
    required this.summary,
    required this.riskLevel,
    required this.arguments,
    this.status = 'pending',
  });

  factory PendingAction.fromJson(Map<String, dynamic> json) => PendingAction(
        id: json['id']?.toString() ?? '',
        toolName: json['tool_name']?.toString() ?? '',
        summary: json['summary']?.toString() ?? '',
        riskLevel: json['risk_level']?.toString() ?? 'medium',
        arguments: (json['arguments'] is Map)
            ? Map<String, dynamic>.from(json['arguments'] as Map)
            : {},
        status: json['status']?.toString() ?? 'pending',
      );
}

class ChatAttachment {
  final String id;
  final String kind;
  final String filename;
  final String url;

  ChatAttachment({
    required this.id,
    required this.kind,
    required this.filename,
    required this.url,
  });

  factory ChatAttachment.fromJson(Map<String, dynamic> json) => ChatAttachment(
        id: json['id']?.toString() ?? '',
        kind: json['kind']?.toString() ?? 'image',
        filename: json['filename']?.toString() ?? 'file',
        url: json['url']?.toString() ?? '',
      );
}

class ChatMessage {
  final String id;
  final String role;
  final String text;
  final List<ChatAttachment> attachments;
  final List<ToolEvent> toolEvents;
  final List<PendingAction> pendingActions;
  final String? localImagePath;
  final bool isLocalAudio;
  final DateTime createdAt;

  ChatMessage({
    required this.id,
    required this.role,
    required this.text,
    this.attachments = const [],
    this.toolEvents = const [],
    this.pendingActions = const [],
    this.localImagePath,
    this.isLocalAudio = false,
    DateTime? createdAt,
  }) : createdAt = createdAt ?? DateTime.now();

  factory ChatMessage.fromJson(Map<String, dynamic> json) => ChatMessage(
        id: json['id']?.toString() ?? '',
        role: json['role']?.toString() ?? 'assistant',
        text: json['text']?.toString() ?? '',
        attachments: (json['attachments'] as List<dynamic>? ?? [])
            .map((e) => ChatAttachment.fromJson(Map<String, dynamic>.from(e as Map)))
            .toList(),
        toolEvents: (json['tool_events'] as List<dynamic>? ?? [])
            .map((e) => ToolEvent.fromJson(Map<String, dynamic>.from(e as Map)))
            .toList(),
        pendingActions: (json['pending_actions'] as List<dynamic>? ?? [])
            .map((e) => PendingAction.fromJson(Map<String, dynamic>.from(e as Map)))
            .toList(),
        createdAt: DateTime.tryParse(json['created_at']?.toString() ?? '') ?? DateTime.now(),
      );
}

class BackendStatus {
  final String mode;
  final String zohoDc;
  final bool zohoConnected;
  final bool zohoOauthConfigured;
  final String organizationId;
  final bool geminiConfigured;
  final String geminiModel;
  final int pendingActionsCount;

  BackendStatus({
    required this.mode,
    required this.zohoDc,
    required this.zohoConnected,
    required this.zohoOauthConfigured,
    required this.organizationId,
    required this.geminiConfigured,
    required this.geminiModel,
    required this.pendingActionsCount,
  });

  factory BackendStatus.fromJson(Map<String, dynamic> json) => BackendStatus(
        mode: json['mode']?.toString() ?? 'demo',
        zohoDc: json['zoho_dc']?.toString() ?? 'in',
        zohoConnected: json['zoho_connected'] == true,
        zohoOauthConfigured: json['zoho_oauth_configured'] == true,
        organizationId: json['organization_id']?.toString() ?? '',
        geminiConfigured: json['gemini_configured'] == true,
        geminiModel: json['gemini_model']?.toString() ?? 'gemini-2.5-flash',
        pendingActionsCount: (json['pending_actions_count'] as num?)?.toInt() ?? 0,
      );
}

class DashboardData {
  final String mode;
  final String organizationName;
  final String currencySymbol;
  final double totalReceivables;
  final double totalPayables;
  final int overdueInvoicesCount;
  final int lowStockCount;
  final int totalItems;
  final int totalContacts;
  final double expensesTotal;
  final List<Map<String, dynamic>> lowStockItems;
  final List<Map<String, dynamic>> recentInvoices;
  final List<Map<String, dynamic>> recentExpenses;

  DashboardData({
    required this.mode,
    required this.organizationName,
    required this.currencySymbol,
    required this.totalReceivables,
    required this.totalPayables,
    required this.overdueInvoicesCount,
    required this.lowStockCount,
    required this.totalItems,
    required this.totalContacts,
    required this.expensesTotal,
    required this.lowStockItems,
    required this.recentInvoices,
    required this.recentExpenses,
  });

  factory DashboardData.fromJson(Map<String, dynamic> json) => DashboardData(
        mode: json['mode']?.toString() ?? 'demo',
        organizationName: json['organization_name']?.toString() ?? 'Zoho Books',
        currencySymbol: json['currency_symbol']?.toString() ?? '₹',
        totalReceivables: (json['total_receivables'] as num?)?.toDouble() ?? 0,
        totalPayables: (json['total_payables'] as num?)?.toDouble() ?? 0,
        overdueInvoicesCount: (json['overdue_invoices_count'] as num?)?.toInt() ?? 0,
        lowStockCount: (json['low_stock_count'] as num?)?.toInt() ?? 0,
        totalItems: (json['total_items'] as num?)?.toInt() ?? 0,
        totalContacts: (json['total_contacts'] as num?)?.toInt() ?? 0,
        expensesTotal: (json['expenses_total'] as num?)?.toDouble() ?? 0,
        lowStockItems: (json['low_stock_items'] as List<dynamic>? ?? [])
            .map((e) => Map<String, dynamic>.from(e as Map))
            .toList(),
        recentInvoices: (json['recent_invoices'] as List<dynamic>? ?? [])
            .map((e) => Map<String, dynamic>.from(e as Map))
            .toList(),
        recentExpenses: (json['recent_expenses'] as List<dynamic>? ?? [])
            .map((e) => Map<String, dynamic>.from(e as Map))
            .toList(),
      );
}
