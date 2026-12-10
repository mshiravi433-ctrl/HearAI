import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api.dart';
import '../../core/locale.dart';

class CalculatorsPage extends ConsumerStatefulWidget {
  const CalculatorsPage({super.key});

  @override
  ConsumerState<CalculatorsPage> createState() => _CalculatorsPageState();
}

class _CalculatorsPageState extends ConsumerState<CalculatorsPage> {
  final _age = TextEditingController(text: '70');
  bool _chf = false;
  bool _htn = false;
  bool _dm = false;
  bool _stroke = false;
  bool _vascular = false;
  String _sex = 'male';
  Map<String, dynamic>? _result;
  bool _loading = false;

  @override
  void dispose() {
    _age.dispose();
    super.dispose();
  }

  Future<void> _calculate() async {
    setState(() => _loading = true);
    try {
      final res = await ref.read(apiProvider).calculator('cha2ds2-vasc', {
        'age': int.tryParse(_age.text) ?? 0,
        'sex': _sex,
        'chf': _chf,
        'hypertension': _htn,
        'diabetes': _dm,
        'stroke_tia': _stroke,
        'vascular_disease': _vascular,
      });
      setState(() => _result = res);
    } catch (e) {
      setState(() => _result = {'error': e.toString()});
    } finally {
      setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final isFa = Localizations.localeOf(context).languageCode == 'fa';

    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 8, 16, 32),
      children: [
        Text('CHA₂DS₂-VASc',
            style: theme.textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
        const SizedBox(height: 4),
        Text('Stroke risk in atrial fibrillation',
            style: TextStyle(fontSize: 11.5, color: Colors.white.withValues(alpha: 0.5))),
        const SizedBox(height: 16),
        TextField(
          controller: _age,
          keyboardType: TextInputType.number,
          decoration: const InputDecoration(labelText: 'Age'),
        ),
        const SizedBox(height: 10),
        SegmentedButton<String>(
          segments: const [
            ButtonSegment(value: 'male', label: Text('Male')),
            ButtonSegment(value: 'female', label: Text('Female')),
          ],
          selected: {_sex},
          onSelectionChanged: (v) => setState(() => _sex = v.first),
        ),
        const SizedBox(height: 6),
        SwitchListTile(
          value: _chf,
          onChanged: (v) => setState(() => _chf = v),
          title: const Text('Heart failure', style: TextStyle(fontSize: 13)),
          dense: true,
        ),
        SwitchListTile(
          value: _htn,
          onChanged: (v) => setState(() => _htn = v),
          title: const Text('Hypertension', style: TextStyle(fontSize: 13)),
          dense: true,
        ),
        SwitchListTile(
          value: _dm,
          onChanged: (v) => setState(() => _dm = v),
          title: const Text('Diabetes', style: TextStyle(fontSize: 13)),
          dense: true,
        ),
        SwitchListTile(
          value: _stroke,
          onChanged: (v) => setState(() => _stroke = v),
          title: const Text('Prior stroke / TIA', style: TextStyle(fontSize: 13)),
          dense: true,
        ),
        SwitchListTile(
          value: _vascular,
          onChanged: (v) => setState(() => _vascular = v),
          title: const Text('Vascular disease', style: TextStyle(fontSize: 13)),
          dense: true,
        ),
        const SizedBox(height: 10),
        FilledButton(
          onPressed: _loading ? null : _calculate,
          child: Text(L10n.of(context, 'calculate')),
        ),
        if (_result != null && _result!['error'] == null) ...[
          const SizedBox(height: 16),
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    _result!['display_score'] as String,
                    style: TextStyle(
                      fontSize: 28,
                      fontWeight: FontWeight.w700,
                      color: theme.colorScheme.primary,
                    ),
                  ),
                  const SizedBox(height: 4),
                  Text(
                    isFa ? _result!['risk_label_fa'] as String : _result!['risk_label'] as String,
                    style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 13),
                  ),
                  const SizedBox(height: 8),
                  Text(
                    isFa ? _result!['interpretation_fa'] as String : _result!['interpretation'] as String,
                    style: const TextStyle(fontSize: 12.5, height: 1.5),
                  ),
                  const SizedBox(height: 10),
                  Text(
                    _result!['source'] as String,
                    style: TextStyle(fontSize: 10.5, color: Colors.white.withValues(alpha: 0.4)),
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
