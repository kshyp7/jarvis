# Android — senior practice guide
> Loaded by Jarvis agents when the project is native Android. The project's own conventions (`.claude/jarvis-project.md` and the existing code) override this guide: follow the existing pattern, and suggest improvements separately instead of rewriting.

## Detect & check first
- Identifiers: `settings.gradle(.kts)`, `build.gradle(.kts)` with `com.android.application`/`com.android.library`, `app/src/main/AndroidManifest.xml`, `gradle/libs.versions.toml`, `gradlew`. (If `pubspec.yaml` or `package.json` with `react-native` exists, it is Flutter/RN, not native.)
- Read before writing: AGP + Gradle wrapper versions (`gradle/wrapper/gradle-wrapper.properties`), Kotlin version (K2 = 2.x), `compileSdk`/`minSdk`/`targetSdk`, JVM toolchain (`jvmToolchain(17)` typical).
- UI: Compose (`buildFeatures { compose = true }`, `org.jetbrains.kotlin.plugin.compose`, `@Composable`) vs Views (`res/layout/*.xml`, ViewBinding/DataBinding, Fragments). Mixed is common; match the screen you touch.
- DI: Hilt (`@HiltAndroidApp`, `@AndroidEntryPoint`), Koin (`startKoin`), Dagger, or manual. Never introduce a second DI framework.
- Modules: `:app`, `:core:*`, `:feature:*`, `build-logic/` convention plugins. Add deps via the version catalog (`libs.xxx`), never hard-coded versions.
- Check: annotation processing (KSP vs kapt — prefer KSP for new), serialization lib, networking lib, nav (Navigation Compose / Fragment nav), min API gates (`Build.VERSION.SDK_INT`).
- Run `./gradlew help` / `./gradlew :app:dependencies` to confirm the build works before changing things.

## Architecture
- Default: UDF / MVVM. UI → ViewModel → (UseCase, optional) → Repository → DataSource (remote/local).
- ViewModel exposes one `StateFlow<UiState>` (immutable data/sealed class) + one-off effects via `Channel`/`SharedFlow` or state flags consumed by UI; UI sends events as function calls (`onAction(Action)`).
- Repository is the single source of truth (offline-first: DB is truth, network refreshes DB). Expose `Flow`, `suspend` functions; map DTO → domain model at the boundary.
- UseCases only when logic is reused or non-trivial; one public `operator fun invoke`.
- Layers depend inward: UI knows domain, domain knows no Android (`android.*`) types.
- Modularize by feature (`:feature:login`) plus `:core:data`, `:core:network`, `:core:database`, `:core:designsystem`, `:core:model`. Features must not depend on each other; navigate via routes/interfaces.
- Navigation: type-safe Navigation Compose routes (`@Serializable` destinations) for new Compose code; keep Fragment nav graphs in View apps.
- Legacy MVP/MVC/Java: add new code in Kotlin beside it, keep the existing pattern for the touched screen, extract logic into testable classes, add `@Nullable/@NonNull` annotations at Java↔Kotlin boundaries. Migrate one screen at a time only when asked. Compose can be embedded via `ComposeView` and Views via `AndroidView`.

