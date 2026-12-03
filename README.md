<p align="center">
  <img src="docs/images/icon.png" width="128" alt="Screen Playground app icon">
</p>

<h1 align="center">Screen Playground</h1>

<p align="center">
  <b>Screen recordings that look edited — automatically.</b><br>
  A free, native Mac app: record your screen and get a polished video with zooms that follow your clicks,
  a smooth cursor and a beautiful background.
</p>

<p align="center">
  <a href="https://github.com/davidfromkansas/screen-playground/releases/latest"><img src="docs/images/button-download.png" height="64" alt="Download Screen Playground for macOS"></a>
  &nbsp;
  <a href="https://davidfromkansas.github.io/screen-playground/media/highlight-reel.mp4"><img src="docs/images/button-demo.png" height="64" alt="Watch the demo video"></a>
  <br>
  <sub>Free and open source (MIT) · macOS 15 or later · Apple silicon &amp; Intel · No account</sub>
</p>

<p align="center">
  <a href="https://davidfromkansas.github.io/screen-playground/media/highlight-reel.mp4">
    <img src="docs/images/reel-poster.jpg" width="820" alt="Watch the 40-second demo: editing a recording in Screen Playground">
  </a>
  <br><sub><b><a href="https://davidfromkansas.github.io/screen-playground/media/highlight-reel.mp4">▶ Watch the 40-second demo</a></b> — pick a look, add zooms and captions, split and speed up clips, crop, export.</sub>
</p>

---

## What you get

<p align="center">
  <img src="docs/images/demo.gif" width="720" alt="A project-tracker demo that zooms into each click, adds captions and ends with confetti">
  <br><sub>Rendered by Screen Playground: zooms on the clicks, a smooth cursor, captions and a wallpaper (on a mock app).</sub>
</p>

- **Automatic zoom.** The video zooms in where you click and eases back out, so viewers always see what matters.
- **A smooth cursor.** Shaky mouse movement becomes a calm glide, sharp at any size, with click effects.
- **Beautiful backgrounds.** Wallpapers, gradients, padding, rounded corners and shadows, in 16:9, 9:16, square and more.
- **Quick edits.** Trim, cut, speed up the slow parts, crop, add captions, blur anything private.
- **Camera, mic and music.** Add your webcam, your voice, system audio and background music.
- **Export anywhere.** MP4 up to 4K at 60 fps, GIF or ProRes, or copy straight to the clipboard and paste into Slack.
- **Private by design.** No account, no tracking. Your recordings never leave your Mac.

## Install

