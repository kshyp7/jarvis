# React Native — senior practice guide
> Loaded by Jarvis agents when the project is React Native. The project's own conventions (`.claude/jarvis-project.md` and the existing code) override this guide: follow the existing pattern, and suggest improvements separately instead of rewriting.

## Detect & check first
- RN project if `package.json` has `react-native` or `expo`; Expo if `expo` dep plus `app.json`/`app.config.(js|ts)`; `android/` + `ios/` folders mean bare or prebuilt.
- Workflow: **managed Expo** (no native folders, CNG via `npx expo prebuild`), **prebuild/CNG** (native folders generated, often gitignored; never hand-edit them, use config plugins), **bare RN** (native folders committed and edited directly). Check `.gitignore` for `android/`/`ios/`.
- Versions: `react-native`, `expo` (SDK), `react`, `hermes` usage. Check `npx expo-doctor` or `npx react-native info`.
- New Architecture: default on since RN 0.76 / Expo SDK 52. Check `newArchEnabled` in `android/gradle.properties`, `RCT_NEW_ARCH_ENABLED`/Podfile, or `expo.newArchEnabled` in app config. Verify any native lib you add supports it (reactnative.directory).
- Navigation: `expo-router` (file-based, `app/` dir) vs `@react-navigation/*` (config-based). Don't mix.
- State: TanStack Query, RTK Query, Redux Toolkit, redux-saga, Zustand, MobX, Jotai, Context. Reuse what exists.
- TypeScript: `tsconfig.json` `strict`; JS-only legacy files. Package manager from lockfile (`yarn.lock`, `package-lock.json`, `pnpm-lock.yaml`, `bun.lockb`); never mix.
- `metro.config.js` (custom resolvers, SVG transformer, monorepo `watchFolders`), `babel.config.js` (Reanimated/worklets plugin must be last if listed manually).
- Env/config: `react-native-config`, `EXPO_PUBLIC_*`, `app.config.ts` `extra`, `eas.json` profiles.

## Architecture
- Feature folders: `src/features/<feature>/{screens,components,hooks,api,types.ts}`; shared in `src/{components,theme,lib,services,navigation}`. With expo-router keep `app/` thin: route files import screens from `src/features`.
- Layering: screen (layout, wiring) → hooks (`useOrders`, logic) → services/api (HTTP, mapping DTO→domain) → storage. Components never call `fetch` directly.
- Server state (remote data) in TanStack Query/RTK Query; client state (UI, session, prefs) in Zustand/Redux slices. Never copy query data into a global store.
- Navigation: one root navigator, auth vs app stacks switched by auth state (not `navigate('Login')` imperatively). Typed routes: `RootStackParamList` + `NativeStackScreenProps`, or expo-router typed routes (`experiments.typedRoutes`). Deep-link config lives with navigation.
- Native boundary: wrap native modules in a TS service (`src/services/biometrics.ts`) so screens don't import native libs. New native code: Expo Modules API (Swift/Kotlin) or Turbo Module with codegen spec; no legacy bridge modules for new work.
- Legacy apps (JS, class components, redux-saga, legacy bridge): match existing patterns in touched files; new files may be TS function components if the project already accepts TS. Don't migrate sagas/classes as a side effect; propose migration separately.

## Coding standards
- TypeScript `strict: true`; no `any` (use `unknown` + narrowing); no `@ts-ignore` without a reason comment (prefer `@ts-expect-error`).
- Type navigation params, API responses (zod/valibot at boundaries for untrusted data), and props. Avoid `React.FC`; type props explicitly.
- Function components + hooks only for new code. Rules of hooks: top level, no conditional hooks; exhaustive deps (`react-hooks/exhaustive-deps` on, fix instead of disabling).
- Styling: `StyleSheet.create` or the project's system (NativeWind, Tamagui, Restyle, styled-components). Colors/spacing/typography from theme tokens; support dark mode via `useColorScheme`. No magic numbers repeated.
- Lists: no inline heavy closures/objects in `renderItem`/`style` of large lists; stable `keyExtractor` from IDs, never index.
- Platform code: `Component.ios.tsx`/`Component.android.tsx` for big divergence, `Platform.select`/`Platform.OS` for small. Respect safe areas (`react-native-safe-area-context`), keyboard (`KeyboardAvoidingView` or `react-native-keyboard-controller`).
- Accessibility: `accessibilityRole`, `accessibilityLabel`, hit slop ≥ 44pt, dynamic font scaling not disabled.
- Text must be inside `<Text>`; no `console.log` left in (strip with `babel-plugin-transform-remove-console` in release).
- Lint/format: `npx eslint . --ext .ts,.tsx` (`@react-native/eslint-config` or `eslint-config-expo`), `npx prettier --check .`, `npx tsc --noEmit`.

