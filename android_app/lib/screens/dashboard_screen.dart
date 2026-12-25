import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../api_service.dart';
import '../app_settings.dart';
import '../models.dart';

class DashboardScreen extends StatefulWidget {
  final AppSettings settings;

  const DashboardScreen({super.key, required this.settings});

  @override
  State<DashboardScreen> createState() => _DashboardScreenState();
}

class _DashboardScreenState extends State<DashboardScreen> {
  DashboardData? _data;
  String? _error;
  bool _loading = true;
  final _inr = NumberFormat('#,##,###.##', 'en_IN');

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final d = await ApiService(widget.settings).fetchDashboard();
      if (mounted) setState(() => _data = d);
    } catch (e) {
      if (mounted) setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Dashboard / हिशोब', style: TextStyle(fontWeight: FontWeight.w700)),
        actions: [
          IconButton(icon: const Icon(Icons.refresh), onPressed: _load),
        ],
      ),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : _error != null
              ? Center(
                  child: Padding(
                    padding: const EdgeInsets.all(24),
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        const Icon(Icons.cloud_off_outlined, size: 48, color: Colors.grey),
                        const SizedBox(height: 12),
                        Text('Could not load Zoho Books summary:\n$_error', textAlign: TextAlign.center),
                        const SizedBox(height: 12),
                        FilledButton(onPressed: _load, child: const Text('Retry')),
                      ],
                    ),
                  ),
                )
              : RefreshIndicator(
                  onRefresh: _load,
                  child: ListView(
                    padding: const EdgeInsets.all(14),
                    children: [
                      if (_data != null) ...[
                        Text(
                          _data!.organizationName,
                          style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700),
                        ),
                        const SizedBox(height: 4),
                        Text(
                          _data!.mode == 'demo'
                              ? 'Demo Mode डेटा — Settings मधून खरे Zoho Books जोडा'
                              : 'Live Zoho Books Data',
                          style: TextStyle(fontSize: 12, color: Colors.grey.shade700),
                        ),
                        const SizedBox(height: 14),
                        GridView.count(
                          crossAxisCount: 2,
                          shrinkWrap: true,
                          physics: const NeverScrollableScrollPhysics(),
                          mainAxisSpacing: 10,
                          crossAxisSpacing: 10,
                          childAspectRatio: 1.45,
                          children: [
                            _KpiCard(
                              title: 'येणे बाकी (Receivable)',
                              value: '${_data!.currencySymbol}${_inr.format(_data!.totalReceivables)}',
                              color: Colors.teal,
                              icon: Icons.south_west,
                            ),
                            _KpiCard(
                              title: 'देणे बाकी (Payable)',
                              value: '${_data!.currencySymbol}${_inr.format(_data!.totalPayables)}',
                              color: Colors.orange,
                              icon: Icons.north_east,
                            ),
                            _KpiCard(
                              title: 'खर्च (Expenses)',
                              value: '${_data!.currencySymbol}${_inr.format(_data!.expensesTotal)}',
                              color: Colors.indigo,
                              icon: Icons.account_balance_wallet_outlined,
                            ),
                            _KpiCard(
                              title: 'कमी स्टॉक (Low Stock)',
                              value: '${_data!.lowStockCount} / ${_data!.totalItems}',
                              color: _data!.lowStockCount > 0 ? Colors.red : Colors.green,
                              icon: Icons.inventory_2_outlined,
                            ),
                          ],
                        ),
                        const SizedBox(height: 18),
                        if (_data!.lowStockItems.isNotEmpty) ...[
                          const Text(
                            'कमी स्टॉक आयटम्स (Low Stock Alerts)',
                            style: TextStyle(fontSize: 15, fontWeight: FontWeight.w700),
                          ),
                          const SizedBox(height: 8),
                          for (final item in _data!.lowStockItems)
                            Card(
                              elevation: 0,
                              color: Colors.red.shade50,
                              margin: const EdgeInsets.only(bottom: 8),
                              child: ListTile(
                                dense: true,
                                leading: const Icon(Icons.warning_amber_rounded, color: Colors.red),
                                title: Text(item['name']?.toString() ?? ''),
                                subtitle: Text('SKU: ${item['sku'] ?? '-'} • Rate: ₹${item['rate'] ?? 0}'),
                                trailing: Text(
                                  '${item['stock_on_hand']} ${item['unit'] ?? ''}',
                                  style: const TextStyle(fontWeight: FontWeight.w700, color: Colors.red),
                                ),
                              ),
                            ),
                        ],
                        const SizedBox(height: 12),
                        const Text(
                          'अलीकडील इनव्हॉईसेस (Recent Invoices)',
                          style: TextStyle(fontSize: 15, fontWeight: FontWeight.w700),
                        ),
                        const SizedBox(height: 8),
                        for (final inv in _data!.recentInvoices)
                          Card(
                            elevation: 0,
                            margin: const EdgeInsets.only(bottom: 8),
                            color: Colors.grey.shade50,
                            child: ListTile(
                              dense: true,
                              title: Text('${inv['invoice_number']} • ${inv['customer_name']}'),
                              subtitle: Text('Status: ${inv['status']} • Due: ${inv['due_date'] ?? '-'}'),
                              trailing: Text(
                                '₹${_inr.format((inv['total'] as num?)?.toDouble() ?? 0)}',
                                style: const TextStyle(fontWeight: FontWeight.w700),
                              ),
                            ),
                          ),
                      ],
                    ],
                  ),
                ),
    );
  }
}

class _KpiCard extends StatelessWidget {
  final String title;
  final String value;
  final MaterialColor color;
  final IconData icon;

  const _KpiCard({
    required this.title,
    required this.value,
    required this.color,
    required this.icon,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: color.shade50,
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: color.shade100),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Icon(icon, color: color.shade700, size: 20),
          Text(
            value,
            style: TextStyle(fontSize: 18, fontWeight: FontWeight.w800, color: color.shade900),
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
          ),
          Text(
            title,
            style: TextStyle(fontSize: 11, color: color.shade800),
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
          ),
        ],
      ),
    );
  }
}
