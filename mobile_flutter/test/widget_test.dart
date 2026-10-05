import 'package:flutter_test/flutter_test.dart';
import 'package:agrovision_e9/main.dart';

void main() {
  testWidgets('AgroVisionApp smoke test', (WidgetTester tester) async {
    await tester.pumpWidget(const AgroVisionApp());
    expect(find.byType(AgroVisionApp), findsOneWidget);
  });
}
