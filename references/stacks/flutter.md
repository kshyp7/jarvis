# Flutter — senior practice guide
> Loaded by Jarvis agents when the project is Flutter. The project's own conventions (`.claude/jarvis-project.md` and the existing code) override this guide: follow the existing pattern (including GetX or Provider if the app already uses them), and suggest improvements separately instead of rewriting.

## Detect & check first
- Flutter project = `pubspec.yaml` with `flutter:` SDK dependency + `lib/main.dart`; platform folders `android/`, `ios/` (maybe `web/`, `macos/`). Monorepo: `melos.yaml` or pub workspaces (`workspace:` in root pubspec).
- SDK: read `environment: sdk:` (and `flutter:`) in pubspec; check `.fvmrc` / `.fvm/` (FVM) or `.tool-versions` — if present, run commands via `fvm flutter ...`. Never bump SDK constraints unasked.
- State management in use: grep pubspec for `flutter_riverpod`/`hooks_riverpod`/`riverpod_annotation`, `flutter_bloc`, `provider`, `get`, `mobx`. Match it.
- Routing: `go_router`, `auto_route`, GetX routes, or plain `Navigator`. Match it; don't mix Navigator 1 pushes into a go_router app except for dialogs/sheets.
- Flavors: `lib/main_<flavor>.dart`, `android/app/build.gradle(.kts)` `productFlavors`, iOS schemes/xcconfigs, `flutter_flavorizr`, `--dart-define-from-file` JSON files.
- Code generation: `build_runner`, `freezed`, `json_serializable`, `riverpod_generator`, `retrofit`, `injectable`, `drift`. Generated files `*.g.dart`, `*.freezed.dart` — never hand-edit; regenerate after model changes.
- Lints: `analysis_options.yaml` (`flutter_lints`, `very_good_analysis`, custom rules). New code must pass `flutter analyze` with zero new issues.
- Also check: `l10n.yaml` (gen-l10n), DI (`get_it`/`injectable`), min SDK / iOS deployment target, existing test layout under `test/` and `integration_test/`.

## Architecture
- Default for new apps/features: feature-first folders `lib/features/<feature>/{presentation,application,domain,data}`, shared code in `lib/core/` (theme, network, errors, utils, widgets).
- Layers: presentation (widgets, no business logic) → application/state (Notifier/Bloc/Cubit, use cases) → domain (entities, repository interfaces, pure Dart) → data (repository impls, DTOs, API/DB sources). Dependencies point inward; domain imports no Flutter.
- Riverpod (2.x/3.x, prefer `@riverpod` codegen, `Notifier`/`AsyncNotifier`) or Bloc (`Cubit` for simple, `Bloc` + events for complex flows). Pick one per app.
- Repository pattern: UI never calls dio/DB directly; repositories return domain models or `Result`-style sealed types, not DTOs.
- DI: Riverpod providers are the DI; with Bloc use `RepositoryProvider`/`BlocProvider` or `get_it` + `injectable`. No global singletons created ad hoc.
- Existing GetX/Provider/setState apps: keep the pattern for changes; put new logic in a controller/ChangeNotifier the same way neighbours do; extract services/repositories for testability without changing state library. Propose migration separately with cost.
- Navigation: go_router with typed routes (`go_router_builder`), redirects for auth guards, deep links declared in AndroidManifest/Associated Domains.

## Coding standards
- Effective Dart: `UpperCamelCase` types, `lowerCamelCase` members, `snake_case.dart` files, `_private` members; prefer package imports (`package:app/...`) consistently.
- `const` constructors and `const` widget instances wherever possible; `final` fields; `super.key` in widget constructors.
- Null safety: no `!` unless a guarantee is visible in the same scope; prefer `?.`, `??`, pattern matching (`if (x case final v?)`), early returns. Never `!` on JSON/network/platform values.
- Immutable state: sealed classes + `switch` exhaustiveness (Dart 3), or `freezed` unions/`copyWith`. Records for small multi-returns. No mutable lists exposed from state.
- Split UI into small `StatelessWidget` classes, not `Widget _buildX()` helper methods (classes get const + rebuild isolation).
- Keys: `ValueKey(id)` for reorderable/list items with state; `GlobalKey` only for Form/Navigator where needed.
- No hardcoded user strings: `intl` + ARB via gen-l10n (`AppLocalizations.of(context)` / `context.l10n`). No hardcoded colors/text styles: use `Theme.of(context)`, `ColorScheme`, Material 3.
- Use `debugPrint`/`logger`/`dart:developer log`, never `print` in committed code (`avoid_print`).
- Errors: catch specific types, map to domain failures; never swallow with empty `catch`.
- Before handing back: `dart format .` (line length per project), `flutter analyze`, tests green, codegen up to date.

