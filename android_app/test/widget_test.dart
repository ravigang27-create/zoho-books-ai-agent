import 'package:flutter_test/flutter_test.dart';
import 'package:zoho_books_agent_app/main.dart';

void main() {
  testWidgets('ZohoBooksAgentApp boots cleanly', (WidgetTester tester) async {
    await tester.pumpWidget(const ZohoBooksAgentApp());
    expect(find.byType(ZohoBooksAgentApp), findsOneWidget);
  });
}
