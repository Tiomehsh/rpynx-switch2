<p align="center">
  <img src="app/launcher/icon.jpg" width="140" alt="rpynx-switch2">
</p>

<h1 align="center">rpynx-switch2</h1>

<p align="center">
  <strong>Play Ren'Py visual novels natively on Nintendo Switch 2</strong><br>
  <sub>Ren'Py 8.5.3 · CPython 3.12.8 · Native 1080p · 120 Hz + VRR · Simplified Chinese UI</sub>
</p>

<p align="center">
  <a href="README.md">简体中文</a> · <a href="README.en.md">English</a>
</p>

<p align="center">
  <a href="https://github.com/Tiomehsh/rpynx-switch2/releases/latest"><img src="https://img.shields.io/github/v/release/Tiomehsh/rpynx-switch2?color=E60012" alt="Latest Release"></a>
  <img src="https://img.shields.io/badge/Platform-Nintendo%20Switch%202-E60012?logo=nintendoswitch&logoColor=white" alt="Nintendo Switch 2">
  <img src="https://img.shields.io/badge/Engine-Ren'Py%208.5.3-FF6B6B" alt="Ren'Py 8.5.3">
  <img src="https://img.shields.io/badge/Runtime-CPython%203.12.8-3776AB?logo=python&logoColor=white" alt="CPython 3.12.8">
  <img src="https://img.shields.io/badge/Display-1080p%20%C2%B7%20120Hz%20VRR-00C853" alt="1080p 120Hz VRR">
  <img src="https://img.shields.io/badge/License-MIT-blue" alt="MIT License">
</p>

