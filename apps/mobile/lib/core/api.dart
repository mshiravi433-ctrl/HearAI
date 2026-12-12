import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

/// The base URL is injected at build time:
/// `--dart-define=CARDIOAI_API_URL=https://api.example.com`
///
/// Never hard-code a production host. For local Android emulators the host
/// machine is reachable at 10.0.2.2.
const _defaultBase = String.fromEnvironment(
  'CARDIOAI_API_URL',
  defaultValue: 'http://10.0.2.2:8000/api/v1',
);

final dioProvider = Provider<Dio>((ref) {
  final dio = Dio(
    BaseOptions(
      baseUrl: _defaultBase,
      connectTimeout: const Duration(seconds: 15),
      receiveTimeout: const Duration(seconds: 30),
      headers: {'Content-Type': 'application/json'},
    ),
  );
  return dio;
});

class CardioApi {
  CardioApi(this._dio);
  final Dio _dio;

  Future<Map<String, dynamic>> health() async =>
      (await _dio.get('/health')).data as Map<String, dynamic>;

  Future<List<Map<String, dynamic>>> diseases(String lang) async {
    final res = await _dio.get('/diseases', queryParameters: {'lang': lang});
    return List<Map<String, dynamic>>.from(res.data['items'] as List);
  }

  Future<List<Map<String, dynamic>>> drugs(String lang) async {
    final res = await _dio.get('/drugs', queryParameters: {'lang': lang});
    return List<Map<String, dynamic>>.from(res.data['items'] as List);
  }

  Future<Map<String, dynamic>> consult({
    required String task,
    required List<String> symptoms,
    int? age,
    String? sex,
  }) async {
    final res = await _dio.post('/agents/consult', data: {
      'task': task,
      'symptoms': symptoms,
      if (age != null) 'age': age,
      if (sex != null) 'sex': sex,
    });
    return res.data as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> calculator(
    String key,
    Map<String, dynamic> inputs,
  ) async {
    final res = await _dio.post('/calculators/$key', data: inputs);
    return res.data as Map<String, dynamic>;
  }
}

final apiProvider = Provider<CardioApi>(
  (ref) => CardioApi(ref.watch(dioProvider)),
);