1. [Download the latest release](https://github.com/davidfromkansas/screen-playground/releases/latest) (`ScreenPlayground-x.y.z.dmg`).
2. Open it and drag **Screen Playground** into **Applications**.
3. Open the app and choose where to keep your recordings. The default is `~/ScreenPlayground`.

<p align="center">
  <img src="docs/images/welcome.png" width="520" alt="The welcome screen: choose where to save recordings">
</p>

macOS will ask for **Screen Recording** permission the first time you record. Microphone, camera, Accessibility and
Input Monitoring are optional. The app updates itself: when a new version is out, it downloads in the background and
asks before restarting.

## Make your first video

1. Press **⌥⌘↩** anywhere (or click **New recording**). Pick a display, a window or an area, then click **Record**.
2. Do your thing. Press **⌥⌘↩** again to stop.
3. The editor opens with zooms already added. Pick a background, add captions, split and trim clips, or just keep the
   defaults.
4. Click **Export**: save a file, or copy it to the clipboard and paste it wherever you're sharing.

<p align="center">
  <img src="docs/images/editor.png" width="820" alt="The editor: preview, style panel and a timeline with clips, zooms and a caption">
</p>

**Edit individual clips.** Put the playhead where you want and click the scissors (or press **C**) to split the
recording into clips. Click any clip to speed it up or slow it down (0.5× to 8×), change its volume, or hide the cursor
just for that part; press **Delete** to cut it.

<p align="center">
  <img src="docs/images/clips.png" width="820" alt="The timeline split into three clips, the middle one at 2× with the Clip inspector open">
</p>

**Crop by dragging.** Click **Crop** and pull the glowing frame's corners or edges, or pick 16:9, 4:3, 1:1 or 9:16.
Press Return to apply.

<p align="center">
  <img src="docs/images/crop.png" width="820" alt="Crop mode with a glowing, draggable frame and aspect presets">
</p>

## Let an AI agent make the demo

Ask Claude Code, the Claude app or Codex for *"a 20-second demo of the signup flow on localhost:3000"*.
The agent writes a short script. Screen Playground then clicks and types through it with a real, smooth cursor while
recording, zooms in on the clicks, adds the captions, cuts dead time and exports an MP4.

<p align="center">
  <img src="docs/images/agent-caption.png" width="640" alt="A frame from an agent-made demo with a caption">
</p>

**Set it up:** in Screen Playground open **Settings › Agents & command line** and click **Set Up…** next to your agent
app. Or, from a terminal:

```bash
pgctl install --for claude-code      # Claude Code: adds a skill; it runs pgctl from its terminal
pgctl install --for claude-desktop   # the Claude app's chats: adds an MCP server
pgctl install --for codex            # Codex CLI / IDE: adds an MCP server
```

- Allow **Screen Recording** and **Accessibility** for Screen Playground. Accessibility is what lets it click and type.
- While a demo runs, your cursor moves on its own. **Press Esc or move the mouse to stop it**; what was recorded so
  far is kept.
- It never types into password fields and won't click when a popup covers the target. If the app you're demoing
  needs a login, sign in to it yourself first.
- Cloud agents (Codex cloud tasks, claude.ai on the web, Claude Code on the web) run on remote machines and can't
  record your screen.

<details>
<summary><b>pgctl commands</b></summary>

| Command | What it does |
|---|---|
| `pgctl run demo.json` | Perform a demo script while recording, then finalize and export it (`pgctl help script` explains the format). |
| `pgctl record start` / `mark` / `record stop` | Record while the agent drives the app itself, dropping caption and zoom marks. |
| `pgctl frames <project>` | Render frames and a contact sheet, so the agent can check its own video. |
| `pgctl edit <project>` | Add captions or zooms, cut, speed up, cut idle time, or change the look; saved to the project. |
| `pgctl export <project> out.mp4` | Export to MP4, GIF or ProRes. |
| `pgctl mcp` | The same tools over MCP, for apps without a terminal. |

Add `--json` to any command for machine-readable output; errors include a `code` and a suggested `fix`. `pgctl`
lives inside the app (`Screen Playground.app/Contents/MacOS/pgctl`); `pgctl install` links it into `~/.local/bin`.
The agent skill is in [skills/screen-playground-demo/SKILL.md](skills/screen-playground-demo/SKILL.md).
</details>

## Keyboard shortcuts

| Anywhere | | Editor | |
|---|---|---|---|
| ⌥⌘↩ | Start / stop recording | Space | Play / pause |
| ⌥⌘P | Pause / resume | C | Split at the playhead |
| ⌃⌥⌘F | Add a flag | X | Delete the section under the playhead |
| | | Z / M | Add a zoom / a mask |
| | | ←  → | Step a frame (⇧ for a second) |
| | | ⌘C | Copy the current frame |
| | | ⌘Z / ⇧⌘Z | Undo / redo |

## Questions

<details>
<summary><b>Where are my recordings?</b></summary>

In the folder you chose on first launch (`~/ScreenPlayground` by default), in **Projects**; exports go to **Exports**.
Change it any time in **Settings › Storage**, which moves your projects along. If you used a version before 0.3, your
recordings stay in `~/Movies/Screen Playground`.
</details>

<details>
<summary><b>Is it really free? Does it send anything anywhere?</b></summary>

Yes, it's free, with no account. Recordings never leave your Mac. The only network request is a check for a newer
version (at launch and every few hours), which asks GitHub for a small public file and sends nothing about you. Turn it off in **Settings › Updates**.
</details>

<details>
<summary><b>It keeps asking for Screen Recording permission</b></summary>

After allowing it in **System Settings › Privacy & Security › Screen Recording**, quit and reopen Screen Playground.
macOS only applies the permission on the next launch.
</details>

<details>
<summary><b>How much space do recordings take?</b></summary>

Roughly 100–250 MB per minute, less when the screen is mostly still. Delete a project from the Home screen
(right-click › Move to Trash).
</details>

---

## For developers

Requires macOS 15+ and Xcode 26+, plus `xcodegen` (and `ffmpeg`/`jq` for the end-to-end tests):
`brew install xcodegen ffmpeg jq`.

```bash
make run        # generate the Xcode project, build, launch
make test-fast  # pure-Swift unit tests (seconds)
make test       # all package tests incl. Metal render + export
make e2e        # headless scenarios → MP4s checked with ffprobe
```

Builds are ad-hoc signed by default, so macOS may ask for Screen Recording again after a rebuild; to keep the
permission, set your own signing identity in `Configs/Signing.local.xcconfig` (see [CONTRIBUTING.md](CONTRIBUTING.md)).
Releases are built, notarized and published with `scripts/release.sh <version> --publish`, which also publishes the
update feed. `scripts/make-reel.py` rebuilds the highlight reel.

### How it works

- **Record raw, render in post.** ScreenCaptureKit records the screen *without* the cursor into crash-safe fragmented
  movies; mouse moves, clicks, keys and cursor images are logged separately.
- **Edit non-destructively.** All edits are project state (`project.json` inside a `.screenplayground` package).
- **One renderer.** Deterministic spring physics drive the cursor and camera, and a single Metal compositor renders
  both the preview and the export, so what you see is what you export.

| Package module | Role |
|---|---|
| `PlaygroundCore` | Project format, typed source/output time, bundle I/O, control protocol |
| `Timeline` | TimeMap (cuts/speed), edits, auto-zoom, marks, idle detection |
| `Motion` | Springs, cursor processing, camera path |
| `Composition` | Scene evaluator and layout → `FrameDescription` |
| `Render` | Metal compositor, cursor art, wallpapers, captions, keycaps |
| `Media` / `Export` | Decoding, audio composition, MP4/GIF/ProRes export |
| `Capture` | Recorder: SCStream, mic/camera, event tap, crash recovery |

## Contributing

Bug reports, ideas and pull requests are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md) for how to build, test and
send changes, and [SECURITY.md](SECURITY.md) for reporting security problems privately. Everyone taking part follows
the [code of conduct](CODE_OF_CONDUCT.md).

## License

Screen Playground is open source under the [MIT License](LICENSE).

The MIT license covers the code. The **Screen Playground name and app icon** are not part of it: if you ship your own
build or fork, please give it a different name and icon so people can tell it apart from the official app.
