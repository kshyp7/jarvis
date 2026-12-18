# iOS — senior practice guide
> Loaded by Jarvis agents when the project is native iOS. The project's own conventions (`.claude/jarvis-project.md` and the existing code) override this guide: follow the existing pattern, and suggest improvements separately instead of rewriting.

## Detect & check first
- Identifiers: `*.xcodeproj`, `*.xcworkspace`, `Package.swift`, `Podfile`/`Podfile.lock`, `Cartfile`, `project.yml` (XcodeGen), `Project.swift` (Tuist), `Info.plist`, `*.entitlements`, `PrivacyInfo.xcprivacy`.
- If a `.xcworkspace` exists (CocoaPods/Tuist), build the workspace, never the bare `.xcodeproj`. Generated projects (XcodeGen/Tuist): edit the spec, then regenerate; don't hand-edit `project.pbxproj`.
- Check before coding:
  - Swift version (`SWIFT_VERSION`, `swift-tools-version` in Package.swift) and strict concurrency (`SWIFT_STRICT_CONCURRENCY`, Swift 6 language mode, `.swiftLanguageMode(.v6)`). Don't silently raise or lower it.
  - Deployment target (`IPHONEOS_DEPLOYMENT_TARGET`) — gates APIs: `@Observable` and SwiftData need iOS 17+, `NavigationStack` iOS 16+. Use `if #available` / `@available` otherwise.
  - UI framework: SwiftUI, UIKit (storyboards/XIBs vs programmatic), or mixed via `UIHostingController`/`UIViewRepresentable`.
  - Schemes, build configurations (Debug/Staging/Release), `.xcconfig` files, targets (app, extensions, widgets, watch).
  - Dependency manager: SPM (`Package.resolved`), CocoaPods, Carthage. Don't introduce a second one.
  - Architecture in use (MVC, MVVM, VIPER, TCA, Clean), DI approach, networking layer, persistence, existing lint config (`.swiftlint.yml`, `.swiftformat`).
- Read 2–3 existing features end to end before adding a new one; copy their shape.

## Architecture
- Default for new SwiftUI code: MVVM with `@Observable @MainActor final class` view models; views stay dumb (render state, forward intents). Inject dependencies via initializer or `@Environment`.
- If TCA (`ComposableArchitecture`) is already used, use reducers/`@Reducer`, dependencies via `@Dependency`; don't mix MVVM into TCA features.
- Layers: View → ViewModel/Feature → Use case/Service (protocol) → Repository → API client / persistence. Domain models are plain `struct`s, independent of DTOs and `NSManagedObject`/`@Model`.
- Navigation: SwiftUI `NavigationStack(path:)` with a typed route `enum` + `navigationDestination(for:)`, owned by a router/coordinator object; UIKit: Coordinator pattern owning `UINavigationController`. Deep links map URL → route in one place.
- Modularize with local SPM packages (Features, Core, DesignSystem, Networking) for build times and boundaries; keep the app target thin.
- Legacy MVC / Objective-C: add new code in Swift alongside, don't rewrite working ObjC. Extract logic out of massive view controllers into testable services incrementally.
- Interop: Swift→ObjC needs `@objc`/`NSObject` subclass and the generated `<Module>-Swift.h`; ObjC→Swift via bridging header. Add nullability (`NS_ASSUME_NONNULL_BEGIN`, `nullable`) and `NS_SWIFT_NAME` to ObjC headers you touch. Generic lightweight annotations (`NSArray<NSString *> *`) for clean imports.
- SwiftUI in UIKit: `UIHostingController`; UIKit in SwiftUI: `UIViewRepresentable`/`UIViewControllerRepresentable` with a `Coordinator` for delegates.

