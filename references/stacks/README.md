# Stack guides

Senior-level practice for one tech stack per file: architecture, coding standards, concurrency and lifecycle, data, debugging, performance, testing, release and security, plus a review checklist and the usual commands. Agents load **only the guide for the stack in front of them**, and only the sections they need, so stacks you don't use cost nothing.

## Which guide

| The project has… | Guide |
|---|---|
| `build.gradle(.kts)` with `com.android.application`, `AndroidManifest.xml`, Kotlin/Java sources (no `pubspec.yaml`, no `react-native` in package.json) | `android.md` |
| `*.xcodeproj` / `*.xcworkspace` / `Package.swift` with an iOS app target (no `pubspec.yaml`, no `react-native`) | `ios.md` |
| `pubspec.yaml` with a `flutter:` section | `flutter.md` |
| `package.json` with `react-native` or `expo` | `react-native.md` |

Cross-platform projects (Flutter, React Native) also contain `android/` and `ios/` folders: use the Flutter or React Native guide, and open `android.md` / `ios.md` only for native-side work (Gradle, signing, Podfile, a native module, a platform channel).

No guide for the stack yet (web, backend, …)? Work from general senior practice and the project's own conventions, and say in your report that no guide was available. For new or recently changed tech, check the installed version and current docs first (SKILL.md step 2c). If the same stack keeps coming up, propose a guide for it (see *Adding a stack*).

## How Jarvis uses them
- **Jarvis** picks the guide from the table and puts its full path in every brief for code, test, review or release work (`Stack guide:` line in `templates/agent-brief.md`). When it does the work itself, it reads the relevant sections too.
- **Coder / mobile:** read *Architecture*, *Coding standards* and the section for the task (e.g. *Concurrency & lifecycle*) before writing code.
- **QA:** *Testing*, plus *Debugging playbook* when investigating.
- **Reviewer:** the *Review checklist*, then the sections behind any finding.
- **DevOps:** *Build, release & store*.
- **Estimator:** *Build, release & store* for steps people forget to estimate (signing, store review).

Version-specific details (store rules, API availability, tool flags) change often. When one matters for the task, check the current docs or the installed version before relying on it.

## Order of authority
1. What the user says in this conversation.
2. The project's conventions: `.claude/jarvis-project.md` and the existing code. Follow the pattern already in use (GetX, MVC, Redux-saga…) and suggest improvements separately; never rewrite working code toward this guide unasked.
3. These guides.
4. General knowledge.

## Adding a stack
Copy the headings of any existing guide (keep them identical, the tests check them), keep it under ~230 lines, name the concrete smell to grep for in every review-checklist item, and add a row to the table above.
