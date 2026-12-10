import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

/// Persian is the default; the choice persists for the session.
final localeProvider = StateProvider<Locale>((ref) => const Locale('fa'));

class L10n {
  static const Map<String, Map<String, String>> _strings = {
    'fa': {
      'appName': 'CardioAI',
      'dashboard': 'داشبورد',
      'aiDoctor': 'دکتر هوشمند',
      'diseases': 'بیماری‌ها',
      'drugs': 'داروها',
      'calculators': 'محاسبه‌گرها',
      'disclaimer': 'ابزار آموزشی و پشتیبان تصمیم — جایگزین پزشک نیست.',
      'symptoms': 'علائم',
      'chestPain': 'درد قفسه سینه',
      'dyspnoea': 'تنگی نفس',
      'palpitations': 'تپش قلب',
      'syncope': 'سنکوپ',
      'consult': 'دریافت مشاوره',
      'emergency': 'اورژانس',
      'emergencyAdvice': 'همین حالا با اورژانس تماس بگیرید.',
      'confidence': 'اطمینان',
      'differential': 'تشخیص افتراقی',
      'score': 'امتیاز',
      'calculate': 'محاسبه',
    },
    'en': {
      'appName': 'CardioAI',
      'dashboard': 'Dashboard',
      'aiDoctor': 'AI Doctor',
      'diseases': 'Diseases',
      'drugs': 'Drugs',
      'calculators': 'Calculators',
      'disclaimer': 'Education and decision support only — not a substitute for a clinician.',
      'symptoms': 'Symptoms',
      'chestPain': 'Chest pain',
      'dyspnoea': 'Breathlessness',
      'palpitations': 'Palpitations',
      'syncope': 'Syncope',
      'consult': 'Run consult',
      'emergency': 'Emergency',
      'emergencyAdvice': 'Call emergency services now.',
      'confidence': 'Confidence',
      'differential': 'Differential',
      'score': 'Score',
      'calculate': 'Calculate',
    },
  };

  static String of(BuildContext context, String key) {
    final code = Localizations.localeOf(context).languageCode;
    return _strings[code]?[key] ?? _strings['en']![key] ?? key;
  }
}