## Coding standards
- Follow Swift API Design Guidelines: clarity at point of use, `lowerCamelCase` members, `UpperCamelCase` types, boolean names read as assertions (`isEnabled`), methods with side effects as verbs, argument labels form phrases.
- No `!` force unwrap, `try!`, `as!`, or implicitly unwrapped optionals outside tests and `@IBOutlet`. Use `guard let`, `if let x`, `??`, typed throws/`Result`. `fatalError` only for true programmer errors with a message.
- Prefer value types (`struct`, `enum`); `final class` by default for reference types. Conform models to `Equatable`, `Hashable`, `Sendable`, `Codable` as needed.
- Access control: `private` by default, `internal` for module API, `public`/`package` only for package boundaries. `private(set)` for read-only state.
- Program to protocols at seams (networking, storage, clock, analytics) for testability; avoid protocol-for-everything.
- Model screen state as an `enum` (`idle/loading/loaded(T)/failed(Error)`) instead of several booleans.
- Use `switch` exhaustively; avoid `default:` on your own enums so new cases fail to compile.
- Localization: String Catalogs (`Localizable.xcstrings`), `String(localized:)` / `LocalizedStringKey`; never concatenate translatable strings; use `formatted()` for numbers, dates, currency. Support Dynamic Type and Dark Mode; add `accessibilityLabel` to icon-only controls.
- No magic numbers/colors: Asset Catalog colors, design-system tokens, `Font.TextStyle`.
- Logging: `os.Logger` with subsystem/category, not `print`. Mark private data `\(value, privacy: .private)`.
- Lint/format: `swiftlint lint --strict`, `swiftlint --fix`, `swiftformat .` (or `swift format` from the toolchain). Don't reformat untouched files in a feature diff.

## Concurrency & lifecycle
- Use `async/await` over completion handlers for new code; wrap legacy callbacks with `withCheckedThrowingContinuation` (resume exactly once).
- UI state and view models are `@MainActor`. Never touch UIKit/SwiftUI state off the main actor; no `DispatchQueue.main.async` sprinkling in async code.
- Shared mutable state → `actor` or `@MainActor`, or `Mutex` (Synchronization, iOS 18+) for tiny critical sections. Types crossing isolation must be `Sendable`; avoid `@unchecked Sendable` and `nonisolated(unsafe)` unless documented why it's safe.
- Prefer structured concurrency (`async let`, `TaskGroup`) over detached `Task {}`. `Task.detached` rarely. Store long-lived `Task` handles and `cancel()` them in teardown.
- Honor cancellation: `try Task.checkCancellation()`, `Task.isCancelled` in loops; `URLSession` async calls cancel automatically.
- SwiftUI: start work in `.task {}` / `.task(id:)` (auto-cancelled on disappear), not `onAppear { Task { } }`. `onAppear` can fire multiple times; don't assume once.
- Retain cycles: escaping closures stored on `self` (Combine `sink`, timers, notification blocks, completion handlers) capture `[weak self]`; `Task {}` in a class captures `self` strongly until finished — cancel it or use weak capture for long loops. `Timer`/`CADisplayLink` retain their target. Delegates are `weak var`.
- Combine: keep `AnyCancellable` in a `Set`, prefer async sequences (`for await`, `NotificationCenter.notifications(named:)`) in new code.
- Lifecycle: use scene phase (`@Environment(\.scenePhase)`) or `UISceneDelegate`; save state on `.background`. Use `@SceneStorage`/state restoration for UI state.
- Background work: `BGTaskScheduler` (register identifiers in Info.plist `BGTaskSchedulerPermittedIdentifiers`), background `URLSession` for uploads/downloads, `beginBackgroundTask` only for short finishes (always end it). Background modes must be justified in review.

## State, data & networking
- SwiftUI state: `@State` for view-local values and owned `@Observable` objects, `@Bindable` for bindings into observables, `@Environment` for shared dependencies. Legacy `ObservableObject`: `@StateObject` owns, `@ObservedObject` borrows — never create an object in `@ObservedObject`.
- Networking: one `APIClient` over `URLSession.data(for:)`, typed `Endpoint` requests, `JSONDecoder` configured once (date strategy, `convertFromSnakeCase` or explicit `CodingKeys`). Validate `HTTPURLResponse.statusCode`.
- Map transport/HTTP/decoding errors into a domain `enum AppError: Error` with user-facing messages; never show raw `error.localizedDescription` from decoding.
- Decoding: DTOs separate from domain models; tolerate unknown enum cases (`decodeIfPresent`, fallback case) so new backend values don't crash.
- Retries with backoff only for idempotent requests; timeouts via `URLSessionConfiguration`. Use `NWPathMonitor` for reachability hints, not as a gate before requests.
- Auth: tokens in Keychain (`kSecClassGenericPassword`, sensible `kSecAttrAccessible…`); refresh token serialized through an `actor` so parallel 401s trigger one refresh.
- SwiftData: `ModelContainer` created once; `ModelContext` is not `Sendable` — use `@ModelActor` for background work; pass `PersistentIdentifier` across actors, not models. Plan `VersionedSchema` + `SchemaMigrationPlan` before shipping schema changes.
- Core Data: `viewContext` on main only; background via `newBackgroundContext()`/`performBackgroundTask`, always inside `perform {}`; pass `NSManagedObjectID` across contexts; set `automaticallyMergesChangesFromParent` and a merge policy. Enable `-com.apple.CoreData.ConcurrencyDebug 1` in debug schemes.
- Caching/offline: `URLCache` for HTTP-cacheable data, local store as source of truth for offline features, explicit sync/conflict policy. `UserDefaults` only for small preferences — never tokens or large blobs.
- Files: user data in Application Support or Documents (exclude regenerable data from backup via `isExcludedFromBackup`), caches in Caches.