## Concurrency & lifecycle
- Always `await` or explicitly `unawaited(...)` Futures (`unawaited_futures` lint). Handle errors on every Future you start.
- Streams: store `StreamSubscription`, `cancel()` in `dispose`/`close`; close your own `StreamController`s. Prefer `StreamBuilder`/providers over manual listen in widgets.
- `dispose()` every `TextEditingController`, `ScrollController`, `AnimationController`, `FocusNode`, `PageController`, `TabController`, `Timer`, and `removeListener` for added listeners. Riverpod: `ref.onDispose`; Bloc: override `close()`.
- After any `await` in a State: `if (!mounted) return;` before `setState`/`context`. In StatelessWidget/callbacks use `if (!context.mounted) return;` (`use_build_context_synchronously`).
- Capture `Navigator.of(context)`/`ScaffoldMessenger.of(context)` before the await if needed after it.
- Heavy CPU work (big JSON parse, image processing, crypto): `Isolate.run()` or `compute()`; never block the UI isolate > ~8 ms.
- `AppLifecycleListener` / `WidgetsBindingObserver.didChangeAppLifecycleState`: pause camera/streams/timers on `paused`/`hidden`, refresh tokens/data on `resumed`.
- Don't start async work in `build()`; start in `initState`, providers, or Bloc events.

## State, data & networking
- HTTP: `dio` (interceptors, cancel tokens, timeouts) or `http` for simple apps; optional `retrofit` codegen. One configured client instance via DI.
- Interceptors: auth header injection, token refresh with a single in-flight refresh (queue concurrent 401s), logging only in debug (`PrettyDioLogger`/`LogInterceptor`, redact tokens).
- Set connect/receive timeouts; map `DioException` types + status codes to sealed domain failures (network, unauthorized, server, validation, unknown). UI shows friendly messages, logs details.
- JSON: `json_serializable` (+ `freezed`) DTOs, `fromJson`/`toJson`; tolerate missing/null fields; convert DTO → domain in data layer. Large payloads parse in an isolate.
- Storage: `shared_preferences` (`SharedPreferencesAsync`) for small non-sensitive flags; `flutter_secure_storage` for tokens/secrets; `drift` (SQLite, typed queries, migrations) for relational/offline data; `isar`/`hive` only if already used (check maintenance status); `path_provider` for files.
- DB migrations: bump schema version, write migration, test upgrade path from previous version.
- Offline/caching: repository decides cache-then-network vs network-first; `connectivity_plus` is a hint, not truth — handle failures anyway. `cached_network_image` for images.
- Expose async state as `AsyncValue` (Riverpod) or explicit loading/data/error states; always render all three.

## Debugging playbook
- Start: reproduce, read the full console stack trace, `flutter doctor -v`, check `flutter --version` matches the project's FVM/SDK.
- Red/grey screen (release shows grey): exception in build — read the first error, not the cascade; set `FlutterError.onError` + `PlatformDispatcher.instance.onError` for reporting.
- "RenderFlex overflowed": wrap with `Expanded`/`Flexible`, scroll view, or constrain text (`maxLines`, `overflow`); use Inspector "Show guidelines"/layout explorer.
- "Unbounded height/width" / "Vertical viewport given unbounded height": ListView inside Column → `Expanded` or `shrinkWrap` (small lists only) or slivers.
- "setState() called after dispose()": missing `mounted` check after await or uncancelled subscription/timer.
- "Looking up a deactivated widget's ancestor" / context errors: context used after pop/await; capture earlier.
- Provider/Riverpod "not found"/"ProviderScope missing", Bloc "BlocProvider.of() called with a context that does not contain": provider placed below the consumer — move it up or use `Builder`.
- `MissingPluginException` / PlatformException: full restart (not hot reload) after adding plugin, `flutter clean && flutter pub get`, iOS `pod install`; check channel names and platform implementation.
- Works in debug, fails in release: R8/ProGuard stripping (add keep rules in `proguard-rules.pro`), missing `INTERNET` permission in main `AndroidManifest.xml`, missing iOS `Info.plist` usage descriptions, reflection/`toString` reliance broken by `--obfuscate`, `assert`-only code, HTTP cleartext blocked (ATS / `usesCleartextTraffic`).
- iOS pods: `cd ios && pod deintegrate && pod install --repo-update`; check `platform :ios` in Podfile vs plugin minimums; Apple Silicon issues usually fixed by updating CocoaPods, not `arch -x86_64`.
- Gradle: align AGP/Gradle/Kotlin versions with Flutter's supported matrix, `minSdk`/`compileSdk` from plugin requirements, JDK version (`flutter config --jdk-dir`), `./gradlew app:dependencies` for conflicts, migrate to declarative `plugins {}` block if warned.
- DevTools: Inspector (widget tree, layout), Performance (frame chart, jank, shader compilation), CPU profiler, Memory (leaks, snapshot diff), Network, Logging. Run `flutter run --profile` for perf.
- Hot reload doesn't apply changes to `main()`, `initState`, globals, enums/generics changes → hot restart.

