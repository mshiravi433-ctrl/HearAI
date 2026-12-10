# CardioAI Mobile (Flutter)

Android + iOS client sharing the FastAPI backend with the web app.

## Status
Foundation scaffold: design tokens, routing, Riverpod state, Dio API client,
dashboard, AI consult, disease atlas, drug library, calculator and a widget test.
Flutter is not installed in this sandbox, so `flutter analyze` / `flutter test`
must be run locally or in CI.

```bash
cd apps/mobile
flutter pub get
flutter test
flutter run --dart-define=CARDIOAI_API_URL=http://10.0.2.2:8000/api/v1
```

## Conventions
- **One API contract**: every screen reads from the same FastAPI endpoints the web app uses.
- **Bilingual by default**: `Locale('fa')` with `en` fallback; strings live in `lib/core/locale.dart`.
- **Safety UI**: emergency banners are rendered from API flags, never inferred client-side.
- **No secrets** in the app bundle; the API base URL is a `--dart-define`.

## Roadmap (Master Spec §11)
| Phase | Mobile scope |
|---|---|
| 1 | Auth, roles, patient list |
| 2 | AI consult streaming |
| 3 | ECG capture + upload, labs |
| 5 | 3D atlas WebView, device data (BP/HR) |
| 6 | Store release, security review |