## Debugging playbook
- Crash in production → Xcode Organizer > Crashes or Crashlytics/Sentry; ensure dSYMs are uploaded (`DEBUG_INFORMATION_FORMAT = dwarf-with-dsym`); symbolicate locally with `atos -arch arm64 -o App.dSYM/... -l <loadAddr> <addr>` or drag `.ips` into Xcode. Read the exception type: `EXC_BAD_ACCESS` (dangling/over-release), `EXC_BREAKPOINT`/`SIGTRAP` (Swift trap: force unwrap, index out of range, `fatalError`), `0x8badf00d` (watchdog: main thread blocked at launch/resume).
- Crash only in Release → optimization exposing UB or races; try Address/Thread Sanitizer and the Release config locally.
- Memory growth/leaks → Debug Memory Graph (purple `!` markers), Instruments Leaks + Allocations (mark generations), check `deinit` logs on view models/VCs.
- Data races/odd state → Thread Sanitizer, Swift 6 strict concurrency warnings; Main Thread Checker (on by default in Debug) for UI off-main.
- Freezes/hangs → Xcode hang reports in Organizer, Instruments Hangs/Time Profiler; look for sync I/O, `DispatchQueue.main.sync`, semaphores waiting on main, large JSON decode on main.
- Auto Layout → console "Unable to simultaneously satisfy constraints": add `accessibilityIdentifier`s, use View Debugger, fix priorities; set `translatesAutoresizingMaskIntoConstraints = false` for programmatic views.
- SwiftUI not updating / updating too often → `Self._printChanges()` in `body`, SwiftUI instrument (view body counts, update causes); check observed object ownership, identity (`id:`), and mutations off main.
- Networking → Xcode Network instrument, Proxyman/Charles, `URLSession` metrics; ATS errors (`-1022`) mean an HTTP/insecure endpoint.
- Works on simulator, fails on device → signing/provisioning profile mismatch, missing entitlement or capability (push, App Groups, Keychain sharing, iCloud), bundle ID mismatch, device-only frameworks or missing arm64 slice, case-sensitive file paths, missing Info.plist usage description (instant crash on permission request), real network/ATS, memory limits.
- Build failures → read the first error, not the last; clean build folder; `rm -rf ~/Library/Developer/Xcode/DerivedData/<Project>-*`; `xcodebuild -resolvePackageDependencies`; `pod install` (not `update`) after pulling.
- Logs from device → Console.app filtered by subsystem; `log stream --predicate 'subsystem == "com.example.app"'`.

## Performance
- Launch: keep `application(_:didFinishLaunching…)`/`App.init` minimal; defer SDK init and DB migration; avoid heavy static initializers; measure with Instruments App Launch and `XCTApplicationLaunchMetric`; check Organizer launch metrics.
- Hitches: Instruments Animation Hitches / Time Profiler; keep main-thread work per frame tiny; move parsing, image processing, sorting off main.
- SwiftUI: stable identity (`ForEach` over `Identifiable` with stable IDs, never `\.self` on mutable values or array indices); avoid `AnyView`; split large `body` into small subviews so invalidation is scoped; with `@Observable`, read only the properties a view needs; avoid creating formatters/objects inside `body`; avoid conditional modifiers that change identity.
- Lists: `List`/`LazyVStack` for long content, not `VStack` in `ScrollView`; UIKit: diffable data sources, cell reuse, prefetching (`UITableViewDataSourcePrefetching`), self-sizing cells.
- Images: downsample with `CGImageSourceCreateThumbnailAtIndex` to display size, decode off main (`byPreparingForDisplay()`/`preparingThumbnail(of:)`), cache in memory (`NSCache`) and disk; use asset catalogs, vector/SF Symbols where possible.
- App size: App Thinning report from the archive export, asset catalogs, remove unused resources and dependencies, `-Osize` only if measured; avoid bundling large assets — use On-Demand Resources/background assets.
- Energy/network: batch requests, avoid polling and timers in background, use `discretionary` background sessions for non-urgent transfers, stop location updates when done; check Energy Log / Xcode energy gauge, MetricKit (`MXMetricManager`) for field data.

