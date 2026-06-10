# SONIX — Terminal Music Visualizer
## Complete Documentation  ·  v1.0.0

---

```
  ░██████╗░██████╗░███╗   ██╗██╗██╗  ██╗
  ██╔════╝██╔═══██╗████╗  ██║██║╚██╗██╔╝
  ╚█████╗ ██║   ██║██╔██╗ ██║██║ ╚███╔╝
   ╚═══██╗██║   ██║██║╚██╗██║██║ ██╔██╗
  ██████╔╝╚██████╔╝██║ ╚████║██║██╔╝ ██╗
  ╚═════╝  ╚═════╝ ╚═╝  ╚═══╝╚═╝╚═╝  ╚═╝
```

---

## Table of Contents

1. [Overview](#1-overview)
2. [Installation](#2-installation)
3. [Quick Start](#3-quick-start)
4. [Visualization Modes](#4-visualization-modes)
5. [Color Themes](#5-color-themes)
6. [CLI Reference](#6-cli-reference)
7. [Runtime Controls](#7-runtime-controls)
8. [Screen Recording Guide](#8-screen-recording-guide)
9. [Architecture Deep-Dive](#9-architecture-deep-dive)
10. [Troubleshooting](#10-troubleshooting)

---

## 1. Overview

SONIX is a **real-time terminal music visualizer** built in Python. It captures audio from your microphone or system loopback, runs a **Mel-scale FFT** pipeline, and renders six different artistic visualization modes using Unicode block characters and 256-color ANSI terminals — all inside your terminal emulator.

Designed specifically for **screen recording and social media content**, every visual mode is optimized to look great at common terminal sizes and crop ratios.

**Key technical traits:**

- Real-time FFT with Mel-scale band mapping (perceptually uniform frequency spacing)
- Asymmetric smoothing (slow rise, faster fall) for punchy, musical feel
- Sub-bass beat detection with cooldown guard to avoid false positives
- 60fps render loop with frame-paced sleeping
- 7-level gradient coloring per theme
- 100% native Python — no compiled C extensions except numpy/sounddevice

---

## 2. Installation

### Requirements

| Dependency    | Version  | Purpose                           |
|---------------|----------|-----------------------------------|
| Python        | ≥ 3.9    | Runtime                           |
| numpy         | ≥ 1.21   | FFT, array math                   |
| sounddevice   | ≥ 0.4    | Cross-platform audio capture      |
| curses        | built-in | Terminal rendering (Python stdlib) |

### Install dependencies

```bash
pip install numpy sounddevice
```

On Fedora / RHEL systems you may also need:
```bash
sudo dnf install portaudio-devel python3-devel
pip install sounddevice --user
```

On Arch / CachyOS:
```bash
sudo pacman -S portaudio python-numpy
pip install sounddevice
```

### Verify audio backend

```bash
python -c "import sounddevice; print(sounddevice.query_devices())"
```

You should see a list of input devices. If you get an error, install PortAudio:

```bash
# Debian/Ubuntu
sudo apt install portaudio19-dev

# Fedora
sudo dnf install portaudio-devel

# Arch
sudo pacman -S portaudio
```

### Font recommendation

Install a Nerd Font (e.g., **JetBrainsMono Nerd Font**, **FiraCode Nerd Font**) in your terminal for maximum Unicode block character support. The visualizer uses:

```
▁ ▂ ▃ ▄ ▅ ▆ ▇ █   — block heights
░ ▒ ▓ █           — shade levels
▀ ▄               — half-blocks (peak caps)
● ○ ◉ ◦ · :       — radial particles
│ ─               — UI borders
```

---

## 3. Quick Start

```bash
# Run with defaults (mirror mode, synthwave theme)
python sonix.py

# Start in a specific mode and theme
python sonix.py --mode symmetric --theme fire

# List your audio devices first
python sonix.py --list-devices

# Use a specific device (e.g., device 3)
python sonix.py --device 3

# Short flags
python sonix.py -m radial -t ocean -d 2
```

---

## 4. Visualization Modes

### `bars` — Classic Spectrum Analyzer

The traditional upward bar chart. Each bar represents a Mel-scale frequency band. Bars include a floating peak cap that lingers above the bar before falling.

```
  ██
  ██ ██
  ██ ██ ██       ██
  ██ ██ ██ ██ ██ ██ ██
```

**Best for:** Standard music visualization aesthetic. Clean and readable.
**Instagram crop:** 4:5 portrait or 1:1 square.

---

### `mirror` — Vertical Mirror (Default)

Bars grow symmetrically **outward from the horizontal center** of the panel — upward and downward simultaneously. Creates a dramatic diamond-like silhouette that reacts to music in a highly cinematic way.

```
  ██████████████████████
  ████████████████████
  ██████████████████
  ────────────────────   ← center axis
  ██████████████████
  ████████████████████
  ██████████████████████
```

**Best for:** Dramatic music content, drops and builds. Looks stunning with SYNTHWAVE and NEBULA themes.
**Instagram crop:** 16:9 landscape or 4:5 portrait.

---

### `wave` — Oscilloscope Waveform

Renders the raw PCM audio signal as an oscilloscope trace. Vertical connector lines between adjacent samples create a continuous smooth curve. A dim center axis provides a visual anchor. Color intensity is modulated by instantaneous amplitude.

```
        ╭──╮         ╭──╮
  ──────╯  ╰────────╯  ╰──────────
```

**Best for:** Chill/ambient music, waveform aesthetics, lo-fi content.
**Instagram crop:** 16:9 landscape.

---

### `symmetric` — Horizontal Mirror

Bars radiate left and right from a **central vertical axis**, creating a perfectly mirrored butterfly effect. A thin center hairline anchors the symmetry. Beat peak caps glow on transients.

```
         ████│████
       ██████│██████
         ████│████
   ██████████│██████████
         ████│████
```

**Best for:** Highly photogenic. Symmetry reads extremely well as a still frame or in motion. Best with AURORA and OCEAN.
**Instagram crop:** 1:1 square.

---

### `blocks` — Unicode Shade Bars

Instead of integer cell heights, each bar uses `░ ▒ ▓ █` to achieve **sub-character precision** — effectively 5× the vertical resolution of standard bars. Transitions between shade levels as bands modulate give a very smooth, tactile appearance.

**Best for:** Detailed, textured look. Pairs well with MONO theme for minimal aesthetic.

---

### `radial` — Rotating Circular Spectrum

Frequency bands radiate outward from the screen center in a circular pattern, with a slow rotation applied for cinematic effect. A hollow center avoids visual crowding. Characters transition from `· : ◦ ○ ◉ ● ▪ ■` as distance from center increases. The center orb pulses on detected beats.

**Best for:** Artistic/abstract content. Very distinctive. Looks best with NEBULA or AURORA.
**Instagram crop:** 1:1 square or 4:5 portrait.

---

## 5. Color Themes

| Theme      | Color Range              | Mood                          |
|------------|--------------------------|-------------------------------|
| `synthwave`| Indigo → hot pink        | Retro, cyberpunk, night drive |
| `fire`     | Dark crimson → yellow    | Aggressive, hype, drops       |
| `ocean`    | Deep navy → cyan         | Calm, flowing, electronic     |
| `matrix`   | Forest green → lime      | Hacker, technical, dark       |
| `mono`     | Near-black → white       | Minimal, cinematic, clean     |
| `nebula`   | Dark purple → rose       | Dreamy, ambient, mysterious   |
| `aurora`   | Dark teal → ice blue     | Cold, ethereal, lo-fi         |

Each theme defines:
- **7 gradient bar colors** (Mel band energy → color level mapping)
- **Beat flash color** (accent on transient peaks)
- **Title / border / accent** UI colors

Themes use **256-color xterm palette** numbers, guaranteed to render correctly in:
- Alacritty, Kitty, WezTerm, iTerm2, GNOME Terminal, Konsole
- tmux, screen (with 256-color passthrough)

---

## 6. CLI Reference

```
usage: sonix [-h] [--mode {bars,mirror,wave,symmetric,blocks,radial}]
             [--theme {synthwave,fire,ocean,matrix,mono,nebula,aurora}]
             [--device N] [--list-devices]
```

| Flag                  | Short | Default     | Description                             |
|-----------------------|-------|-------------|-----------------------------------------|
| `--mode MODE`         | `-m`  | `mirror`    | Initial visualization mode             |
| `--theme THEME`       | `-t`  | `synthwave` | Initial color theme                    |
| `--device N`          | `-d`  | system def  | Audio input device by index            |
| `--list-devices`      | `-l`  | —           | Print audio device list and exit       |
| `--help`              | `-h`  | —           | Show help                              |

### Examples

```bash
# Default run
python sonix.py

# Fire theme, bars mode
python sonix.py -m bars -t fire

# Ocean + wave for ambient recording
python sonix.py -m wave -t ocean

# Radial art mode, nebula theme, specific mic
python sonix.py -m radial -t nebula -d 1

# Check available audio devices
python sonix.py -l
```

---

## 7. Runtime Controls

| Key      | Action                        |
|----------|-------------------------------|
| `M`      | Cycle to next visualization mode |
| `T`      | Cycle to next color theme     |
| `Q`      | Quit                          |
| `X`      | Quit (alternative)            |
| `ESC`    | Quit                          |

All controls are case-insensitive.

---

## 8. Screen Recording Guide

### Terminal setup for best visual quality

**Recommended terminal size:** `220 × 50` cells or larger.

```bash
# Resize your terminal programmatically (most emulators support this)
printf '\e[8;50;220t'
```

**Font:** JetBrainsMono Nerd Font, size 14–16px. Larger font = thicker bars = better visibility.

**Disable terminal chrome for recording:** Most terminal emulators have a fullscreen mode. In Alacritty on Hyprland, float the window with no decorations.

### OBS Studio Setup

1. Add a **Window Capture** or **Screen Capture** source targeting your terminal
2. Set output to **1920×1080** at **60fps**
3. Use **x264 / H.264**, CRF 18 for maximum quality
4. Add a **Color Correction** filter: boost Saturation +15 to make colors pop on Instagram

### Hyprland-specific (for your setup)

```bash
# Launch in a floating, borderless Hyprland window
hyprctl dispatch exec "[float;size 1200 630;center]" alacritty -e python sonix.py -m mirror -t synthwave
```

Add to your Hyprland config for one-shot binding:
```
bind = SUPER SHIFT, V, exec, [float;size 1200 630;center] alacritty -e python ~/sonix.py -m mirror -t synthwave
```

### Using PipeWire loopback (capture system audio, not mic)

If you want to visualize music playing on your system instead of microphone input:

```bash
# List devices — look for "Monitor of ..." entries
python sonix.py --list-devices

# The Monitor device captures system audio output
python sonix.py --device <monitor_device_id>
```

With PipeWire + pw-loopback:
```bash
pw-loopback --capture-props='media.class=Audio/Sink' &
python sonix.py --list-devices   # find the new loopback device
python sonix.py -d <loopback_id> -m symmetric -t synthwave
```

### Mode–Theme pairing recommendations for Instagram

| Content type          | Mode       | Theme      | Why                                   |
|-----------------------|------------|------------|---------------------------------------|
| EDM / drops           | `mirror`   | `synthwave`| Dramatic symmetry + cyberpunk palette |
| Hip-hop               | `bars`     | `fire`     | Classic look, aggressive colors       |
| Lo-fi / ambient       | `wave`     | `ocean`    | Calm oscilloscope, cool tones         |
| Metal / heavy         | `blocks`   | `fire`     | Dense texture, red heat map           |
| Abstract art          | `radial`   | `nebula`   | Circular art, dreamy purple-rose      |
| Minimal aesthetic     | `symmetric`| `mono`     | Clean symmetry, black and white       |
| Chill electronic      | `mirror`   | `aurora`   | Soft teal/ice, smooth motion          |

### Post-processing tips

- **Crop to 9:16** (1080×1920) by zooming into the center of the terminal for Stories/Reels
- **Add a blur vignette** in CapCut around the edges to make terminal borders disappear
- **Reverse the color** with a hue-rotate filter on MONO theme for an invert effect
- **Speed up 2×** for Reels — the motion reads better at higher speed

---

## 9. Architecture Deep-Dive

### Module layout

```
sonix.py
├── Constants          (SAMPLE_RATE, FFT_SIZE, SMOOTH_*, BEAT_*)
├── Enums              (VisMode, ColorTheme)
├── THEMES dict        (256-color palette definitions)
├── AudioEngine        (audio capture + DSP)
│   ├── _mel_bands()   — Mel-scale FFT bin mapping
│   ├── _cb()          — sounddevice audio callback
│   └── _process_loop() — FFT, smoothing, beat detection
├── Renderer           (all curses drawing)
│   ├── _setup_colors() — curses color pair init
│   ├── _bar_attr()    — gradient color lookup
│   ├── draw_bars()
│   ├── draw_mirror()
│   ├── draw_wave()
│   ├── draw_symmetric()
│   ├── draw_blocks()
│   ├── draw_radial()
│   └── draw_ui()
└── Sonix              (main app, render loop, input)
    ├── _handle_input()
    ├── _render()
    └── run()
```

### Audio pipeline

```
Microphone / Loopback
        │
        ▼
sounddevice.InputStream  (CHUNK_SIZE=1024 samples, 44100 Hz)
        │  audio callback — called every ~23ms
        ▼
Ring buffer (FFT_SIZE=4096 float32 samples)
        │
        ▼  Background thread at 60fps:
Apply Hann window  → reduces spectral leakage at buffer edges
        │
        ▼
numpy.fft.rfft(4096)  → 2049 complex bins
        │
        ▼
Magnitude  →  dB conversion  →  normalize to [0, 1]
        │
        ▼
Mel-band aggregation (NUM_BANDS bins, logarithmic spacing)
  Each band = mean of FFT bins in that perceptual frequency range
        │
        ▼
Asymmetric EMA smoothing
  rising:  smooth[i] = 0.82 * smooth[i] + 0.18 * raw[i]
  falling: smooth[i] = 0.68 * smooth[i] + 0.32 * raw[i]
        │
        ▼
Beat detection:
  energy = mean(raw_bands[0:n//10])²   (sub-bass bands)
  ratio  = energy / rolling_mean(last 43 frames)
  BEAT   = ratio > 1.35 AND cooldown elapsed
        │
        ▼
self.magnitudes, self.beat_detected, self.beat_intensity
(read by Renderer on every frame)
```

### Why Mel scale?

The Mel scale is a perceptual frequency scale where equal distances correspond to equal perceived pitch differences. Standard linear FFT bins give huge resolution to high frequencies (which humans hear poorly) and barely any bins to bass (which we perceive most strongly).

Mel mapping fixes this: the 128 bars you see represent ~30 Hz to 16 kHz with perceptually uniform spacing, so bass, mids, and highs each occupy proportional visual real estate.

### Why asymmetric smoothing?

Music should feel **punchy**. When a beat hits, bars should jump up fast. When it fades, they should linger slightly before falling. The asymmetric EMA implements this:

```python
alpha = SMOOTH_RISE if delta > 0 else SMOOTH_FALL
# SMOOTH_RISE = 0.82  → bar rises to 18% of target per frame  (slower)
# SMOOTH_FALL = 0.68  → bar falls to 32% of target per frame  (faster)
```

This gives bars an organic, physical feel — like the real energy of sound decaying naturally.

### Beat detection algorithm

Sub-bass energy (bands 0 to n//10, approximately 30–200 Hz) is squared to emphasize peaks, then compared to a rolling mean of the last ~43 frames (~1 second).

```
beat_detected = (current_energy / rolling_avg) > 1.35
             AND (time_since_last_beat > 0.14s)
```

The 1.35 threshold means "current bass energy is 35% above the recent average." The cooldown prevents multiple triggers per kick drum hit.

### Render loop

```python
while running:
    handle_input()       # poll getch(), update mode/theme state
    render_frame()       # erase → draw vis → draw UI → refresh
    # curses timeout(14) provides the ~14ms frame pacing implicitly
```

curses `timeout(14)` means `getch()` blocks for up to 14ms, giving a natural 60fps ceiling without busy-waiting.

---

## 10. Troubleshooting

### `PortAudio / sounddevice` errors on startup

```
OSError: [Errno -9996] Invalid input device (no default)
```

**Fix:** List devices and specify one explicitly:
```bash
python sonix.py --list-devices
python sonix.py --device 0
```

---

### Visualizer shows nothing / very low bars

The visualizer captures microphone input by default. If your music plays through speakers, the mic picks up room audio (quiet). For better results:

1. Use a loopback device to capture system audio (see §8)
2. Play music louder
3. Use headphones and hum/sing into the mic as a test

---

### Colors look wrong / 8 colors only

Your terminal may not support 256 colors.

```bash
echo $TERM           # should be: xterm-256color or similar
tput colors          # should print: 256
```

Fix:
```bash
export TERM=xterm-256color
python sonix.py
```

In tmux, add to `~/.tmux.conf`:
```
set -g default-terminal "tmux-256color"
set -ag terminal-overrides ",xterm-256color:RGB"
```

---

### Bars look choppy / low framerate

1. Reduce terminal size — fewer cells to draw = faster render
2. Check CPU load: `htop` — the DSP thread should use < 5% on modern hardware
3. Try a simpler mode (`bars` or `blocks`) which are computationally lighter than `radial`

---

### Unicode characters render as boxes / question marks

Install a Nerd Font or a complete Unicode font. Quick test:
```bash
python -c "print('▁▂▃▄▅▆▇█ ░▒▓ ● ○ ◉')"
```

If any character shows as □, your font doesn't support it. Install JetBrainsMono Nerd Font and set it in your terminal emulator.

---

### `ModuleNotFoundError: No module named 'sounddevice'`

```bash
pip install sounddevice numpy
# or with --user flag:
pip install --user sounddevice numpy
# or Fedora/CachyOS system Python:
pip install sounddevice numpy --break-system-packages
```

---

*SONIX v1.0.0 — built for terminal aesthetics and Instagram content*