## Concurrency & lifecycle
- Every `useEffect` that subscribes (listeners, timers, `AppState`, `NetInfo`, `Keyboard`, sockets) returns cleanup (`sub.remove()`, `clearInterval`).
- Fetches in effects: `AbortController`, abort on cleanup; TanStack Query passes `signal` to `queryFn`; forward it to fetch/axios.
- No state updates after unmount/screen blur: cancel work; use `useFocusEffect` for focus-scoped work (refresh, listeners) instead of mount effects.
- Stale closures: use functional `setState(prev => …)`; refs for latest values in long-lived callbacks.
- `AppState` (`active`/`background`/`inactive`): pause polling, refetch on foreground (TanStack `focusManager` wired to AppState), lock sensitive screens.
- Background work is OS-limited: iOS ~30s after backgrounding, BGTaskScheduler is opportunistic; Android Doze/WorkManager. Use `expo-background-task`/`expo-task-manager` or `react-native-background-fetch`; never assume timers run in background. Push (FCM/APNs via `expo-notifications`/Notifee) for server-driven work.
- Threads: JS thread runs React + business logic; UI thread renders native views. Long JS work (big JSON parse, sorting thousands of items) blocks touches. Chunk it, move to native, or defer.
- `InteractionManager.runAfterInteractions` (or `requestIdleCallback`) to defer heavy work until navigation transitions finish.
- Animations/gestures: Reanimated shared values + worklets on UI thread with `react-native-gesture-handler`; call JS from worklets via `runOnJS` (or its replacement in newer Reanimated/worklets versions); don't read React state inside worklets.

## State, data & networking
- TanStack Query: query keys as arrays from a key factory (`orderKeys.detail(id)`); set `staleTime` deliberately; `retry` limited (no retry on 4xx); invalidate after mutations; optimistic updates with rollback in `onError`.
- HTTP: one client (axios instance or fetch wrapper) with base URL, timeout, auth header injection, 401 → refresh-token flow with a single in-flight refresh, request IDs.
- Map errors at the service layer into typed app errors (network, timeout, unauthorized, validation, server) → user-facing messages; never show raw error text.
- Storage: `react-native-mmkv` (fast, sync) or AsyncStorage for non-sensitive data/cache; **tokens and secrets only in `expo-secure-store` or `react-native-keychain`** (Keychain/Keystore).
- Persist query cache with `@tanstack/query-async-storage-persister`/MMKV persister when offline is required; version persisted schemas and migrate.
- Offline: `@react-native-community/netinfo` + TanStack `onlineManager`; queue mutations; idempotency keys for retries; show offline state.
- Env config (`react-native-config`, `EXPO_PUBLIC_*`, `extra`) is baked into the bundle/binary and readable by anyone: config only, never secrets. Separate dev/staging/prod via EAS profiles or build flavors/schemes.

## Debugging playbook
| Symptom | Where to look | Tool |
|---|---|---|
| Red box / LogBox JS error | JS stack, component stack | React Native DevTools (press `j` in Metro; RN 0.76+) |
| App closes with no red box | Native crash | `adb logcat *:E`, Android Studio Logcat; Xcode console / Devices → crash logs |
| "Unable to resolve module" / stale code | Metro cache, wrong import path | `npx react-native start --reset-cache` / `npx expo start -c`; delete `node_modules`, reinstall |
| iOS build fails after dep change | Pods out of sync | `cd ios && pod install` (`--repo-update`); clean DerivedData; `npx expo prebuild --clean` |
| Gradle errors | AGP/Kotlin/JDK mismatch, duplicate classes | `cd android && ./gradlew clean`; check JDK 17, `gradle.properties`, `./gradlew app:dependencies` |
| Native module "null"/not found | Autolinking, not rebuilt, Expo Go lacks module | rebuild native app (dev client, not Expo Go); `npx react-native config`; check New Arch support |
| Works in dev, fails in release | Minification (R8/ProGuard rules), env vars missing in build profile, Hermes behavior differences, missing native config (permissions, Info.plist keys, ATS/cleartext), `__DEV__` branches | `npx react-native run-android --mode release`, `npx expo run:ios --configuration Release`; read logcat/Xcode console |
| Unreadable release stack traces | Missing Hermes source maps | Upload source maps to Sentry/Crashlytics; symbolicate with `metro-symbolicate` |
| Jank / slow screen | JS thread vs UI thread | Perf monitor (dev menu), React DevTools Profiler, Android Studio / Xcode Instruments, `why-did-you-render` |
| Network failures | Request/response, cert, cleartext | DevTools Network tab (in recent RN versions; otherwise Reactotron/Proxyman/Charles); Android `usesCleartextTraffic` |
- Flipper is deprecated/removed from the RN template (0.74+); use React Native DevTools, Reactotron, or platform tools.
- Reproduce first, read the full native log, then change one thing at a time; record root cause in the fix.