## Testing
- New tests: Swift Testing (`import Testing`, `@Test`, `#expect`, `#require`, `@Suite`, parameterized `arguments:`) where the toolchain supports it; keep XCTest for existing suites, UI tests and performance tests (`measure`). Both can coexist in one target.
- Unit-test view models, reducers, services, mappers. Inject protocol-based fakes (API client, storage, clock, UUID) — no real network in unit tests; for URL-level tests use a custom `URLProtocol` stub.
- Async tests: `async` test functions, `await` the work; `confirmation()` (Swift Testing) or `XCTestExpectation`/`fulfillment(of:)` for callbacks. Mark `@MainActor` when testing main-actor types.
- Snapshot tests (`swift-snapshot-testing`) for design-system components and key screens; pin device, OS and appearance; record intentionally.
- XCUITest for a few critical flows (login, purchase, onboarding); use `accessibilityIdentifier`, launch arguments/environment to stub backend and reset state; no `sleep`, use `waitForExistence(timeout:)`.
- Test plans (`.xctestplan`) for configurations (locales, sanitizers, parallelization); enable code coverage for the app target.
- Run on a named simulator (`-destination 'platform=iOS Simulator,name=iPhone 16'` — pick one from `xcrun simctl list devices available`); packages with `swift test` (macOS-compatible code only) or `xcodebuild test -scheme <Package>` for iOS-only packages.
- Every bug fix gets a regression test that fails before the fix.

## Build, release & store
- Signing: Development/Distribution certificates + provisioning profiles (Development, Ad Hoc, App Store). Automatic signing for small teams; manual + fastlane `match` (certs/profiles in an encrypted repo) for teams/CI. Each extension needs its own bundle ID and profile; entitlements must match the App ID capabilities.
- Versioning: `MARKETING_VERSION` (`CFBundleShortVersionString`, user-facing, e.g. 2.3.0) vs `CURRENT_PROJECT_VERSION` (`CFBundleVersion`, build number, must increase for every upload of a version). Bump via `agvtool` or fastlane `increment_build_number`.
- Archive with the Release config (`xcodebuild archive`), export with an `ExportOptions.plist` (`method` app-store-connect, team ID, signing style). Keep dSYMs.
- Minimum Xcode/SDK for App Store submission changes yearly — check Apple's current requirement before release work.
- TestFlight: internal testers (team, no review) get builds immediately; external groups need Beta App Review for the first build of a version; builds expire after 90 days. Provide "What to Test" notes.
- Common App Review rejections: crashes/broken flows (2.1), incomplete metadata or placeholder content, missing demo account for login-gated apps, missing Sign in with Apple when required by third-party login rules, external purchase of digital goods instead of IAP (3.1.1, check current regional rules), missing account deletion in-app when accounts can be created (5.1.1(v)), vague permission usage strings, privacy policy missing, mismatched privacy nutrition labels. (Guideline numbers as of writing; check the current App Review Guidelines.)
- Privacy: `PrivacyInfo.xcprivacy` must declare collected data, tracking domains, and required-reason APIs (e.g. `UserDefaults`, file timestamps, system boot time, disk space) with approved reason codes; third-party SDKs on Apple's list need their own signed manifests. ATT prompt (`AppTrackingTransparency`) before tracking. Every permission needs an `NS…UsageDescription` string.
- Release: phased release (7-day rollout, pausable) for risky versions; manual release after approval when coordinating with backend; keep server compatible with previous app versions and add a forced-update mechanism.
- Fastlane: `gym` (build/archive), `pilot` / `upload_to_testflight`, `deliver` (metadata, screenshots, submit), `match` (signing), `scan` (tests), `snapshot` (screenshots). Use App Store Connect API keys in CI, not Apple ID passwords. Xcode Cloud is the alternative if already configured.

