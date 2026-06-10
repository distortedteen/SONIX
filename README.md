<p align="center">
  <img src="https://img.shields.io/badge/Python-3.9%2B-blue?style=flat&logo=python" alt="Python 3.9+">
  <img src="https://img.shields.io/badge/License-MIT-green?style=flat" alt="License MIT">
  <img src="https://img.shields.io/badge/version-1.0.0-ff69b4?style=flat" alt="Version 1.0.0">
  <img src="https://img.shields.io/badge/Platform-Linux%20%7C%20macOS-lightgrey?style=flat" alt="Platform">
</p>

<pre align="center">
  ░██████╗░██████╗░███╗   ██╗██╗██╗  ██╗
  ██╔════╝██╔═══██╗████╗  ██║██║╚██╗██╔╝
  ╚█████╗ ██║   ██║██╔██╗ ██║██║ ╚███╔╝
   ╚═══██╗██║   ██║██║╚██╗██║██║ ██╔██╗
  ██████╔╝╚██████╔╝██║ ╚████║██║██╔╝ ██╗
  ╚═════╝  ╚═════╝ ╚═╝  ╚═══╝╚═╝╚═╝  ╚═╝
</pre>

<h1 align="center">SONIX — Terminal Music Visualizer</h1>

<p align="center">
  Real-time FFT audio art in your terminal. 6 modes. 7 themes. 60 fps.
  <br>
  Built for screen recording and social media content.
</p>

---

## ✨ Features

- **6 visualization modes** — Classic bars, vertical mirror, oscilloscope wave, horizontal symmetric, Unicode blocks, rotating radial
- **7 color themes** — Synthwave, Fire, Ocean, Matrix, Mono, Nebula, Aurora
- **Real-time FFT** — Mel-scale frequency mapping with perceptually uniform band spacing
- **Beat detection** — Sub-bass energy analysis with adjustable sensitivity
- **Asymmetric smoothing** — Slow rise / fast fall for punchy, musical motion
- **Audio file playback** — WAV, MP3, FLAC, OGG, M4A, AAC via ffmpeg
- **System audio capture** — PipeWire loopback support (microphone-free)
- **60 fps render loop** — With adaptive frame pacing
- **Full terminal UI** — HUD with FPS counter, peak meter, beat indicator

---

## 📦 Installation

### Prerequisites

```bash
# Python 3.9+, numpy, and sounddevice
pip install numpy sounddevice

# Ensure PortAudio is available (if sounddevice fails):
# Debian/Ubuntu:  sudo apt install portaudio19-dev
# Fedora:         sudo dnf install portaudio-devel
# Arch/CachyOS:   sudo pacman -S portaudio
```

### Verify

```bash
python sonix.py --list-devices
```

You should see a list of audio input devices.

### Font (recommended)

Install a **Nerd Font** (e.g. [JetBrainsMono Nerd Font](https://www.nerdfonts.com/)) for full Unicode block character support.

---

## 🎮 Quick Start

```bash
# Default: mirror mode, synthwave theme
python sonix.py

# Pick mode and theme
python sonix.py --mode symmetric --theme fire

# Play an audio file
python sonix.py --file track.mp3

# Capture system audio (not microphone)
python sonix.py --system-audio

# Use a specific input device
python sonix.py --device 3
```

---

## 🎨 Visualization Modes

| Mode | Description | Best For |
|---|---|---|
| `bars` | Classic upward bar spectrum analyzer with floating peak caps | Clean, readable music visualization |
| `mirror` | Bars grow symmetrically outward from horizontal center | Dramatic drops and builds — **default** |
| `wave` | Oscilloscope-style raw PCM waveform | Chill/ambient, lo-fi aesthetics |
| `symmetric` | Bars radiate left/right from a vertical center axis | Highly photogenic symmetry |
| `blocks` | Sub-character Unicode shade precision (░▒▓█) | Detailed, textured look |
| `radial` | Rotating circular spectrum with particles | Abstract, artistic content |

Cycle modes at runtime with the `M` key.

## 🎭 Color Themes

| Theme | Gradient | Mood |
|---|---|---|
| `synthwave` | Indigo → hot pink | Retro cyberpunk |
| `fire` | Crimson → yellow | Aggressive, hype |
| `ocean` | Navy → cyan | Calm, flowing |
| `matrix` | Forest → lime | Hacker, dark |
| `mono` | Black → white | Minimal, clean |
| `nebula` | Purple → rose | Dreamy, ambient |
| `aurora` | Teal → ice blue | Cold, ethereal |

Cycle themes at runtime with the `T` key.

---

## ⌨️ Controls

### Live Mode (microphone / system audio)

| Key | Action |
|---|---|
| `M` | Cycle visualization mode |
| `T` | Cycle color theme |
| `Q` / `ESC` | Quit |

### File Mode (audio playback)

| Key | Action |
|---|---|
| `Space` | Play / Pause |
| `R` | Restart track |
| `[` / `]` | Seek backward / forward 5s |
| `M` | Cycle visualization mode |
| `T` | Cycle color theme |
| `Q` / `ESC` | Quit |

---

## ⚙️ CLI Reference

```
python sonix.py [options]

Options:
  -m, --mode MODE       Initial visualization mode (default: mirror)
  -t, --theme THEME     Initial color theme (default: synthwave)
  -d, --device N        Audio input device index
  -f, --file FILE       Audio file to play
  -s, --system-audio    Capture system audio (loopback)
  -l, --list-devices    List audio input devices and exit
  -h, --help            Show help
```

---

## 🧠 Architecture

```
AudioEngine                    Renderer
┌─────────────────────┐        ┌──────────────────┐
│ sounddevice capture │───────▶│  draw_bars()     │
│       ↓             │        │  draw_mirror()   │
│   Ring buffer       │        │  draw_wave()     │
│       ↓             │        │  draw_symmetric()│
│   FFT (4096)        │        │  draw_blocks()   │
│       ↓             │        │  draw_radial()   │
│   Mel-band mapping  │        │  draw_ui()       │
│       ↓             │        └──────────────────┘
│   Beat detection    │                 │
│       ↓             │                 ↓
│  magnitudes / wave  │          curses stdscr
│  beat / intensity   │
└─────────────────────┘
```

- **Audio pipeline**: Soundcard → ring buffer → Hann window → FFT → Mel aggregation → smoothing → beat detection
- **Mel scale**: Perceptually uniform frequency spacing (30 Hz → 16 kHz)
- **Smoothing**: Asymmetric EMA — slow rise (α=0.82), fast fall (α=0.68)
- **Beat detection**: Sub-bass energy ratio with 1s history and 140ms cooldown

---

## 🎬 Screen Recording Tips

- **Terminal size**: ~220 × 50 cells for 16:9 content
- **Font**: JetBrainsMono Nerd Font, 14–16px
- **OBS**: Window Capture → 1920×1080 @ 60fps → x264 CRF 18
- **Companion audio**: Use `--system-audio` with PipeWire loopback to capture internal audio

Recommended mode–theme pairings:

| Content | Mode | Theme |
|---|---|---|
| EDM / drops | `mirror` | `synthwave` |
| Hip-hop | `bars` | `fire` |
| Lo-fi / ambient | `wave` | `ocean` |
| Abstract art | `radial` | `nebula` |
| Minimal aesthetic | `symmetric` | `mono` |

---

## 📄 License

MIT

---

<p align="center">
  <sub>Built for terminal aesthetics and Instagram content.</sub>
</p>
