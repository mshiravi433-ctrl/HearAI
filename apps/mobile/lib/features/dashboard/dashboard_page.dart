import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api.dart';
import '../../core/locale.dart';

final _healthProvider = FutureProvider<Map<String, dynamic>>((ref) => ref.watch(apiProvider).health());

class DashboardPage extends ConsumerWidget {
  const DashboardPage({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final health = ref.watch(_healthProvider);
    final theme = Theme.of(context);

    return RefreshIndicator(
      onRefresh: () async => ref.invalidate(_healthProvider),
      child: ListView(
        padding: const EdgeInsets.fromLTRB(16, 8, 16, 32),
        children: [
          Container(
            padding: const EdgeInsets.all(20),
            decoration: BoxDecoration(
              borderRadius: BorderRadius.circular(22),
              gradient: const LinearGradient(
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
                colors: [Color(0xFF16233A), Color(0xFF0B1220)],
              ),
              border: Border.all(color: const Color(0x14FFFFFF)),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  L10n.of(context, 'disclaimer'),
                  style: TextStyle(fontSize: 12, height: 1.5, color: Colors.white.withValues(alpha: 0.55)),
                ),
                const SizedBox(height: 16),
                health.when(
                  data: (h) {
                    final kb = h['knowledge_base'] as Map<String, dynamic>;
                    return Wrap(
                      spacing: 8,
                      runSpacing: 8,
                      children: [
                        _StatChip(label: L10n.of(context, 'diseases'), value: '${kb['diseases']}'),
                        _StatChip(label: L10n.of(context, 'drugs'), value: '${kb['drugs']}'),
                        _StatChip(label: 'Interactions', value: '${kb['interactions']}'),
                        _StatChip(label: L10n.of(context, 'calculators'), value: '${kb['calculators']}'),
                      ],
                    );
                  },
                  loading: () => const LinearProgressIndicator(minHeight: 2),
                  error: (e, _) => Text(
                    'API: $e',
                    style: TextStyle(fontSize: 11, color: theme.colorScheme.error),
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 20),
          Text('Modules', style: theme.textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
          const SizedBox(height: 10),
          _ModuleTile(icon: Icons.psychology, title: L10n.of(context, 'aiDoctor'), subtitle: 'Multi-agent consult'),
          _ModuleTile(icon: Icons.favorite, title: L10n.of(context, 'diseases'), subtitle: 'Guideline-referenced atlas'),
          _ModuleTile(icon: Icons.medication, title: L10n.of(context, 'drugs'), subtitle: 'Dosing, monitoring, interactions'),
          _ModuleTile(icon: Icons.calculate, title: L10n.of(context, 'calculators'), subtitle: 'Deterministic risk scores'),
        ],
      ),
    );
  }
}

class _StatChip extends StatelessWidget {
  const _StatChip({required this.label, required this.value});
  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(10),
        color: Colors.white.withValues(alpha: 0.04),
        border: Border.all(color: const Color(0x14FFFFFF)),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(value, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15)),
          const SizedBox(width: 6),
          Text(label, style: TextStyle(fontSize: 11, color: Colors.white.withValues(alpha: 0.5))),
        ],
      ),
    );
  }
}

class _ModuleTile extends StatelessWidget {
  const _ModuleTile({required this.icon, required this.title, required this.subtitle});
  final IconData icon;
  final String title;
  final String subtitle;

  @override
  Widget build(BuildContext context) {
    return Card(
      margin: const EdgeInsets.only(bottom: 8),
      child: ListTile(
        leading: Icon(icon, color: Theme.of(context).colorScheme.primary),
        title: Text(title, style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 14)),
        subtitle: Text(subtitle, style: const TextStyle(fontSize: 11.5)),
        trailing: const Icon(Icons.chevron_right, size: 18),
      ),
    );
  }
}
