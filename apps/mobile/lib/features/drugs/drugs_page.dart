import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api.dart';
import '../../core/locale.dart';

final _drugsProvider = FutureProvider.autoDispose<List<Map<String, dynamic>>>((ref) {
  final lang = Localizations.localeOf(ref.watch(_localeContextProvider)).languageCode;
  return ref.watch(apiProvider).drugs(lang);
});

final _localeContextProvider = StateProvider<Locale>((_) => const Locale('fa'));

class DrugsPage extends ConsumerWidget {
  const DrugsPage({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final locale = Localizations.localeOf(context);
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (ref.read(_localeContextProvider) != locale) {
        ref.read(_localeContextProvider.notifier).state = locale;
      }
    });

    final drugs = ref.watch(_drugsProvider);
    final theme = Theme.of(context);

    return drugs.when(
      data: (items) => ListView.separated(
        padding: const EdgeInsets.fromLTRB(16, 8, 16, 32),
        itemCount: items.length,
        separatorBuilder: (_, __) => const SizedBox(height: 8),
        itemBuilder: (context, i) {
          final d = items[i];
          final highAlert = d['high_alert'] == true;
          return Card(
            child: ListTile(
              leading: Icon(Icons.medication_outlined, color: theme.colorScheme.primary),
              title: Row(
                children: [
                  Expanded(
                    child: Text(
                      d['name'] as String,
                      style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 14),
                    ),
                  ),
                  if (highAlert)
                    Icon(Icons.warning_amber_rounded,
                        size: 16, color: theme.colorScheme.error),
                ],
              ),
              subtitle: Text(
                d['drug_class'] as String,
                maxLines: 2,
                style: const TextStyle(fontSize: 11, height: 1.4),
              ),
            ),
          );
        },
      ),
      loading: () => const Center(child: CircularProgressIndicator()),
      error: (e, _) => Center(child: Text('${L10n.of(context, 'drugs')}: $e')),
    );
  }
}
