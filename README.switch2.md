# rpynx-switch2

Switch 2 (`ounce-devkit` / `libounce` / `ouncevk`) port of [nixentric/rpynx](https://github.com/nixentric/rpynx) (Ren'Py 8.5.3 + CPython 3.12.8).

## Highlights

- **Native Switch 2 GPU acceleration**: Links against `ouncevk` (Mesa Zink + NVK Vulkan 1.4 / OpenGL ES 3.2) and `libounce`.
- **Native 1080p launcher**: 1920x1080 dot-for-dot LVGL rendering with Simplified Chinese UI (`PlSharedFontType_ChineseSimplified` primary font + `Standard` fallback).
- **120 Hz + VRR runtime**: Requests 120 Hz + VRR via `nwindowSetFrameRates` with 120 Hz Ren'Py frame pacing and 8 ms controller polling.
- **Clean return to launcher**: Releases active GL/EGL context and shuts down `ouncevk` cleanly on exit with zero stray threads.

## Build with Docker

```bash
docker build -f Dockerfile.switch2 -t ns2-renpy-build .

# Build CPython 3.12.8 & Ren'Py 8.5.3 static libraries (first time only)
docker run --rm -v "$PWD":/src -w /src ns2-renpy-build sh -c "runtime/python/build.sh && runtime/renpy/build.sh"

# Build launcher (dist/renpy-loader.nro)
docker run --rm -v "$PWD":/src -w /src ns2-renpy-build make -j8

# Build runtime (dist/renpy-runtime.nro)
docker run --rm -v "$PWD":/src -w /src ns2-renpy-build make PROGRAM=runtime -j8
```

## Deploy to SD Card

Copy the built binaries to your Switch 2 SD card:

- `dist/renpy-loader.nro` -> `/switch/renpy-loader/renpy-loader.nro`
- `dist/renpy-runtime.nro` -> `/switch/renpy-loader/runtimes/renpy-runtime.nro`

Launch from Homebrew Menu in full-memory mode (hold `R` while opening a title).