## Performance
- Target 60/120 fps: keep JS frame work < ~16 ms; measure in a release build on a low-end Android device, not dev mode.
- Lists: `@shopify/flash-list` for long/complex lists (check the installed major version's requirements: v2 targets the New Architecture). FlatList: `keyExtractor`, `getItemLayout` for fixed heights, `initialNumToRender`, `windowSize`, `maxToRenderPerBatch`, `removeClippedSubviews` (Android). Memoize `renderItem` and item components (`React.memo`). Never `ScrollView` + `map` for long data.
- `React.memo`/`useMemo`/`useCallback` where profiling shows wasted renders or for list items/props of memoized children; React Compiler (if enabled) removes most manual memoization, so don't add it blindly.
- Context: split contexts, memoize values; high-frequency state in Zustand/Jotai with selectors to avoid tree-wide re-renders.
- Images: `expo-image` (or `react-native-fast-image` in older bare apps) with caching, correct sizes from CDN, placeholders/blurhash; avoid huge PNGs in bundle; use WebP/AVIF.
- Animations: Reanimated (UI thread) over `Animated` JS-driven; if using `Animated`, `useNativeDriver: true`.
- Startup: Hermes on (default); lazy-load screens/routes; defer non-critical SDK init; keep splash until fonts/auth hydrated (`expo-splash-screen`); avoid synchronous large storage reads at boot.
- Bundle size: audit with `npx react-native-bundle-visualizer` / `expo-atlas`; avoid moment/lodash full imports; enable R8/`shrinkResources` on Android; app thinning on iOS.
- Memory: unsubscribe listeners, release large images, watch for leaks with Xcode Instruments / Android Studio Profiler.

## Testing
- Unit/component: Jest (`jest-expo` or `@react-native/jest-preset`) + `@testing-library/react-native` (query by role/text, `userEvent`, no snapshot-only tests). `@testing-library/jest-native` matchers are built into recent RNTL versions.
- Mock native modules in `jest.setup.ts` (`jest.mock('react-native-mmkv')`, Reanimated `react-native-reanimated/mock`, `@react-native-async-storage/async-storage/jest/async-storage-mock`); extend `transformIgnorePatterns` for untranspiled RN packages.
- API: MSW (`msw/native`) for request-level mocks; wrap tests in a fresh `QueryClient` with `retry: false`.
- Hooks: `renderHook` from RNTL. Test navigation flows with a real navigator in tests, not mocked `navigate`.
- E2E: Maestro (YAML flows, simple, works with Expo/EAS) or Detox (gray-box, bare apps, CI-heavy). Add `testID` on key elements.
- Commands: `npx jest`, `npx jest --coverage`, `maestro test .maestro/`, `detox build -c ios.sim.release && detox test -c ios.sim.release`.

## Build, release & store
- EAS: profiles in `eas.json` (development/preview/production); `eas build -p android|ios --profile production`; `eas submit -p ios|android`; credentials managed by EAS unless the team owns them; `autoIncrement` for build numbers with `appVersionSource: "remote"`.
- EAS Update (OTA): only JS/asset changes. Any native change (new native lib, config plugin, permissions, SDK upgrade, app config affecting native) needs a store build. Set `runtimeVersion` (policy `fingerprint` or `appVersion`) so updates only reach compatible binaries; publish to a channel (`eas update --channel production`), stage rollouts, keep rollback (`eas update:republish`).
- OTA vs store: bugfix in JS → OTA; native/permission/store-metadata change or anything Apple review guidelines would consider a feature change → store release.
- Bare Android: release keystore never in git; signing via `~/.gradle/gradle.properties` or CI secrets; bump `versionCode` (int, monotonic) and `versionName`; build AAB with `./gradlew bundleRelease`; Play Console tracks internal → closed → open → production with staged rollout.
- Bare iOS: bump `CFBundleShortVersionString` and `CFBundleVersion`; signing via Xcode automatic or Fastlane `match`; archive with Xcode or `fastlane gym`; TestFlight internal → external → App Store; privacy manifest (`PrivacyInfo.xcprivacy`) and usage-description strings required.
- Fastlane lanes for repeatable builds (`gym`, `pilot`, `supply`, `match`); CI on GitHub Actions/Bitrise/EAS Workflows.
- Crash reporting: `@sentry/react-native` (Expo plugin uploads source maps on EAS builds) or Firebase Crashlytics; upload Hermes source maps and dSYMs for every release and every OTA update.
- Release checklist: version bumped, changelog, release build smoke-tested on real devices, source maps uploaded, staged rollout, monitor crash-free rate before 100%.

## Security
- Tokens/refresh tokens/PII in `expo-secure-store`/`react-native-keychain` only; never AsyncStorage/MMKV unencrypted, never Redux persist in plain text.
- The JS bundle and env config are extractable from the APK/IPA: no API secrets, private keys, or admin credentials in the app. Secrets stay on a backend proxy.
- Certificate pinning (`react-native-ssl-public-key-pinning`, TrustKit) only with backup pins and a rotation plan; a bad pin bricks the app until a store update.
- Deep links/universal links: validate params and host, never trust them for auth decisions; use App Links/Universal Links (verified) over custom schemes for sensitive flows.
- `react-native-webview`: `originWhitelist` restrictive, validate `onMessage` origin/payload, `javaScriptEnabled` only if needed, no `allowFileAccess`/`allowUniversalAccessFromFileURLs`, don't inject tokens into untrusted pages.
- No PII/tokens in logs, analytics, or crash breadcrumbs; scrub Sentry events (`beforeSend`).
- HTTPS only (ATS on iOS, no cleartext on Android in release); biometric gate via `expo-local-authentication` for sensitive actions; obfuscation (R8/Hermes bytecode) is not a security boundary.
- Check `npm audit`/Dependabot for vulnerable deps; request only needed permissions with clear rationale strings.

## Review checklist
- [ ] `any`, `as any`, `@ts-ignore` added
- [ ] `useEffect` without cleanup for subscriptions, timers, listeners, `AppState`/`NetInfo`
- [ ] fetch in effect without `AbortController`/`signal`
- [ ] `eslint-disable react-hooks/exhaustive-deps` or missing deps
- [ ] inline arrow `renderItem` / inline style objects in large lists; `ScrollView` + `.map` over long data
- [ ] missing or index-based `key`/`keyExtractor`
- [ ] tokens/PII in AsyncStorage, MMKV, Redux persist, or logs
- [ ] secrets in `.env`, `EXPO_PUBLIC_*`, `react-native-config`, or app config
- [ ] server data copied into Redux/Zustand instead of query cache
- [ ] `fetch`/axios called directly from components
- [ ] untyped navigation params / `navigation: any`
- [ ] hardcoded colors/spacing instead of theme tokens; no dark-mode handling
- [ ] new native dependency shipped as OTA update, or without New Architecture support
- [ ] hand edits in generated `android/`/`ios/` in a prebuild/CNG project
- [ ] `console.log` left in, or `__DEV__`-only code paths hiding release bugs
- [ ] JS-driven animations (`Animated` without `useNativeDriver`) or heavy work on JS thread during gestures
- [ ] WebView with permissive `originWhitelist` or unvalidated `onMessage`
- [ ] deep link params used without validation
- [ ] missing `accessibilityLabel`/role on touchables; tiny hit areas
- [ ] no tests for new hooks/services; version/build number not bumped for release

## Commands
```bash
npm ci                                   # or yarn install --frozen-lockfile / pnpm i --frozen-lockfile
npx react-native start --reset-cache     # Expo: npx expo start -c
npx react-native run-android             # Expo: npx expo run:android
npx react-native run-ios                 # Expo: npx expo run:ios
cd ios && pod install && cd ..           # bare only (or npx pod-install)
npx jest                                 # tests
npx eslint . && npx prettier --check .   # lint/format
npx tsc --noEmit                         # typecheck
npx expo-doctor                          # Expo dependency/config health
npx expo install --check                 # align deps with Expo SDK
npx expo prebuild --clean                # regenerate native folders (CNG)
eas build -p all --profile production    # cloud builds
eas submit -p ios --latest               # store upload (and -p android)
eas update --channel production -m "msg" # OTA (JS/assets only)
```