> Native Nintendo Switch 2 (`ounce-devkit` / `libounce` / `ouncevk`) port of [nixentric/rpynx](https://github.com/nixentric/rpynx). Unofficial homebrew, not affiliated with Ren'Py or Nintendo. Intended for legally obtained, DRM-free Ren'Py games.

---

## Highlights

- **Native Switch 2 GPU acceleration**: Links against `libounce` and `ouncevk` (Mesa Zink + NVK Vulkan 1.4 / OpenGL ES 3.2).
- **Switch 2 memory & I/O tuning**: Automatically scales the active Ren'Py image cache limit to **1200 MB** (`im.cache.init()`), raises statement prediction to **48**, indexes archive directories in O(1), and suppresses per-keypress SD logging by default (`RSL_LOG_INPUT=1` to re-enable) so multi-GB 1080p titles stay responsive.
- **Native 1080p launcher**: 1920×1080 dot-for-dot OLED dark LVGL interface with Simplified Chinese localization, system shared-font fallback, and Switch 1 HOME-forwarder prompts removed.
- **120 Hz + VRR runtime with live toggle**: Requests 120 Hz variable refresh rate via `nwindowSetFrameRates` with 8 ms controller polling, and lets you switch **120 Hz VRR ↔ 60 Hz power-save** live from the in-game overlay.
- **OLED L3 quick overlay & top-right performance HUD**: Press **L3 (Left Stick click)** in-game for a launcher-styled quick menu synced to your chosen accent colour (Quick Save/Load, Hide UI, History, Auto-Forward, Refresh Rate & Pointer Speed toggles, clean Quit to Launcher), plus an optional non-intrusive **top-right performance HUD** showing live **FPS / static-frame status, image cache usage (`used/1200M`), SoC temp, and battery**.
- **Joy-Con 2 desktop mouse & multi-touch gestures**: Native Switch 2 Joy-Con 2 mouse (`PadPointer` / `nmouse`) and USB/BT mouse support with same-side shoulder suppression while mouse-engaged; touchscreen **2-finger tap** opens the game menu and **3-finger tap** toggles Hide UI.
- **Native fullscreen & multilingual keyboard**: Starts directly at native 1080p fullscreen and opens the full-language system software keyboard (including CJK / Pinyin IME with dictionary support).
- **Clean return to launcher**: Tears down the active GL/EGL context and shuts down `ouncevk` cleanly on exit with zero stray threads.
- **Switch 2 importer**: Imports games from folders, `.zip`, `.7z`, or `.rar` to an SD card or over Wi-Fi (FTP), tuned for Switch 2 1080p / 60 fps targets with 2:3 cover generation.

## Download

Download prebuilt Switch 2 binaries from the [latest release](https://github.com/Tiomehsh/rpynx-switch2/releases/latest):

| File | SD Card Path / Description |
|---|---|
| [rpynx-switch2-v1.1.0-sd.zip](https://github.com/Tiomehsh/rpynx-switch2/releases/latest/download/rpynx-switch2-v1.1.0-sd.zip) | Recommended: extract directly to the root of your Switch 2 SD card |
| [renpy-loader.nro](https://github.com/Tiomehsh/rpynx-switch2/releases/latest/download/renpy-loader.nro) | Graphical library launcher → `/switch/renpy-loader/renpy-loader.nro` |
| [renpy-runtime.nro](https://github.com/Tiomehsh/rpynx-switch2/releases/latest/download/renpy-runtime.nro) | Python 3.12 + Ren'Py 8.5.3 runtime → `/switch/renpy-loader/runtimes/renpy-runtime.nro` |
| [SHA256SUMS.txt](https://github.com/Tiomehsh/rpynx-switch2/releases/latest/download/SHA256SUMS.txt) | SHA-256 checksums |

## Quick Start

### 1. Launch in Full-Memory Mode

After copying the files to your SD card, hold **R** while opening any title from the HOME menu to enter Homebrew Menu, then launch `rpynx`.

> Applet mode (Album) does not have enough memory to run games.

### 2. Add Games to Switch 2 (No Terminal Required)

Choose either of these graphical ways to copy games onto your Switch 2:

#### Option A: Copy a `.zip` or Game Folder Straight to the SD Card (Simplest)

No PC software or command line needed — place games directly in **`/switch/renpy-loader/games/`** on your SD card:

1. **Copy the game**: Using an SD card reader, USB (MTP), or any graphical FTP app (such as FileZilla or [NS2Dock](https://github.com/Tiomehsh/NS2Dock)), drag either a Ren'Py game **`.zip` archive** or an extracted **game folder** (containing a `game/` subfolder) into `/switch/renpy-loader/games/`.
2. **Unpack on the console (for `.zip` files)**: Open `rpynx` on Switch 2, select the archive, and choose **Unpack**. The launcher extracts the game, packs non-ASCII filenames automatically, detects the runtime, and removes the `.zip` when finished.
3. **Cover art (optional)**: Drop any 2:3 portrait baseline JPEG named `cover.jpg` (up to `600×900`) into the game folder, or select **Change picture** on the game's detail page to crop artwork on-device.

#### Option B: Drag-and-Drop Desktop Importer (Wi-Fi / USB + Auto Cover Art)

Convenient for `.7z` / `.rar` archives or batch transfers:

1. Download the graphical desktop importer (`.exe` for Windows, `.dmg` for macOS) from the upstream [nixentric/rpynx latest release](https://github.com/nixentric/rpynx/releases/latest) and open it.
2. Drag a game folder or `.zip` / `.7z` / `.rar` archive into the window.
3. Choose your **SD card**, or press **+** in `rpynx` on Switch 2 → **Add games over Wi-Fi** / **USB**, enter the address shown on screen, and click **Export**.

> **Switch 2 note**: Performance warnings from the upstream Switch 1 importer (`720p` / `30 fps` / `4096` texture) can be ignored on Switch 2 — leave **Optimize** unchecked to keep native 1080p 60 fps media.
> **FAT32 note**: FAT32 SD cards cannot store a single `.rpa` file of 4 GiB or larger; split oversized `.rpa` archives or use exFAT.

<details>
<summary>Option C (Advanced): Command-Line Importer</summary>

This repository's `importer/rsl_import.py` includes Switch 2 media thresholds (1080p / 60 fps / 450×675 cover) and FTP `LIST` fallback:

```bash
# Export to a mounted SD card
python3 importer/rsl_import.py /path/to/MyGame.zip --out /Volumes/SWITCH_SD

# Or send over Wi-Fi (FTP) directly to Switch 2
python3 importer/rsl_import.py /path/to/MyGame.zip --out ftp://<Switch_IP>:5000
```

</details>

### 3. Default Controls

| Button | Action | Button | Action |
|---|---|---|---|
| **A** | Confirm / Advance | **L / R** | Rollback / Roll forward |
| **B** | Back / Cancel | **ZL / ZR** | Auto-forward / Hold to skip |
| **X** | Hide dialogue UI | **+** | Game menu (Save / Settings / Quit) |
| **Y** | Dialogue history | **L3 (Left Stick click)** | OLED quick overlay (Quick Save/Load, Hz toggle, Perf HUD, Quit) |
| **2-finger / 3-finger tap** | Game menu / Hide UI | **Hold + and − (3 s)** | Reset default bindings |

Every action can be remapped inside the launcher (**+** → **Controller settings**). Touchscreen input, multi-touch gestures, right-stick virtual cursor, **Joy-Con 2 desktop mouse**, and USB/Bluetooth mice are supported out of the box.

## Build with Docker

Requires Docker (on macOS, [OrbStack](https://orbstack.dev/) or Colima works cleanly).

### 1. Build the Switch 2 container image

Clone [ouncebrew/ounce-devkit](https://github.com/ouncebrew/ounce-devkit) alongside this repository and build the toolchain image:

```bash
git clone https://github.com/ouncebrew/ounce-devkit.git ../ounce-devkit
docker build -f Dockerfile.switch2 -t ns2-renpy-build ..
```

### 2. Compile libraries and `.nro` binaries

```bash
# First-time build: compile CPython 3.12.8 and Ren'Py 8.5.3 static libraries
docker run --rm -v "$PWD":/src -w /src ns2-renpy-build \
  sh -c "runtime/python/build.sh && runtime/renpy/build.sh"

# Build launcher -> dist/renpy-loader.nro
docker run --rm -v "$PWD":/src -w /src ns2-renpy-build make -j8

# Build runtime -> dist/renpy-runtime.nro
docker run --rm -v "$PWD":/src -w /src ns2-renpy-build make PROGRAM=runtime -j8
```

## Credits & License

- Upstream project: [nixentric/rpynx](https://github.com/nixentric/rpynx)
- Switch 2 devkit: [ouncebrew/ounce-devkit](https://github.com/ouncebrew/ounce-devkit)
- License: [MIT License](LICENSE)
