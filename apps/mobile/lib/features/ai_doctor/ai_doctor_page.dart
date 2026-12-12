import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api.dart';
import '../../core/locale.dart';

class AiDoctorPage extends ConsumerStatefulWidget {
  const AiDoctorPage({super.key});

  @override
  ConsumerState<AiDoctorPage> createState() => _AiDoctorPageState();
}

class _AiDoctorPageState extends ConsumerState<AiDoctorPage> {
  final Set<String> _selected = {};
  final _ageController = TextEditingController(text: '58');
  Map<String, dynamic>? _result;
  bool _loading = false;
  String? _error;

  static const _symptomOptions = [
    ('chest_pain', 'chestPain'),
    ('dyspnoea', 'dyspnoea'),
    ('palpitations', 'palpitations'),
    ('syncope', 'syncope'),
  ];

  @override
  void dispose() {
    _ageController.dispose();
    super.dispose();
  }

  Future<void> _consult() async {
    setState(() {
      _loading = true;
      _error = null;
      _result = null;
    });
    try {
      final res = await ref.read(apiProvider).consult(
            task: 'diagnosis',
            symptoms: _selected.toList(),
            age: int.tryParse(_ageController.text),
            sex: 'male',
          );
      setState(() => _result = res);
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final emergency = _result?['emergency'] == true;

    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 8, 16, 32),
      children: [
        if (emergency)
          Container(
            margin: const EdgeInsets.only(bottom: 12),
            padding: const EdgeInsets.all(14),
            decoration: BoxDecoration(
              color: theme.colorScheme.error.withValues(alpha: 0.12),
              borderRadius: BorderRadius.circular(14),
              border: Border.all(color: theme.colorScheme.error.withValues(alpha: 0.4)),
            ),
            child: Row(
              children: [
                Icon(Icons.warning_amber_rounded, color: theme.colorScheme.error),
                const SizedBox(width: 10),
                Expanded(
                  child: Text(
                    L10n.of(context, 'emergencyAdvice'),
                    style: const TextStyle(fontSize: 12.5, height: 1.5),
                  ),
                ),
              ],
            ),
          ),
        Text(L10n.of(context, 'symptoms'),
            style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700)),
        const SizedBox(height: 8),
        Wrap(
          spacing: 8,
          runSpacing: 8,
          children: [
            for (final (key, labelKey) in _symptomOptions)
              FilterChip(
                label: Text(L10n.of(context, labelKey), style: const TextStyle(fontSize: 12)),
                selected: _selected.contains(key),
                onSelected: (on) => setState(() {
                  on ? _selected.add(key) : _selected.remove(key);
                }),
              ),
          ],
        ),
        const SizedBox(height: 16),
        TextField(
          controller: _ageController,
          keyboardType: TextInputType.number,
          decoration: const InputDecoration(labelText: 'Age', isDense: true),
        ),
        const SizedBox(height: 16),
        FilledButton.icon(
          onPressed: _selected.isEmpty || _loading ? null : _consult,
          icon: _loading
              ? const SizedBox(
                  width: 16, height: 16, child: CircularProgressIndicator(strokeWidth: 2))
              : const Icon(Icons.psychology, size: 18),
          label: Text(L10n.of(context, 'consult')),
        ),
        if (_error != null) ...[
          const SizedBox(height: 12),
          Text(_error!, style: TextStyle(color: theme.colorScheme.error, fontSize: 12)),
        ],
        if (_result != null) ...[
          const SizedBox(height: 18),
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Text('Central brain output',
                          style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700)),
                      Text(
                        '${((_result!['confidence'] as num) * 100).toStringAsFixed(0)}%',
                        style: TextStyle(color: theme.colorScheme.primary, fontWeight: FontWeight.w700),
                      ),
                    ],
                  ),
                  const SizedBox(height: 8),
                  LinearProgressIndicator(
                    value: (_result!['confidence'] as num).toDouble(),
                    minHeight: 4,
                    borderRadius: BorderRadius.circular(2),
                  ),
                  const SizedBox(height: 12),
                  for (final agent in (_result!['agents'] as List))
                    Padding(
                      padding: const EdgeInsets.only(bottom: 10),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            agent['agent'] as String,
                            style: TextStyle(
                                fontSize: 11.5,
                                fontWeight: FontWeight.w700,
                                color: theme.colorScheme.primary),
                          ),
                          const SizedBox(height: 2),
                          Text(
                            Localizations.localeOf(context).languageCode == 'fa'
                                ? agent['content_fa'] as String
                                : agent['content_en'] as String,
                            style: const TextStyle(fontSize: 12.5, height: 1.5),
                          ),
                        ],
                      ),
                    ),
                  Text(
                    Localizations.localeOf(context).languageCode == 'fa'
                        ? _result!['limitations_fa'] as String
                        : _result!['limitations_en'] as String,
                    style: TextStyle(fontSize: 10.5, color: Colors.white.withValues(alpha: 0.45)),
                  ),
                ],
              ),
            ),
          ),
        ],
      ],
    );
  }
}