## Coding standards
- Follow official Kotlin style (`kotlin.code.style=official`). 4-space indent, trailing commas, explicit visibility in library modules (`explicitApi()` optional).
- Naming: `LoginViewModel`, `LoginUiState`, `LoginScreen` (Composable PascalCase, returns Unit), `UserRepository` interface + `OfflineFirstUserRepository`/`DefaultUserRepository` impl, `UserDto`/`UserEntity`/`User`.
- Null-safety: no `!!` outside tests; use `?.`, `?:`, `requireNotNull(x) { "why" }`, `checkNotNull`. Avoid `lateinit` except DI/test fields. Platform types from Java: annotate or treat as nullable.
- Prefer `val`, immutable collections (`List`, not `MutableList`, in public APIs), `data class` for state, `sealed interface` for UI state/results, `when` exhaustive without `else` on sealed types.
- Exhaustive error types: `sealed interface Result`/`kotlin.Result` — never swallow `CancellationException` (rethrow it in `catch (e: Exception)`).
- No business logic in Activities/Fragments/Composables. Composables: stateless + state hoisting, `modifier: Modifier = Modifier` as first optional param.
- Resources: user-visible text in `strings.xml` (plurals via `pluralStringResource`), dimens/colors via theme (`MaterialTheme`), no hard-coded colors; `contentDescription` on meaningful images; support RTL (`start`/`end`).
- Lint: Android Lint (`./gradlew lint`, `lintDebug`; baseline `lint-baseline.xml` — don't add new issues to it), detekt (`./gradlew detekt`), ktlint (`./gradlew ktlintCheck`/`ktlintFormat` or Spotless `spotlessApply`). Use whatever the project already wires up.

## Concurrency & lifecycle
- Coroutines everywhere; no `AsyncTask`, raw `Thread`, RxJava in new code unless the project uses Rx (then stay consistent).
- Scopes: `viewModelScope` in ViewModels, `lifecycleScope` in UI; never `GlobalScope`. App-wide work: injected `@ApplicationScope CoroutineScope` with `SupervisorJob`.
- Dispatchers: inject them (`@IoDispatcher`) for testability. Room/Retrofit suspend functions are main-safe already; use `withContext(Dispatchers.IO)` for blocking I/O, `Default` for CPU work.
- Collect flows in UI with `collectAsStateWithLifecycle()` (Compose) or `repeatOnLifecycle(Lifecycle.State.STARTED)` (Views); never plain `lifecycleScope.launch { flow.collect }` in `onCreate`.
- Expose state with `stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), initial)`.
- Config changes: state lives in ViewModel; Compose UI-only state in `rememberSaveable`. Don't lock orientation to dodge bugs.
- Process death: persist critical screen input/ids in `SavedStateHandle`; test with "Don't keep activities" or `adb shell am kill <pkg>` while backgrounded.
- Leaks: never store `Activity`/`View`/`Fragment` or non-application `Context` in ViewModels, singletons, companion objects or static fields. Use `@ApplicationContext`. Null out Fragment view bindings in `onDestroyView`.
- Long/background work: WorkManager (constraints, retry/backoff), foreground services only with a declared `foregroundServiceType`.

## State, data & networking
- HTTP: Retrofit + OkHttp (or Ktor client in KMP). One `OkHttpClient` singleton; timeouts set; `HttpLoggingInterceptor` only in debug, header redaction for `Authorization`.
- Serialization: kotlinx.serialization (`ignoreUnknownKeys = true`) or Moshi with codegen; avoid Gson in new Kotlin code (ignores nullability/defaults).
- Auth: OkHttp `Authenticator` for token refresh (synchronized, single refresh), interceptor adds headers.
- Errors: map `IOException` → network error, `HttpException` code → domain error, parse error → data error; expose domain errors to UI, never raw exceptions/stack text.
- Room: entities + DAO returning `Flow`/`suspend`; migrations for every schema bump (`exportSchema = true`, schemas in VCS, `MigrationTestHelper`); never `fallbackToDestructiveMigration()` in production without explicit decision.
- Preferences: Jetpack DataStore (Preferences or Proto); no new `SharedPreferences`; never read DataStore with `runBlocking` on main.
- Caching/offline: DB-first, refresh with network, `NetworkBoundResource`-style or `Flow` merge; HTTP cache via OkHttp `Cache` where the API sends cache headers.
- Paging: Paging 3 (`PagingSource`, `RemoteMediator` for DB+network), `collectAsLazyPagingItems()`.
- Images: Coil (Compose-first) or Glide in View apps.

## Debugging playbook
- Crash in release only → R8 removed/renamed something: get mapping `app/build/outputs/mapping/release/mapping.txt`, retrace (`retrace mapping.txt stack.txt`; Play Console/Crashlytics auto-deobfuscate if mapping uploaded). Fix with `-keep` rules or `@Keep`, especially for reflection/serialization models.
- Crash anywhere → `adb logcat -b crash` or `adb logcat *:E`; filter app: `adb logcat --pid=$(adb shell pidof -s <pkg>)`. Look for "Caused by:" root, not the top frame.
- ANR → `adb bugreport` or Play Console ANR traces; main thread blocked by I/O, locks, `runBlocking`, heavy `onCreate`, broadcast receivers. Enable `StrictMode` in debug to catch disk/network on main.
- Memory leak / OOM → LeakCanary (`debugImplementation`), Android Studio Memory Profiler heap dump; usual causes: static Context, unregistered listeners/callbacks, bitmaps, Fragment binding not cleared.
- Compose recomposes too much / jank → Layout Inspector recomposition counts, Compose compiler reports/metrics (`reportsDestination`), unstable params (List, var, classes from non-Compose modules), lambdas capturing changing state; use `derivedStateOf`, `key`, stable types.
- Works on emulator, not device → OEM battery restrictions (Doze/App Standby; test `adb shell dumpsys deviceidle force-idle`), different API level behaviors, ABI (`arm64-v8a` native libs), cleartext HTTP blocked, permissions denied, locale/font scale, low memory.
- Network issues → OkHttp logging (debug), Android Studio Network Inspector, check `network_security_config.xml`, proxy with Charles/mitmproxy (debug build trusting user CAs only).
- Background work not running → `adb shell dumpsys jobscheduler`, WorkManager inspector (App Inspection), check constraints.
- Useful adb: `adb devices`, `adb install -r app-debug.apk`, `adb shell am start -n <pkg>/.MainActivity`, `adb shell pm clear <pkg>`, `adb shell dumpsys activity <pkg>`, `adb shell dumpsys meminfo <pkg>`, `adb shell cmd package compile -m speed -f <pkg>`.

## Performance
- Startup: measure with Macrobenchmark (`StartupTimingMetric`); ship Baseline Profiles (`androidx.baselineprofile` plugin, `:baselineprofile` module) and Startup Profiles; lazy-init SDKs (App Startup library or on first use); no I/O in `Application.onCreate`.
- Jank: JankStats, Perfetto/System Trace, Profile GPU Rendering; keep frame work < 16 ms (less on 90/120 Hz).
- Compose: stable/immutable state (`@Immutable`/`@Stable`, kotlinx immutable collections, or strong skipping mode, on by default in recent Compose compilers); read state as late as possible (lambda modifiers `Modifier.offset { }`, `graphicsLayer { }`); avoid heavy work in composition; always test performance in release build (debug Compose is slow).
- Lists: `LazyColumn` with stable `key` and `contentType`; Views: `RecyclerView` + `ListAdapter`/`DiffUtil`, never `notifyDataSetChanged()` for small changes.
- Images: Coil with size-constrained requests, memory/disk cache, placeholders; never decode full-size bitmaps; prefer WebP/AVIF, vector drawables for icons.
- Size: `isMinifyEnabled = true` + `isShrinkResources = true` in release, R8 full mode (default in AGP 8), AAB splits; inspect with APK Analyzer; remove unused deps/locales (`androidResources { localeFilters }`, `resourceConfigurations` on older AGP).
- Battery: WorkManager with constraints, batch network, no wakelocks without timeout, avoid exact alarms unless needed (requires permission), fused location with appropriate priority.

## Testing
- Unit (`src/test`): JUnit4/5, MockK (or fakes preferred for repositories), kotlinx-coroutines-test (`runTest`, `StandardTestDispatcher`, `Dispatchers.setMain` via a `MainDispatcherRule`), Turbine for `Flow` (`flow.test { awaitItem() }`), Truth/AssertK.
- Test ViewModels by sending actions and asserting `uiState` sequence; test repositories with fake data sources; Room DAO tests with in-memory DB.
- Robolectric for Android-framework code on JVM (also runs Compose UI tests on JVM).
- UI (`src/androidTest`): Compose (`createComposeRule`, `onNodeWithText`, `onNodeWithTag`, semantics), Espresso for Views; Hilt tests with `@HiltAndroidTest` + `HiltAndroidRule`. Use Gradle Managed Devices for CI (`./gradlew pixel6api34DebugAndroidTest`-style tasks defined in the project).
- Screenshot tests: Roborazzi or Paparazzi (JVM), or Compose Preview Screenshot Testing; record vs verify tasks committed to VCS.
- Commands: `./gradlew testDebugUnitTest`, `./gradlew :feature:login:testDebugUnitTest --tests "*LoginViewModelTest*"`, `./gradlew connectedDebugAndroidTest`, `./gradlew koverHtmlReport` / `jacocoTestReport` if configured.

## Build, release & store
- Signing: keystore never committed; passwords from env vars/CI secrets or `~/.gradle/gradle.properties`/`local.properties` (gitignored). Use Play App Signing (upload key ≠ app signing key; upload key can be reset via Play support, app signing key cannot be lost). Back up the upload keystore.
- Build types: `debug` (`applicationIdSuffix ".debug"`, debuggable) and `release` (minified, not debuggable); flavors for environments/brands (`productFlavors { dev; prod }` under a `flavorDimensions`). Config per variant via `buildConfigField`/resValues — never secrets.
- Versioning: `versionCode` strictly increasing integer per upload (often CI build number); `versionName` semver for humans. Duplicate versionCode = upload rejected.
- Ship AAB: `./gradlew bundleRelease` → `app/build/outputs/bundle/release/app-release.aab`. Test the bundle locally with `bundletool build-apks --connected-device` / `install-apks`.
- targetSdk: check Play's current target API requirement (raised yearly) before release; read behavior changes for each new API level.
- Tracks: internal (fast, small tester list; check the current limit) → closed (alpha/test groups) → open (beta) → production with staged rollout (e.g. 1%→5%→20%→50%→100%); watch Android vitals (crash/ANR rates) before raising; halt rollout on regressions. New personal developer accounts may require a closed test period before production — check current Play policy.
- Review Play pre-launch report (crashes, accessibility, security warnings) on every upload.
- Common rejections/policy issues: missing/incorrect Data safety form, missing privacy policy, sensitive permissions without declaration (SMS/Call log, `QUERY_ALL_PACKAGES`, `MANAGE_EXTERNAL_STORAGE`, background location, exact alarms, foreground service types), no account-deletion path for apps with accounts, misleading metadata, outdated targetSdk, broken login for reviewers (provide test credentials in App access).
- Automation: Fastlane `supply` (`fastlane supply --aab ... --track internal`) or Gradle Play Publisher; upload R8 mapping and native debug symbols with each release.

## Security
- Secrets: no API keys/secrets in code, `strings.xml`, or `BuildConfig` (all are extractable from the APK). Keep secrets server-side; for unavoidable client keys, restrict them (API key app restrictions) and inject via CI, accepting they are public.
- Local storage: Android Keystore for keys; encrypt sensitive data (Tink, or `EncryptedSharedPreferences` in existing code — check androidx.security-crypto's status, as recent releases deprecate it; prefer Tink + DataStore for new code). Tokens never in plain SharedPreferences or logs.
- `android:allowBackup` / `dataExtractionRules`: exclude tokens and sensitive DBs from backup.
- Network: HTTPS only; `network_security_config.xml` with `cleartextTrafficPermitted="false"`; user CAs trusted only in `debug-overrides`.
- Certificate pinning (OkHttp `CertificatePinner` or config `<pin-set>`): only with backup pins + expiry + a rotation plan; a wrong pin bricks the app's networking until update.
- Components: every `<activity>/<service>/<receiver>/<provider>` with an intent-filter needs explicit `android:exported`; non-public ones `exported="false"`; validate all incoming Intent extras and deep links; use `PendingIntent.FLAG_IMMUTABLE` by default.
- Permissions: request minimum, at runtime with rationale (`ActivityResultContracts.RequestPermission`), handle denial/"don't ask again"; prefer Photo Picker over storage permissions.
- WebView: JavaScript off unless needed; no `addJavascriptInterface` for untrusted content; `setAllowFileAccess(false)`; validate URLs in `shouldOverrideUrlLoading`; don't load untrusted HTTP.
- Logs: no PII/tokens in `Log.*`; strip verbose logs in release (Timber with a release tree or R8 `-assumenosideeffects`).
- Integrity: Play Integrity API for server-side verification where abuse matters; root/tamper checks are speed bumps, not security.

## Review checklist
- [ ] No `!!` outside tests; no unchecked `as` casts on nullable data.
- [ ] No `GlobalScope`, `runBlocking` on main, or `Thread.sleep` in app code.
- [ ] No network/disk/DB call on the main thread (look for missing `suspend`/`withContext`, `allowMainThreadQueries()`).
- [ ] No `Context`/`Activity`/`View` stored in a ViewModel, singleton, `object`, or `companion object`.
- [ ] Flows collected with `collectAsStateWithLifecycle`/`repeatOnLifecycle`, not raw `collect` in `onCreate`/`launchWhenStarted` (deprecated).
- [ ] `catch (e: Exception)` around suspend code rethrows `CancellationException`.
- [ ] UI state is immutable (`val`, `List`), exposed as `StateFlow` not `MutableStateFlow`.
- [ ] Composables take `modifier: Modifier = Modifier`, are stateless/hoisted; `LazyColumn` items have `key`.
- [ ] No hard-coded user-visible strings or colors in UI code/layouts.
- [ ] No secrets, keys, or URLs with tokens in code, `BuildConfig`, `strings.xml`, or committed `local.properties`/keystore.
- [ ] Logging doesn't print tokens/PII; `HttpLoggingInterceptor` BODY level only in debug.
- [ ] New manifest components declare `android:exported` correctly; `PendingIntent` uses `FLAG_IMMUTABLE`.
- [ ] New permissions are necessary, requested at runtime, with denial handled; Play policy declaration needed?
- [ ] Room schema change has a `Migration` + test; no `fallbackToDestructiveMigration()` slipped in.
- [ ] Serialized/reflection models survive R8 (keep rules or `@Serializable`/codegen); release build tested.
- [ ] Dependencies added via version catalog; no duplicate libs doing the same job (Gson+Moshi, Glide+Coil).
- [ ] `versionCode` bumped for release; targetSdk meets Play's current requirement.
- [ ] Tests added/updated for ViewModel and repository logic; lint/detekt clean with no new baseline entries.
- [ ] Process death handled for screens with user input (`SavedStateHandle`/`rememberSaveable`).

## Commands
```bash
./gradlew assembleDebug                      # build debug APK
./gradlew testDebugUnitTest                  # JVM unit tests
./gradlew connectedDebugAndroidTest          # instrumented tests on device/emulator
./gradlew lintDebug                          # Android Lint
./gradlew detekt ktlintCheck                 # static analysis/format check (if configured)
./gradlew installDebug                       # install on connected device
adb shell am start -n <pkg>/.MainActivity    # launch
./gradlew bundleRelease                      # signed AAB for Play
```
