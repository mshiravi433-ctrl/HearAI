import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api.dart';
import '../../core/locale.dart';

final _diseasesProvider = FutureProvider.autoDispose<List<Map<String, dynamic>>>(
  (ref) {
    final lang = Localizations.localeOf(ref.watch(_localeContextProvider)).languageCode;
    return ref.watch(apiProvider).diseases(lang);
  },
);

/// Bridges the widget locale into Riverpod without leaking BuildContext.
final _localeContextProvider = StateProvider<Locale>((_) => const Locale('fa'));

class DiseasesPage extends ConsumerWidget {
  const DiseasesPage({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final locale = Localizations.localeOf(context);
    // Keep the provider's locale in sync with the app locale.
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (ref.read(_localeContextProvider) != locale) {
        ref.read(_localeContextProvider.notifier).state = locale;
      }
    });

    final diseases = ref.watch(_diseasesProvider);

    return diseases.when(
      data: (items) => ListView.separated(
        padding: const EdgeInsets.fromLTRB(16, 8, 16, 32),
        itemCount: items.length,
        separatorBuilder: (_, __) => const SizedBox(height: 8),
        itemBuilder: (context, i) {
          final d = items[i];
          return Card(
            child: ListTile(
              title: Text(
                d['name'] as String,
                style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 14),
              ),
              subtitle: Padding(
                padding: const EdgeInsets.only(top: 4),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Container(
                      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
                      decoration: BoxDecoration(
                        color: Colors.white.withValues(alpha: 0.05),
                        borderRadius: BorderRadius.circular(20),
                      ),
                      child: Text(
                        (d['category'] as String).replaceAll('-', ' '),
                        style: const TextStyle(fontSize: 10),
                      ),
                    ),
                    const SizedBox(height: 6),
                    Text(
                      d['summary'] as String,
                      maxLines: 2,
                      overflow: TextOverflow.ellipsis,
                      style: const TextStyle(fontSize: 11.5, height: 1.5),
                    ),
                  ],
                ),
              ),
              isThreeLine: true,
            ),
          );
        },
      ),
      loading: () => const Center(child: CircularProgressIndicator()),
      error: (e, _) => Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Text('${L10n.of(context, 'diseases')}: $e', textAlign: TextAlign.center),
              const SizedBox(height: 12),
              OutlinedButton(
                onPressed: () => ref.invalidate(_diseasesProvider),
                child: const Text('Retry'),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
