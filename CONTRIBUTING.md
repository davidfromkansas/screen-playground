# Contributing to Screen Playground

Thanks for helping! Bug reports, ideas and pull requests are all welcome.

## Reporting bugs and ideas

- **Bugs:** [open an issue](https://github.com/davidfromkansas/screen-playground/issues/new/choose) with your macOS
  version, Screen Playground version (**Screen Playground › About**), what you did, and what happened. A short screen
  recording helps a lot (Screen Playground can make one!).
- **Ideas:** open a feature request and describe the problem you want solved, not only the solution.
- **Questions, and videos you made:** use [Discussions](https://github.com/davidfromkansas/screen-playground/discussions).
- **Security problems:** please don't open a public issue — see [SECURITY.md](SECURITY.md).

## Building from source

Requirements: macOS 15 or later, Xcode 26 or later, and [XcodeGen](https://github.com/yonaskolb/XcodeGen).
`ffmpeg` and `jq` are only needed for the end-to-end tests.

```bash
brew install xcodegen ffmpeg jq
make run        # generate the Xcode project, build, launch
```

The Xcode project is generated from `project.yml`, so edit that (not the `.xcodeproj`) when adding files or settings,
then run `make gen`.

**Signing.** Builds are ad-hoc signed by default, so macOS forgets the Screen Recording permission after each rebuild.
To keep it, create `Configs/Signing.local.xcconfig` (it's git-ignored) with an identity from your keychain:

```
CODE_SIGN_IDENTITY = Apple Development: Your Name (TEAMID)
```

A free Apple ID works: Xcode › Settings › Accounts › Manage Certificates › **+** › Apple Development.

## Tests

```bash
make test-fast  # pure-Swift unit tests (seconds)
make test       # all package tests, including Metal rendering and export
make e2e        # headless scenarios: exports checked with ffprobe
xcodebuild test -project ScreenPlayground.xcodeproj -scheme ScreenPlayground \
  -destination 'platform=macOS,arch=arm64'   # app tests (recorder tests need Screen Recording)
```

Recorder tests only run when the test host already has Screen Recording permission, and they never use the microphone
or camera. The UI automation tests (`DemoRunnerTests`) move the real mouse, so they only run with `PG_UI_TESTS=1`.

## Pull requests

1. Fork the repo and create a branch from `main`.
2. Keep changes focused: one fix or feature per pull request.
3. Add or update tests for behaviour changes, and run `make test-fast` (and `make test` for rendering or export
   changes) before opening the pull request.
4. Match the surrounding code style: Swift 6 with strict concurrency, small types, comments that explain *why*.
5. For UI changes, include a before/after screenshot in the pull request.

CI builds the app and runs the unit tests on every pull request.

## Project layout

| Path | What's there |
|---|---|
| `App/ScreenPlayground` | The macOS app: recorder UI, editor, settings, updater, automation server |
| `Packages/PlaygroundKit` | The engine as Swift packages: project format, timeline, motion, composition, Metal renderer, media, export, capture |
| `Tools/pgctl` | The command-line tool (also an MCP server) for scripting and AI agents |
| `skills/` | The AI-agent skill that ships inside the app |
| `site/` | The landing page |
| `scripts/` | Release, end-to-end tests and the README media builders |

## Forking and shipping your own build

You're free to fork and ship your own version under the MIT license. A few things are specific to the official build:

- **Name and icon.** The license covers the code, not the "Screen Playground" name or icon. Please give your fork its
  own name and icon so people don't confuse it with the official app.
- **Bundle ID.** Change `PRODUCT_BUNDLE_IDENTIFIER` (and `Control.releaseBundleID` in `PlaygroundCore/Control.swift`).
- **Updates.** The updater only installs releases signed by the official Developer ID team. Point
  `UpdateFeed.defaultURL` at your own feed and change `UpdateInstaller.releaseRequirement` to your team ID, or turn
  automatic updates off.
- **Releases.** `scripts/release.sh` builds, notarizes and publishes using your own Developer ID certificate and a
  `notarytool` keychain profile.

## Code of conduct

Everyone taking part is expected to follow the [code of conduct](CODE_OF_CONDUCT.md).

By contributing, you agree that your contributions are licensed under the [MIT License](LICENSE).
