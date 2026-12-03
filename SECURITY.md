# Security policy

## Reporting a vulnerability

Please **don't** report security problems in public issues. Instead, use GitHub's private reporting:
[Report a vulnerability](https://github.com/davidfromkansas/screen-playground/security/advisories/new).

Include what you found, how to reproduce it, and what an attacker could do with it. You'll get a reply within a week,
and credit in the release notes once it's fixed (unless you'd rather not).

## Supported versions

Only the latest release gets security fixes. The app updates itself, so most people are on it.

## What's in scope

Areas where a bug could matter most:

- **The updater** (`App/ScreenPlayground/Updates`): it downloads releases and must only install ones that match the
  published checksum and are signed by the official Developer ID team and notarized.
- **The local control socket** (`App/ScreenPlayground/Automation`, `Packages/PlaygroundKit/Sources/PlaygroundCore/Control.swift`):
  it must only accept connections from the same user.
- **Demo automation** (`DemoRunner`): it clicks and types on your behalf, and must never type into password fields
  or click a target that something else is covering.
- **Project files**: opening a `.screenplayground` project from someone else should never run code or touch files
  outside it.