## Performance
- Measure first in profile mode on a real (low-end) device; debug mode numbers are meaningless.
- Minimize rebuilds: `const` widgets, push state down, split widgets, `ref.watch(provider.select(...))`, `BlocSelector`/`buildWhen`, `context.select`, `ValueListenableBuilder` for local values. Use the rebuild counter in DevTools.
- Lists: `ListView.builder`/`separated`, `SliverList`/`CustomScrollView`, `itemExtent`/`prototypeItem` for fixed heights; never build large `Column` of children in a `SingleChildScrollView`.
- Images: `cacheWidth`/`cacheHeight` or `ResizeImage` to decode at display size, `cached_network_image`, precache above-the-fold images, prefer WebP/SVG (`flutter_svg`) appropriately.
- Avoid expensive widgets in hot paths: `Opacity` (use `FadeTransition`/color alpha), `saveLayer` via clips/shadows, `IntrinsicHeight`; use `RepaintBoundary` around independently animating areas.
- No work in `build()`: no parsing, sorting, network, or object allocation of controllers; compute in state layer and memoize.
- Impeller is the default renderer on iOS and most modern Android devices (some older Android devices fall back to Skia), so shader compilation jank is largely gone; if jank remains, profile raster thread, reduce overdraw/blur/clips.
- App size: `flutter build appbundle --analyze-size`, `--split-debug-info=build/symbols --obfuscate`, deferred imports (`deferred as`) for rarely used features, remove unused assets/fonts, tree-shake icons (default).
- Startup: keep `main()` light, defer non-critical init, use native splash (`flutter_native_splash`).

## Testing
- Unit tests (`test/`, `package:test`/`flutter_test`) for domain, repositories, notifiers/blocs; mock with `mocktail` (`registerFallbackValue` for custom types).
- Widget tests: `testWidgets`, `tester.pumpWidget(MaterialApp(home: ...))` with required providers/localizations, `pump()` for single frame, `pumpAndSettle()` only when animations end (hangs on infinite ones), finders `find.byType/byKey/text`, `tester.tap/enterText`.
- Riverpod: `ProviderContainer(overrides: [...])` / `ProviderScope(overrides:)`; newer Riverpod versions add test helpers, so check the installed version. Bloc: `bloc_test` `blocTest(build:, act:, expect:)`, `MockBloc`/`whenListen`.
- Golden tests: `matchesGoldenFile`, `alchemist` or `golden_toolkit`-style setups; generate on one fixed platform (CI) with `--update-goldens`; load fonts to avoid Ahem boxes.
- Integration: `integration_test` package in `integration_test/`, run on device/emulator; `patrol` when native dialogs/permissions are involved.
- Coverage: `flutter test --coverage` → `coverage/lcov.info`. Test error and loading states, not just happy path.
- Fake network with `http_mock_adapter` (dio) or mocked repositories; never hit real APIs in unit/widget tests.

## Build, release & store
- Version in pubspec `version: 1.4.2+37` = versionName/CFBundleShortVersionString + build number (versionCode/CFBundleVersion); build number must increase every store upload. Override with `--build-name`/`--build-number` in CI.
- Flavors: `flutter run --flavor dev -t lib/main_dev.dart`; env config via `--dart-define=KEY=value` or `--dart-define-from-file=config/dev.json`, read with `String.fromEnvironment`/`bool.fromEnvironment` (const). Keep per-flavor app IDs/bundle IDs, icons, Firebase configs.
- Android signing: `android/key.properties` + keystore referenced from `build.gradle(.kts)` `signingConfigs`; both git-ignored; CI decodes from secrets. Use Play App Signing (upload key ≠ app signing key).
- Android artifact: `flutter build appbundle --release` for Play (AAB required); `apk --split-per-abi` only for side-loading/testing. Keep `targetSdk` at Play's required level.
- iOS: signing/team/provisioning in Xcode (`Runner` target, automatic signing for dev; match/manual for CI); `flutter build ipa --export-options-plist=...`; upload via Xcode Organizer, Transporter, or fastlane `pilot` (`altool` is being retired). Privacy manifest (`PrivacyInfo.xcprivacy`) and usage strings required.
- Obfuscation & symbols: `--obfuscate --split-debug-info=build/symbols`; upload Dart symbols to Crashlytics (`firebase crashlytics:symbols:upload`) or Sentry (`sentry_dart_plugin`), plus Android mapping and iOS dSYMs. Keep symbols per release.
- CI/CD: Fastlane (`supply` for Play tracks, `pilot`/`deliver` for TestFlight/App Store, `match` for certs), Codemagic, or GitHub Actions with `subosito/flutter-action`.
- Rollout: Play internal → closed → open → production with staged rollout %; iOS TestFlight internal → external (beta review) → phased release. Changelog/release notes per track.

