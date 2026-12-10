import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import 'shell.dart';
import '../features/dashboard/dashboard_page.dart';
import '../features/ai_doctor/ai_doctor_page.dart';
import '../features/diseases/diseases_page.dart';
import '../features/drugs/drugs_page.dart';
import '../features/calculators/calculators_page.dart';

final routerProvider = Provider<GoRouter>((ref) {
  return GoRouter(
    initialLocation: '/',
    routes: [
      StatefulShellRoute.indexedStack(
        builder: (context, state, shell) => AppShell(shell: shell),
        branches: [
          StatefulShellBranch(routes: [GoRoute(path: '/', builder: (_, __) => const DashboardPage())]),
          StatefulShellBranch(routes: [GoRoute(path: '/ai-doctor', builder: (_, __) => const AiDoctorPage())]),
          StatefulShellBranch(routes: [GoRoute(path: '/diseases', builder: (_, __) => const DiseasesPage())]),
          StatefulShellBranch(routes: [GoRoute(path: '/drugs', builder: (_, __) => const DrugsPage())]),
          StatefulShellBranch(routes: [GoRoute(path: '/calculators', builder: (_, __) => const CalculatorsPage())]),
        ],
      ),
    ],
  );
});