## Security
- Secrets: tokens and credentials in Keychain only; never in `UserDefaults`, Info.plist, `.xcconfig` committed to git, or source. Any key shipped in the binary is extractable — keep real secrets server-side and proxy calls.
- ATS on: no `NSAllowsArbitraryLoads`; scoped `NSExceptionDomains` only with justification.
- Certificate/public-key pinning (`URLSessionDelegate` challenge handling or `NSPinnedDomains` in Info.plist): use for high-risk apps (banking, health); pin public keys with backup pins and a rotation plan, or a bad rotation bricks the app.
- Data protection: default `NSFileProtectionComplete` for sensitive files (entitlement or per-file `.completeFileProtection`); remember background tasks can't read `complete`-protected files while locked. Keychain items `kSecAttrAccessibleWhenUnlockedThisDeviceOnly` for most secrets; biometrics via `LocalAuthentication` + `SecAccessControl` (`.biometryCurrentSet`), not a boolean check.
- Jailbreak detection is bypassable; use it only as a risk signal, and rely on server-side checks plus App Attest / DeviceCheck for integrity.
- Logging: no PII, tokens, or full request bodies in logs or crash reports; `os.Logger` privacy modifiers; scrub analytics.
- Hide sensitive screens in the app switcher snapshot (overlay on `.inactive`/`.background`); `textContentType`/`isSecureTextEntry` for passwords; disable autocorrect/caching for sensitive fields.
- Deep links / universal links: validate all parameters; never perform state-changing actions from a link without confirmation. Prefer universal links (AASA) over custom URL schemes for auth callbacks; use `ASWebAuthenticationSession` for OAuth with PKCE.
- WebViews: `WKWebView` only (no `UIWebView`), restrict JS bridges (`WKScriptMessageHandler`) to trusted origins.

## Review checklist
- [ ] `!` force unwrap, `try!`, `as!`, or IUO (`Type!`) outside tests/`@IBOutlet`.
- [ ] Strong `self` captured in an escaping closure stored on `self` (`sink`, timers, `NotificationCenter` block observers, stored completion handlers) — needs `[weak self]`.
- [ ] UI updated off the main actor; view model missing `@MainActor`; `DispatchQueue.main.async` patches in async code.
- [ ] `@unchecked Sendable`, `nonisolated(unsafe)`, or `Task.detached` without a comment explaining safety.
- [ ] `Task {}` started in `onAppear`/`init` and never cancelled — should be `.task {}` or stored and cancelled.
- [ ] `@ObservedObject var vm = VM()` (object recreated each render) — should be `@StateObject`/`@State`.
- [ ] `ForEach(..., id: \.self)` on non-unique/mutable data, or index-based IDs; `AnyView` in hot paths.
- [ ] Core Data/SwiftData objects passed across threads/actors instead of object IDs; context used outside `perform`.
- [ ] Tokens/secrets in `UserDefaults`, Info.plist, `.xcconfig`, or string literals (grep `apiKey`, `secret`, `Bearer`).
- [ ] `NSAllowsArbitraryLoads` or broad ATS exceptions added.
- [ ] `print(` or logs containing email, token, or full payloads; missing `privacy: .private`.
- [ ] Synchronous I/O, `Data(contentsOf:)` on remote URLs, large decode, or `.sync` on the main thread.
- [ ] Full-size images decoded on main / not downsampled in lists.
- [ ] New permission used without `NS…UsageDescription`, or new required-reason API without a `PrivacyInfo.xcprivacy` entry.
- [ ] Hardcoded user-facing strings not in the String Catalog; string concatenation for sentences; hardcoded colors/fonts ignoring Dynamic Type/Dark Mode.
- [ ] `default:` on an exhaustive in-house enum hiding new cases; decoding that crashes on unknown enum values.
- [ ] Missing `accessibilityLabel` on icon-only buttons.
- [ ] Hand-edited `project.pbxproj` conflicts, wrong target membership, or a new dependency added via a second package manager.
- [ ] Build number not bumped / marketing version mismatch across app and extensions for a release.
- [ ] New logic without tests; network hit in unit tests; `sleep` in UI tests.

## Commands
```bash
xcrun simctl list devices available                     # list simulators
xcodebuild -list -workspace App.xcworkspace             # schemes & configs
xcodebuild build -workspace App.xcworkspace -scheme App \
  -destination 'platform=iOS Simulator,name=iPhone 16'
xcodebuild test -workspace App.xcworkspace -scheme App \
  -destination 'platform=iOS Simulator,name=iPhone 16' -testPlan App   # -only-testing:AppTests/FooTests
swift test                                              # SPM package (macOS-compatible)
swiftlint lint --strict && swiftformat --lint .
xcodebuild archive -workspace App.xcworkspace -scheme App -configuration Release \
  -archivePath build/App.xcarchive -destination 'generic/platform=iOS'
xcodebuild -exportArchive -archivePath build/App.xcarchive \
  -exportOptionsPlist ExportOptions.plist -exportPath build/export
bundle exec fastlane gym && bundle exec fastlane pilot upload
```