## Security
- Tokens/credentials in `flutter_secure_storage` (Keychain/Keystore; Android/iOS option names vary by package version, so check its README), never `shared_preferences`.
- No secrets in Dart code, assets, `.env` bundled via `flutter_dotenv`, or `--dart-define`: all are extractable from the binary. Secrets belong on a backend; the app gets short-lived tokens.
- Obfuscation only slows reverse engineering; it is not a security control.
- HTTPS only; certificate/public-key pinning (dio `badCertificateCallback`/`HttpClient` security context, or `http_certificate_pinning`) only with a rotation plan and backup pins — it can brick the app on cert change.
- Never disable cert validation (`badCertificateCallback => true`) outside local debug.
- Permissions: request at point of use via `permission_handler`, handle denied/permanently denied (open settings), declare only needed ones in Manifest/Info.plist.
- Validate deep link / intent parameters; don't log PII or tokens; disable verbose logging in release; consider `flutter_jailbreak_detection`/screenshot blocking only for high-risk apps.
- Keep dependencies current: `flutter pub outdated`, check package publisher/maintenance on pub.dev before adding.

## Review checklist
- [ ] `TextEditingController`/`AnimationController`/`ScrollController`/`FocusNode` created without matching `dispose()`
- [ ] `StreamSubscription`/`Timer` without `cancel()`; `StreamController` never closed
- [ ] `context` or `setState` used after `await` without `mounted`/`context.mounted` check
- [ ] `!` on nullable values from network, JSON, platform channels or `Map[...]`
- [ ] Heavy work inside `build()` (parsing, sorting, `DateFormat(...)` creation, network calls, new controllers)
- [ ] Missing `const` on constructors/widgets where possible
- [ ] `Widget _buildX()` helper methods that should be separate widgets
- [ ] `ListView(children: list.map(...).toList())` or big `Column` in `SingleChildScrollView` instead of `.builder`
- [ ] Hardcoded user-facing strings, colors or text styles instead of l10n/Theme
- [ ] `print(` in committed code; tokens/PII in logs or interceptors
- [ ] Un-awaited Futures without `unawaited()`; empty `catch {}` or `catch (e)` swallowing errors
- [ ] UI calling dio/http/DB directly instead of a repository
- [ ] Mutable state objects (non-final fields, exposed `List`) instead of immutable/`copyWith`
- [ ] Hand-edited `*.g.dart`/`*.freezed.dart` or generated files out of date
- [ ] Secrets/API keys in Dart, assets, `.env`, or `--dart-define`; tokens in `shared_preferences`
- [ ] New plugin without Android permission/ProGuard rule or iOS `Info.plist` usage string
- [ ] `pumpAndSettle` on infinite animations; new logic without unit/widget test
- [ ] `ref.watch` in callbacks (should be `ref.read`) or `ref.read` in `build` (should be `watch`)
- [ ] Network images without size limits/caching; missing loading and error states
- [ ] `flutter analyze` warnings introduced; files not `dart format`ted

## Commands
```bash
flutter pub get                       # or: fvm flutter pub get
dart format .                         # check only: dart format --set-exit-if-changed .
flutter analyze
dart run build_runner build --delete-conflicting-outputs   # or: watch -d
flutter gen-l10n
flutter test                          # --coverage ; --update-goldens
flutter test integration_test         # on a running device/emulator
flutter run --flavor dev -t lib/main_dev.dart --dart-define-from-file=config/dev.json
flutter run --profile                 # performance measurement
flutter build appbundle --release --flavor prod -t lib/main_prod.dart --obfuscate --split-debug-info=build/symbols
flutter build ipa --release --flavor prod -t lib/main_prod.dart --obfuscate --split-debug-info=build/symbols
flutter clean && flutter pub get && (cd ios && pod install)
flutter doctor -v ; flutter pub outdated
```
